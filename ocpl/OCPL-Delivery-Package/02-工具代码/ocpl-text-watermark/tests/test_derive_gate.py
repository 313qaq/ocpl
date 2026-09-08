"""
DeriveGate 网关原子测试（范式 v3）。
覆盖：registry 服务 / on_activate 全链（身份+密钥持久化+血统链+stamp）/ audit / un_stamp 回滚。
"""
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))


@pytest.fixture()
def repo():
    d = tempfile.mkdtemp(prefix="ocpl_derive_")
    with open(os.path.join(d, "LICENSE"), "w", encoding="utf-8") as f:
        f.write("Open Culture Production License v0.4\n")
    for name in ("A.java", "B.java"):
        with open(os.path.join(d, name), "w", encoding="utf-8") as f:
            f.write("public class " + name[0] + " {}\n")
    yield d


def test_registry_services():
    from src import registry
    registry.setup_defaults()
    svc = registry.get("ocpl/identity")
    assert callable(svc["create"])


def test_gate_activate_full(repo):
    from src.derive import DeriveGate
    gate = DeriveGate(repo, interactive=False)
    rc = gate.on_activate("TestProj", "作者T", "助手X", year="2026", yes=True)
    assert rc == 0
    # 身份 + 密钥持久化
    assert os.path.exists(os.path.join(repo, ".ocpl", "ocpl.json"))
    assert os.path.exists(os.path.join(repo, ".ocpl", "keys", "TestProj_private.pem"))
    assert os.path.exists(os.path.join(repo, ".ocpl", "keys", "TestProj_public.pem"))
    # 血统链（IdentityDatabase 原版格式）
    import json
    chain = json.load(open(os.path.join(repo, ".ocpl", "identity_chain.json"), encoding="utf-8"))
    assert chain["record_count"] == 1
    rec = chain["records"][0]
    assert rec["record_id"] == "TestProj"
    assert rec["extra"]["type"] == "project"
    # 头注
    head = open(os.path.join(repo, "A.java"), encoding="utf-8").read()
    assert "OCPL v0.4" in head
    # audit
    assert gate.audit() == 0


def test_gate_reject_non_ocpl(tmp_path):
    from src.derive import DeriveGate
    d = str(tmp_path)
    with open(os.path.join(d, "x.java"), "w", encoding="utf-8") as f:
        f.write("class X {}\n")
    gate = DeriveGate(d, interactive=False)
    assert gate.on_activate("NoLic", "a", "ai", yes=True) == 1  # 无 OCPL LICENSE → 拒绝


def test_un_stamp_reverts(repo):
    from src.derive import DeriveGate
    gate = DeriveGate(repo, interactive=False)
    gate.on_activate("TestProj", "作者T", "助手X", yes=True)
    gate.un_stamp()
    head = open(os.path.join(repo, "A.java"), encoding="utf-8").read()
    assert "OCPL v0.4" not in head


def test_sanitize_injection():
    from src.derive import _sanitize
    with pytest.raises(ValueError):
        _sanitize("恶意*/注入")
