<p align="center">
  <h1>📜 OCPL — Open Culture Production License</h1>
  <strong>开放文化生产许可证 v0.4 · 草案提案</strong><br><br>
  <i>一份面向 AI 时代的 Copyleft 协议概念验证 + 可运行的水印工具链原型</i>
</p>

---

<p align="center">
  <strong>⚠️ This is a draft proposal, not legal advice.</strong><br>
  It has not been reviewed by legal professionals.<br>
  Do not use in commercial contexts without consulting a lawyer.<br>
  <a href="#局限性声明">详细说明 →</a>
</p>

---

## 一句话解释

> **代码世界有 GPL（你改了代码，修改也必须开源）。AI 时代的文化生产领域，从来没有这样的东西——OCPL 想填补这个空白。**

OCPL 的核心思路：**不保护独占权，而是要求开放配方**——通过分层水印技术 + 血统追踪链 + 传染性许可条款，让 AI 模型、生成内容、创作配方、数据集之间的衍生关系变得可检测、可追溯、可执行。

这不是一份正式许可证。这是一个**实验性的概念提案**，附带了一套跑通的工程原型，用来证明"这个想法在技术上是可行的"。

## 这个仓库包含什么

```
├── LICENSE                              ← OCPL v0.4 协议文本（草案）
│
├── 00-附录_资料来源与制作说明.txt        ← 完整资料来源 & AI 协作过程披露
├── 00-局限性声明.txt                    ← ★ 先读这个：能力边界 & 已知缺陷
├── 00-入门指南_313风格.txt              ← 零基础上手文档
│
└── OCPL-Delivery-Package/
    ├── 01-协议文档/
    │   ├── Open-Culture-Production-License-v0.4.md     ← 完整协议（Markdown 版）
    │   ├── Open-Culture-Production-License-v0.4.txt    ← 完整协议（纯文本版）
    │   └── _杂物箱_历史版本/                           ← v0.1→v0.3 迭代存档
    │
    ├── 02-工具代码/ocpl-text-watermark/                ← ★ 可运行的水印工具链
    │   ├── cli.py             # CLI 入口（init/detect/publish/robustness）
    │   ├── src/               # 身份系统 / 联合检测器 / 鲁棒性测试
    │   └── demos/             # 验证脚本（6/6 全通过）
    │
    ├── 03-理念介绍/                                   ← 理论背景 & 技术调研
    │   ├── text-watermark-research.md/txt              # KGW 水印算法调研
    │   ├── 对话整理_版权开源与AI知识生产.md/txt         # 核心问题梳理
    │   ├── AI开源计划_313分析.md/txt                   # 313 视角的分析
    │   └── _OCPL理念介绍_完整版.md/txt                 # 完整理念阐述
    │
    └── 04-原型演示/                                    # Web 原型（HTML/JS/CSS）
```

## 快速上手

### 1. 协议：我在解决什么问题？

| 传统方案的盲区 | OCPL 的尝试 |
|---------------|------------|
| 版权管"结果"，不管"过程" | **配方强制公开**——提示词、参数、种子值全部可追溯 |
| CC 允许使用但不要求回馈 | **传染性条款**——衍生品必须以相同许可发布 |
| 无法验证"这是不是从我的模型生成的" | **分层水印**——L2 输出级水印（已实现）+ L1 权重型（预留） |
| 侵权取证依赖人工比对 | **自动检测工具**——z-score 统计检验 + 多代联合检测 |

### 2. 工具链：5 分钟跑通

```bash
# 克隆后进入工具目录
cd OCPL-Delivery-Package/02-工具代码/ocpl-text-watermark

# 安装依赖（最小版，不需要 PyTorch）
pip install -r requirements-minimal.txt

# 创建一个数字身份
python cli.py init --model "MyModel" -o my_identity.json

# 检测一段文本是否来自该身份的模型输出
python cli.py detect -t "待检测的文本..." -i my_identity.json

# 鲁棒性自检（测试抗攻击能力）
python cli.py robustness -t "生成的文本..." -i my_identity.json

# 环境诊断
python cli.py doctor
```

完整教程见 [`00-入门指南_313风格.txt`](00-入门指南_313风格.txt)。

### 3. 验证状态

| 模块 | 测试项 | 状态 |
|------|--------|------|
| IdentityDatabase | 构建/查询/祖先后代/序列化/合并 | ✅ 通过 |
| 联合检测器 | 多代联合检测/单种子对比/空库保护 | ✅ 通过 |
| 攻击鲁棒性 | 同义词替换/回译/裁剪 × 3种攻击 | ✅ 通过 |
| 离线 Bigram 检测 | KGW 离线检测/对抗文本对比 | ✅ 通过 |
| Pipeline 集成 | 上游合并/血统导出/攻击自检 | ✅ 通过 |
| CLI 入口 | version/doctor/init | ✅ 通过 |

