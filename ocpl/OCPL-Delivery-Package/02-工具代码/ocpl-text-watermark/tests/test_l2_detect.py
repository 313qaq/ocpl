"""
Tests for L2 Output Watermark — Detect Module

Note: Requires MarkLLM + a loaded model.
"""

import pytest
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


def _has_markllm():
    try:
        import markllm
        return True
    except ImportError:
        return False


requires_markllm = pytest.mark.skipif(
    not _has_markllm(),
    reason="MarkLLM not installed",
)


@requires_markllm
class TestL2DetectorCreation:
    """检测器初始化测试."""

    def test_detector_creation(self):
        from identity import create_identity
        from l2_output import L2Detector
        from config import WatermarkConfig

        identity = create_identity(model_name="detect-test")
        detector = L2Detector(identity=identity)
        assert detector.identity == identity


@requires_markllm
class TestAlgorithmRegistry:
    """算法注册表测试."""

    def test_kgw_exists(self):
        from l2_output.algorithms import get_algorithm
        spec = get_algorithm("KGW")
        assert spec.name == "KGW"
        assert "Kirchenbauer" in spec.source
        assert spec.year == 2023

    def test_list_all(self):
        from l2_output.algorithms import list_algorithms
        algos = list_algorithms()
        assert "KGW" in algos

    def test_unknown_algorithm_raises(self):
        from l2_output.algorithms import get_algorithm
        with pytest.raises(KeyError):
            get_algorithm("NONEXISTENT")

    def test_recommend(self):
        from l2_output.algorithms import recommend_for_use_case
        assert recommend_for_use_case("robust") == "SIR"
        assert recommend_for_use_case("default") == "KGW"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
