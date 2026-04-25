"""
L2 Output-Level Watermark — OCPL §3.5 L2 层实现
================================================

基于 MarkLLM (Apache 2.0) 的输出级文本水印封装。
在模型推理时通过 logit 操作嵌入统计性水印信号。
"""

from __future__ import annotations

import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class WatermarkResult:
    """水印检测结果."""

    # 检测结果
    is_watermarked: bool          # 是否检测到水印 (基于阈值判定)
    confidence: float             # 置信度 / z-score
    p_value: Optional[float] = None  # 统计检验的 p 值

    # 详细统计
    green_token_ratio: float = 0.0  # 绿名单 token 比例
    total_tokens: int = 0           # 总 token 数
    score: float = 0.0              # 原始检测分数

    # 身份匹配
    matched_identity_id: Optional[str] = None  # 匹配到的身份 ID（如有）

    def summary(self) -> str:
        """返回人类可读的结果摘要."""
        status = "✅ 检测到水印" if self.is_watermarked else "❌ 未检测到水印"
        return (
            f"{status} | 置信度(z): {self.confidence:.3f} | "
            f"绿名单比例: {self.green_token_ratio:.4f} | "
            f"Token数: {self.total_tokens}"
        )

    def to_dict(self) -> dict:
        return {
            "is_watermarked": self.is_watermarked,
            "confidence": self.confidence,
            "p_value": self.p_value,
            "green_token_ratio": self.green_token_ratio,
            "total_tokens": self.total_tokens,
            "score": self.score,
            "matched_identity_id": self.matched_identity_id,
        }


# ---------------------------------------------------------------------------
# 注入器 (Injector)
# ---------------------------------------------------------------------------

class L2Injector:
    """
    L2 输出级水印注入器.

    封装 MarkLLM 的 WatermarkLogitsProcessor，
    在推理过程中自动对 logits 施加水印偏置。

    用法::

        injector = L2Injector(identity=identity, config=config)
        processor = injector.get_logits_processor(tokenizer)
        output = model.generate(..., logits_processor=[processor])
    """

    def __init__(
        self,
        identity,       # Identity 实例
        config=None,     # WatermarkConfig
        tokenizer=None,  # HuggingFace Tokenizer
    ):
        from ..config import WatermarkConfig

        self.identity = identity
        self.config = config or WatermarkConfig()
        self.tokenizer = tokenizer
        self._processor = None

    def get_logits_processor(self, tokenizer=None):
        """
        获取已配置的水印 LogitsProcessor.

        Args:
            tokenizer: HuggingFace 分词器。如初始化时未提供，此处必须提供。

        Returns:
            可用于 model.generate() 的 WatermarkLogitsProcessor
        """
        tok = tokenizer or self.tokenizer
        if tok is None:
            raise ValueError("Tokenizer must be provided either at init or here.")

        try:
            from markllm.watermark import Watermark as MarkLLMWatermark
            from markllm.config import Config as MarkLLMConfig
        except ImportError:
            raise ImportError(
                "MarkLLM not installed. Install with:\n"
                "  pip install git+https://github.com/THU-BPM/MarkLLM.git"
            )

        # 构建 MarkLLM 配置
        wm_config = MarkLLMConfig(
            algorithm=self.config.algorithm,
            # KGW 特定参数映射到 MarkLLM 接口
            gamma=self.config.gamma,
            delta=self.config.delta,
            seeding_scheme=self.config.seeding_scheme,
            context_width=self.config.context_width,
            # 使用身份种子作为 watermark key/seed
            seed=self.identity.watermark_seed,
        )

        # 创建 MarkLLM 水印实例
        vocab = list(tok.get_vocab().values())
        self._processor = MarkLLMWatermark(
            config=wm_config,
            vocab=vocab,
            device="cpu",  # 将由模型设备管理
            tokenizer=tok,
        )
        return self._processor

    def get_informed_consent_text(self) -> str:
        """
        返回知情同意告知文本 (OCPL §3.5.5).

        用户在发布流程中需要确认此内容。
        """
        return f"""=== OCPL 数字身份植入告知 ===

本操作将在以下模型的生成文本中嵌入 L2 输出级水印：

  • 模型: {self.identity.model_name}
  • 身份ID: {self.identity.id_hex}
  • 身份简称: {self.identity.id_short}

  • 水印算法: {self.config.algorithm} ({self.config.seeding_scheme})
  • 参数: gamma={self.config.gamma}, delta={self.config.delta}
  • 效果: 生成文本将携带可被统计检测识别的身份标记

⚠️ 重要说明:

1. 水印通过微调 token 选择概率嵌入，不影响文本可读性。
2. 该身份标记可能随下游衍生传递（链式继承特性）。
3. 多次衍生后上游标记可能与新标记融合，详见 OCPL v0.4 §3.5.5。
4. 拒绝植入后可手动发布，但举证责任完全由发布者承担。

确认继续? [y/N]
"""


