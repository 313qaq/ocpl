"""
OCPL Multi-Generation Joint Detector — §3.5.2 分层冗余核心实现
===============================================================

多代联合检测器：遍历身份库中所有历史种子，分别检测后取最优结果。

核心思想（实验验证结论）：
  攻击者可能破坏了最新一代的水印信号，
  但更早的代际（如 Round A 的原始水印）可能有残留。
  通过查询完整的身份迭代记录，可以捕获这些残留信号。

实验关键数据（ocpl_dewatermark_demo.py）：
  Fusion D (二代) + 窗口打乱攻击:
    - 单种子检测(D的seed): z=-0.22 ❌ 未检出
    - 联合检测(回溯到A):   z=+1.56 ✅ 检出
    → Δ = +1.78

从 demos/ocpl_dewatermark_demo.py 的 enhanced_detect() 工程化迁移。
"""

import math
import hashlib
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any


# ------------------------------------------------------------------
#  轻量 KGW 检测内核（不依赖 torch / MarkLLM）
# ------------------------------------------------------------------

class KGWDetectorCore:
    """
    纯 Python 实现的 KGW 水印检测内核。

    用于：
    1. 联合检测中的批量种子扫描
    2. 离线环境（无 GPU / 无 transformers）
    3. token_id 级别的精确检测

    与 MarkLLM/L2Detector 的关系：
      L2Detector → 面向真实 tokenizer 的文本级检测（生产路径）
      KGWDetectorCore → 面向 token_id 序列的检测（离线/联合检测路径）
    """

    def __init__(
        self,
        seed: int,
        vocab_size: int,
        strength: float = 6.0,
        green_ratio: float = 0.5,
        hashing_key: str = "kgw-ocpl",
    ):
        self.seed = seed
        self.vocab_size = vocab_size
        self.strength = strength
        self.green_ratio = green_ratio
        self.hashing_key = hashing_key

    def _is_green(self, token_id: int, prev_token: int = 0) -> bool:
        """判断某个 token 是否在绿名单上."""
        h = hashlib.sha256()
        h.update(f"{self.hashing_key}-{self.seed}-{prev_token}".encode())
        h.update(str(token_id).encode())
        return (int(h.hexdigest(), 16) % 100) < (self.green_ratio * 100)

    def detect(
        self,
        token_ids: List[int],
        start_prev: int = 0,
        p_threshold: float = 0.05,
    ) -> "DetectionResult":
        """
        对 token_id 序列执行 KGW 检测.

        Args:
            token_ids: 待检测的 token id 列表
            start_prev: 起始前序 token（用于第一个 token 的 hash）
            p_threshold: 显著性阈值

        Returns:
            DetectionResult
        """
        n = len(token_ids)
        if n == 0:
            return DetectionResult(
                score=0, z_score=0, p_value=1.0,
                is_watermarked=False, message="空序列",
                green_count=0, total_tokens=0, seed=self.seed,
            )

        green = 0
        prev = start_prev
        for tid in token_ids:
            if self._is_green(tid, prev):
                green += 1
            prev = tid

        ratio = green / n
        exp_r = self.green_ratio
        std_err = math.sqrt(exp_r * (1 - exp_r) / n)
        z = (ratio - exp_r) / std_err if std_err > 0 else 0.0

        if z > 0:
            p = 0.5 * (1 - math.erf(z / math.sqrt(2)))
        else:
            p = 1.0 - 0.5 * (1 - math.erf(-z / math.sqrt(2)))

        is_wm = p < p_threshold and ratio > exp_r
        msg = (
            f"[WM] z={z:+.2f} p={p:.2e}"
            if is_wm
            else f"[NO] z={z:+.2f} p={p:.2e}"
        )

        return DetectionResult(
            score=round(ratio, 6),
            z_score=round(z, 4),
            p_value=round(p, 8),
            is_watermarked=is_wm,
            message=msg,
            green_count=green,
            total_tokens=n,
            seed=self.seed,
        )


