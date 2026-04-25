"""
OCPL Publishing Pipeline — §1 "发布流程" + §3.5.5 知情同意 + 多代溯源
======================================================================

v2: 集成 lineage (身份库) 和 multi_detect (联合检测) 模块。

编排完整的 OCPL 合规发布流程:

  1. 身份生成/加载
  2. 上游血统合并（★ 新增：从上游配方/身份库合并祖先记录）
  3. L2 水印注入器初始化
  4. ⚠️ 知情同意（显式告知 + 用户确认）
  5. 水印化文本生成
  6. ★ 联合检测自检（遍历所有代际种子，非仅检测本代）
  7. ★ 血统链输出（用于写入配方 / 登记资料库）
"""

import json
import time
from dataclasses import dataclass, field, asdict
from typing import Optional, List, Dict, Any

try:
    from .identity import Identity, create_identity
    from .config import OCPLConfig, get_default_config
    from .lineage import IdentityDatabase, IdentityRecord
    from .multi_detect import MultiGenerationDetector
except ImportError:
    # 兼容：demo 脚本通过 sys.path.insert 加载时使用绝对导入
    from identity import Identity, create_identity
    from config import OCPLConfig, get_default_config
    from lineage import IdentityDatabase, IdentityRecord
    from multi_detect import MultiGenerationDetector


@dataclass
class PublishResult:
    """发布流程的完整结果."""

    identity: dict
    watermark_config: dict
    consent_given: bool = False
    consent_timestamp: Optional[float] = None

    # 生成结果
    prompts: List[str] = field(default_factory=list)
    generated_texts: List[str] = field(default_factory=list)
    generated_token_ids: List[List[int]] = field(default_factory=list)

    # 自检结果（单代检测）
    self_check_results: List[dict] = field(default_factory=list)

    # ★ 联合检测结果（多代溯源）
    joint_detection_results: List[dict] = field(default_factory=list)

    # ★ 血统链
    lineage_db: Optional[dict] = None   # IdentityDatabase.to_dict()

    # ★ 鲁棒性自检报告（完整工程化新增）
    robustness_report: Optional[dict] = None  # RobustnessReport.to_dict()

    # 元数据
    total_time_seconds: float = 0.0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False)


