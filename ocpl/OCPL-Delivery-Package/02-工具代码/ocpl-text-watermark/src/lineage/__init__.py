"""
OCPL Lineage Management — §3.5.3 L4 链式继承 + §3.5.2 分层冗余
==============================================================

身份信息库（Identity Database）与血统链（Lineage Chain）管理。

核心职责：
  1. 记录每个 OCPL 资源的数字身份（seed/vocab/strength/generation）
  2. 维护代际父子关系（parent → child 链条）
  3. 提供序列化/反序列化（JSON）用于持久化和资料库交换
  4. 支持合并上游身份记录（发布流程 Step ②）

从 demos/ocpl_dewatermark_demo.py 的 build_identity_db() 工程化迁移。
"""

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Iterator


@dataclass
class IdentityRecord:
    """
    单条身份记录 —— 对应身份库中的一个条目。

    每个通过 OCPL 发布流程发布的资源都会产生一条 IdentityRecord，
    记录其水印种子、词表大小、代际层级和父节点引用。
    """

    # 唯一标识
    record_id: str                          # 如 "Round-A", "Fusion-C", "Model-v0.1"

    # 水印参数（核心溯源数据）
    seed: int                               # KGW 水印种子值
    vocab_size: int                         # 该资源使用的词表大小
    strength: float = 6.0                   #水印强度 (delta)

    # 代际信息
    generation: int = 1                     # 代际层数（1=原始, 2=一代衍生, ...）
    parent_id: Optional[str] = None         # 父节点 record_id

    # 元数据
    label: str = ""                         # 人类可读描述
    algorithm: str = "KGW"                  # 水印算法
    created_at: float = field(default_factory=time.time)

    # 扩展字段（预留 L1/L3 用）
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    @classmethod
    def from_dict(cls, data: dict) -> "IdentityRecord":
        return cls(**data)

    @classmethod
    def from_json(cls, json_str: str) -> "IdentityRecord":
        return cls.from_dict(json.loads(json_str))

    def __repr__(self):
        parent_s = f" ← {self.parent_id}" if self.parent_id else ""
        return (
            f"IdentityRecord(id={self.record_id}, seed={self.seed}, "
            f"vocab={self.vocab_size}, gen={self.generation}{parent_s})"
        )


