# OCPL 文本水印开源方案调研报告

> 调研日期：2026-04-24
> 目标：为 OCPL v0.4 的 3.5 分层水印架构寻找可直接复用的开源实现
> 约束：仅收录 **宽松许可证（MIT / Apache 2.0 / BSD）** 的项目，避免版权风险

---

## 一、调研结论速览

| 层级 | 推荐项目 | 许可证 | 成熟度 | 可直接复用程度 |
|------|---------|--------|--------|--------------|
| L2 输出级 | **MarkLLM** (THU-BPM) | Apache 2.0 ⭐ | 极高 | ⭐⭐⭐⭐⭐ 几乎开箱即用 |
| L2 输出级 | **lm-watermarking** (Kirchenbauer) | 未明确标注（学术项目，通常较宽松） | 高 | ⭐⭐⭐⭐ 原始实现，需适配 |
| L1 权重级 | **暂无理想的现成开源方案** | - | - | 需自行实现或基于论文复现 |

### 核心发现

1. **L2 输出级水印**的开源生态非常成熟，MarkLLM 一个项目就集成了 17+ 种算法
2. **L1 权重级水印**在 LLM 领域尚无成熟的、有宽松许可证的开源工具——这是一个**空白点**
3. 最新的权重水印论文 (Invariant-based Robust Weights Watermark, 2025.07) 方法很好（无需重新训练/微调），但**尚未发布代码**

---

## 二、L2 输出级水印：详细评估

### 2.1 MarkLLM（首选推荐）

| 项目属性 | 详情 |
|---------|------|
| **仓库地址** | https://github.com/THU-BPM/MarkLLM （镜像: UnicornSnake/markllm）|
| **维护机构** | 清华大学 BPM 实验室 |
| **发表场合** | EMNLP 2024 Demo |
| **许可证** | **Apache 2.0** ✅ 商业友好，可自由修改分发 |
| **Star 数** | ~943 |
| **语言** | Python 92% + Jupyter 7.2% |

#### 支持的算法（20种）

| 类别 | 算法名 | 来源 | 特点 |
|------|--------|------|------|
| **KGW 家族** | KGW | ICML 2023 | 经典绿名单水印，Kirchenbauer 原始方法 |
| | Unigram | ICLR 2024 | 可证明鲁棒的单 gram 水印 |
| | EWD | ACL 2024 | 基于熵的水印检测 |
| | DiPmark | ICML 2024 | 分布保持水印 |
| | Unbiased Watermark | ICLR 2024 | 无偏水印 |
| | TS Watermark | ICML 2024 | Token 特定水印 |
| | Adaptive Watermark | ICML 2024 | 自适应文本水印 |
| **Christ 家族** | SWEET | ACL 2024 | 代码生成专用水印 |
| | UPV | ICLR 2024 | 不可伪造的公开可验证水印 |
| | SIR / X-SIR | ICLR 2024 / ACL 2024 | 语义不变鲁棒水印 + 跨语言版 |
| | SemStamp / k-SemStamp | NAACL 2024 / ACL 2024 | 语义水印 + 聚类语义版 |
| | PF Watermark | ICLR 2025 | Permute-and-Flip 方法 |
| | MorphMark | ACL 2025 | 灵活自适应水印 |
| **其他** | SynthID-Text | Nature 2024 | Google DeepMind 的方法 |
| | EXP 系列 | - | 基于 Gumbel 噪声 |
| | EXP-Edit / ITS-Edit | TMLR 2024 | 编辑型鲁棒水印 |
| | IE | Arxiv | 低熵水印 |

#### 功能模块

```
├── 统一算法框架（可扩展）
│   └── 所有算法通过统一接口调用，切换只需改配置
├── 可视化模块
│   └── 离散/连续水印可视化，支持自定义颜色和布局
└── 评估模块（12 种评估工具）
    ├── 检测工具（基础成功率 / 动态阈值）
    ├── 鲁棒性测试（6 种攻击模拟）
    │   ├── 词删除、同义词替换、上下文感知替换
    │   ├── GPT 改写、Dipper 改写、随机游走攻击
    └── 质量分析（困惑度、多样性、BLEU、判别器等）
```

#### 依赖要求

- Python ≥ 3.10
- PyTorch
- 通过 `pip install -r requirements.txt` 安装

> ⚠️ EXP-Edit / ITS-Edit 算法需要额外编译 .pyx 文件（Cython）

#### 与 OCPL 的适配路径

**优势：**
- Apache 2.0 许可证 → 可以自由修改并嵌入 OCPL 工具链
- 已有完整的检测 + 鲁棒性测试 → 直接作为 L2 层的基础设施
- 支持 HuggingFace Transformers 集成 → 与主流模型生态兼容
- 可视化模块可用于展示"水印工作原理"→ 对 OCPL 的透明度/知情同意目标有帮助

