"""
OCPL Offline Model — 零外部依赖的字符级 Bigram 语言模型
=============================================================

用于：
  1. 离线环境下的水印注入/检测验证（无 GPU / 无 transformers）
  2. 端到端功能测试（不依赖 HuggingFace 模型下载）
  3. CLI 一键演示

核心组件：
  - CharBigramModel    : 字符级 bigram LM（仅 numpy）
  - FusionBigramModel  : 融合模型（合并两个文本后重建 bigram）
  - OfflineWatermarker : 注入 + 检测一体机

从 demos/ocpl_dewatermark_demo.py 的 MiniLanguageModel/FusionModel/KGWWatermark 工程化迁移。
"""

import hashlib
import math
import random
import time
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any, Tuple

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False


# ====================================================================
#   字符级 Bigram 语言模型（纯 Python/Numpy fallback）
# ====================================================================

class CharBigramModel:
    """
    字符级 Bigram 语言模型 —— 用于离线水印测试.

    用法::

        model = CharBigramModel(corpus="这是一段测试文本...")
        result = model.generate_with_watermark(
            prompt="测试",
            seed=87654321,
            strength=6.0,
            max_tokens=400,
        )
        print(result["text"])
        print(result["token_ids"])

        # 检测
        det = model.detect_watermark(
            token_ids=result["token_ids"],
            seed=87654321,
        )
        print(det)  # {"z_score": +2.3, "is_watermarked": True, ...}
    """

    def __init__(
        self,
        corpus: str,
        name: str = "CharBigram",
        n: int = 2,
    ):
        """
        Args:
            corpus: 训练语料文本
            name: 模型名称
            n: N-gram 阶数（默认 bigram=2）
        """
        self.name = name
        self.n = n
        self.corpus = corpus

        # 构建字符表
        chars = sorted(set(corpus))
        self.char_to_idx = {c: i for i, c in enumerate(chars)}
        self.idx_to_char = {i: c for c, i in self.char_to_idx.items()}
        self.vocab_size = len(chars)

        if HAS_NUMPY:
            self._build_numpy(corpus)
        else:
            self._build_pure_python(corpus)

        print(f"  [{name}] 词表: {self.vocab_size}字, 语料: {len(corpus)}字符")

    def _build_numpy(self, corpus: str):
        """用 numpy 构建转移矩阵."""
        v = self.vocab_size
        trans = np.ones((v, v), dtype=np.float64) * 0.1
        for i in range(len(corpus) - 1):
            prev = self.char_to_idx.get(corpus[i], 0)
            nxt = self.char_to_idx.get(corpus[i + 1], 0)
            trans[prev, nxt] += 1.0
        row_sums = trans.sum(axis=1, keepdims=True)
        self.probs = trans / row_sums
        self.logits = np.log(self.probs + 1e-10)
        self._backend = "numpy"

    def _build_pure_python(self, corpus: str):
        """纯 Python 转移矩阵（无 numpy 时 fallback）."""
        v = self.vocab_size
        # 用 list of list 存转移计数
        counts = [[0.1] * v for _ in range(v)]
        for i in range(len(corpus) - 1):
            prev = self.char_to_idx.get(corpus[i], 0)
            nxt = self.char_to_idx.get(corpus[i + 1], 0)
            counts[prev][nxt] += 1.0

        # 归一化为概率
        probs = []
        logits = []
        for row in counts:
            total = sum(row)
            p = [c / total for c in row]
            probs.append(p)
            logits.append([math.log(x + 1e-10) for x in p])

        self.probs = probs
        self.logits = logits
        self._backend = "pure_python"

    def _get_logits(self, prev_id: int) -> List[float]:
        """获取前序 token 对应的 logits 向量."""
        idx = min(prev_id, len(self.logits) - 1)
        if self._backend == "numpy":
            return self.logits[idx].tolist()
        return self.logits[idx]

    def get_prev_init(self, prompt: str) -> int:
        """从 prompt 中提取前序 token id."""
        ids = [self.char_to_idx.get(c, 0) for c in prompt]
        return ids[-2] if len(ids) >= 2 else 0

    def text_to_ids(self, text: str) -> List[int]:
        """将文本转为 token ids."""
        return [self.char_to_idx.get(c, 0) for c in text]

    def ids_to_text(self, ids: List[int]) -> str:
        """将 token ids 还原为文本."""
        return "".join(self.idx_to_char.get(i, "") for i in ids)

    def generate_no_wm(
        self,
        prompt: str,
        max_tokens: int = 400,
        temperature: float = 0.85,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        无水印生成.

        Returns:
            dict with keys: text, token_ids, time_sec
        """
        return self._generate_core(prompt, max_tokens, temperature, wm=None, seed=seed)

    def generate_with_watermark(
        self,
        prompt: str,
        seed: int,
        strength: float = 6.0,
        max_tokens: int = 400,
        temperature: float = 0.85,
        hashing_key: str = "kgw-ocpl",
        wm_seed: Optional[int] = None,  # 别名，避免与 seed 冲突
    ) -> Dict[str, Any]:
        """
        带水印生成.

        Args:
            prompt: 提示文本
            seed: 水印种子值
            strength: 水印强度 (delta)
            max_tokens: 最大生成长度
            temperature: 采样温度
            hashing_key: 哈希键名

        Returns:
            dict with keys: text, token_ids, green_pct, time_sec
        """
        wm = _OfflineKGW(
            seed=seed,
            vocab_size=self.vocab_size,
            strength=strength,
            hashing_key=hashing_key,
        )
        result = self._generate_core(prompt, max_tokens, temperature, wm=wm, seed=seed)
        return result

    def _generate_core(
        self,
        prompt: str,
        max_tokens: int,
        temperature: float,
        wm: Optional["_OfflineKGW"] = None,
        seed: Optional[int] = None,
    ) -> Dict[str, Any]:
        """核心生成循环."""
        if seed is not None:
            random.seed(seed)

        t0 = time.time()
        ids = self.text_to_ids(prompt)
        current = ids[-1] if ids else random.randint(0, self.vocab_size - 1)
        prev_tok = ids[-2] if len(ids) >= 2 else 0

        generated = []
        green_hist = []

        for _ in range(max_tokens):
            logits = self._get_logits(current)
            detect_prev = prev_tok

            # 水印偏置
            if wm is not None:
                logits = wm.apply_logits(logits, detect_prev)

            # 温度缩放 + softmax
            if HAS_NUMPY:
                scaled = np.array(logits) / temperature
                exp_s = np.exp(scaled - np.max(scaled))
                p = (exp_s / exp_s.sum()).tolist()
            else:
                max_l = max(logits)
                exp_s = [math.exp((l - max_l) / temperature) for l in logits]
                s = sum(exp_s)
                p = [e / s for e in exp_s]

            # 采样
            r = random.random()
            cumsum = 0.0
            next_t = 0
            for j, prob in enumerate(p):
                cumsum += prob
                if r < cumsum:
                    next_t = j
                    break

            if wm is not None:
                green_hist.append(wm.is_green(next_t, detect_prev))

            generated.append(next_t)
            prev_tok = current
            current = next_t

            ch = self.idx_to_char.get(next_t, "")
            if ch in "。\n" and len(generated) > 150:
                break

        elapsed = time.time() - t0
        text = self.ids_to_text(generated).strip()
        g_pct = sum(green_hist) / len(green_hist) * 100 if green_hist else 0.0

        return {
            "text": text,
            "token_ids": generated,
            "green_history": green_hist,
            "green_pct": g_pct,
            "time_sec": round(elapsed, 3),
        }

    def detect_watermark(
        self,
        token_ids: List[int],
        seed: int,
        strength: float = 6.0,
        start_prev: int = 0,
        p_threshold: float = 0.05,
        hashing_key: str = "kgw-ocpl",
    ) -> Dict[str, Any]:
        """
        检测水印（纯 Python 实现，与 KGWDetectorCore 结果一致）.

        Returns:
            detection dict with keys: score, z_score, p_value, is_watermarked,
                                      message, green_count, total_tokens
        """
        wm = _OfflineKGW(seed=seed, vocab_size=self.vocab_size,
                         strength=strength, hashing_key=hashing_key)
        return wm.detect(token_ids, start_prev=start_prev, p_threshold=p_threshold)


class FusionBigramModel(CharBigramModel):
    """
    融合 Bigram 模型 —— 合并两个文本后重新训练.

    模拟 OCPL 多代融合场景：上游模型的输出 + 新语料 → 衍生模型.
    """

    def __init__(
        self,
        text_a: str,
        text_b: str,
        base_corpus: str = "",
        name: str = "FusionBigram",
    ):
        combined = base_corpus + "\n" + text_a + "\n" + text_b
        super().__init__(corpus=combined, name=name)


# ====================================================================
#   离线 KGW 水印器（与 multi_detect.KGWDetectorCore 同构）
# ====================================================================

class _OfflineKGW:
    """
    内部类：离线 KGW 水印注入+检测.

    与 src/multi_detect/KGWDetectorCore 使用完全相同的 hash 函数和检测逻辑，
    但额外支持 apply_logits()（注入功能）.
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
        self.strength = strength
        self.hashing_key = hashing_key
        self.vocab_size = vocab_size
        self.green_ratio = green_ratio

    def is_green(self, token_id: int, prev_token: int = 0) -> bool:
        """判断 token 是否在绿名单上."""
        h = hashlib.sha256()
        h.update(f"{self.hashing_key}-{self.seed}-{prev_token}".encode())
        h.update(str(token_id).encode())
        return (int(h.hexdigest(), 16) % 100) < (self.green_ratio * 100)

    def apply_logits(self, logits: List[float], prev_token_id: int = 0) -> List[float]:
        """
        将水印偏置应用到 logits 上（注入模式）.

        绿名单上的 token logits += delta (strength).
        """
        result = list(logits)
        v = min(self.vocab_size, len(result))
        for i in range(v):
            if self.is_green(i, prev_token_id):
                result[i] += self.strength
        return result

    def detect(
        self,
        token_ids: List[int],
        start_prev: int = 0,
        p_threshold: float = 0.05,
    ) -> Dict[str, Any]:
        """检测 token 序列中的水印信号."""
        n = len(token_ids)
        if n == 0:
            return {
                "score": 0, "z_score": 0, "p_value": 1.0,
                "is_watermarked": False, "message": "空序列",
                "green_count": 0, "total_tokens": 0,
            }

        green = 0
        prev = start_prev
        for tid in token_ids:
            if self.is_green(tid, prev):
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
        msg = f"[WM] z={z:+.2f} p={p:.2e}" if is_wm else f"[NO] z={z:+.2f} p={p:.2e}"

        return {
            "score": round(ratio, 6),
            "z_score": round(z, 4),
            "p_value": round(p, 8),
            "is_watermarked": is_wm,
            "message": msg,
            "green_count": green,
            "total_tokens": n,
        }


# ====================================================================
#   离线一体化 Watermarker（注入 + 检测 + 攻击 + 报告）
# ====================================================================

@dataclass
class OfflineGenerationResult:
    """离线生成的结果."""
    model_name: str
    text: str
    token_ids: List[int]
    seed: int
    generation_label: str = ""
    green_pct: float = 0.0
    time_sec: float = 0.0
    detection: Optional[Dict] = None  # 单种子检测结果


class OfflineWatermarker:
    """
    离线水印工具箱 —— 注入、检测、攻击、联合检测一站完成.

    设计目标：**零外部依赖**（除可选的 numpy/matplotlib 外），
               可在任何 Python 环境下运行。

    用法::

        from src.offline_model import OfflineWatermarker

        ow = OfflineWatermarker()

        # Round 1: 生成带水印文本
        r1 = ow.generate_round(
            label="A",
            corpus=CORPUS_A,
            prompt="开源文化",
            base_seed=87654321,
        )

        # Round 2: 融合
        r2 = ow.fuse_and_generate(
            label="B",
            text_a=r1.text,
            text_b=CORPUS_B,
            prompt="开源文化",
            target_seed=r1.seed,
        )

        # 攻击 + 鲁棒性报告
        report = ow.robustness_check(r2.token_ids, r2.seed, vocab=r2.vocab_size)
        print(report.summary())
    """

    def __init__(self, default_strength: float = 6.0, hashing_key: str = "kgw-ocpl"):
        self.default_strength = default_strength
        self.hashing_key = hashing_key
        self._models: Dict[str, CharBigramModel] = {}
        self._results: Dict[str, OfflineGenerationResult] = {}

    def generate_round(
        self,
        label: str,
        corpus: str,
        prompt: str,
        base_seed: int,
        strength: float = 6.0,
        max_tokens: int = 400,
        temperature: float = 1.1,
        candidate_offsets: Optional[List[int]] = None,
    ) -> OfflineGenerationResult:
        """
        执行一轮 OCPL 发布：创建模型 → 自适应种子搜索 → 生成带水印文本 → 自检.

        Args:
            label: 轮次标签（如 "A", "B", "C"）
            corpus: 训练语料
            prompt: 生成提示
            base_seed: 种子基准值
            strength: 水印强度
            max_tokens: 最大生成长度
            temperature: 采样温度
            candidate_offsets: 候选种子偏移列表

        Returns:
            OfflineGenerationResult
        """
        if candidate_offsets is None:
            candidate_offsets = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]

        print(f"\n  [Offline Round {label}] 创建模型...")
        model = CharBigramModel(corpus=corpus, name=f"Model-{label}")
        self._models[label] = model

        best_result = None
        best_det = None
        final_seed = base_seed
        best_z = -999.0

        print(f"  [Offline Round {label}] 自适应种子搜索...")
        for offset in candidate_offsets:
            trial_seed = base_seed + offset
            r = model.generate_with_watermark(
                prompt=prompt,
                seed=trial_seed,
                strength=strength,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            prev_init = model.get_prev_init(prompt)
            det = model.detect_watermark(
                token_ids=r["token_ids"],
                seed=trial_seed,
                strength=strength,
                start_prev=prev_init,
            )
            print(f"    seed={trial_seed}: {len(r['token_ids'])}tok, z={det['z_score']:+.2f}")

            if det["is_watermarked"]:
                best_result = r
                best_det = det
                final_seed = trial_seed
                print(f"    [OK] 显著种子: {trial_seed}")
                break

            if det["z_score"] > best_z:
                best_z = det["z_score"]
                best_result = r
                best_det = det
                final_seed = trial_seed

        if not best_det["is_watermarked"]:
            print(f"    [WARN] 未找到显著种子，使用 z 最高候选 ({final_seed})")

        result_obj = OfflineGenerationResult(
            model_name=model.name,
            text=best_result["text"],
            token_ids=best_result["token_ids"],
            seed=final_seed,
            generation_label=f"Round-{label}",
            green_pct=best_result["green_pct"],
            time_sec=best_result["time_sec"],
            detection=best_det,
        )
        self._results[label] = result_obj
        print(f"  [Offline Round {label}] 完成: {len(best_result['token_ids'])}tok, "
              f"绿={best_result['green_pct']:.1f}%, seed={final_seed}, "
              f"z={best_det['z_score']:+.2f}")
        return result_obj

    def fuse_and_generate(
        self,
        label: str,
        text_a: str,
        text_b: str,
        prompt: str,
        target_seed: int,
        base_corpus: str = "",
        strength: float = 6.0,
        max_tokens: int = 400,
        temperature: float = 1.1,
    ) -> OfflineGenerationResult:
        """
        融合两段文本并生成带水印输出.

        Args:
            label: 标签（如 "C", "D", "E"）
            text_a: 上游输出文本
            text_b: 新语料文本
            prompt: 生成提示
            target_seed: 目标水印种子基准
            base_corpus: 基础语料（默认 A+B 合并）

        Returns:
            OfflineGenerationResult
        """
        name = f"Fusion-{label}"
        print(f"\n  [Offline Fusion {label}] 构建融合模型...")

        fusion = FusionBigramModel(
            text_a=text_a, text_b=text_b,
            base_corpus=base_corpus, name=name,
        )
        self._models[name] = fusion

        offsets = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]
        prev_init = fusion.get_prev_init(prompt)

        best_result = None
        best_det = None
        final_seed = target_seed
        best_z = -999.0

        print(f"  [Offline Fusion {label}] 自适应种子搜索...")
        for off in offsets:
            trial_seed = target_seed + off
            r = fusion.generate_with_watermark(
                prompt=prompt, seed=trial_seed,
                strength=strength, max_tokens=max_tokens,
                temperature=temperature,
            )
            det = fusion.detect_watermark(
                token_ids=r["token_ids"], seed=trial_seed,
                strength=strength, start_prev=prev_init,
            )
            print(f"    seed={trial_seed}: {len(r['token_ids'])}tok, z={det['z_score']:+.2f}")

            if det["is_watermarked"]:
                best_result = r
                best_det = det
                final_seed = trial_seed
                print(f"    [OK] 显著种子: {trial_seed}")
                break

            if det["z_score"] > best_z:
                best_z = det["z_score"]
                best_result = r
                best_det = det
                final_seed = trial_seed

        result_obj = OfflineGenerationResult(
            model_name=name,
            text=best_result["text"],
            token_ids=best_result["token_ids"],
            seed=final_seed,
            generation_label=f"Fusion-{label}",
            green_pct=best_result["green_pct"],
            time_sec=best_result["time_sec"],
            detection=best_det,
        )
        self._results[label] = result_obj

        vocab_s = fusion.vocab_size
        print(f"  [Offline Fusion {label}] 完成: {len(best_result['token_ids'])}tok, "
              f"词表={vocab_s}, seed={final_seed}, z={best_det['z_score']:+.2f}")
        return result_obj

    def robustness_check(
        self,
        token_ids: List[int],
        seed: int,
        vocab_size: int,
        attack_seed: int = 42,
    ) -> "RobustnessReport":
        """
        执行鲁棒性自检（单种子 + 可选联合检测）.

        注意：完整版（含联合检测增强）应使用 pipeline 的
              run_robustness_self_check() 方法。

        此方法提供轻量级的单种子鲁棒性评估。
        """
        from . import AttackSuite

        wm = _OfflineKGW(seed=seed, vocab_size=vocab_size)

        def detect_fn(tokens):
            return wm.detect(tokens)

        suite = AttackSuite(attack_seed=attack_seed)
        results = suite.run_all_attacks(
            token_ids=token_ids,
            detect_fn=detect_fn,
        )

        # 转换为 RobustnessReport 格式（单种子版）
        from . import compute_robustness_report, RobustnessReport
        dummy_joint = [{"attack_name": r["attack_name"], "z_score": r["z_score"],
                        "is_watermarked": r["is_watermarked"]} for r in results]
        report = compute_robustness_report(results, dummy_joint)
        return report

    def get_result(self, label: str) -> Optional[OfflineGenerationResult]:
        """获取之前轮次的生成结果."""
        return self._results.get(label)

    def get_model(self, label: str) -> Optional[CharBigramModel]:
        """获取之前创建的模型."""
        return self._models.get(label)
