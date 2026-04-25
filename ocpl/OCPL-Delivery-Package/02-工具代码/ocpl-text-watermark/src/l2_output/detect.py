"""
L2 Watermark Detector — 独立检测模块
======================================

提供独立的检测功能，可与注入器分开使用。
支持检测任意文本是否来自某个带身份水印的模型。
"""

from typing import List, Optional
from transformers import AutoTokenizer


class StandaloneDetector:
    """
    独立的水印检测器 — 无需加载完整模型即可检测.

    只需要 tokenizer 和待验证的身份信息即可工作。

    用法::

        detector = StandaloneDetector(
            model_name="deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
            identity=identity,
            config=config,
        )

        result = detector.detect("这是某段待验证的文本...")
        print(result.summary())
    """

    def __init__(
        self,
        model_name: str,
        identity,
        config=None,
        cache_dir: Optional[str] = None,
    ):
        self.model_name = model_name
        self.identity = identity
        self.config = config
        self._tokenizer = None

        # 延迟加载 tokenizer
        self._cache_dir = cache_dir

    @property
    def tokenizer(self):
        if self._tokenizer is None:
            from transformers import AutoTokenizer

            print(f"[OCPL] Loading tokenizer for detection: {self.model_name}")
            self._tokenizer = AutoTokenizer.from_pretrained(
                self.model_name,
                trust_remote_code=True,
                cache_dir=self._cache_dir,
            )
        return self._tokenizer

    def detect(self, text: str):
        """检测文本中的水印. 返回 WatermarkResult."""
        from . import L2Detector

        detector = L2Detector(
            identity=self.identity,
            config=self.config,
            tokenizer=self.tokenizer,
        )
        return detector.detect(text)

    def batch_detect(self, texts: List[str]):
        """批量检测."""
        from . import L2Detector

        detector = L2Detector(
            identity=self.identity,
            config=self.config,
            tokenizer=self.tokenizer,
        )
        return detector.batch_detect(texts)


def compare_texts(
    texts_with_watermark: List[str],
    texts_without_watermark: List[str],
    identity,
    config=None,
    model_name: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
) -> dict:
    """
    对比实验：有水印文本 vs 无水印文本的检测结果.

    用于验证水印系统的基础有效性。

    Args:
        texts_with_watermark: 已知包含水印的文本列表
        texts_without_watermark: 已知不含水印的文本列表（人类写作或无水印模型生成）
        identity: 身份标识
        config: 水印配置
        model_name: 对应的模型名称

    Returns:
        对比结果字典
    """
    detector = StandaloneDetector(
        model_name=model_name,
        identity=identity,
        config=config,
    )

    wm_results = detector.batch_detect(texts_with_watermark)
    no_wm_results = detector.batch_detect(texts_without_watermark)

    return {
        "watermarked": {
            "count": len(wm_results),
            "detected": sum(1 for r in wm_results if r.is_watermarked),
            "avg_confidence": sum(r.confidence for r in wm_results) / max(len(wm_results), 1),
            "details": [r.to_dict() for r in wm_results],
        },
        "non_watermarked": {
            "count": len(no_wm_results),
            "false_positives": sum(1 for r in no_wm_results if r.is_watermarked),
            "avg_confidence": sum(r.confidence for r in no_wm_results) / max(len(no_wm_results), 1),
            "details": [r.to_dict() for r in no_wm_results],
        },
    }
