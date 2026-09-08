"""
Derive Gate — OCPL 传染网关原子（v3 范式化）
=============================================

定位：ocpl 生态的**项目级合规入口原子**。热插拔挂在本体服务之上——
接入任何 OCPL 项目必须经本网关；它按生命周期**触发**（不重造）本体的
identity / lineage / watermark / audit 机能。

依赖（经 registry，公理②）：
  - ocpl/identity：发布者身份 + RSA 密钥持久化 + seed 派生
  - ocpl/lineage ：IdentityDatabase（血统链 merge/记录）
  - git：时间逆基座（stamp 可回滚）+ git-log 归因

状态收口（公理③）：仓库根 .ocpl/ 目录（ocpl.json 元状态 + identity_chain.json 原版血统库 + keys/）
副作用配逆（公理①）：stamp<->un_stamp（git 基座）、hook<->unhook（备份逆）
三道闸（公理①/④）：头注字段黑名单（*/、反斜杠、换行）
"""
import os
import re
import json
import datetime

from src.registry import setup_defaults, get
from src.lineage import IdentityRecord

SKIP_DIRS = {".git", ".ocpl", "build", "release-key", "__pycache__", "node_modules", ".gradle", ".idea"}
SRC_EXTS = (".java", ".py", ".kt", ".ts", ".js", ".c", ".h", ".cpp", ".hpp", ".go", ".rs", ".swift")
MD_EXTS = (".md", ".markdown", ".txt")
BS = chr(92)

MANIFEST = {
    "id": "ocpl/derive",
    "provides": ["gate:project-ocpl-compliance"],
    "depends": ["ocpl/identity", "ocpl/lineage", "git:repo", "file:repo"],
    "side_effects": [
        {"file": "*源文件(stamp)", "inverse": "un_stamp"},
        {"file": ".git/hooks/post-commit", "inverse": "unhook"},
        {"file": ".ocpl/*", "inverse": "可删重建"},
    ],
}


def _sanitize(field):
    f = (field or "").strip().replace(chr(13), "").replace(chr(10), "")
    for bad in ("*", "/", BS):
        if bad in f:
            raise ValueError("字段含非法字符（注入防护拒绝）：" + repr(field))
    return f[:80] if len(f) > 80 else f


def _walk(repo):
    for dp, dns, fns in os.walk(repo):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if fn.endswith(SRC_EXTS) or fn.endswith(MD_EXTS):
                yield os.path.join(dp, fn)


def _has_head(text):
    return "OCPL v0.4" in text[:600]


