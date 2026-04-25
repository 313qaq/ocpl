"""
OCPL Text Watermark Toolkit
============================

Open Culture Production License v0.4 — Text Watermarking Reference Implementation.

Implements §3.5 (Digital Identity & Layered Watermarking) of OCPL v0.4.

Modules:
  - identity       : 数字身份生成/管理 (SHA-256 + RSA)
  - config         : 集中配置管理
  - l2_output      : L2 输出级水印 (注入 + 检测, 基于 MarkLLM/KGW)
  - l1_weight      : L1 权重型水印 (预留接口)
  - pipeline       : OCPL 发布流程编排 (v2: 支持多代溯源)
  - lineage        : ★ 身份信息库 + 血统链管理 (IdentityDatabase)
  - multi_detect   : ★ 多代联合检测器 (MultiGenerationDetector)
"""

__version__ = "0.2.0-mvp"
__license__ = "MIT"

# 便捷导入
try:
    from .identity import Identity, create_identity, generate_key_pair
    from .config import OCPLConfig, WatermarkConfig, ModelConfig, get_default_config
    from .pipeline import OCPipeline, PublishResult
    from .lineage import IdentityDatabase, IdentityRecord, build_identity_db_from_rounds
    from .multi_detect import (
        MultiGenerationDetector,
        JointDetectionResult,
        KGWDetectorCore,
        DetectionResult,
    )
except ImportError:
    # 兼容 demo 模式
    pass