@dataclass
class DetectionResult:
    """单次检测结果."""
    score: float           # 绿名单占比
    z_score: float         # Z-Score
    p_value: float         # P 值
    is_watermarked: bool   # 是否检出水印
    message: str           # 人类可读消息
    green_count: int       # 绿名单 token 数
    total_tokens: int      # 总 token 数
    seed: int = 0          # 使用的种子值

    def to_dict(self) -> dict:
        return asdict(self)

    def summary(self) -> str:
        return self.message


# ------------------------------------------------------------------
#  多代联合检测器
# ------------------------------------------------------------------

@dataclass
class JointDetectionResult:
    """
    多代联合检测结果.

    包含两种策略的结果：
      - max-z 策略：取所有种子中最高的 z-score
      - weighted-top3 策略：取 top-3 加权融合
    """
    # max-z 策略结果
    best_z: float
    best_match_id: Optional[str]
    best_match_generation: int = 1
    best_detection: Optional[DetectionResult] = None

    # 所有种子的独立检测结果
    all_scores: List[Dict[str, Any]] = field(default_factory=list)
    # 格式：[(record_id, z_score, is_watermarked), ...]

    # 加权融合策略结果
    combined_z: float = 0.0
    combined_is_watermarked: bool = False

    # 最终判定
    is_watermarked: bool = False
    strategy: str = "max-z + weighted-top3-fusion"

    # 元信息
    delta_improvement: float = 0.0  # vs 单种子检测的提升量
    single_seed_z: float = 0.0     # 单种子检测时的 z（用于计算 Δ）

    def to_dict(self) -> dict:
        d = asdict(self)
        if self.best_detection:
            d["best_detection"] = self.best_detection.to_dict()
        return d

    def summary(self) -> str:
        """返回人类可读摘要."""
        flag = "✅ WM" if self.is_watermarked else "❌ NO"
        delta_s = f", Δ={self.delta_improvement:+.2f}" if self.delta_improvement != 0 else ""
        match_s = f" (匹配: {self.best_match_id})" if self.best_match_id else ""
        return (
            f"[Joint {flag}] best_z={self.best_z:+.2f}, "
            f"combined_z={self.combined_z:+.2f}{delta_s}{match_s}"
        )


