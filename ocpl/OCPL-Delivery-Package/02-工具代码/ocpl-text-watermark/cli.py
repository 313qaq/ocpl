#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OCPL Text Watermark — CLI 一键运行入口
========================================

脱离 AI 助手，用户可独立完成 OCPL 水印发布全流程。

用法:
  # 基础：生成身份 + 配方文件
  python cli.py init --model "MyModel" --output my_identity.json

  # 检测文本水印
  python cli.py detect --text "待检测的文本..." --identity my_identity.json

  # 联合检测（多代溯源）
  python cli.py detect --text "..." --lineage upstream_chain.json

  # 完整发布流程（交互式）
  python cli.py publish --model "MyModel" --prompts "写一段关于开源的文本"

  # 鲁棒性自检
  python cli.py robustness --text "生成的文本..." --identity my_identity.json

  # 验证安装
  python cli.py --version
  python cli.py doctor

设计原则:
  - 零配置开箱即用（所有参数有合理默认值）
  - 输出人类可读 + JSON 可解析双模式
  - 错误信息友好，告诉用户怎么修而不是抛 traceback
"""

import sys
import os
import argparse
import json
import time
from typing import List, Optional

# 依赖显式化：本包内模块一律 from src.xxx import（依赖可见，公理②）
# 说明：cli.py 与 src/ 同目录，src 为包（含 __init__.py），直接运行无需 sys.path hack。
def _load_modules():
    """核心模块加载校验（identity/lineage/config——init/detect 身份面必需）。
    水印/离线组件（l2_output/multi_detect/offline_model/robustness/pipeline）为命令级依赖，
    由各命令按需加载；其 cli↔src 引用脱节属本体待修项（见 05-范式化架构/P0 登记），
    缺失时命令明确报错而非整体假崩。"""
    try:
        from src.identity import create_identity, Identity
        from src.lineage import (
            IdentityDatabase, IdentityRecord,
            build_identity_db_from_rounds,
        )
        from src.config import get_default_config, OCPLConfig
        return True, None
    except ImportError as e:
        return False, str(e)


def _warn_missing_feature(cmd_name, err):
    print(f"[{cmd_name}] 依赖不可用：{err}", file=sys.stderr)
    print("    原版历史重构遗留：cli 引用与 src 模块脱节（非本次引入，待对齐清单见 05-范式化架构/P0 登记）。", file=sys.stderr)
    return 1

def _text_to_tokens(text: str, vocab_size: int = 32000) -> List[int]:
    """简单的文本→token 映射（用于 CLI 快速测试）。

    生产环境应使用对应模型的 tokenizer。
    这里用字符级 hash 作为演示。
    """
    tokens = []
    for ch in text:
        tokens.append(hash(ch) % vocab_size)
    return tokens


def _read_input_file(path: str) -> str:
    """读取文本文件内容。"""
    if path == "-":
        return sys.stdin.read()
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ======================================================================
# CLI 命令实现
# ======================================================================

def cmd_init(args) -> int:
    """初始化：创建数字身份（发布者 RSA 密钥持久化）+ 配方文件。"""
    ok, err = _load_modules()
    if not ok:
        print(f"[错误] 模块加载失败: {err}", file=sys.stderr)
        print("请确保已安装依赖: pip install -r requirements.txt", file=sys.stderr)
        return 1

    from src.registry import setup_defaults, get
    from src.config import get_default_config
    setup_defaults()

    identity = get("ocpl/identity")["create"](
        model_name=args.model,
        keys_dir=args.keys_dir,          # 持久化 private(本地)/public(对象) 密钥
    )

    config = get_default_config()
    config.model.name = args.model

    output = args.output or f"{args.model.replace('/', '_')}_identity.json"
    keys_dir = args.keys_dir or (os.path.dirname(os.path.abspath(output)) if args.output else ".")

    payload = {
        "identity": identity.to_dict(),
        "publisher_public_key_pem": identity.publisher_public_key_pem,
        "watermark_config": {
            "algorithm": "KGW",
            "gamma": config.watermark.gamma,
            "delta": config.watermark.delta,
        },
        "author": args.author or "",
        "contact": args.contact or "",
        "license_id": args.license_id or "OCPL-0.4",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "version": "0.2.1",
    }

    with open(output, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    print("[✓] 身份创建成功（发布者 RSA 密钥已持久化）")
    print(f"    ID:       {identity.id_short}")
    print(f"    种子:     {identity.watermark_seed}")
    print(f"    公钥指纹: {identity.publisher_key_fingerprint[:24]}...")
    print(f"    公钥文件: {os.path.join(keys_dir, identity.model_name.replace('/', '_') + '_public.pem')}")
    print(f"    私钥文件: {os.path.join(keys_dir, identity.model_name.replace('/', '_') + '_private.pem')}（请保密，勿分发）")
    print(f"    配方文件: {os.path.abspath(output)}")

    return 0


def cmd_detect(args) -> int:
    """检测文本中的水印。"""
    ok, err = _load_modules()
    if not ok:
        print(f"[错误] 模块加载失败: {err}", file=sys.stderr)
        return 1

    try:
        from src.multi_detect import MultiGenerationDetector, KGWDetectorCore
        from src.offline_model import OfflineBigramModel, build_offline_model
    except ImportError as e:
        return _warn_missing_feature("detect", str(e))

    # --- 读取输入 ---
    if args.text:
        text = args.text
    elif args.file:
        text = _read_input_file(args.file)
    else:
        print("[错误] 请提供 --text 或 --file", file=sys.stderr)
        return 1

    if not text.strip():
        print("[错误] 文本为空", file=sys.stderr)
        return 1

    token_ids = _text_to_tokens(text, vocab_size=args.vocab_size)
    print(f"[信息] 文本长度: {len(text)} 字符, Token 数: {len(token_ids)}")

    use_json = args.output_format == "json"
    results = {}

    # --- 模式 A: 单种子检测 ---
    if args.identity:
        ident_data = _load_json(args.identity)
        seed = ident_data.get("identity", {}).get("watermark_seed", args.seed)
        label = ident_data.get("identity", {}).get("id", "")

        core = KGWDetectorCore(seed=seed, vocab_size=args.vocab_size)
        det_result = core.detect(token_ids)

        results["single"] = det_result.to_dict()

        if not use_json:
            print(f"\n{'─' * 50}")
            print(f"单种子检测结果 (seed={seed})")
            print(f"{'─' * 50}")
            print(det_result.report(label=f"{label} (单种子)"))

    # --- 模式 B: 联合检测（多代溯源）---
    if args.lineage:
        db = IdentityDatabase.from_file(args.lineage)
        detector = MultiGenerationDetector(identity_db=db, vocab_size=args.vocab_size)
        joint_result = detector.detect(token_ids)

        results["joint"] = joint_result.to_dict()

        if not use_json:
            print(f"\n{'─' * 50}")
            print(f"联合检测结果 ({len(db)} 条身份记录)")
            print(f"{'─' * 50}")
            print(joint_result.summary())

    # --- 模式 C: 无身份/血统时用离线 bigram ---
    if not args.identity and not args.lineage:
        print("\n[提示] 未提供 --identity 或 --lineage，使用离线 bigram 检测模式")
        model = build_offline_model(token_ids, n=2)
        offline_det = model.detect(token_ids)

        results["offline"] = {
            "method": "offline_bigram",
            "z_score": offline_det["z_score"],
            "p_value": offline_det["p_value"],
            "detected": offline_det["detected"],
            "confidence": offline_det.get("confidence", 0),
        }

        if not use_json:
            print(f"\n{'─' * 50}")
            print(f"离线 Bigram 检测结果")
            print(f"{'─' * 50}")
            print(f"  z-score:   {offline_det['z_score']:+.3f}")
            print(f"  p-value:   {offline_det['p_value']:.4f}")
            print(f"  判定:      {'⚠ 可能含水印' if offline_det['detected'] else '✗ 未检出'}")
            print(f"  置信度:    {offline_det.get('confidence', 0):.1%}")

    # --- 输出 JSON ---
    if use_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))

    # --- 返回码 ---
    has_detect = results.get("joint", results.get("single", results.get("offline", {})))
    z = has_detect.get("z_score", 0)
    return 0 if z >= 1.96 else 2  # 2 = 检测未通过


def cmd_publish(args) -> int:
    """完整发布流程。"""
    ok, err = _load_modules()
    if not ok:
        print(f"[错误] 模块加载失败: {err}", file=sys.stderr)
        return 1

    try:
        from src.pipeline import OCPipeline
        from src.identity import create_identity
    except ImportError as e:
        return _warn_missing_feature("publish", str(e))

    pipeline = OCPipeline()

    # 加载上游血统
    if args.upstream:
        count = pipeline.load_upstream_from_file(args.upstream)
        print(f"[信息] 已加载 {count} 条上游身份记录")

    # 创建身份
    identity = create_identity(model_name=args.model)
    pipeline.setup_identity(model_name=args.model, existing_identity=identity)

    # 解析 prompts
    prompts = args.prompts or []
    if args.prompt_file:
        content = _read_input_file(args.prompt_file)
        prompts.extend([p.strip() for p in content.split("\n") if p.strip()])

    if not prompts:
        # 交互式输入
        print("\n[交互模式] 请输入 prompt（每行一个，空行结束）:")
        while True:
            line = input("  > ").strip()
            if not line:
                break
            prompts.append(line)

    if not args.no_confirm:
        print(f"\n{'='*50}")
        print(f"OCPL 发布确认")
        print(f"{'='*50}")
        print(f"  模型:     {args.model}")
        print(f"  身份ID:   {identity.id_short}")
        print(f"  种子:     {identity.watermark_seed}")
        print(f"  上游:     {args.upstream or '无'}")
        print(f"  Prompts:  {len(prompts)} 个")
        print(f"\n  这将生成带有 OCPL 水印的文本。")
        ans = input("\n  继续? [y/N]: ").strip().lower()
        if ans != "y":
            print("[取消] 发布已取消")
            return 0

    # 执行发布（带血统）
    result = pipeline.publish_with_lineage(
        model_name=args.model,
        prompts=prompts,
        record_id=args.record_id or f"{args.model}-v0.1",
        parent_id=args.parent_id or "",
        interactive=False,  # 已在上面手动确认
    )

    # 输出配方
    output_path = args.output or f"{args.model.replace('/', '_')}_recipe.json"
    recipe = {
        "identity": result.identity,
        "watermark_config": result.watermark_config,
        "consent": {
            "given": result.consent_given,
            "timestamp": result.consent_timestamp,
        },
        "lineage_db": result.lineage_db,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "version": "0.2.0",
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(recipe, f, ensure_ascii=False, indent=2)

    print(f"\n[✓] 发布成功!")
    print(f"    身份:   {identity.id_short}")
    print(f"    配方:   {os.path.abspath(output_path)}")
    if result.joint_detection_results:
        print(f"    联合检测: {len(result.joint_detection_results)} 组结果")
    if result.lineage_db:
        n_rec = len(result.lineage_db.get("records", []))
        print(f"    血统链:  {n_rec} 条记录")

    return 0


def cmd_robustness(args) -> int:
    """鲁棒性自检。"""
    ok, err = _load_modules()
    if not ok:
        print(f"[错误] 模块加载失败: {err}", file=sys.stderr)
        return 1

    try:
        from src.robustness import AttackSuite, compute_robustness_report
        from src.multi_detect import KGWDetectorCore
        from src.pipeline import OCPipeline
    except ImportError as e:
        return _warn_missing_feature("robustness", str(e))

    # --- 读取输入 ---
    if args.text:
        text = args.text
    elif args.file:
        text = _read_input_file(args.file)
    else:
        print("[错误] 请提供 --text 或 --file", file=sys.stderr)
        return 1

    token_ids = _text_to_tokens(text, vocab_size=args.vocab_size)

    # --- 获取种子 ---
    seed = args.seed
    if args.identity:
        ident_data = _load_json(args.identity)
        seed = ident_data.get("identity", {}).get("watermark_seed", seed)

    if seed is None:
        print("[错误] 请提供 --seed 或 --identity", file=sys.stderr)
        return 1

    # --- 加载血统（可选）---
    pipeline = OCPipeline()
    if args.lineage:
        pipeline.load_upstream_from_file(args.lineage)

    # 执行自检
    report = pipeline.run_robustness_self_check(
        token_ids=token_ids,
        model_label=args.label or f"seed-{seed}",
        attack_seed=args.attack_seed,
        threshold_z=args.threshold_z,
        vocab_size=args.vocab_size,
    )

    # 输出
    if args.output_format == "json":
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(f"\n{report.summary()}")

    return 0 if report.passed else 3  # 3 = 鲁棒性未通过


def cmd_doctor(args) -> int:
    """环境诊断。"""
    print("=" * 50)
    print("OCPL Text Watermark — 环境诊断")
    print("=" * 50)

    issues = []

    # Python 版本
    py_ver = sys.version.split()[0]
    py_ok = sys.version_info >= (3, 8)
    status = "✓" if py_ok else "✗"
    print(f"\n{status} Python {py_ver} {'(需要 >= 3.8)' if not py_ok else ''}")
    if not py_ok:
        issues.append(f"Python 版本过低: {py_ver}")

    # 依赖检查
    deps = [
        ("numpy", "numpy"),
        ("pycryptodome", "Crypto"),
        ("matplotlib", "matplotlib"),
    ]
    print(f"\n--- 依赖 ---")
    for name, module in deps:
        try:
            __import__(module)
            print(f"  ✓ {name}")
        except ImportError:
            print(f"  ✗ {name} (未安装)")
            issues.append(f"缺少依赖: {name}")

    # src 模块
    print(f"\n--- src 模块 ---")
    modules_to_check = [
        ("identity", "src/identity.py"),
        ("config", "src/config.py"),
        ("lineage", "src/lineage/__init__.py"),
        ("multi_detect", "src/multi_detect/__init__.py"),
        ("robustness", "src/robustness/__init__.py"),
        ("offline_model", "src/offline_model.py"),
        ("pipeline", "src/pipeline.py"),
    ]
    for mod_name, path in modules_to_check:
        full_path = os.path.join(_SCRIPT_DIR, path)
        if os.path.exists(full_path):
            print(f"  ✓ {mod_name}")
        else:
            print(f"  ✗ {mod_name} ({path} 不存在)")
            issues.append(f"缺少模块: {path}")

    # demos
    print(f"\n--- 验证脚本 ---")
    validation_script = os.path.join(_SCRIPT_DIR, "demos", "mvp_validation.py")
    if os.path.exists(validation_script):
        print(f"  ✓ mvp_validation.py")
    else:
        print(f"  ⚠ mvp_validation.py 不存在 (可选)")

    # 总结
    print(f"\n{'=' * 50}")
    if not issues:
        print("✅ 所有检查通过！可以开始使用。")
        print("\n快速开始:")
        print("  python cli.py init --model \"MyModel\"")
        print("  python cli.py detect --text \"测试文本\" --identity identity.json")
        print("  python demos/mvp_validation.py   # 运行验证套件")
    else:
        print(f"⚠️ 发现 {len(issues)} 个问题:")
        for i, issue in enumerate(issues, 1):
            print(f"  {i}. {issue}")
        print("\n修复建议:")
        print("  pip install numpy pycryptodome matplotlib")

    return 0


def cmd_derive(args) -> int:
    """OCPL 传染网关原子（derive）：接入项目 = 自动编排本体机能。"""
    try:
        from src.derive import derive_main
        rest = [args.action] + ([args.repo] if args.repo else [])
        extra = []
        if args.name: extra += ["-n", args.name]
        if args.author: extra += ["-a", args.author]
        if args.ai: extra += ["-ai", args.ai]
        if args.upstream: extra += ["-u", args.upstream]
        if args.yes: extra.append("-y")
        return derive_main(rest + extra)
    except ImportError as e:
        return _warn_missing_feature("derive", str(e))


def cmd_version(args) -> int:
    """显示版本信息。"""
    print("OCPL Text Watermark Toolkit")
    print(f"Version:     0.2.0-full")
    print(f"License:     MIT + OCPL-0.4")
    print(f"Python:      {sys.version.split()[0]}")
    print(f"Project:     https://github.com/open-culture-production/ocpl-text-watermark")
    return 0


# ======================================================================
# 工具函数
# ======================================================================

def _load_json(path: str) -> dict:
    """安全加载 JSON 文件。"""
    if not os.path.exists(path):
        print(f"[错误] 文件不存在: {path}", file=sys.stderr)
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ======================================================================
# 主入口
# ======================================================================

def main():
    parser = argparse.ArgumentParser(
        prog="ocpl-watermark",
        description="OCPL 文字水印工具 — 一键运行入口",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s init --model "MyLLM-v1"                    # 创建身份
  %(prog)s detect --text "Hello world" --identity id.json   # 单种子检测
  %(prog)s detect --text "..." --lineage chain.json         # 联合检测
  %(prog)s publish --model "Derivative-v1" --upstream upstream.json
  %(prog)s robustness --text "..." --identity id.json       # 鲁棒性自检
  %(prog)s doctor                                         # 环境诊断
        """,
    )

    parser.add_argument("--version", action="store_true", help="显示版本信息")

    subparsers = parser.add_subparsers(dest="command", help="可用命令")

    # --- init ---
    p_init = subparsers.add_parser("init", help="创建数字身份 + 配方文件")
    p_init.add_argument("--model", "-m", required=True, help="模型名称")
    p_init.add_argument("--author", "-a", default="", help="作者")
    p_init.add_argument("--contact", default="", help="联系方式")
    p_init.add_argument("--license-id", default="OCPL-0.4", help="许可证 ID")
    p_init.add_argument("--output", "-o", default=None, help="输出文件路径")
    p_init.add_argument("--keys-dir", default=None, help="发布者 RSA 密钥持久化目录（private 留本地/public 入配方）")

    # --- detect ---
    p_detect = subparsers.add_parser("detect", help="检测文本水印")
    p_detect.add_argument("--text", "-t", default=None, help="待检测文本")
    p_detect.add_argument("--file", "-f", default=None, help="从文件读取文本 (- 表示 stdin)")
    p_detect.add_argument("--identity", "-i", default=None, help="身份文件 (单种子检测)")
    p_detect.add_argument("--lineage", "-l", default=None, help="血统链文件 (联合检测)")
    p_detect.add_argument("--vocab-size", type=int, default=32000, help="词表大小 (默认 32000)")
    p_detect.add_argument("--seed", type=int, default=None, help="手动指定种子")
    p_detect.add_argument("--output-format", choices=["text", "json"], default="text", help="输出格式")

    # --- publish ---
    p_pub = subparsers.add_parser("publish", help="完整发布流程")
    p_pub.add_argument("--model", "-m", required=True, help="模型名称")
    p_pub.add_argument("--prompts", "-p", nargs="*", default=None, help="生成 prompt 列表")
    p_pub.add_argument("--prompt-file", default=None, help="从文件读取 prompts")
    p_pub.add_argument("--upstream", "-u", default=None, help="上游血统链文件")
    p_pub.add_argument("--record-id", default=None, help="本次发布的记录 ID")
    p_pub.add_argument("--parent-id", default=None, help="父模型 ID")
    p_pub.add_argument("--output", "-o", default=None, help="输出配方文件路径")
    p_pub.add_argument("--no-confirm", action="store_true", help="跳过交互确认")
    p_pub.add_argument("--vocab-size", type=int, default=32000, help="词表大小")

    # --- robustness ---
    p_rob = subparsers.add_parser("robustness", help="鲁棒性自检")
    p_rob.add_argument("--text", "-t", default=None, help="待检测文本")
    p_rob.add_argument("--file", "-f", default=None, help="从文件读取文本")
    p_rob.add_argument("--identity", "-i", default=None, help="身份文件")
    p_rob.add_argument("--lineage", "-l", default=None, help="血统链文件")
    p_rob.add_argument("--seed", type=int, default=None, help="水印种子")
    p_rob.add_argument("--label", default="", help="模型标签")
    p_rob.add_argument("--attack-seed", type=int, default=42, help="攻击随机种子")
    p_rob.add_argument("--threshold-z", type=float, default=1.96, help="z-score 阈值")
    p_rob.add_argument("--vocab-size", type=int, default=32000, help="词表大小")
    p_rob.add_argument("--output-format", choices=["text", "json"], default="text")

    # --- doctor ---
    subparsers.add_parser("doctor", help="环境诊断")
    p_dev = subparsers.add_parser("derive", help="OCPL 传染网关原子（项目级接入）")
    p_dev.add_argument("action", choices=["gate", "stamp", "un-stamp", "audit", "lineage", "hook"], help="动作")
    p_dev.add_argument("repo", nargs="?", default=".", help="目标仓库（默认当前目录）")
    p_dev.add_argument("-n", "--name", default=None, help="项目/仓库名（gate 用）")
    p_dev.add_argument("-a", "--author", default=None, help="人类作者（gate/stamp 用）")
    p_dev.add_argument("-ai", default=None, help="AI 协作链（gate/stamp 用）")
    p_dev.add_argument("-u", "--upstream", default=None, help="上游 identity_chain.json（血统继承）")
    p_dev.add_argument("-y", "--yes", action="store_true", help="跳过 consent 确认（gate 用）")

    args = parser.parse_args()

    # --version 特殊处理
    if args.version:
        return cmd_version(args)

    if not args.command:
        parser.print_help()
        return 0

    dispatch = {
        "init": cmd_init,
        "detect": cmd_detect,
        "publish": cmd_publish,
        "robustness": cmd_robustness,
        "doctor": cmd_doctor,
        "derive": cmd_derive,
    }

    handler = dispatch.get(args.command)
    if handler:
        return handler(args)
    else:
        print(f"未知命令: {args.command}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
