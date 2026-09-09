"""
Derive Gate — OCPL 传染网关原子（v0.2 精简打包终版）
定位：ocpl 生态项目级合规入口；触发（不重造）identity/lineage 机能。
血统产物：仓库根 .ocpl/（ocpl.json + identity_chain.json + keys/）
依赖：pycryptodome（RSA）。运行：python ocpl-derive.py <cmd> <repo> ...
"""
import os
import re
import json
import datetime

from src.identity import create_identity
from src.lineage import IdentityDatabase, IdentityRecord
from src.registry import setup_defaults, get

SKIP_DIRS = {".git", ".ocpl", "build", "release-key", "__pycache__", "node_modules",
             ".gradle", ".idea", "ocpl-derive"}
SRC_EXTS = (".java", ".py", ".pyw", ".kt", ".ts", ".js", ".c", ".h", ".cpp", ".hpp", ".go", ".rs", ".swift")
MD_EXTS = (".md", ".markdown", ".txt")
PY_EXTS = (".py", ".pyw")
BS = chr(92)
NL = chr(10)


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


def _head_for(ext, name, author, ai, year, iid, parent=None):
    line = name + " · OCPL v0.4 · © " + year + " " + author + " · AI 协作：" + ai + " · 身份 " + iid
    if parent:
        line = line + " · 衍生自 " + parent
    if ext in MD_EXTS:
        return "<!--" + NL + line + NL + "-->" + NL
    if ext in PY_EXTS:
        return "# " + line + NL
    return "/*" + NL + " * " + line + NL + " */" + NL


