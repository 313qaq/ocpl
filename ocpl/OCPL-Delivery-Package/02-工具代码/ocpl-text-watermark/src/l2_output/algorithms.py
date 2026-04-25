"""
Algorithm Configuration — L2 水印算法注册表
=============================================

管理所有可用的 L2 水印算法及其在 MarkLLM 中的映射。
支持运行时切换算法。

当前版本基于 MarkLLM v1.x 支持的算法列表。
"""

from dataclasses import dataclass
from typing import Dict, Optional, Any


@dataclass
class AlgorithmSpec:
    """水印算法规格描述."""

    name: str               # 算法标识符（MarkLLM 内部名称）
    display_name: str       # 人类可读名称
    source: str             # 来源论文
    year: int               # 发表年份
    venue: str              # 发表会议/期刊
    family: str             # 算法家族 (KGW / Christ / Other)
    description: str        # 一句话描述
    strengths: list         # 优势
    weaknesses: list        # 劣势
    recommended_use: str    # 推荐使用场景
    markllm_class: str      # MarkLLM 中的类名


# 算法注册表
ALGORITHM_REGISTRY: Dict[str, AlgorithmSpec] = {
    "KGW": AlgorithmSpec(
        name="KGW",
        display_name="KGW (Kirchenbauer-Geiping-Watermark)",
        source="Kirchenbauer et al.",
        year=2023,
        venue="ICML",
        family="KGW",
        description="经典绿名单/红名单统计水印方法",
        strengths=["社区认知度高", "实现简单", "检测可靠"],
        weaknesses=["对编辑攻击敏感", "隐蔽性一般"],
        recommended_use="通用场景，作为默认算法首选",
        markllm_class="KGWWatermark",
    ),

    "Unigram": AlgorithmSpec(
        name="Unigram",
        display_name="Unigram Watermark",
        source="Lei et al.",
        year=2024,
        venue="ICLR",
        family="KGW",
        description="可证明鲁棒的单 gram 水印方案",
        strengths=["理论保证", "鲁棒性强"],
        weaknesses=["需要较大文本量才能稳定检测"],
        recommended_use="长文本生成场景",
        markllm_class="UnigramWatermark",
    ),

    "SIR": AlgorithmSpec(
        name="SIR",
        display_name="Semantic Invariant Robust Watermark",
        source="Hou et al.",
        year=2024,
        venue="ICLR",
        family="Christ",
        description="语义不变鲁棒水印——改写后仍可检测",
        strengths=["抗同义词替换", "抗 GPT 改写"],
        weaknesses=["计算开销略高"],
        recommended_use="高隐蔽性需求场景",
        markllm_class="SIRWatermark",
    ),

    "SynthID-Text": AlgorithmSpec(
        name="SynthID-Text",
        display_name="SynthID-Text (Google DeepMind)",
        source="DeepMind",
        year=2024,
        venue="Nature",
        family="Other",
        description="Google 的可扩展文本水印方案",
        strengths=["高质量保持好", "可扩展性强"],
        weaknesses ["非完全开源", "专利风险待确认"],
        recommended_use="生产环境部署",
        markllm_class="SynthIDTextWatermark",
    ),
}


def get_algorithm(name: str) -> AlgorithmSpec:
    """
    获取算法规格.

    Args:
        name: 算法标识符

    Returns:
        AlgorithmSpec

    Raises:
        KeyError: 算法未注册
    """
    if name not in ALGORITHM_REGISTRY:
        available = ", ".join(sorted(ALGORITHM_REGISTRY.keys()))
        raise KeyError(
            f"Unknown algorithm '{name}'. Available: {available}"
        )
    return ALGORITHM_REGISTRY[name]


def list_algorithms(family: Optional[str] = None) -> Dict[str, AlgorithmSpec]:
    """
    列出可用算法.

    Args:
        family: 可选过滤条件，按算法家族筛选

    Returns:
        算法字典
    """
    if family:
        return {
            k: v for k, v in ALGORITHM_REGISTRY.items()
            if v.family == family
        }
    return dict(ALGORITHM_REGISTRY)


def recommend_for_use_case(use_case: str) -> str:
    """
    根据使用场景推荐算法.

    Args:
        use_case: 场景描述关键词

    Returns:
        推荐的算法标识符
    """
    use_case_lower = use_case.lower()

    if any(w in use_case_lower for w in ["robust", "paraphrase", "edit", "attack"]):
        return "SIR"
    elif any(w in use_case_lower for w in ["production", "scale", "quality"]):
        return "SynthID-Text"
    elif any(w in use_case_lower for w in ["prove", "theoretical", "guarantee"]):
        return "Unigram"
    else:
        return "KGW"  # 默认推荐