class OCPipeline:
    """
    OCPL 发布流程编排器 (v2 — 支持多代溯源).

    用法::

        # === 基础用法（与 v1 兼容） ===
        pipeline = OCPipeline(config=config)
        result = pipeline.publish(
            model_name="deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B",
            prompts=["写一首关于春天的诗",],
            interactive=True,
        )

        # === 多代溯源模式（v2 新增） ===
        pipeline = OCPipeline(config=config)

        # 加载上游身份库
        upstream_db = IdentityDatabase.from_file("upstream_recipe/identity.json")
        pipeline.set_upstream_lineage(upstream_db)

        result = pipeline.publish_with_lineage(
            model_name="my-derivative-model",
            prompts=["续写以下内容..."],
            record_id="MyDerivative-v0.1",
            parent_id="UpstreamModel-v1.0",
            interactive=True,
        )
    """

    def __init__(self, config: Optional[OCPLConfig] = None):
        self.config = config or get_default_config()
        self._identity: Optional[Identity] = None
        self._model_with_watermark = None

        # ★ 新增：血统链管理
        self._lineage_db = IdentityDatabase()
        self._joint_detector: Optional[MultiGenerationDetector] = None

    # ------------------------------------------------------------------
    # Step 1: Identity
    # ------------------------------------------------------------------

    def setup_identity(
        self,
        model_name: str,
        existing_identity: Optional[Identity] = None,
        publisher_key_pem: Optional[str] = None,
    ) -> Identity:
        """初始化或加载身份."""
        if existing_identity:
            self._identity = existing_identity
            print(f"[OCPL Step 1] Loaded identity: {existing_identity.id_short}")
        else:
            self._identity = create_identity(
                model_name=model_name,
                publisher_public_key_pem=publisher_key_pem,
            )
            print(f"[OCPL Step 1] Created new identity: {self._identity.id_short}")
            print(f"           Full ID: {self._identity.id_hex}")

        return self._identity

    # ------------------------------------------------------------------
    # Step 1.5: 上游血统合并（★ v2 新增）
    # ------------------------------------------------------------------

    def set_upstream_lineage(self, upstream_db: IdentityDatabase) -> int:
        """
        设置上游身份库（在 publish 之前调用）.

        对应 OCPL §3.5.5 发布流程 Step ②：
          解析配方 → 提取上游资源中的各层身份标记

        Args:
            upstream_db: 上游资源的 IdentityDatabase

        Returns:
            合并的记录数
        """
        added = self._lineage_db.merge(upstream_db)
        print(f"[OCPL Step 1.5] Merged {added} upstream identity records")
        print(f"  Total lineage records: {len(self._lineage_db)}")
        return added

    def load_upstream_from_file(self, path: str) -> int:
        """便捷方法：从 JSON 文件加载上游身份库."""
        upstream_db = IdentityDatabase.from_file(path)
        return self.set_upstream_lineage(upstream_db)

    def load_upstream_from_dict(self, seed_map: Dict) -> int:
        """
        便捷方法：从 demo 格式的字典加载上游身份.

        Args:
            seed_map: {id: {seed, vocab, generation, parent, strength, label}}
        """
        try:
            from .lineage import build_identity_db_from_rounds
        except ImportError:
            from lineage import build_identity_db_from_rounds
        round_records = [
            {
                "id": rid,
                "seed": info["seed"],
                "vocab": info["vocab"],
                "generation": info.get("generation", 1),
                "parent": info.get("parent"),
                "label": info.get("label", ""),
                "strength": info.get("strength", 6.0),
            }
            for rid, info in seed_map.items()
        ]
        upstream_db = build_identity_db_from_rounds(round_records)
        return self.set_upstream_lineage(upstream_db)

    # ------------------------------------------------------------------
    # Step 2: L2 Injection Setup
    # ------------------------------------------------------------------

    def setup_model(self, device: str = "auto") -> object:
        """加载模型并绑定水印."""
        if not self._identity:
            raise RuntimeError("Call setup_identity() first.")

        try:
            from .l2_output.inject import ModelWithWatermark
        except ImportError:
            from l2_output.inject import ModelWithWatermark

        self._model_with_watermark = ModelWithWatermark.load(
            model_name=self.config.model.name,
            identity=self._identity,
            config=self.config,
            device=device,
            cache_dir=self.config.model_cache_dir,
        )
        return self._model_with_watermark

    # ------------------------------------------------------------------
    # Step 3: Informed Consent (§3.5.5)
    # ------------------------------------------------------------------

    def request_consent(self, interactive: bool = True) -> bool:
        """请求用户知情同意 (OCPL §3.5.5)."""
        if not self._model_with_watermark:
            raise RuntimeError("Call setup_model() first.")

        consent_text = self._model_with_watermark.injector.get_informed_consent_text()

        # ★ 增加上游血统信息
        if len(self._lineage_db) > 0:
            consent_text += (
                "\n\n"
                f"⚠ 上游身份标记：本次发布将继承 {len(self._lineage_db)} 条上游身份记录，"
                "这些标记将在您的衍生品中持续存在。\n"
            )

        print("\n" + "=" * 60)
        print(consent_text)
        print("=" * 60 + "\n")

        if not interactive or not self.config.require_consent:
            print("[OCPL Step 3] Auto-consented (non-interactive mode)")
            return True

        try:
            response = input().strip().lower()
            agreed = response in ("y", "yes", "确认", "ok")
        except EOFError:
            print("[OCPL Step 3] Consent acknowledged (no TTY detected)")
            agreed = True

        if agreed:
            print("[OCPL Step 3] ✅ 用户已同意")
        else:
            print("[OCPL Step 4] ❌ 用户拒绝 — 将使用无水印模式")

        return agreed

    # ------------------------------------------------------------------
    # Step 4 & 5 & 6: Generate + Self-Check + Joint Detection (★)
    # ------------------------------------------------------------------

    def generate_and_verify(
        self,
        prompts: List[str],
        max_new_tokens: int = 256,
        record_id: Optional[str] = None,     # ★ 本代记录ID
        **gen_kwargs,
    ) -> PublishResult:
        """
        执行完整生成+检测流程（含联合检测）.
        """
        start_time = time.time()

        result = PublishResult(
            identity=self._identity.to_dict(),
            watermark_config={
                "algorithm": self.config.watermark.algorithm,
                "gamma": self.config.watermark.gamma,
                "delta": self.config.watermark.delta,
                "seeding_scheme": self.config.watermark.seeding_scheme,
            },
        )

        mwm = self._model_with_watermark
        detector = None
        joint_detector = None

        # 初始化联合检测器（如果有血统数据）
        if len(self._lineage_db) > 0:
            joint_detector = MultiGenerationDetector(identity_db=self._lineage_db)

        for i, prompt in enumerate(prompts):
            print(f"\n[OCPL Step 4] Generating text {i+1}/{len(prompts)}...")
            print(f"  Prompt: {prompt[:80]}...")

            # 生成带水印文本
            text = mwm.generate(prompt, max_new_tokens=max_new_tokens, **gen_kwargs)
            result.prompts.append(prompt)
            result.generated_texts.append(text)
            print(f"  Generated ({len(text)} chars): {text[:100]}...")

            # 尝试获取 token_ids（如果可用）
            token_ids = getattr(mwm, 'last_token_ids', None)
            if token_ids is not None:
                result.generated_token_ids.append(token_ids)

            # --- 单代自检 ---
            try:
                from .l2_output import L2Detector
            except ImportError:
                from l2_output import L2Detector
            if detector is None:
                detector = L2Detector(
                    identity=self._identity,
                    config=self.config.watermark,
                    tokenizer=mwm.tokenizer,
                )

            check_result = detector.detect(text)
            result.self_check_results.append(check_result.to_dict())
            print(f"  [Self-Check] {check_result.summary()}")

            # --- ★ 联合检测 ---
            if joint_detector and token_ids:
                joint_result = joint_detector.detect(token_ids)
                result.joint_detection_results.append(joint_result.to_dict())
                print(f"  [Joint-Detect] {joint_result.summary()}")

        result.total_time_seconds = time.time() - start_time

        # ★ 注册本代到血统链
        if record_id and self._identity:
            my_record = IdentityRecord(
                record_id=record_id,
                seed=self._identity.watermark_seed,
                vocab_size=mwm.tokenizer.vocab_size if mwm else 0,
                generation=self._compute_generation(),
                label=f"{record_id} (本代)",
                strength=self.config.watermark.delta,
            )
            self._lineage_db.add_record(my_record)
            result.lineage_db = self._lineage_db.to_dict()
            print(f"\n  [Lineage] Registered: {record_id}")
            print(f"  [Lineage] Full chain:\n{self._lineage_db.summary()}")

        print(f"\n[OCPL] Done. Total time: {result.total_time_seconds:.1f}s")
        return result

    def _compute_generation(self) -> int:
        """根据当前血统链计算本代的 generation 编号."""
        if len(self._lineage_db) == 0:
            return 1
        max_gen = max(r.generation for r in self._lineage_db)
        return max_gen + 1

    # ------------------------------------------------------------------
    # Full Pipeline（v1 兼容）
    # ------------------------------------------------------------------

    def publish(
        self,
        model_name: Optional[str] = None,
        prompts: Optional[List[str]] = None,
        interactive: bool = True,
        identity: Optional[Identity] = None,
        **kwargs,
    ) -> PublishResult:
        """执行完整发布流程（Step 1-6 一站式调用，与 v1 兼容）."""
        model_name = model_name or self.config.model.name

        self.setup_identity(model_name=model_name, existing_identity=identity)
        self.setup_model()
        consented = self.request_consent(interactive=interactive)
        result = PublishResult(
            identity=self._identity.to_dict(),
            watermark_config={
                "algorithm": self.config.watermark.algorithm,
                "gamma": self.config.watermark.gamma,
                "delta": self.config.watermark.delta,
            },
            consent_given=consented,
            consent_timestamp=time.time() if consented else None,
        )

        if consented and prompts:
            gen_result = self.generate_and_verify(prompts=prompts, **kwargs)
            result.generated_texts = gen_result.generated_texts
            result.self_check_results = gen_result.self_check_results
            result.joint_detection_results = gen_result.joint_detection_results
            result.lineage_db = gen_result.lineage_db
            result.prompts = gen_result.prompts
            result.total_time_seconds = gen_result.total_time_seconds

        return result

    # ------------------------------------------------------------------
    # Full Pipeline with Lineage（★ v2 新增）
    # ------------------------------------------------------------------

    def publish_with_lineage(
        self,
        model_name: str,
        prompts: List[str],
        record_id: str,
        parent_id: Optional[str] = None,
        upstream_path: Optional[str] = None,
        upstream_seed_map: Optional[Dict] = None,
        interactive: bool = True,
        identity: Optional[Identity] = None,
        **kwargs,
    ) -> PublishResult:
        """
        完整的多代溯源发布流程.

        这是 v2 的核心入口 —— 在原有 publish() 基础上增加：
          1. 上游血统合并
          2. 联合检测自检
          3. 本代注册到血统链
          4. 输出完整血统 JSON（可写入配方文件）

        Args:
            model_name: 模型名
            prompts: 提示列表
            record_id: 本代资源的唯一标识（如 "Fusion-C-v1"）
            parent_id: 直接父节点的 record_id（可选）
            upstream_path: 上游身份库 JSON 文件路径（可选）
            upstream_seed_map: 备选 —— demo 格式的种子映射字典
            interactive: 是否需要交互确认
            identity: 已有身份（可选）

        Returns:
            PublishResult（含 joint_detection_results 和 lineage_db）
        """
        # Step 0: 合并上游血统
        if upstream_path:
            self.load_upstream_from_file(upstream_path)
        elif upstream_seed_map:
            self.load_upstream_from_dict(upstream_seed_map)

        # Step 1-3: 身份、模型、同意
        self.setup_identity(model_name=model_name, existing_identity=identity)
        self.setup_model()
        consented = self.request_consent(interactive=interactive)

        result = PublishResult(
            identity=self._identity.to_dict(),
            watermark_config={
                "algorithm": self.config.watermark.algorithm,
                "gamma": self.config.watermark.gamma,
                "delta": self.config.watermark.delta,
            },
            consent_given=consented,
            consent_timestamp=time.time() if consented else None,
        )

        # Step 4-6: 生成+检测+联合检测+血统注册
        if consented and prompts:
            gen_result = self.generate_and_verify(
                prompts=prompts, record_id=record_id, **kwargs
            )
            result.generated_texts = gen_result.generated_texts
            result.self_check_results = gen_result.self_check_results
            result.joint_detection_results = gen_result.joint_detection_results
            result.lineage_db = gen_result.lineage_db
            result.prompts = gen_result.prompts
            result.total_time_seconds = gen_result.total_time_seconds

            # 如果指定了 parent_id 但还没设置，更新本代记录
            if parent_id:
                rec = self._lineage_db.get(record_id)
                if rec:
                    rec.parent_id = parent_id
                    result.lineage_db = self._lineage_db.to_dict()

        return result

    # ------------------------------------------------------------------
    # 工具方法
    # ------------------------------------------------------------------

    def get_lineage_db(self) -> IdentityDatabase:
        """获取当前血统库（外部查询用）."""
        return self._lineage_db

    def export_lineage(self, path: str) -> None:
        """导出血统链到 JSON 文件."""
        self._lineage_db.to_file(path)
        print(f"[OCPL] Lineage exported to: {path}")

    # ------------------------------------------------------------------
    # ★ Step 7: 攻击鲁棒性自检（完整工程化新增）
    # ------------------------------------------------------------------

    def run_robustness_self_check(
        self,
        token_ids: List[int],
        model_label: str = "",
        attack_seed: int = 42,
        threshold_z: float = 1.96,
        threshold_survival: float = 0.5,
        vocab_size: Optional[int] = None,
    ) -> "RobustnessReport":
        """
        对生成的文本执行完整的攻击鲁棒性自检.

        流程：
          1. 用单种子检测器对原始+攻击后文本逐一检测
          2. 用联合检测器（含所有上游种子）重复检测
          3. 计算鲁棒性报告（存活率、最低 z、是否通过）

        Args:
            token_ids: 生成的 token id 序列
            model_label: 模型标签（用于报告）
            attack_seed: 攻击随机种子
            threshold_z: z-score 通过阈值
            threshold_survival: 存活率通过阈值
            vocab_size: 词表大小（用于 topk_replace 攻击，可选）

        Returns:
            RobustnessReport

        用法::

            result = pipeline.publish_with_lineage(...)
            if result.generated_token_ids:
                report = pipeline.run_robustness_self_check(
                    token_ids=result.generated_token_ids[0],
                    model_label="my-model",
                )
                print(report.summary())
                assert report.passed, "鲁棒性未通过！"
        """
        try:
            from .robustness import (
                AttackSuite,
                compute_robustness_report,
                RobustnessReport,
            )
        except ImportError:
            from robustness import (
                AttackSuite,
                compute_robustness_report,
                RobustnessReport,
            )

        my_seed = self._identity.watermark_seed if self._identity else 0
        my_vocab = vocab_size or (self._identity.vocab_size if self._identity else len(set(token_ids)))

        print(f"\n[OCPL Step 7] 鲁棒性自检 — {model_label or 'unknown'}")
        print(f"  种子={my_seed}, 词表={my_vocab}, tokens={len(token_ids)}")

        # --- 单种子检测函数 ---
        def single_detect_fn(attacked_ids: List[int]) -> Dict:
            try:
                from .multi_detect import KGWDetectorCore
            except ImportError:
                from multi_detect import KGWDetectorCore
            core = KGWDetectorCore(seed=my_seed, vocab_size=my_vocab)
            det = core.detect(attacked_ids)
            return det.to_dict()

        # --- 联合检测函数 ---
        def joint_detect_fn(attached_ids: List[int]) -> Dict:
            if not self._joint_detector and len(self._lineage_db) > 0:
                self._joint_detector = MultiGenerationDetector(identity_db=self._lineage_db)

            if self._joint_detector:
                result = self._joint_detector.detect(attached_ids)
                return result.to_dict()
            else:
                # 无血统数据时退化为单种子
                return single_detect_fn(attached_ids)

        suite = AttackSuite()

        # 单种子模式攻击
        print(f"  [单种子] 执行 {len(suite._attacks)} 种攻击...")
        single_results = suite.run_all_attacks(
            token_ids=token_ids,
            detect_fn=single_detect_fn,
            start_prev=0,
            attack_seed=attack_seed,
        )

        # 联合检测模式攻击
        print(f"  [联合检测] 执行 {len(suite._attacks)} 种攻击...")
        joint_results = suite.run_all_attacks(
            token_ids=token_ids,
            detect_fn=joint_detect_fn,
            start_prev=0,
            attack_seed=attack_seed,
        )

        # --- 输出对比 ---
        print(f"\n  {'攻击':14s} {'单种子Z':>8s} {'联合Z':>8s} {'Δ':>6s}")
        print(f"  {'─' * 14} {'─' * 8} {'─' * 8} {'─' * 6}")
        for s, j in zip(single_results, joint_results):
            delta = j["z_score"] - s["z_score"]
            name = j["attack_label"][:12]
            print(f"  {name:14s} {s['z_score']:+8.2f} "
                  f"{j['z_score']:+8.2f} {delta:+6.2f}")

        # --- 报告 ---
        report = compute_robustness_report(
            single_results, joint_results,
            model_label=model_label or f"seed-{my_seed}",
            total_tokens=len(token_ids),
            threshold_z=threshold_z,
            threshold_survival=threshold_survival,
        )

        print(f"\n{report.summary()}")
        return report
