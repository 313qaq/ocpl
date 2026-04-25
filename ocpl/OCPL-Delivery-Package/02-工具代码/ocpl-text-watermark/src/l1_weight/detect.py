"""
L1 Weight Detector — 预留实现文件
====================================

白盒检测：对比嫌疑模型与原始模型的权重不变量差异，
判断嫌疑模型是否从原始模型衍生。

### 检测流程

1. 提取原始模型的不变量向量 V_orig
2. 提取嫌疑模型的不变量向量 V_suspect
3. 计算 delta = V_suspect - V_orig
4. 用身份 ID 重建期望的水印模式 W_expected
5. 计算相关性: corr(delta, W_expected)
6. 如果 corr > threshold → 判定匹配

### 输出

- 匹配置信度 (0-1)
- 哪些层/哪些维度贡献了最大信号
- 是否可能被部分移除（如经过裁剪/量化）
"""

# TODO: 待实现
raise NotImplementedError("L1 Weight Detector — 见 detect.py 文件头部注释")