# ---------------------------------------------------------------------------
# 检测器 (Detector)
# ---------------------------------------------------------------------------

class L2Detector:
    """
    L2 输出级水印检测器.

    分析给定文本是否包含特定身份的水印标记，
    返回概率性证据（置信度 + p值），而非确定性判决。
    符合 OCPL §3.5.4 "举证辅助而非终审判决" 定位。
    """

    def __init__(
        self,
        identity=None,   # Identity 实例（用于验证特定身份）
        config=None,      # WatermarkConfig
        tokenizer=None,   # HuggingFace Tokenizer
    ):
        from ..config import WatermarkConfig

        self.identity = identity
        self.config = config or WatermarkConfig()
        self.tokenizer = tokenizer

    def detect(self, text: str, tokenizer=None) -> WatermarkResult:
        """
        检测文本中的水印.

        Args:
            text: 待检测的文本
            tokenizer: 如初始化时未提供，此处必须提供

        Returns:
            WatermarkResult 包含检测结果和置信度
        """
        tok = tokenizer or self.tokenizer
        if tok is None:
            raise ValueError("Tokenizer must be provided either at init or here.")

        try:
            from markllm.watermark import Watermark as MarkLLMWatermark
            from markllm.config import Config as MarkLLMConfig
        except ImportError:
            raise ImportError(
                "MarkLLM not installed. Install with:\n"
                "  pip install git+https://github.com/THU-BPM/MarkLLM.git"
            )

        wm_config = MarkLLMConfig(
            algorithm=self.config.algorithm,
            gamma=self.config.gamma,
            delta=self.config.delta,
            seeding_scheme=self.config.seeding_scheme,
            context_width=self.config.context_width,
            seed=self.identity.watermark_seed if self.identity else None,
        )

        vocab = list(tok.get_vocab().values())
        detector = MarkLLMWatermark(
            config=wm_config,
            vocab=vocab,
            device="cpu",
            tokenizer=tok,
        )

        # 执行检测
        score_dict = detector.detect(text)

        # 解析结果为标准格式
        z_score = score_dict.get("z_score", score_dict.get("score", 0))
        p_value = score_dict.get("p_value", None)
        is_watermarked = z_score >= self.config.detection_threshold
        green_ratio = score_dict.get("green_fraction", 0)

        result = WatermarkResult(
            is_watermarked=is_watermarked,
            confidence=z_score,
            p_value=p_value,
            green_token_ratio=green_ratio,
            total_tokens=score_dict.get("num_tokens", len(text.split())),
            score=z_score,
            matched_identity_id=self.identity.id_hex[:8] if is_watermarked and self.identity else None,
        )

        logger.info(result.summary())
        return result

    def batch_detect(
        self,
        texts: List[str],
        tokenizer=None,
    ) -> List[WatermarkResult]:
        """批量检测多个文本."""
        return [self.detect(t, tokenizer) for t in texts]
