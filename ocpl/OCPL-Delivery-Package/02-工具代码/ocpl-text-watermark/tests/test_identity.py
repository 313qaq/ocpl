"""
Tests for Identity Module — OCPL §1 "数字身份"
"""

import pytest
import time
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from identity import (
    Identity,
    create_identity,
    generate_key_pair,
    fingerprint_public_key,
    verify_identity_source,
)


class TestKeyGeneration:
    """密钥对生成测试."""

    def test_generate_key_pair_returns_pem(self):
        priv, pub = generate_key_pair()
        assert "-----BEGIN RSA PRIVATE KEY-----" in priv
        assert "-----BEGIN PUBLIC KEY-----" in pub

    def test_generate_different_keys(self):
        priv1, pub1 = generate_key_pair()
        priv2, pub2 = generate_key_pair()
        assert priv1 != priv2
        assert pub1 != pub2


class TestFingerprint:
    """公钥指纹测试."""

    def test_fingerprint_is_sha256_hex(self):
        _, pub = generate_key_pair()
        fp = fingerprint_public_key(pub)
        assert len(fp) == 64  # SHA-256 hex length
        assert all(c in "0123456789abcdef" for c in fp)

    def test_fingerprint_deterministic(self):
        _, pub = generate_key_pair()
        fp1 = fingerprint_public_key(pub)
        fp2 = fingerprint_public_key(pub)
        assert fp1 == fp2


class TestCreateIdentity:
    """身份创建测试."""

    def test_create_basic_identity(self):
        identity = create_identity(
            model_name="test-model",
            publisher_public_key_pem="dummy-key",
        )
        assert identity.id_hex is not None
        assert len(identity.id_hex) == 64
        assert len(identity.id_short) == 8
        assert identity.model_name == "test-model"
        assert identity.created_at > 0
        assert identity.watermark_seed is not None
        assert isinstance(identity.watermark_seed, int)

    def test_identity_uniqueness(self):
        """同一模型不同时间戳应产生不同身份."""
        id1 = create_identity(model_name="model-A")
        id2 = create_identity(model_name="model-A")
        assert id1.id_hex != id2.id_hex  # 时间戳不同

    def test_identity_model_dependence(self):
        """不同模型应产生不同身份（即使时间戳相同）."""
        ts = time.time()
        id1 = create_identity(model_name="model-X", timestamp=ts)
        id2 = create_identity(model_name="model-Y", timestamp=ts)
        assert id1.id_hex != id2.id_hex

    def test_auto_generate_key_if_missing(self):
        """未提供公钥时应自动生成."""
        identity = create_identity(model_name="auto-key-test")
        assert identity.publisher_key_fingerprint != ""
        assert len(identity.publisher_key_fingerprint) == 64


class TestIdentitySerialization:
    """身份序列化测试."""

    def test_to_dict_roundtrip(self):
        original = create_identity(model_name="ser-test")
        data = original.to_dict()
        restored = Identity.from_dict(data)
        assert restored.id_hex == original.id_hex
        assert restored.model_name == original.model_name
        assert restored.watermark_seed == original.watermark_seed

    def test_json_roundtrip(self):
        original = create_identity(model_name="json-test")
        json_str = original.to_json()
        restored = Identity.from_json(json_str)
        assert restored.id_hex == original.id_hex


class TestVerifyIdentity:
    """身份验证测试."""

    def test_verify_matching_model(self):
        identity = create_identity(model_name="verify-test-model")
        assert verify_identity_source(identity, "verify-test-model") is True

    def test_verify_mismatch_model(self):
        identity = create_identity(model_name="model-A")
        assert verify_identity_source(identity, "model-B") is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