class DeriveGate:
    def __init__(self, repo, interactive=False):
        self.repo = os.path.abspath(repo)
        self.ocpl_dir = os.path.join(self.repo, ".ocpl")
        setup_defaults()
        self.identity_svc = get("ocpl/identity")
        self.lineage_svc = get("ocpl/lineage")

    # ---- ctx ----
    def _meta(self):
        p = os.path.join(self.ocpl_dir, "ocpl.json")
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                pass
        return {"state": "unknown", "identity": {}, "upstream": {}}

    def _save_meta(self, m):
        os.makedirs(self.ocpl_dir, exist_ok=True)
        with open(os.path.join(self.ocpl_dir, "ocpl.json"), "w", encoding="utf-8") as f:
            json.dump(m, f, ensure_ascii=False, indent=1)

    @property
    def _chain_path(self):
        return os.path.join(self.ocpl_dir, "identity_chain.json")

    @property
    def _keys_dir(self):
        return os.path.join(self.ocpl_dir, "keys")

    # ---- 生命周期：on_activate（接入即编排触发本体机能） ----
    def on_activate(self, name, author, ai, year=None, upstream_chain=None, yes=False):
        """接入 OCPL 项目唯一入口：detect → 身份登记 → 上游血统 merge → consent → stamp → hook。"""
        # ① detect：识别仓库 OCPL 化状态
        lic = os.path.join(self.repo, "LICENSE")
        lic_head = open(lic, encoding="utf-8-sig", errors="replace").read(300) if os.path.exists(lic) else ""
        ocpl = ("OCPL" in lic_head) or ("Open Culture Production License" in lic_head)
        m = self._meta()
        m["upstream"] = {"ocpl": ocpl, "detected_at": datetime.date.today().isoformat()}
        if not ocpl:
            print("[derive] 仓库非 OCPL（LICENSE 无 OCPL 声明）——先添加 OCPL LICENSE 再接入")
            return 1
        # ② 身份登记（发布者 RSA 密钥持久化）
        ident = self.identity_svc["create"](name, self._keys_dir)
        m["identity"] = {"name": name, "author": author, "ai": ai,
                         "id": ident.id_hex, "seed": ident.watermark_seed}
        # ③ 上游血统 merge（若有上游 identity_chain）
        db = self.lineage_svc["open"](self._chain_path)
        if upstream_chain and os.path.exists(upstream_chain):
            try:
                from src.lineage import IdentityDatabase
                added = db.merge(IdentityDatabase.from_file(upstream_chain))
                print("[derive] 上游血统 merge：" + str(added) + " 条")
            except Exception as e:
                print("[derive] 上游 merge 失败：" + str(e))
        # ④ 项目入链（血统登记，get_chain 可查）
        self.lineage_svc["add_project"](db, name, ident.watermark_seed, author, ai,
                                        parent_id=None if not upstream_chain else "upstream", generation=1)
        db.to_file(self._chain_path)
        m["state"] = "activated"
        self._save_meta(m)
        # ⑤ consent（范式边界：stamp 改用户文件需显式意图）
        if not yes:
            ans = input("将给仓库源文件添加 OCPL 头注（可 un-stamp 回滚）。继续？[y/N] ").strip().lower()
            if ans not in ("y", "yes"):
                print("[derive] 已取消（身份与血统已登记，stamp 未执行）")
                return 0
        # ⑥ stamp（传染触发）→ hook
        self.stamp(author, ai, year)
        self.hook("install")
        print("[derive] on_activate 完成：detect → 身份 → 血统 → stamp → hook 全链触发")
        return 0

    # ---- 传染：stamp / un_stamp ----
    def stamp(self, author, ai, year=None, appendix=None):
        year = year or str(datetime.date.today().year)
        author = _sanitize(author); ai = _sanitize(ai)
        head_java = "/*\n * {name} · OCPL v0.4（草案提案，非法律意见）\n * © {year} {author} · AI 协作：{ai}\n * 身份 {id} · 配方见 .ocpl/\n */\n"
        head_md = "<!--\nOCPL v0.4 · {name} · © {year} {author} · AI 协作：{ai} · 身份 {id}\n-->\n"
        m = self._meta(); ident = m.get("identity", {})
        name = ident.get("name", "project"); iid = (ident.get("id") or "")[:8]
        new = keep = 0
        for f in _walk(self.repo):
            try:
                text = open(f, encoding="utf-8").read()
            except Exception:
                continue
            if _has_head(text):
                keep += 1
                continue
            h = (head_md if f.endswith(MD_EXTS) else head_java).format(
                name=name, author=author, ai=ai, year=year, id=iid)
            open(f, "w", encoding="utf-8").write(h + text)
            new += 1
        print("[derive] stamp 新增 " + str(new) + " / 已有头保留 " + str(keep))

    def un_stamp(self):
        rem = 0
        for f in _walk(self.repo):
            try:
                lines = open(f, encoding="utf-8").read().split(chr(10))
            except Exception:
                continue
            out, i, dropped = [], 0, False
            while i < len(lines):
                l = lines[i]
                if l.strip().startswith("/*"):
                    blk = [l]; j = i + 1
                    while j < len(lines) and "*/" not in lines[j]:
                        blk.append(lines[j]); j += 1
                    if j < len(lines):
                        blk.append(lines[j])
                    if "OCPL v0.4" in chr(10).join(blk):
                        i = j + 1; dropped = True
                        continue
                    out.extend(blk); i = j + 1
                    continue
                out.append(l); i += 1
            if dropped:
                open(f, "w", encoding="utf-8").write(chr(10).join(out))
                rem += 1
        print("[derive] un-stamp 移除头注 " + str(rem) + "（git diff 可校验）")

    # ---- 血统：git-log 自动归因 ----
    def autofill_lineage(self):
        try:
            import subprocess
            out = subprocess.run(["git", "log", "-1", "--name-only", "--format=%h"],
                                 cwd=self.repo, capture_output=True, text=True, timeout=10)
            lines = out.stdout.strip().split(chr(10))
            commit_id = lines[0] if lines else "?"
            m = self._meta(); ident = m.get("identity", {})
            db = self.lineage_svc["open"](self._chain_path)
            added = 0
            for rel in lines[1:]:
                rel = rel.strip()
                if not rel or not rel.endswith(SRC_EXTS + MD_EXTS):
                    continue
                rec = next((r for r in db if r.record_id == rel), None)
                if rec is None:
                    db.add_record(IdentityRecord(
                        record_id=rel, seed=ident.get("seed", 0), vocab_size=0,
                        label="file", algorithm="derive-git",
                        extra={"commit": commit_id, "derived_by": ident.get("author", "?"),
                               "ts": datetime.date.today().isoformat()}))
                    added += 1
            db.to_file(self._chain_path)
            print("[derive] git 归因 " + str(added) + " 文件 -> " + commit_id)
        except Exception as e:
            print("[derive] git 归因不可用（" + str(e) + "）")

    # ---- audit ----
    def audit(self):
        missing = [os.path.relpath(f, self.repo) for f in _walk(self.repo)
                   if not _has_head(open(f, encoding="utf-8", errors="replace").read())]
        m = self._meta()
        ok = (not missing) and bool(m.get("identity")) and os.path.exists(self._chain_path)
        print("[derive] audit 漏标 " + str(len(missing)) + " / 身份=" + str(bool(m.get("identity")))
              + " / 血统库=" + str(os.path.exists(self._chain_path)))
        print("[derive] audit " + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1

    # ---- hook（生命周期持续触发） ----
    def hook(self, action):
        import subprocess
        try:
            gd = subprocess.run(["git", "rev-parse", "--git-dir"], cwd=self.repo,
                                capture_output=True, text=True).stdout.strip()
        except Exception:
            gd = ".git"
        if not gd or not os.path.isdir(os.path.join(self.repo, gd)):
            print("[derive] 非 git 仓：hook 跳过（血统自动归因需在 git 开发仓内启用）")
            return
        hooks = os.path.join(self.repo, gd, "hooks")
        os.makedirs(hooks, exist_ok=True)
        hp = os.path.join(hooks, "post-commit")
        if action == "install":
            backup = open(hp, encoding="utf-8", errors="replace").read() if os.path.exists(hp) else None
            body = ("#!/bin/sh\n# ocpl-derive\ncd \"$(git rev-parse --show-toplevel)\" || exit 0\n"
                    "python3 -c \"import sys;sys.path.insert(0,'.');"
                    "from src.registry import setup_defaults;setup_defaults();"
                    "from src.derive import DeriveGate;DeriveGate('.').autofill_lineage()\" 2>/dev/null || true\n")
            with open(hp, "w", encoding="utf-8") as f:
                f.write(body)
            meta = self._meta()
            meta.setdefault("hook_backup", backup)
            self._save_meta(meta)
            print("[derive] post-commit hook 已装（自动血统归因；原内容备份于 .ocpl/ocpl.json）")
        else:
            meta = self._meta()
            backup = meta.get("hook_backup")
            if os.path.exists(hp):
                if backup:
                    open(hp, "w", encoding="utf-8").write(backup)
                else:
                    os.remove(hp)
            meta.pop("hook_backup", None)
            self._save_meta(meta)
            print("[derive] post-commit hook 已卸")


def derive_main(argv):
    """derive 子命令入口：gate / stamp / un-stamp / audit / lineage / hook。"""
    cmd = argv[0] if argv else "help"
    repo = argv[1] if len(argv) > 1 else "."
    gate = DeriveGate(repo)
    if cmd == "gate":
        kv = dict(zip(argv[2::2], argv[3::2]))
        return gate.on_activate(kv.get("-n", "project"), kv.get("-a", "Author"),
                                kv.get("-ai", "未披露"), kv.get("-y"),
                                kv.get("-u"), "-y" in argv or "--yes" in argv)
    if cmd == "stamp":
        kv = dict(zip(argv[2::2], argv[3::2]))
        gate.stamp(kv.get("-a", "Author"), kv.get("-ai", "未披露"), kv.get("-y"))
        return 0
    if cmd == "un-stamp":
        gate.un_stamp(); return 0
    if cmd == "audit":
        return gate.audit()
    if cmd == "lineage":
        gate.autofill_lineage(); return 0
    if cmd == "hook":
        gate.hook(argv[2] if len(argv) > 2 else "install"); return 0
    print("derive 用法：gate|stamp|un-stamp|audit|lineage|hook")
    return 1
