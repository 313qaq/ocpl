# ocpl 范式化组合架构 v3（derive 网关原子设计稿）

> 作者意图（2026-09-08）：利用时空技能**热插拔**机制，使衍生自动化原子成为**必须使用的入口**，
> 由该原子**触发源码生态的全部传染/溯源/血统机能**——原子是编排器，不是再造轮子。

## 〇、架构一句话

**ocpl 本体能力 = 一组可插拔服务（identity/lineage/watermark/…）；derive = 唯一的网关原子（组合器），
接入任何 OCPL 项目必须经它；它在生命周期内按序"触发"而非"重造"各服务的全部机能。**

```
                 ┌─────────────────────────────────────────┐
  使用 OCPL 项目  │   derive-atom（网关/组合器，热插拔）        │
   ─────────────▶ │   on_activate ── 依赖满足检查 → 编排触发链  │────▶ identity-service
                 │   （必须入口：项目无 derive 状态即视为      │────▶ lineage-service
                 │     未合规接入，detect 拦截提示）           │────▶ watermark-service(L2)
                 │   持续：git hooks → 原子自动再触发          │────▶ audit-service
                 └─────────────────────────────────────────┘        （本体 src/ 各模块）
```

## 一、服务面划分（本体现有能力 → 可插拔服务契约）

| 服务 id | provides（接口） | 实现位置 | 可替换性 |
|---|---|---|---|
| `ocpl/identity` | create / verify / keypair（发布者身份+seed 派生） | src/identity.py | RSA vs 纯哈希实现可换 |
| `ocpl/lineage` | add/get/get_chain/get_ancestors/merge/to_file（血统） | src/lineage/__init__.py | 存储后端可换 |
| `ocpl/watermark` | inject/detect/multi_detect/robustness（L2 文本流） | src/l2_output、multi_detect、robustness | 算法可换（KGW→其他） |
| `ocpl/audit` | 合规校验（标注覆盖/许可/**文件哈希对照**——代码溯源走此契约） | derive 侧薄壳 | 规则可插拔 |
| `ocpl/watermark` | **仅 AI 生成文本流**（L2 注入/检测）——代码文件不适用；只在 ocpl 化生成文档时被触发 | src/l2_output 等 | 不进 derive 代码路径默认依赖 |
| `ocpl/pipeline` | 发布编排（setup/consent） | src/pipeline.py | 面向文本生成流；derive 不重造 |

**范式要点**：derive 原子只依赖这些服务的**接口**（depends 声明），不依赖实现 → 服务可热插拔（换 identity 实现、换 watermark 算法，derive 与其余服务不动）。

## 二、derive-atom 契约（原子规格）

```
MANIFEST {
  id: ocpl/derive,
  provides: [ "gate:project-ocpl-compliance" ],   // 网关：项目合规接入唯一入口
  depends: [ identity, lineage, watermark(audit 用), git, file:repo ],
  side_effects: [ {file: 源文件头, inv: un-stamp(git 基座)}, {file: .git/hooks, inv: unhook} ],
}
生命周期：
  on_activate(repo)  = 依赖检查 → detect（识别上游 OCPL 状态）
                        → 若无 derive 合规状态 → 拦截提示（"必须经 derive 接入"）
                        → identity-service 登记（或复用上游身份）→ lineage merge(上游库)
                        → consent → stamp（传染触发）→ hook 安装 → audit
  持续事件            = post-commit → lineage 归因 + audit；pre-push → audit 拦截违规
  on_deactivate       = unhook（保留已标文件）
```

**"必须使用"的工程语义**：项目根无 `ocpl.json`（derive 状态）→ detect 判定"未合规接入"并**提示**；是否拦截分发由发布者**显式 opt-in**（"要求经 derive 合规接入"开关，默认关）——框架提示不擅拦（范式边界：拦截他人分发属业务层，需用户意图授权，框架只提示/记录）。

## 三、触发链（原子触发的本体机能——不重造）

| 触发阶段 | 调用的本体服务 | 结果 |
|---|---|---|
| 接入 detect | identity（识别上游身份文件） | 判定上游 OCPL 化状态 |
| 传染 stamp | identity（本仓身份+seed） | 源文件头（作者/AI 链/许可） |
| 血统登记 | lineage（IdentityRecord/merge/get_chain） | 本仓=链节点，上游=祖先，全链可查 |
| 溯源验证 | audit（文件哈希基线对照） | 可验证"此文件是否源自上游"（watermark 仅用于 AI 生成文本内容，不进代码路径） |
| 持续 | hooks → 上述 2-4 自动再触发 | 血统随 commit 自动更新 |

## 四、热插拔机制落地

1. **服务注册表**（ocpl 运行时）：`{服务id: 实现}`——derive 与 cli 都经注册表取服务，不直接 import 具体模块
2. **接口协议**：每服务一个抽象契约（如 identity-service.create(model)→{id,seed}）；换实现=注册表换绑定，调用方零改动（真热插拔）
3. **生命周期框架**：组合器（cli/derive 共用）统一加载/逆序停用/异常隔离

## 五、必须先修的本体契约缺陷（进入实现的第一个工作包）

按服务契约审计发现的脱节（范式公理②违规）：
1. `cli.cmd_init` 调用旧版 create_identity 签名（author/contact/license_id）→ **对齐新 identity 契约**
2. `cli.cmd_init` 打印 `identity.public_key_pem`（新 Identity 无此字段）→ 修打印/或 identity 服务补密钥持久化（由作者定：**密钥持久化意图**）
3. src 内部 `from identity import`（依赖 sys.path hack）→ 改为**经服务注册表/包内相对导入**（依赖可见）
4. identity 新版生成密钥即弃 → 若意图"发布者签名"，密钥对需持久化（private 本地/public 入配方）

## 六、vfw 演示链（用本架构 ocpl 化测试项目）

```
vfw ocpl 包（已 OCPL 化 178 文件）
  → derive.on_activate（v3）：detect → identity 登记（vfw 项目身份+seed）
    → lineage.merge(上游库) → stamp 校验 → hook → audit PASS
  → 血统链：get_chain("vfw") = [上游祖先…, vfw] —— text-watermark publish 可直接消费
```

## 七、实施序

1. P0：修本体契约缺陷（§五 4 项）——先定"密钥持久化意图"
2. P1：服务注册表 + 接口契约（identity/lineage 先落地）
3. P2：derive-atom（生命周期/必须入口/触发链）
4. P3：cli 并入注册表模式 + derive 子命令
5. P4：tests（对齐原版纪律）；vfw 演示链全绿
6. 提交 ocpl → 用其 ocpl 化 vfw