**当前状态：6/6 全部通过**（在 DeepSeek-R1-Distill-Qwen-1.5B 上验证）

## 核心架构

```
┌─────────────────────────────────────────────┐
│           OCPL v0.4 协议层                    │
│  §1 数字身份  │  §2 使用规则  │  §4 衍生义务   │
├─────────────────────────────────────────────┤
│           L4 链式继承 (IdentityDatabase)      │
│  自动合并上游血统 · 多代溯源 · 序列化          │
├─────────────────────────────────────────────┤
│  L2 输出水印 (KGW / MarkLLM)                  │
│  绿名单机制 · z-score 检验 · 联合判定          │
├─────────────────────────────────────────────┤
│  L1 权重水印 [预留接口]                       │
└─────────────────────────────────────────────┘
```

## 技术栈

| 组件 | 选择 | 许可证 |
|------|------|--------|
| L2 水印引擎 | MarkLLM (THU-BPM) | Apache 2.0 |
| 默认水印算法 | KGW (Kirchenbauer et al., ICML 2023) | 学术引用 |
| 载体模型 | DeepSeek-R1-Distill-Qwen-1.5B | MIT |
| 本项目代码 | — | **MIT** |

## 从 v0.1 到 v0.4 的迭代

| 版本 | 名称 | 关键变化 |
|------|------|---------|
| v0.1 | AI-Copyleft License | 初稿，基本定义 + 简单条款 |
| v0.2 | AI-Copyleft License | 扩展条款，加入水印构想 |
| v0.3 | Open Culture Production License | 改名，四层水印架构 + 发布流程 |
| **v0.4** | **Open Culture Production License** | **闭源边界 + 版权阻止机制 + 完整工具链** |

历史版本归档在 `01-协议文档/_杂物箱_历史版本/`。

---

## ⚠️ 局限性声明 <a name="局限性声明"></a>

**在提 Issue 或采用之前，请了解以下事实：**

### 🔴 法律效力未经验证
- **没有任何律师 review 过这份协议。**
- 条款的可执行性完全未知。
- 不要在商业环境中直接使用它作为法律工具。
- 它是**讨论素材**，不是法律文书。

### 🔴 检测能力依赖发布者配合
- 当前实现的 KGW 水印检测需要正确的 seed（存储在 recipe.json 中）
- 恶意发布者拒绝提供或篡改 seed → **检测失效**
- L1 权重级水印（不依赖外部 seed）仅预留接口，尚未实现
- "公开的身份认证仓库"目前只是协议里的**设想**，没有实际基础设施

### 🟡 作者是谁
- 因个人兴趣进行哲思、借助 AI 完成的**完全非专业业余者**
- 不是密码学家、不是 ML 工程师、不是律师
- 没有代码评审、没有 CI、没有用户测试反馈
- 所有验证都在单个模型 + 少量样本的受控环境中完成

### 🟡 工程覆盖范围
- ✅ 身份管理 / L2 水印注入&检测 / 血统链 / 鲁棒性测试 / CLI
- ❌ L1 权重级水印 / 身份防篡改 / 认证仓库 / 批量检测 / 多语言支持

完整限制说明见 [`00-局限性声明.txt`](00-局限性声明.txt)。

---

## 未来需要什么

| 缺口 | 需要什么 | 一个人能做吗？ |
|------|---------|--------------|
| 法律 review | IP 律师 | ❌ |
| L1 权重级水印 | ML 算法工程师 + GPU | ❌ |
| 身份防篡改 | 密码学审计 + PKI 设计 | 部分 |
| 社区与采用者 | 推广 + 外部贡献者 | ❌ |
| 认证仓库基础设施 | 服务器 + 运维 + 治理 | ❌ |

**如果你是以上任何一个领域的从业者，并且对这个方向感兴趣——欢迎参与。**

## 如何参与

1. **Fork + 实验** — 把工具链跑起来，在你的模型上试试
2. **读协议 + 吐槽** — 条款哪里不合理？逻辑有没有漏洞？
3. **法律视角** — 如果你是律师/法学生，对协议文本的任何意见都极其宝贵
4. **ML 视角** — KGW 以外的水印方案？L1 权重级水印的可行性？
5. **Issue / PR** — bug 报告、改进建议、文档修正，全部欢迎

## 致谢

- [MarkLLM](https://github.com/THU-BPM/MarkLLM) — LLM 水印算法统一框架
- [KGW 算法](https://arxiv.org/abs/2301.10266) (Kirchenbauer et al., ICML 23) — 绿名单水印方案
- [DeepSeek-R1 系列](https://huggingface.co/deepseek-ai) — 载体模型
- [persona-distiller](https://github.com/liliMozi/junk-drawer) — 入门指南撰写所用的人格蒸馏工具

---

<p align="center">
  <i>"承认局限性的精确程度，决定了一个项目能走多远。"</i><br>
  <sub>OCPL v0.4 · 2026-04-24 · Draft Proposal</sub>
</p>