**需要做的适配工作：**
1. 将身份 ID（OCPL 数字身份）与水印密钥（seeding key）绑定
2. 在 `WatermarkLogitsProcessor` 外层包装一层 `ocpl_id` 接口
3. 将检测结果格式化为 OCPL 资料库可接受的标准化输出
4. 在 demo 中展示完整流程：注入 → 生成 → 检测 → 报告

---

### 2.2 lm-watermarking（Kirchenbauer 官方原始实现）

| 项目属性 | 详情 |
|---------|------|
| **仓库地址** | https://github.com/jwkirchenbauer/lm-watermarking |
| **作者** | John Kirchenbauer et al. (UMD) |
| **对应论文** | "A Watermark for Large Language Models", ICML 2023 |
| **许可证** | 页面未明确标注（学术项目，GitHub 上通常为 MIT 或类似）⚠️ **需确认** |
| **功能** | KGW 算法的官方参考实现 |

#### 核心组件

| 文件 | 功能 |
|------|------|
| `watermark_processor.py` | 最小化实现（轻量） |
| `extended_watermark_processor.py` | 完整功能实现（**推荐使用**）|
| `demo_watermark.py` | Gradio 演示 + 示例代码 |
| `normalizers.py` | 文本规范化处理 |
| `homoglyphs.py` | 同形字攻击处理 |

#### 关键参数

| 参数 | 推荐值 | 含义 |
|------|--------|------|
| `gamma` | 0.25 | 绿名单词汇比例 |
| `delta` | 2.0 | Logit 偏置强度 |
| `h` | 4 | 上下文宽度（前 h 个 token 影响当前 token 的分区）|
| `seeding_scheme` | selfhash | PRF 方案（自哈希）|
| `z_threshold` | 4.0 | 检测阈值 |

#### 使用方式（核心代码片段）

```python
# === 注入（推理时水印化）===
from extended_watermark_processor import WatermarkLogitsProcessor
from transformers import LogitsProcessorList

watermark_processor = WatermarkLogitsProcessor(
    vocab=list(tokenizer.get_vocab().values()),
    gamma=0.25,
    delta=2.0,
    seeding_scheme="selfhash"
)

output_tokens = model.generate(
    **tokenized_input,
    logits_processor=LogitsProcessorList([watermark_processor])
)

# === 检测 ===
from extended_watermark_processor import WatermarkDetector

detector = WatermarkDetector(
    vocab=list(tokenizer.get_vocab().values()),
    gamma=0.25,
    seeding_scheme="selfhash",
    device=model.device,
    z_threshold=4.0,
    ignore_repeated_ngrams=True
)
score_dict = detector.detect(output_text)  # 返回统计分数 + p 值
```

#### 与 MarkLLM 的关系

lm-watermarking 是 KGW 算法的**原始参考实现**。MarkLLM 内部已经包含了 KGW（以及其他16种算法），且接口更统一。因此：
- 如果只需要 KGW 一种算法 → lm-watermarking 更轻量
- 如果需要多算法对比 / 未来可能扩展 → 直接用 MarkLLM

---

## 三、L1 权重级水印：现状与可行路径

### 3.1 为什么没有现成的开源工具？

文本领域的权重水印研究远不如图像领域成熟。主要原因：

1. **LLM 参数量大**——在数十亿到数千亿参数中隐藏信息而不影响性能，技术难度高
2. **白盒验证需求**——权重水印需要在拥有模型权重的情况下才能验证，应用场景受限
3. **研究重心偏向输出级**——社区更关注"识别 AI 生成的文字"，而非"标记模型本身"

### 3.2 有价值的论文参考（均无已发布的开源代码）

| 论文 | 年份 | 核心方法 | 是否需要训练 | 开源代码 | 许可证 |
|------|------|---------|------------|---------|--------|
| **Watermarking LLMs with Weight Quantization** (Li et al.) | EMNLP 2023 | 利用 fp32/int8 双模式量化嵌入水印 | 否 | ❌ 无 | ? |
| **Invariant-based Robust Weights Watermark** (Guo et al.) | arXiv 2025.07 | 基于模型不变量构建线性约束推导水印值 | **否（零训练成本！）** | ❌ 尚未发布 | ? |
| **Emark** (2024) | 2024 | 针对嵌入式 LLM 的鲁棒水印 | 待确认 | ❌ | ? |
| **TIBW: Task-Independent Backdoor Watermarking** | 2025 | 后门触发式权重水印 | 是（微调） | ❌ | ? |
| **Double-I Watermark** (arXiv 2402) | 2024 | 微调阶段注入后门水印 | 是（微调） | ❌ | ? |

### 3.3 最值得关注的方案：Invariant-based Robust Weights Watermark

这篇 2025年7月的论文是目前的最佳候选：

**为什么它适合 OCPL：**

| 维度 | 评价 |
|------|------|
| **零训练成本** | 不需要重新训练或微调，对任意 Transformer 模型直接操作 |
| **白盒模式** | 直接在权重空间操作，符合 OCPL L1 定义 |
| **鲁棒性** | 声称抗微调、量化、剪枝等多种变换 |
| **多用户支持** | 为每个用户生成唯一密钥，天然匹配 OCPL"每个模型唯一身份"的需求 |
| **低计算开销** | 仅需一次前向/数学求解过程 |
| **噪声混淆机制** | 抗共谋攻击（多人联合试图消除水印）|

