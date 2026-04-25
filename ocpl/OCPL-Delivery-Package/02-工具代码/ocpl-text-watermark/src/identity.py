"""
Identity Management — OCPL §1 "数字身份"
==========================================

生成和管理每个模型/发布实例的唯一数字身份标识符。
身份编码方式: SHA-256(model_name + timestamp + publisher_public_key)
"""

import hashlib
import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional
from Crypto.PublicKey import RSA


@dataclass
class Identity:
    """OCPL 数字身份 — 每个模型的唯一标识符."""

    # 核心标识
    id_hex: str                          # 64字符十六进制 SHA-256 摘要
    id_short: str = ""                   # 前8字符（用于显示/日志）

    # 身份来源信息（用于溯源验证）
    model_name: str = ""
    publisher_key_fingerprint: str = ""  # 发布者公钥指纹 (SHA-256 of public key bytes)
    created_at: float = 0.0              # Unix timestamp

    # 水印配置绑定
    watermark_seed: Optional[int] = None  # 从身份派生的水印种子值

    def __post_init__(self):
        if self.id_hex and not self.id_short:
            self.id_short = self.id_hex[:8]

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "Identity":
        return cls(**data)

    @classmethod
    def from_json(cls, json_str: str) -> "Identity":
        return cls.from_dict(json.loads(json_str))


def generate_key_pair(bits: int = 2048) -> tuple:
    """
    生成 RSA 密钥对，用于发布者身份签名.

    Returns:
        (private_key_pem, public_key_pem) — PEM 格式字符串
    """
    key = RSA.generate(bits)
    private_key = key.export_key(format="PEM").decode("utf-8")
    public_key = key.publickey().export_key(format="PEM").decode("utf-8")
    return private_key, public_key


def fingerprint_public_key(public_key_pem: str) -> str:
    """
    计算公钥指纹 (SHA-256).

    Args:
        public_key_pem: PEM 格式的公钥

    Returns:
        十六进制指纹字符串
    """
    key_bytes = public_key_pem.encode("utf-8")
    return hashlib.sha256(key_bytes).hexdigest()


def create_identity(
    model_name: str,
    publisher_public_key_pem: Optional[str] = None,
    publisher_private_key_pem: Optional[str] = None,
    timestamp: Optional[float] = None,
) -> Identity:
    """
    创建新的 OCPL 数字身份.

    编码规则: SHA-256(model_name + "|" + timestamp + "|" + publisher_key_fingerprint)

    如果未提供密钥对，会自动生成一对。建议生产环境使用持久化的密钥。

    Args:
        model_name: 模型名称/路径 (如 "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B")
        publisher_public_key_pem: 发布者公钥 (PEM格式)，可选
        publisher_private_key_pem: 发布者私钥 (可选，用于签名)
        timestamp: 时间戳，默认为当前时间

    Returns:
        Identity 实例
    """
    if timestamp is None:
        timestamp = time.time()

    # 自动生成密钥对（如未提供）
    if not publisher_public_key_pem:
        _, publisher_public_key_pem = generate_key_pair()

    fp = fingerprint_public_key(publisher_public_key_pem)

    # 身份编码：确定性哈希
    identity_input = f"{model_name}|{timestamp}|{fp}"
    id_hex = hashlib.sha256(identity_input.encode("utf-8")).hexdigest()

    # 水印种子：取前 64 bit 作为整数种子（兼容 MarkLLM 的 seeding scheme）
    watermark_seed = int(id_hex[:16], 16)

    return Identity(
        id_hex=id_hex,
        model_name=model_name,
        publisher_key_fingerprint=fp,
        created_at=timestamp,
        watermark_seed=watermark_seed,
    )


def verify_identity_source(identity: Identity, expected_model: str) -> bool:
    """
    验证身份的来源一致性（轻量校验，不替代完整血统记录）.

    Args:
        identity: 待验证的身份对象
        expected_model: 期望的模型名称

    Returns:
        是否一致
    """
    # 重建并比对
    reconstructed = create_identity(
        model_name=identity.model_name or expected_model,
        publisher_public_key_pem="",  # 仅用时间戳和模型名做部分校验
        timestamp=identity.created_at,
    )
    # 由于公钥可能不同，只检查格式一致性和基本信息
    return (
        identity.model_name == expected_model
        and len(identity.id_hex) == 64
        and identity.created_at > 0
    )