class IdentityDatabase:
    """
    OCPL 身份信息库 —— 管理完整的血统链。

    用法::

        db = IdentityDatabase()

        # 注册原始资源
        db.add_record(IdentityRecord(
            record_id="Model-A",
            seed=87654321, vocab_size=198,
            generation=1, label="原始模型 A"
        ))

        # 注册衍生资源（自动维护 parent 关系）
        db.add_record(IdentityRecord(
            record_id="Fusion-B",
            seed=87654321, vocab_size=296,
            generation=2, parent_id="Model-A",
            label="A 的一代融合"
        ))

        # 查询
        record = db.get("Model-A")
        ancestors = db.get_ancestors("Fusion-B")   # ["Model-A"]
        descendants = db.get_descendants("Model-A") # ["Fusion-B"]

        # 序列化（写入配方文件 / 资料库）
        db.to_file("identity_chain.json")

        # 从上游合并
        upstream_db = IdentityDatabase.from_file("upstream_identity.json")
        db.merge(upstream_db)
    """

    def __init__(self):
        self._records: Dict[str, IdentityRecord] = {}

    # ------------------------------------------------------------------
    # 基本操作
    # ------------------------------------------------------------------

    def add_record(self, record: IdentityRecord) -> None:
        """添加一条身份记录。若 record_id 已存在则覆盖（更新）。"""
        self._records[record.record_id] = record

    def get(self, record_id: str) -> Optional[IdentityRecord]:
        """按 ID 查询单条记录。"""
        return self._records.get(record_id)

    def remove(self, record_id: str) -> bool:
        """移除一条记录。返回是否成功。"""
        if record_id in self._records:
            del self._records[record_id]
            return True
        return False

    def __contains__(self, record_id: str) -> bool:
        return record_id in self._records

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[IdentityRecord]:
        return iter(self._records.values())

    # ------------------------------------------------------------------
    # 血统查询
    # ------------------------------------------------------------------

    def get_ancestors(self, record_id: str) -> List[IdentityRecord]:
        """
        获取某条记录的所有祖先（从父节点递归到根）。

        返回列表：[parent, grandparent, ..., root]（由近及远）
        """
        ancestors = []
        current_id = record_id
        visited = set()
        while current_id and current_id not in visited:
            visited.add(current_id)
            rec = self._records.get(current_id)
            if not rec or not rec.parent_id:
                break
            parent_rec = self._records.get(rec.parent_id)
            if parent_rec:
                ancestors.append(parent_rec)
            current_id = rec.parent_id
        return ancestors

    def get_descendants(self, record_id: str) -> List[IdentityRecord]:
        """
        获取某条记录的所有后代（直接 + 间接子节点）。
        """
        result = []
        for rec in self._records.values():
            if rec.parent_id == record_id:
                result.append(rec)
                result.extend(self.get_descendants(rec.record_id))
        return result

    def get_chain(self, record_id: str) -> List[IdentityRecord]:
        """
        获取完整血统链：从根节点到当前记录的有序路径。

        返回：[root, ..., parent, self]
        """
        ancestors = list(reversed(self.get_ancestors(record_id)))
        current = self._records.get(record_id)
        if current:
            ancestors.append(current)
        return ancestors

    def get_all_seeds(self) -> List[int]:
        """返回所有记录的种子列表（用于联合检测）。"""
        return [r.seed for r in self._records.values()]

    def get_seed_map(self) -> Dict[str, Dict]:
        """
        返回种子映射字典，格式兼容 enhanced_detect() 的 identity_db 参数。

        { record_id: {"seed": int, "vocab": int, "generation": int,
                       "parent": str|None, "strength": float, "label": str} }
        """
        return {
            rid: {
                "seed": r.seed,
                "vocab": r.vocab_size,
                "generation": r.generation,
                "parent": r.parent_id,
                "strength": r.strength,
                "label": r.label,
            }
            for rid, r in self._records.items()
        }

    # ------------------------------------------------------------------
    # 合并（发布流程核心）
    # ------------------------------------------------------------------

    def merge(self, other: "IdentityDatabase", overwrite: bool = False) -> int:
        """
        合并另一个身份库的上游记录。

        这是 OCPL 发布流程 Step ② 的核心操作：
        解析配方中的上游来源，提取其身份标记，合并到当前资源。

        Args:
            other: 上游资源的身份库
            overwrite: 冲突时是否覆盖（默认保留已有）

        Returns:
            新增的记录数
        """
        added = 0
        for record in other:
            if record.record_id not in self._records or overwrite:
                self._records[record.record_id] = record
                added += 1
        return added

    # ------------------------------------------------------------------
    # 序列化
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "version": "1.0",
            "created_at": time.time(),
            "record_count": len(self._records),
            "records": [r.to_dict() for r in self._records.values()],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)

    def to_file(self, path: str) -> None:
        """序列化到 JSON 文件."""
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_json())

    @classmethod
    def from_dict(cls, data: dict) -> "IdentityDatabase":
        db = cls()
        for r_data in data.get("records", []):
            rec = IdentityRecord.from_dict(r_data)
            db.add_record(rec)
        return db

    @classmethod
    def from_json(cls, json_str: str) -> "IdentityDatabase":
        return cls.from_dict(json.loads(json_str))

    @classmethod
    def from_file(cls, path: str) -> "IdentityDatabase":
        """从 JSON 文件加载身份库."""
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    # ------------------------------------------------------------------
    # 调试输出
    # ------------------------------------------------------------------

    def summary(self) -> str:
        """返回人类可读的身份库摘要."""
        lines = [f"IdentityDatabase ({len(self._records)} records):"]
        for rid, rec in self._records.items():
            parent_s = f" ← {rec.parent_id}" if rec.parent_id else ""
            lines.append(
                f"  {rid:24s}: seed={rec.seed:10d}, "
                f"vocab={rec.vocab_size:3d}, gen={rec.generation}{parent_s}"
            )
        return "\n".join(lines)


def build_identity_db_from_rounds(
    round_records: List[Dict],
) -> IdentityDatabase:
    """
    便捷构造函数：从实验/发布轮次的原始数据构建身份库。

    兼容 demo 中 build_identity_db() 的调用模式。

    Args:
        round_records: 轮次记录列表，每项包含：
            - "id" (str): 记录 ID
            - "seed" (int): 水印种子
            - "vocab" (int): 词表大小
            - "generation" (int): 代际
            - "parent" (str|None): 父节点 ID
            - "label" (str): 描述
            - "strength" (float): 强度（可选）

    Returns:
        IdentityDatabase 实例
    """
    db = IdentityDatabase()
    for rr in round_records:
        rec = IdentityRecord(
            record_id=rr["id"],
            seed=rr["seed"],
            vocab_size=rr["vocab"],
            generation=rr.get("generation", 1),
            parent_id=rr.get("parent"),
            label=rr.get("label", ""),
            strength=rr.get("strength", 6.0),
        )
        db.add_record(rec)
    return db
