"""
OCPL Attack Robustness — §3.5.4 举证辅助 + 攻击模拟
======================================================

提供标准化的去水印攻击模拟和鲁棒性自检能力。

支持的攻击类型：
  1. RandomResample   — 随机重采样（替换 rate 比例的 token）
  2. WindowShuffle    — 滑动窗口打乱
  3. TopKReplace      — Top-K 截断替换

用法::

    from src.robustness import AttackSuite, RobustnessReport

    suite = AttackSuite()
    attacked = suite.attack(token_ids, "resample", rate=0.15)
    report = suite.full_robustness_check(
        token_ids=original_tokens,
        detector=my_detector,
        identity_db=db,
    )
    print(report.summary())

从 demos/ocpl_dewatermark_demo.py 的攻击逻辑工程化迁移。
"""

import random
import time
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Any, Callable


# ====================================================================
#   攻击函数（纯操作，无依赖）
# ====================================================================

def attack_resample(
    token_ids: List[int],
    rate: float = 0.15,
    seed: Optional[int] = None,
) -> List[int]:
    """
    随机重采样攻击：将 rate 比例的 token 替换为随机值.

    Args:
        token_ids: 原始 token id 序列
        rate: 替换比例 (0~1)
        seed: 随机种子（可复现）

    Returns:
        攻击后的 token 序列（副本）
    """
    if seed is not None:
        random.seed(seed)
    attacked = list(token_ids)
    n = len(attacked)
    n_replace = max(1, int(n * rate))
    indices = random.sample(range(n), n_replace)
    vocab_max = max(token_ids) + 1 if token_ids else 100
    for idx in indices:
        attacked[idx] = random.randint(0, vocab_max - 1)
    return attacked