**问题：代码还没发布。**

### 3.4 OCPL 项目对 L1 的策略建议

考虑到 L1 无现成开源工具的现状，建议分两步：

**短期（v0.1 项目）：先不做 L1，聚焦 L2**

理由：
- MarkLLM 已经提供了非常成熟的 L2 实现
- L2 本身已经可以完成"证明这段文字来自某个带身份的模型"的核心功能
- 先跑通一个端到端 demo，比同时做两层更实际

**中期（v0.2 或后续版本）：基于 Invariant-based 论文自行实现 L1**

理由：
- 该论文的方法不需要训练，工程实现门槛相对低（主要是数学运算）
- 一旦实现，将成为 OCPL 独有的差异化能力（填补了 LLM 权重水印的开源空白）
- 可以做成独立的子模块，与 MarkLLM 的 L2 并列

---

## 四、推荐的第一个项目架构（基于调研结论）

```
ocpl-text-watermark/
│
├── LICENSE                          ← OCPL v0.4（或 Apache 2.0 + OCPL dual-license）
├── README.md                        ← OCPL 配方文档
├── recipe.yaml                      ← 标准化配方
│
├── src/
│   ├── __init__.py
│   ├── identity.py                  ← 身份 ID 管理（生成/验证唯一标识符）
│   │
│   ├── l2_output/                   ← L2 输出级水印（基于 MarkLLM）
│   │   ├── __init__.py
│   │   ├── inject.py                ← 包装 WatermarkLogitsProcessor
│   │   ├── detect.py                ← 包装 WatermarkDetector
│   │   └── config.py                ← 默认参数配置（gamma/delta/h 等）
│   │
│   ├── l1_weight/                   ← L1 权重级水印（预留接口）
│   │   ├── __init__.py
│   │   ├── inject.py                ← TODO: 基于 Invariant-based 论文实现
│   │   └── detect.py                ← TODO:
│   │
│   └── pipeline.py                  ← 发布流程编排（注入→生成→检测→报告）
│
├── tests/
│   ├── test_l2_inject.py            ← L2 注入测试
│   ├── test_l2_detect.py            ← L2 检测测试
│   ├── test_robustness.py           ← 鲁棒性测试（改写/删除/同义词替换）
│   └── test_identity.py             ← 身份唯一性测试
│
└── demos/
    ├── quickstart.ipynb             ← 快速上手：5 分钟体验完整流程
    ├── ocpl_demo.ipynb              ← OCPL 合规演示（含知情同意环节）
    └── robustness_demo.ipynb        ← 鲁棒性对比演示
```

### 技术选型总结

| 决策项 | 选择 | 理由 |
|-------|------|------|
| **载体模型** | GPT-2 Small (124M) 或 Qwen2.5-0.5B | 足够小，消费级显卡可跑，质量足够演示 |
| **L2 引擎** | MarkLLM (Apache 2.0) | 17+ 算法，统一接口，活跃维护 |
| **首选算法** | KGW (Kirchenbauer 2023) | 经典方案，社区认知度高，文档丰富 |
| **备选算法** | SIR (语义不变) / SynthID-Text | 针对更高隐蔽性需求场景 |
| **L1 方案** | 预留接口，后续基于 Guo 2025 论文实现 | 目前无可用开源代码 |
| **身份编码** | SHA-256(模型名 + 时间戳 + 发布者公钥) | 确定性、不可伪造 |
| **配方格式** | YAML（参考 SPDX / Model Card 格式）| 人机可读，易于集成 |

---

## 五、风险提示

1. **lm-watermarking 的许可证尚未确认** —— 在正式集成前必须查看其 GitHub 仓库的 LICENSE 文件。如果是 GPL，则不能直接嵌入 OCPL 工具链（除非 OCPL 自身也采用 GPL 兼容许可）。如果是不明确的"学术许可"，建议联系作者确认。
2. **MarkLLM 的 Apache 2.0 是安全的** —— 但注意其部分依赖库可能有不同许可证（如 Transformers 本身是 Apache 2.0，PyTorch 是 BSD-style，均安全）。
3. **Invariant-based 权重水印论文尚未发布代码** —— 如果选择自行实现，需要注意：复现论文方法不涉及版权问题（算法思想不受版权保护），但不能复制论文中的任何原始代码（如果后续发布了的话）。
4. **SynthID-Text 在 MarkLLM 中有集成，但 Google 的底层专利/商标权需注意** —— 使用其算法实现通常是安全的（MarkLLM 已将其作为 Apache 2.0 重新实现），但在商业部署前应确认。

---

*本调研仅供 OCPL 项目的技术选型参考。最终决策请在确认各项目的具体 LICENSE 文件后做出。*
