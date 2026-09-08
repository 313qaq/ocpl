"""
Tests for L2 Output Watermark — Inject Module

Note: These tests require MarkLLM to be installed.
Run with:  pytest tests/test_l2_inject.py -v
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

# Mark all tests in this file as requiring markllm
def _has_markllm():
    try:
        import markllm
        return True
    except ImportError:
        return False


markllm = pytest.mark.skipif(
    not _has_markllm(),
    reason="MarkLLM not installed. Install: pip install git+https://github.com/THU-BPM/MarkLLM.git"
)


@markllm
class TestL2Injector:
    """L2 注入器测试."""

    def test_injector_creation(self):
        from identity import create_identity
        from l2_output import L2Injector
        from config import WatermarkConfig

        identity = create_identity(model_name="test-model")
        config = WatermarkConfig()
        injector = L2Injector(identity=identity, config=config)
        assert injector.identity == identity
        assert injector.config == config

    def test_consent_text_contains_identity(self):
        from identity import create_identity
        from l2_output import L2Injector

        identity = create_identity(model_name="consent-test")
        injector = L2Injector(identity=identity)
        text = injector.get_informed_consent_text()
        assert identity.id_hex in text
        assert identity.id_short in text
        assert "OCPL" in text
        assert "知情同意" in text or "Informed Consent" in text


@markllm
class TestWatermarkResult:
    """WatermarkResult 数据类测试."""

    def test_result_summary_format(self):
        from l2_output import WatermarkResult

        result = WatermarkResult(
            is_watermarked=True,
            confidence=5.5,
            green_token_ratio=0.28,
            total_tokens=200,
        )
        summary = result.summary()
        assert "✅" in summary
        assert "5.500" in summary

    def test_result_to_dict(self):
        from l2_output import WatermarkResult

        result = WatermarkResult(is_watermarked=False, confidence=1.2)
        d = result.to_dict()
        assert d["is_watermarked"] is False
        assert d["confidence"] == 1.2
        assert "matched_identity_id" in d


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