def attack_window_shuffle(
    token_ids: List[int],
    window_size: int = 5,
    seed: Optional[int] = None,
) -> List[int]:
    """
    滑动窗口打乱攻击：在窗口内随机排列 token 顺序.

    Args:
        token_ids: 原始 token id 序列
        window_size: 窗口大小
        seed: 随机种子

    Returns:
        攻击后的 token 序列（副本）
    """
    if seed is not None:
        random.seed(seed)
    attacked = list(token_ids)
    step = max(1, window_size // 2 + 1)
    for i in range(0, len(attacked) - window_size, step):
        end = min(i + window_size, len(attacked))
        window = attacked[i:end]
        random.shuffle(window)
        attacked[i:end] = window
    return attacked


def attack_topk_replace(
    token_ids: List[int],
    logits_matrix: List[List[float]],
    rate: float = 0.20,
    k: int = 3,
    seed: Optional[int] = None,
) -> List[int]:
    """
    Top-K 截断替换攻击：用模型的高概率词替换低概率位置的 token.

    Args:
        token_ids: 原始 token id 序列
        logits_matrix: 模型的 logits 矩阵 [vocab_size x vocab_size]
                       （每个前序 token 对应的输出分布）
        rate: 替换比例
        k: 从 top-k 中随机选择
        seed: 随机种子

    Returns:
        攻击后的 token 序列（副本）

    注意：
        如果没有 logits_matrix，此攻击会降级为随机重采样.
    """
    if seed is not None:
        random.seed(seed)

    # 无 logits 时降级为 resample
    if not logits_matrix:
        return attack_resample(token_ids, rate=rate)

    import numpy as np

    attacked = list(token_ids)
    n = len(attacked)
    n_replace = max(1, int(n * rate))
    indices = sorted(random.sample(range(n), n_replace))

    for idx in indices:
        prev_tid = attacked[idx - 1] if idx > 0 else 0
        if prev_tid < len(logits_matrix):
            logits = np.array(logits_matrix[prev_tid], dtype=np.float64).copy()
            topk_indices = np.argsort(logits)[-k:].tolist()
            attacked[idx] = random.choice(topk_indices)
        else:
            # 超出范围则随机替换
            vocab_max = max(token_ids) + 1
            attacked[idx] = random.randint(0, vocab_max - 1)

    return attacked


# ====================================================================
#   内置攻击注册表
# ====================================================================

# 标准攻击名称 → (函数, 默认参数, 描述)
_ATTACK_REGISTRY: Dict[str, Dict] = {
    "resample": {
        "fn": attack_resample,
        "kwargs": {"rate": 0.15},
        "label": "Random Resample",
        "description": "随机重采样：替换 15% 的 token 为随机值",
    },
    "window_shuffle": {
        "fn": attack_window_shuffle,
        "kwargs": {"window_size": 5},
        "label": "Window Shuffle",
        "description": "滑动窗口打乱：在 5-token 窗口内随机排列",
    },
    "topk_replace": {
        "fn": attack_topk_replace,
        "kwargs": {"rate": 0.20, "k": 3},
        "label": "Top-K Replace",
        "description": "Top-K 截断：用高概率词替换 20% 的 token",
    },
}


def get_attack_names() -> List[str]:
    """返回所有已注册的攻击名称."""
    return list(_ATTACK_REGISTRY.keys())


def get_attack_info(name: str) -> Dict:
    """获取指定攻击的信息."""
    info = _ATTACK_REGISTRY.get(name)
    if not info:
        raise ValueError(f"未知攻击类型: '{name}'. 可选: {get_attack_names()}")
    return dict(info)


# ====================================================================
#   攻击套件（统一接口）
# ====================================================================

class AttackSuite:
    """
    OCPL 攻击套件 —— 统一执行多种去水印攻击并收集结果.

    用法::

        suite = AttackSuite()

        # 单次攻击
        attacked = suite.attack(tokens, "resample", rate=0.15)

        # 批量攻击 + 检测
        results = suite.run_all_attacks(
            token_ids=tokens,
            detect_fn=lambda ids: my_detector.detect(ids),
        )
        for r in results:
            print(f"{r['attack_name']}: z={r['z_score']:+.2f}")
    """

    def __init__(self, custom_attacks: Optional[Dict] = None):
        """
        Args:
            custom_attacks: 自定义攻击字典，格式同 _ATTACK_REGISTRY
                            会与内置攻击合并
        """
        self._attacks = dict(_ATTACK_REGISTRY)
        if custom_attacks:
            self._attacks.update(custom_attacks)

    def attack(
        self,
        token_ids: List[int],
        attack_name: str,
        **kwargs,
    ) -> List[int]:
        """
        执行单次攻击.

        Args:
            token_ids: 原始 token 序列
            attack_name: 攻击名称 ("resample" / "window_shuffle" / "topk_replace")
            **kwargs: 覆盖该攻击的默认参数

        Returns:
            攻击后的 token 序列
        """
        info = self._attacks.get(attack_name)
        if not info:
            raise ValueError(
                f"未知攻击: '{attack_name}'. 可选: {list(self._attacks.keys())}"
            )

        fn = info["fn"]
        params = {**info.get("kwargs", {}), **kwargs}
        return fn(token_ids, **params)

    def run_all_attacks(
        self,
        token_ids: List[int],
        detect_fn: Callable[[List[int]], Dict],
        logits_matrix: Optional[List] = None,
        start_prev: int = 0,
        attack_seed: int = 42,
        include_original: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        对同一组 token 执行所有注册的攻击，并用检测函数逐一评估.

        Args:
            token_ids: 原始 token 序列
            detect_fn: 检测函数，签名为 fn(attacked_tokens) -> detection_dict
                       返回的 dict 至少包含 "z_score", "is_watermarked"
            logits_matrix: 模型 logits（用于 TopKReplace 攻击）
            start_prev: 起始前序 token
            include_original: 是否包含原始（未攻击）文本的检测结果
            attack_seed: 攻击使用的随机种子

        Returns:
            结果列表，每项为：
              {
                "attack_name": str,
                "attack_label": str,
                "token_count": int,
                "z_score": float,
                "is_watermarked": bool,
                "detection_detail": dict,
              }
        """
        random.seed(attack_seed)
        results = []

        # 原始文本
        if include_original:
            orig_det = detect_fn(list(token_ids))
            results.append({
                "attack_name": "original",
                "attack_label": "Original (无攻击)",
                "token_count": len(token_ids),
                "z_score": orig_det.get("z_score", 0),
                "is_watermarked": orig_det.get("is_watermarked", False),
                "detection_detail": orig_det,
            })

        # 各类攻击
        for name, info in self._attacks.items():
            params = dict(info.get("kwargs", {}))
            # 注入 logits_matrix 给 topk_replace
            if name == "topk_replace":
                params["logits_matrix"] = logits_matrix

            attacked_tokens = self.attack(token_ids, name, **params)
            det_result = detect_fn(attacked_tokens)

            results.append({
                "attack_name": name,
                "attack_label": info["label"],
                "token_count": len(attacked_tokens),
                "z_score": det_result.get("z_score", 0),
                "is_watermarked": det_result.get("is_watermarked", False),
                "detection_detail": det_result,
                "_attacked_tokens": attacked_tokens,  # 内部保留供联合检测使用
            })

        return results


# ====================================================================
#   鲁棒性报告
# ====================================================================

@dataclass
class RobustnessReport:
    """
    鲁棒性自检完整报告.

    包含单种子检测和联合检测在各类攻击下的表现对比。
    """

    # 元信息
    model_label: str = ""
    timestamp: float = field(default_factory=time.time)
    total_tokens: int = 0

    # 单种子检测结果（每种攻击一个）
    single_results: List[Dict[str, Any]] = field(default_factory=list)

    # 联合检测结果（每种攻击一个）
    joint_results: List[Dict[str, Any]] = field(default_factory=list)

    # 统计汇总
    survival_rate_single: float = 0.0   # 单种子攻击后检出率
    survival_rate_joint: float = 0.0    # 联合检测攻击后检出率
    min_z_single: float = 0.0           # 单种子最低 z
    min_z_joint: float = 0.0            # 联合检测最低 z

    # 判定结论
    passed: bool = False                # 是否通过鲁棒性基准
    threshold_z: float = 1.96           # 判定阈值
    threshold_survival: float = 0.5     # 存活率阈值（50% 的攻击后仍可检出）

    def to_dict(self) -> dict:
        d = asdict(self)
        # 移除内部字段
        d.pop("_attacked_tokens", None)
        return d

    def to_json(self) -> str:
        import json
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def summary(self) -> str:
        """返回人类可读摘要."""
        flag = "✅ PASS" if self.passed else "❌ FAIL"
        lines = [
            f"╔══ Robustness Report: {self.model_label or 'N/A'} ══{flag}══╗",
            f"  总 token 数:     {self.total_tokens}",
            f"  攻击种类数:      {len(self.single_results)}",
            "",
            f"  ┌─ 单种子检测 ─────────────────────────────┐",
            f"  │  攻击后存活率:  {self.survival_rate_single:.0%}",
            f"  │  最低 Z-Score:  {self.min_z_single:+.2f}",
            f"  └──────────────────────────────────────────┘",
            "",
            f"  ┌─ 联合检测增强 ───────────────────────────┐",
            f"  │  攻击后存活率:  {self.survival_rate_joint:.0%}",
            f"  │  最低 Z-Score:  {self.min_z_joint:+.2f}",
            f"  │  Δ提升(存活率): {(self.survival_rate_joint - self.survival_rate_single):+.0%}",
            f"  └──────────────────────────────────────────┘",
            "",
            f"  判定阈值: z>{self.threshold_z}, 存活率>{self.threshold_survival:.0%}",
            f"  结论: {flag}",
            f"╚══════════════════════════════════════════════╝",
        ]
        return "\n".join(lines)


def compute_robustness_report(
    single_attack_results: List[Dict],
    joint_attack_results: List[Dict],
    model_label: str = "",
    total_tokens: int = 0,
    threshold_z: float = 1.96,
    threshold_survival: float = 0.5,
) -> RobustnessReport:
    """
    从攻击结果计算鲁棒性报告.

    Args:
        single_attack_results: AttackSuite.run_all_attacks() 的返回（单种子模式）
        joint_attack_results: 同上（联合检测模式）
        model_label: 模型标签
        total_tokens: 原始 token 数量
        threshold_z: z-score 判定阈值
        threshold_survival: 存活率判定阈值

    Returns:
        RobustnessReport
    """
    # 排除 "original" 条目，只统计攻击后的存活情况
    single_attacked = [r for r in single_attack_results if r["attack_name"] != "original"]
    joint_attacked = [r for r in joint_attack_results if r["attack_name"] != "original"]

    surv_single = sum(1 for r in single_attacked if r["is_watermarked"])
    surv_joint = sum(1 for r in joint_attacked if r["is_watermarked"])

    n_attacks = max(len(single_attacked), 1)
    n_joint = max(len(joint_attacked), 1)

    min_z_s = min((r["z_score"] for r in single_attacked), default=0.0)
    min_z_j = min((r["z_score"] for r in joint_attacked), default=0.0)

    rate_s = surv_single / n_attacks
    rate_j = surv_joint / n_joint

    # 通过条件：联合检测存活率 > 阈值 且 最小 z > 阈值
    passed = rate_j >= threshold_survival and min_z_j >= threshold_z

    return RobustnessReport(
        model_label=model_label,
        total_tokens=total_tokens,
        single_results=single_attack_results,
        joint_results=joint_attack_results,
        survival_rate_single=rate_s,
        survival_rate_joint=rate_j,
        min_z_single=min_z_s,
        min_z_joint=min_z_j,
        passed=passed,
        threshold_z=threshold_z,
        threshold_survival=threshold_survival,
    )