class DeriveGate:
    def __init__(self, repo, interactive=False):
        self.repo = os.path.abspath(repo)
        self.ocpl_dir = os.path.join(self.repo, ".ocpl")
        setup_defaults()
        self.identity_svc = get("ocpl/identity")
        self.lineage_svc = get("ocpl/lineage")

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

    def on_activate(self, name, author, ai, year=None, upstream_chain=None, yes=False):
        lic = os.path.join(self.repo, "LICENSE")
        lic_head = open(lic, encoding="utf-8-sig", errors="replace").read(300) if os.path.exists(lic) else ""
        ocpl = ("OCPL" in lic_head) or ("Open Culture Production License" in lic_head)
        m = self._meta()
        m["upstream"] = {"ocpl": ocpl, "detected_at": datetime.date.today().isoformat()}
        if not ocpl:
            print("[derive] 仓库非 OCPL（LICENSE 无 OCPL 声明）——先添加 OCPL LICENSE 再接入")
            return 1
        ident = self.identity_svc["create"](name, self._keys_dir)
        m["identity"] = {"name": name, "author": author, "ai": ai,
                         "id": ident.id_hex, "seed": ident.watermark_seed}
        db = self.lineage_svc["open"](self._chain_path)
        # 显式上游继承（-u 指定上游 identity_chain.json；用于从"不含 .ocpl 的上游源码"起步）
        if upstream_chain and os.path.exists(upstream_chain):
            try:
                added = db.merge(IdentityDatabase.from_file(upstream_chain))
                print("[derive] 上游血统显式 merge：" + str(added) + " 条（" + upstream_chain + "）")
            except Exception as e:
                print("[derive] 上游 merge 失败：" + str(e))
        parent_id = None
        parent_gen = 1
        try:
            existing = [r for r in db]
            if existing:
                parent_id = existing[-1].record_id
                parent_gen = max(getattr(r, "generation", 1) for r in existing) + 1
        except Exception:
            pass
        self.lineage_svc["add_project"](db, name, ident.watermark_seed, author, ai,
                                        parent_id=parent_id, generation=parent_gen)
        m["parent_id"] = parent_id
        db.to_file(self._chain_path)
        m["state"] = "activated"
        self._save_meta(m)
        if not yes:
            ans = input("将给仓库源文件添加 OCPL 头注（可 un-stamp 回滚）。继续？[y/N] ").strip().lower()
            if ans not in ("y", "yes"):
                print("[derive] 已取消（身份与血统已登记，stamp 未执行）")
                return 0
        self.stamp(author, ai, year)
        self.hook("install")
        print("[derive] on_activate 完成：detect → 身份 → 血统 → stamp → hook 全链触发")
        return 0

    def stamp(self, author, ai, year=None):
        year = year or str(datetime.date.today().year)
        author = _sanitize(author)
        ai = _sanitize(ai)
        m = self._meta()
        ident = m.get("identity", {})
        name = ident.get("name", "project")
        iid = (ident.get("id") or "")[:8]
        new = keep = 0
        for f in _walk(self.repo):
            try:
                text = open(f, encoding="utf-8").read()
            except Exception:
                continue
            if _has_head(text):
                keep += 1
                continue
            parent = m.get("parent_id")
            head = _head_for(os.path.splitext(f)[1].lower(), name, author, ai, year, iid, parent)
            open(f, "w", encoding="utf-8").write(head + text)
            new += 1
        print("[derive] stamp 新增 " + str(new) + " / 已有头保留 " + str(keep))

    def un_stamp(self):
        rem = 0
        for f in _walk(self.repo):
            try:
                lines = open(f, encoding="utf-8").read().split(NL)
            except Exception:
                continue
            out, i, dropped = [], 0, False
            while i < len(lines):
                l = lines[i]
                st = l.strip()
                if st.startswith("/*") and "OCPL" in "\n".join(lines[i:i + 8]):
                    blk = [l]
                    j = i + 1
                    while j < len(lines) and "*/" not in lines[j]:
                        blk.append(lines[j])
                        j += 1
                    if j < len(lines):
                        blk.append(lines[j])
                    if "OCPL v0.4" in NL.join(blk):
                        i = j + 1
                        dropped = True
                        continue
                    out.extend(blk)
                    i = j + 1
                    continue
                if (st.startswith("# ") or st.startswith("#")) and "OCPL v0.4" in l:
                    i += 1
                    dropped = True
                    continue
                if st.startswith("<!--") and "OCPL" in l:
                    i += 1
                    while i < len(lines) and "-->" not in lines[i]:
                        i += 1
                    i += 1
                    dropped = True
                    continue
                out.append(l)
                i += 1
            if dropped:
                open(f, "w", encoding="utf-8").write(NL.join(out))
                rem += 1
        print("[derive] un-stamp 移除头注 " + str(rem) + "（git diff 可校验）")

    def autofill_lineage(self):
        try:
            import subprocess
            out = subprocess.run(["git", "log", "-1", "--name-only", "--format=%h"],
                                 cwd=self.repo, capture_output=True, text=True, timeout=10)
            lines = out.stdout.strip().split(NL)
            commit_id = lines[0] if lines else "?"
            m = self._meta()
            ident = m.get("identity", {})
            db = self.lineage_svc["open"](self._chain_path)
            added = 0
            for rel in lines[1:]:
                rel = rel.strip()
                if not rel or not (rel.endswith(SRC_EXTS) or rel.endswith(MD_EXTS)):
                    continue
                if not any(r.record_id == rel for r in db):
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

    def audit(self):
        missing = []
        for f in _walk(self.repo):
            try:
                if not _has_head(open(f, encoding="utf-8", errors="replace").read()):
                    missing.append(os.path.relpath(f, self.repo))
            except Exception:
                continue
        m = self._meta()
        ok = (not missing) and bool(m.get("identity")) and os.path.exists(self._chain_path)
        print("[derive] audit 漏标 " + str(len(missing)) + " / 身份=" + str(bool(m.get("identity")))
              + " / 血统库=" + str(os.path.exists(self._chain_path)))
        print("[derive] audit " + ("PASS" if ok else "FAIL"))
        return 0 if ok else 1

    # ---- ② 链自洽验证 + ④ 证据报告（关系证明面，v0.5 核心） ----

    def verify_chain(self):
        """链结构自洽验证：parent 存在 / 无环 / gen 递增 / 无重复节点。返回 (ok, 问题列表)。"""
        import json as _j
        problems = []
        if not os.path.exists(self._chain_path):
            return False, ["血统库不存在：" + self._chain_path]
        try:
            data = _j.load(open(self._chain_path, encoding="utf-8"))
        except Exception as e:
            return False, ["血统库损坏：" + str(e)]
        recs = {r["record_id"]: r for r in data.get("records", [])}
        for rid, r in recs.items():
            pid = r.get("parent_id")
            if pid and pid not in recs:
                problems.append("parent 不存在：" + rid + " -> " + str(pid))
            if pid == rid:
                problems.append("自环：" + rid)
        # 无环（DFS）
        visited, stack = set(), set()
        def dfs(x):
            if x in stack:
                problems.append("环：" + "->".join(list(stack) + [x]))
                return
            if x in visited or x not in recs:
                return
            stack.add(x)
            if recs[x].get("parent_id"):
                dfs(recs[x]["parent_id"])
            stack.discard(x)
            visited.add(x)
        for rid in recs:
            dfs(rid)
        # gen 与 parent 一致性
        for rid, r in recs.items():
            pid = r.get("parent_id")
            if pid and pid in recs:
                if r.get("generation", 1) <= recs[pid].get("generation", 1):
                    problems.append("gen 未递增：" + rid + " gen=" + str(r.get("generation"))
                                    + " <= parent gen=" + str(recs[pid].get("generation")))
        ok = not problems
        print("[derive] verify：" + ("PASS（链自洽）" if ok else "FAIL"))
        for p in problems:
            print("   - " + p)
        return ok, problems

    def proof(self, record_id=None):
        """④ 证据报告导出：打印可出示的溯源证明（祖先链/代际/指纹/时间）。"""
        import json as _j
        if not os.path.exists(self._chain_path):
            print("[derive] proof：血统库不存在"); return 1
        data = _j.load(open(self._chain_path, encoding="utf-8"))
        recs = data.get("records", [])
        lines = []
        lines.append("OCPL 溯源证明（关系性证据，v0.5）")
        lines.append("生成时间：" + datetime.datetime.now().isoformat(timespec="seconds"))
        lines.append("血统库记录：" + str(len(recs)))
        target = [r for r in recs if r["record_id"] == record_id] if record_id else recs[-1:]
        if not target:
            print("[derive] proof：找不到记录 " + str(record_id)); return 1
        t = target[0]
        # 祖先链
        chain = []
        cur = t
        seen = set()
        while cur and cur["record_id"] not in seen:
            seen.add(cur["record_id"])
            chain.append(cur)
            pid = cur.get("parent_id")
            cur = next((r for r in recs if r["record_id"] == pid), None) if pid else None
        lines.append("证明节点：" + t["record_id"] + "（gen " + str(t.get("generation", 1)) + "）")
        lineage = " <- ".join([c["record_id"] for c in reversed(chain)])
        lines.append("继承链：" + lineage)
        for r in reversed(chain):
            extra = r.get("extra") or {}
            lines.append("  · " + r["record_id"] + " | seed " + str(r.get("seed"))
                         + " | " + r.get("label", "") + " | 作者 " + str(extra.get("author", "-")))
        print(chr(10).join(lines))
        return 0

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
            body = ("#!/bin/sh" + NL + "# ocpl-derive" + NL
                    + "cd \"$(git rev-parse --show-toplevel)\" || exit 0" + NL
                    + "python3 ocpl-derive.py lineage . 2>/dev/null || true" + NL)
            with open(hp, "w", encoding="utf-8") as f:
                f.write(body)
            meta = self._meta()
            meta["hook_backup"] = backup
            self._save_meta(meta)
            print("[derive] post-commit hook 已装（自动血统归因；原内容备份 .ocpl/ocpl.json）")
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
    cmd = argv[0] if argv else "help"
    repo = argv[1] if len(argv) > 1 else "."
    gate = DeriveGate(repo)
    try:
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
            gate.un_stamp()
            return 0
        if cmd == "audit":
            return gate.audit()
        if cmd == "verify":
            ok, _ = gate.verify_chain()
            return 0 if ok else 1
        if cmd == "proof":
            kv = dict(zip(argv[2::2], argv[3::2]))
            return gate.proof(kv.get("-r"))
        if cmd == "lineage":
            gate.autofill_lineage()
            return 0
        if cmd == "hook":
            gate.hook(argv[2] if len(argv) > 2 else "install")
            return 0
    except ValueError as e:
        print("拒绝：" + str(e))
        return 1
    print("derive 用法：gate|stamp|un-stamp|audit|lineage|hook <repo> ...")
    return 1