class MultiGenerationDetector:
    """
    OCPL 多代联合检测器.

    用法::

        from src.lineage import IdentityDatabase
        from src.multi_detect import MultiGenerationDetector

        db = IdentityDatabase.from_file("identity_chain.json")
        detector = MultiGenerationDetector(identity_db=db)

        # 用 token_ids 检测
        result = detector.detect(token_ids)

        # 或者用种子映射字典检测（兼容 demo 格式）
        result = detector.detect_with_seed_map(token_ids, seed_map)

    检测策略：
      Strategy 1 (max-z): 遍历所有历史种子，取最高 z-score
        → 适合"是否有 OCPL 水印"的二分类判断

      Strategy 2 (weighted-top3): 取 z 最高的 top-3 种子加权平均
        → 权重 [1.0, 0.6, 0.3]，降低单次统计波动的噪声影响
        → 更适合弱信号的累积检出
    """

    # Top-K 加权融合权重
    TOPK_WEIGHTS = [1.0, 0.6, 0.3]

    def __init__(
        self,
        identity_db=None,          # IdentityDatabase 实例（推荐）
        seed_map: Optional[Dict] = None,  # 兼容 demo 格式的原始字典
        default_strength: float = 6.0,
        default_p_threshold: float = 0.05,
    ):
        """
        Args:
            identity_db: IdentityDatabase 实例
            seed_map: 备选 —— {id: {seed, vocab, generation, parent, strength}}
            default_strength: 默认水印强度
            default_p_threshold: 默认显著性阈值
        """
        self.identity_db = identity_db
        self._seed_map = seed_map or {}
        self.default_strength = default_strength
        self.p_threshold = default_p_threshold

    @property
    def seed_map(self) -> Dict:
        """获取当前可用的种子映射."""
        if self.identity_db and not self._seed_map:
            return self.identity_db.get_seed_map()
        return self._seed_map

    def detect(
        self,
        token_ids: List[int],
        start_prev: int = 0,
        single_seed_id: Optional[str] = None,
    ) -> JointDetectionResult:
        """
        执行多代联合检测.

        Args:
            token_ids: 待检测的 token id 序列
            start_prev: 起始前序 token
            single_seed_id: 如果指定，同时记录该单种子的检测结果用于对比 Δ

        Returns:
            JointDetectionResult
        """
        smap = self.seed_map
        n = len(token_ids)

        if n == 0:
            return JointDetectionResult(
                best_z=0, best_match_id=None, is_watermarked=False,
            )

        all_dets = []

        for record_id, info in smap.items():
            core = KGWDetectorCore(
                seed=info["seed"],
                vocab_size=info["vocab"],
                strength=info.get("strength", self.default_strength),
            )
            det = core.detect(token_ids, start_prev=start_prev, p_threshold=self.p_threshold)
            all_dets.append({
                "id": record_id,
                "info": info,
                "det": det,
            })

        # --- 策略 1: Max-Z ---
        sorted_dets = sorted(all_dets, key=lambda x: x["det"].z_score, reverse=True)
        best = sorted_dets[0]

        # --- 策略 2: Weighted Top-3 ---
        top3 = sorted_dets[:3]
        weights = self.TOPK_WEIGHTS[:len(top3)]
        combined_z = sum(
            d["det"].z_score * w for d, w in zip(top3, weights)
        ) / sum(weights) if weights else 0.0
        combined_z = round(combined_z, 4)

        combined_is_wm = combined_z > 1.96  # 近似 95% 置信区间
        is_wm_final = combined_is_wm or best["det"].is_watermarked

        # 计算 Δ（如果提供了单种子参考）
        delta = 0.0
        single_z = 0.0
        if single_seed_id:
            for d in all_dets:
                if d["id"] == single_seed_id:
                    single_z = d["det"].z_score
                    delta = round(best["det"].z_score - single_z, 4)
                    break

        all_scores = [
            (d["id"], d["det"].z_score, d["det"].is_watermarked)
            for d in all_dets
        ]

        return JointDetectionResult(
            best_z=best["det"].z_score,
            best_match_id=best["id"],
            best_match_generation=best["info"].get("generation", 1),
            best_detection=best["det"],
            all_scores=all_scores,
            combined_z=combined_z,
            combined_is_watermarked=combined_is_wm,
            is_watermarked=is_wm_final,
            strategy="max-z + weighted-top3-fusion",
            delta_improvement=delta,
            single_seed_z=single_z,
        )

    def batch_detect(
        self,
        texts_token_lists: List[List[int]],
        **kwargs,
    ) -> List[JointDetectionResult]:
        """批量联合检测多个文本."""
        return [self.detect(tokens, **kwargs) for tokens in texts_token_lists]

    def print_report(self, result: JointDetectionResult) -> None:
        """打印详细检测报告."""
        print("\n  ══ 多代联合检测结果 ══")
        print(f"  最终判定: {'✅ 检出水印' if result.is_watermarked else '❌ 未检出'}")
        print(f"  最佳匹配: {result.best_match_id} (gen={result.best_match_generation})")
        print(f"  Best-Z:   {result.best_z:+.4f}")
        print(f"  Combined: {result.combined_z:+.4f}")
        if result.delta_improvement != 0:
            print(f"  Δ提升:    {result.delta_improvement:+.4f} "
                  f"(vs 单种子 z={result.single_seed_z:+.4f})")

        print(f"\n  各种子独立得分:")
        for rid, z, is_wm in result.all_scores:
            marker = "★" if rid == result.best_match_id else " "
            flag = "✓" if is_wm else " "
            print(f"    {marker} {rid:24s}: z={z:+.4f} {flag}")
