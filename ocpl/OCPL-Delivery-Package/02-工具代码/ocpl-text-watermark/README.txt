# OCPL Text Watermark

> **Open Culture Production License - Text Watermarking Toolkit**
>
> 本项目是 OCPL（开放文化生产许可证）生态的第一个参考实现——为开源文本模型提供**自动化数字身份注入与检测**能力。
>
> 基于 MarkLLM（Apache 2.0）构建 L2 输出级水印，预留 L1 权重级水印接口。
>
> **版本: v0.2.0-full (完整工程化) | 验证: ✅ 6/6 全通过**

## 核心概念

本工具实现了 OCPL v0.4 §3.5 定义的**分层冗余水印架构**：

```
L1 权重型 ────── [预留] 基于模型不变量直接在权重空间嵌入身份标记
L2 输出级 ────── ✅ 已实现  基于 logit 操作在生成文本中嵌入统计性水印
L3 元数据型 ──── [资料库] 结构化血统记录
L4 链式继承型 ── ★ 工程化   IdentityDatabase 血统链自动传递
```

## 快速开始（一键运行）

### 方式一：CLI 命令行（推荐，脱离 AI 可独立使用）

```bash
# 1. 安装
pip install -r requirements.txt          # 完整版（含 PyTorch）
pip install -r requirements-minimal.txt  # 最小版（仅 CLI + 离线检测）

# 或 Windows 一键安装:
install.bat

# 2. 创建身份
python cli.py init --model "MyModel" -o my_identity.json

# 3. 检测文本水印
python cli.py detect -t "待检测文本..." -i my_identity.json

# 4. 联合检测（多代溯源）
python cli.py detect -t "..." -l upstream_chain.json

# 5. 完整发布流程
python cli.py publish -m "MyDerivative" -u upstream.json -p "写一段文本"

# 6. 鲁棒性自检
python cli.py robustness -t "生成的文本..." -i my_identity.json

# 7. 环境诊断
python cli.py doctor
```

### 方式二：Python API

```python
from src.lineage import IdentityDatabase, IdentityRecord
from src.multi_detect import MultiGenerationDetector
from src.pipeline import OCPipeline
from src.robustness import AttackSuite, RobustnessReport

# === 身份库 + 血统链 ===
db = IdentityDatabase.from_file("upstream_identity.json")
db.add_record(IdentityRecord(
    record_id="MyModel-v0.1", seed=87654321,
    vocab_size=32000, generation=2, parent_id="Upstream-v1",
))

# === 联合检测 ===
detector = MultiGenerationDetector(identity_db=db)
result = detector.detect(token_ids)
print(result.summary())  # best_z, combined_z, Δ提升, 匹配身份

# === Pipeline v2 发布流程 ===
pipeline = OCPipeline()
pipeline.load_upstream_from_file("upstream.json")     # 合并上游
result = pipeline.publish_with_lineage(
    model_name="my-derivative", prompts=["..."],
    record_id="Derivative-v1", parent_id="Upstream-v1",
)
report = pipeline.run_robustness_self_check(token_ids=result.generated_token_ids[0])
print(report.summary())  # 鲁棒性报告
```

## 技术选型

| 组件 | 选择 | 理由 |
|------|------|------|
| 载体模型 | DeepSeek-R1-Distill-Qwen-1.5B (MIT) | 最小纯文本模型，fp16 约 3GB |
| L2 水印引擎 | MarkLLM (Apache 2.0) | 17+ 算法统一接口 |
| 默认算法 | KGW (Kirchenbauer ICML 2023) | 经典绿名单方案 |
| 身份编码 | SHA-256(模型名 + 时间戳 + 发布者公钥) | 确定性，不可伪造 |
| 离线模式 | CharBigramModel (纯 Python/Numpy) | 零依赖检测 fallback |

## 项目结构

```
ocpl-text-watermark/
├── cli.py                    # ★ 一键运行入口（init/detect/publish/robustness/doctor）
├── install.bat               # ★ Windows 一键安装脚本
├── requirements.txt          # 完整依赖
├── requirements-minimal.txt  # 最小依赖（无需 PyTorch）
│
├── src/
│   ├── __init__.py           # 版本 0.2.0-full + 便捷导入
│   ├── identity.py           # 身份 ID（SHA-256 + RSA 密钥对）
│   ├── config.py             # 集中配置
│   ├── offline_model.py      # ★ 离线 Bigram LM（零外部依赖）
│   ├── lineage/              # ★ 身份库 + 血统链管理
│   │   └── __init__.py       #   IdentityDatabase / build_identity_db_from_rounds
│   ├── multi_detect/         # ★ 多代联合检测器
│   │   └── __init__.py       #   MultiGenerationDetector / KGWDetectorCore
│   ├── robustness/           # ★ 攻击鲁棒性模块
│   │   └── __init__.py       #   AttackSuite / 3种攻击 / RobustnessReport
│   ├── l2_output/            # L2 输出级水印（MarkLLM）
│   ├── l1_weight/            # L1 权重型（预留）
│   └── pipeline.py           # 发布流程 v2（多代溯源+攻击自检）
│
├── demos/
│   ├── mvp_validation.py      # MVP 验证 (4/4 通过)
│   ├── full_validation.py     # ★ 完整工程化验证 (6/6 通过)
│   ├── ocpl_dewatermark_demo.py  # 原始实验脚本
│   └── OCPL_Experiment_Report.docx
│
└── tests/
```

## 与 OCPL v0.4 的对应关系

| OCPL 条款 | 实现 | 模块 |
|-----------|------|------|
| §1 数字身份 | SHA-256 ID + RSA 密钥 | `src/identity.py` |
| §1 发布流程 | Pipeline v2 多代闭环 | `src/pipeline.py` |
| §3.5.2 分层冗余 | 联合检测 (max-z + weighted-top3) | `src/multi_detect/` |
| §3.5.3 四层架构 | L2 已实现 + L4 血统链 | `src/l2_output/` + `src/lineage/` |
| §3.5.4 举证辅助 | 置信度输出 + 攻击自检报告 | `src/robustness/` |
| §3.5.5 知情同意 | 显式同意 + 上游血统告知 | `cli.py publish` |
| L4 链式继承 | 自动合并/查询/序列化 | `src/lineage/` |

## 验证

### MVP 验证（基础能力）

```bash
python demos/mvp_validation.py    # 4 组测试
```

### 完整工程化验证（全部模块）

```bash
python demos/full_validation.py   # 6 组测试
```

| 组别 | 内容 | 状态 |
|------|------|------|
| A: IdentityDatabase | 构建/查询/祖先后代/序列化/合并 | ✅ |
| B: 联合检测器 | 多代联合检测/单种子对比/空库保护 | ✅ |
| C: 攻击鲁棒性 | AttackSuite/3种攻击执行/报告生成 | ✅ |
| D: 离线 Bigram | KGW离线检测/对抗文本对比 | ✅ |
| E: Pipeline 集成 | 上游合并/血统导出/攻击自检 | ✅ |
| F: CLI 入口 | --version/doctor/init | ✅ |

**当前状态：✅ 6/6 全部通过**

## 许可证

- 本项目代码：**MIT License**
- `src/l2_output/` 核心算法：**MarkLLM** (Apache 2.0, THU-BPM)
- 载体模型：**DeepSeek-R1-Distill-Qwen-1.5B** (MIT, deepseek-ai)
