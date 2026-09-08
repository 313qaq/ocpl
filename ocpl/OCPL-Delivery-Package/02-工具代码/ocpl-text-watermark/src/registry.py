"""
Service Registry — ocpl 服务注册表（范式化：服务热插拔入口）
==============================================================

调用方（cli / derive 网关）只依赖服务 id 与接口契约，不依赖具体实现；
换实现 = 重新绑定注册表（热插拔），调用方零改动。

v0.1 注册面：
  - ocpl/identity : create(model_name, keys_dir=None) -> Identity
  - ocpl/lineage  : IdentityDatabase 工厂（读/建 identity_chain.json）
"""
from src.identity import create_identity, Identity
from src.lineage import IdentityDatabase, IdentityRecord

REGISTRY = {}


def register(service_id, impl):
    REGISTRY[service_id] = impl


def get(service_id):
    if service_id not in REGISTRY:
        raise KeyError("服务未注册：" + service_id)
    return REGISTRY[service_id]


# ---- identity 服务契约 ----

def _identity_create(model_name, keys_dir=None):
    return create_identity(model_name=model_name, keys_dir=keys_dir)


# ---- lineage 服务契约 ----

def _lineage_open(chain_path):
    """打开（不存在则建空）identity_chain.json，返回 IdentityDatabase。"""
    try:
        return IdentityDatabase.from_file(chain_path)
    except Exception:
        return IdentityDatabase()


def _lineage_add_project(db, record_id, seed, author, ai, parent_id=None, generation=1):
    rec = IdentityRecord(
        record_id=record_id,
        seed=seed,
        vocab_size=0,            # 代码项目无语表——extra 承载项目信息
        generation=generation,
        parent_id=parent_id,
        label="project",
        algorithm="derive",
        extra={"type": "project", "author": author, "ai": ai},
    )
    db.add_record(rec)
    return rec


def setup_defaults():
    register("ocpl/identity", {"create": _identity_create})
    register("ocpl/lineage", {"open": _lineage_open, "add_project": _lineage_add_project})
