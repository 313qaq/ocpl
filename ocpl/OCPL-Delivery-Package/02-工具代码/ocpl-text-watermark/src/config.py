"""
Default Configuration — OCPL Text Watermark
=============================================

集中管理所有水印参数、模型配置和路径设置。
"""

from dataclasses import dataclass, field
from typing import Optional, List


@dataclass
class WatermarkConfig:
    """L2 输出级水印参数 (基于 KGW 算法)."""

    # 核心参数（对应 Kirchenbauer 2023）
    gamma: float = 0.25       # 绿名单词汇比例 (0-1)
    delta: float = 2.0        # Logit 偏置强度
    context_width: int = 4     # 前序 token 数量 (h)
    seeding_scheme: str = "selfhash"  # PRF 方案

    # 检测参数
    detection_threshold: float = 4.0   # z-score 阈值
    ignore_repeated_ngrams: bool = True  # 忽略重复 n-gram

    # 算法选择
    algorithm: str = "KGW"     # MarkLLM 算法标识


@dataclass
class ModelConfig:
    """载体模型配置."""

    name: str = "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B"
    precision: str = "fp16"    # fp16 / bf16 / int8
    device: str = "auto"       # auto / cpu / cuda / mps
    max_new_tokens: int = 256  # 生成的最大 token 数
    do_sample: bool = True
    temperature: float = 1.0
    top_p: float = 0.9


@dataclass
class OCPLConfig:
    """OCPL 工具包全局配置."""

    watermark: WatermarkConfig = field(default_factory=WatermarkConfig)
    model: ModelConfig = field(default_factory=ModelConfig)

    # 路径配置
    model_cache_dir: Optional[str] = None  # 模型缓存目录，None=默认 HuggingFace 缓存
    output_dir: str = "./output"           # 生成物输出目录

    # 知情同意
    require_consent: bool = True  # 发布流程中是否要求显式确认

    # 日志
    verbose: bool = False


def get_default_config() -> OCPLConfig:
    """返回默认配置实例."""
    return OCPLConfig()
