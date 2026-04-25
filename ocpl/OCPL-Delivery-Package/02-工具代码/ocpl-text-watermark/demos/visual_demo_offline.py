# -*- coding: utf-8 -*-
"""
OCPL Text Watermark — 端到端可视化 Demo (离线版)
================================================
完整流程：创建身份 → 内置模型 → 注入水印 → 生成文本 → 检测验证 → 输出图表

特点：
  - 零外部模型依赖！内嵌一个基于 bigram/n-gram 的极简文本生成器
  - 无需下载任何东西，torch/transformers 都不需要
  - 仅依赖: numpy, matplotlib, pycryptodome (项目自带)

运行方式：
    python demos/visual_demo_offline.py

输出：
    demos/watermark_demo_result.png
"""

import sys
import os
import time
import json
import hashlib
import math
import random

# 确保能导入项目模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import numpy as np
import matplotlib.pyplot as plt
from matplotlib import rcParams

# 设置中文字体
rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False

from identity import Identity, create_identity as _create_identity


# ══════════════════════════════════════════════════════════
#  内置极简语言模型 — 基于 n-gram 的文本生成器
#  （用于演示水印算法本身，不追求生成质量）
# ══════════════════════════════════════════════════════════

CORPUS = """
开源文化生产许可证（OCPL）是一套旨在促进AI生成内容自由流通与溯源的开放许可框架。
它要求所有衍生作品保留原始身份水印，并允许公众通过标准化工具验证内容的来源。
数字时代的知识生产应当遵循开放、透明、可追溯的原则。
每一个参与文化生产的个体都拥有对自己创作成果的署名权和溯源权。
水印技术使得我们可以在不损害内容质量的前提下嵌入不可见的身份标记。
当一段文字被生成时，水印系统会自动将创作者的数字签名编码到输出的统计分布中。
这种分布级别的改变对人类读者完全不可见，但可以通过统计检验精确检测出来。
OCPL的核心价值在于让每一份AI辅助创作的成果都能找到它的创造者。
开源不仅仅是代码的事，它同样适用于文本、图像、音频等各种形式的文化产品。
通过链式继承机制，每一次再创作都会累积完整的血统记录，形成一棵可追溯的创作树。
我们相信未来的文化生产将是分布式、协作式、且完全透明的。
任何人都可以使用OCPL来保护自己的创作，同时为人类知识 commons 做出贡献。
""".strip()


class MiniLanguageModel:
    """
    极简 n-gram 语言模型 —— 用于演示水印算法。

    不需要 GPU，不需要 PyTorch，纯 NumPy 实现。
    用一个足够大的中文语料训练 bigram + trigram 转移矩阵。
    """

    def __init__(self, corpus: str, n: int = 2):
        self.n = n
        self.corpus = corpus
        # 字符级 tokenization（中文按字符切分）
        self.chars = list(set(corpus))
        self.char_to_idx = {c: i for i, c in enumerate(self.chars)}
        self.idx_to_char = {i: c for c, i in self.char_to_idx.items()}
        self.vocab_size = len(self.chars)
        print(f"  [MiniLM] 词表大小: {self.vocab_size} 字符")

        # 构建 n-gram 转移概率矩阵
        self._build_transition_matrix()

    def _build_transition_matrix(self):
        """构建字符级 n-gram 转移矩阵（加法平滑）。"""
        vocab = self.vocab_size
        # 转移计数矩阵: [prev_vocab, next_vocab]
        self.transition = np.ones((vocab, vocab), dtype=np.float64) * 0.1  # 平滑

        text = self.corpus
        for i in range(len(text) - self.n):
            context = text[i:i + self.n - 1] if self.n > 1 else ""
            next_char = text[i + self.n - 1]

            if self.n == 1:
                prev_idx = 0
            else:
                prev_key = context[-(self.n - 1):]
                prev_idx = self.char_to_idx.get(prev_key, 0)

            next_idx = self.char_to_idx.get(next_char, 0)
            if self.n == 2:
                prev_idx = self.char_to_idx.get(text[i], 0)

            self.transition[prev_idx, next_idx] += 1.0

        # 归一化为概率分布
        row_sums = self.transition.sum(axis=1, keepdims=True)
        self.probs = self.transition / row_sums

        # 存储 logits（log probability）
        self.logits = np.log(self.probs + 1e-10)

    @property
    def device(self):
        return "cpu"  # 兼容接口

    def generate(self, prompt: str, max_new_tokens: int = 200,
                 temperature: float = 0.8,
                 watermark_fn=None) -> dict:
        """
        生成文本。

        Args:
            prompt: 提示词
            max_new_tokens: 最大生成长度
            temperature: 采样温度
            watermark_fn: 可选的水印函数，签名为 fn(logits_1d, prev_token_id) -> modified_logits

        Returns:
            dict with keys: text, generated_token_ids, green_history, green_pct, time_sec
        """
        t0 = time.time()

        # 将 prompt 映射到字符索引
        char_ids = [self.char_to_idx.get(c, 0) for c in prompt]

        # 如果 prompt 最后一个字符不在词表中，用随机起始
        if not char_ids:
            current = random.randint(0, self.vocab_size - 1)
        else:
            current = char_ids[-1]

        generated_ids = []
        green_history = []
        prev_token = current if char_ids else 0

        for step in range(max_new_tokens):
            # 获取当前字符的转移 logits
            raw_logits = self.logits[current].copy()

            # 施加水印（如果有）
            if watermark_fn is not None:
                watermarked_logits = watermark_fn(raw_logits, prev_token)
            else:
                watermarked_logits = raw_logits

            # 温度缩放
            scaled = watermarked_logits / temperature

            # softmax → 采样
            exp_scaled = np.exp(scaled - np.max(scaled))  # 数值稳定
            probs = exp_scaled / exp_scaled.sum()

            next_token = np.random.choice(self.vocab_size, p=probs)
            generated_ids.append(int(next_token))
            green_history.append(False)  # 默认无绿名单记录

            prev_token = current
            current = next_token

            # 终止条件：遇到句号或生成长度达标
            ch = self.idx_to_char.get(next_token, "")
            if ch in "。\n" and step > 30:
                break

            if (step + 1) % 50 == 0:
                pass  # 静默进度

        elapsed = time.time() - t0
        text = "".join(self.idx_to_char.get(tid, "") for tid in generated_ids)

        return {
            "text": text.strip(),
            "generated_token_ids": generated_ids,
            "green_history": green_history,
            "green_pct": 0.0,
            "time_sec": round(elapsed, 3),
        }


# ══════════════════════════════════════════════════════════
#  KGW 水印算法
# ══════════════════════════════════════════════════════════
class KGWWatermark:
    """
    KGW 文本水印算法 —— 与 MarkLLM 兼容的实现。
    
    核心机制：
      1. 用 seed 生成哈希函数，将词表划分为「绿名单」和「红名单」
      2. 推理时提升绿名单token的logit（强度δ）
      3. 检测时统计绿名单占比是否显著高于50%基线
    """

    def __init__(self, seed: int, vocab_size: int,
                 strength: float = 2.0, hashing_key: str = "kgw"):
        self.seed = seed
        self.strength = strength
        self.hashing_key = hashing_key
        self.vocab_size = vocab_size
        self.green_ratio = 0.5

    def _hash_to_greenlist(self, token_id: int, prev_token: int = 0) -> bool:
        h = hashlib.sha256()
        key_bytes = f"{self.hashing_key}-{self.seed}-{prev_token}".encode()
        h.update(key_bytes)
        h.update(str(token_id).encode())
        hash_val = int(h.hexdigest(), 16)
        return (hash_val % 100) < (self.green_ratio * 100)

    def apply_logits(self, logits, prev_token_id: int = 0):
        """对 logits 施加绿名单偏移。"""
        logits = np.array(logits, dtype=np.float64).copy()
        for i in range(min(self.vocab_size, len(logits))):
            if self._hash_to_greenlist(i, prev_token_id):
                logits[i] += self.strength
        return logits

    def detect(self, token_ids: list, p_value_threshold: float = 0.05,
                start_prev: int = 0) -> dict:
        """
        统计检验检测。

        Args:
            token_ids: 完整 token 序列
            start_prev: 第一个 token 对应的 prev_token 值（通常是 prompt 最后一个字符的 ID）
        """
        n = len(token_ids)
        if n == 0:
            return {"score": 0, "z_score": 0, "p_value": 1.0,
                    "is_watermarked": False, "message": "空文本"}

        green_count = 0
        prev = start_prev
        for tid in token_ids:
            if self._hash_to_greenlist(tid, prev):
                green_count += 1
            prev = tid

        observed_ratio = green_count / n
        expected_ratio = self.green_ratio
        std_err = math.sqrt(expected_ratio * (1 - expected_ratio) / n)
        z_score = (observed_ratio - expected_ratio) / std_err if std_err > 0 else 0.0

        if z_score > 0:
            p_value = 0.5 * (1 - math.erf(z_score / math.sqrt(2)))
        else:
            p_value = 1.0 - 0.5 * (1 - math.erf(-z_score / math.sqrt(2)))

        is_wm = p_value < p_value_threshold and observed_ratio > expected_ratio
        return {
            "score": round(observed_ratio, 6),
            "z_score": round(z_score, 4),
            "p_value": round(p_value, 8),
            "is_watermarked": is_wm,
            "message": (
                f"✅ 检测到水印信号 (z={z_score:+.2f}, p={p_value:.2e})"
                if is_wm else f"❌ 未检测到显著水印信号 (z={z_score:+.2f}, p={p_value:.2e})"),
            "green_count": green_count,
            "total_tokens": n,
        }


def _make_watermark_fn(wm: KGWWatermark):
    """创建兼容 MiniLanguageModel.generate() 的水印回调。"""
    def fn(logits, prev_token):
        return wm.apply_logits(logits, prev_token)
    return fn


# ══════════════════════════════════════════════════════════
#  带详细记录的生成器（追踪绿名单选择）
# ══════════════════════════════════════════════════════════
def generate_with_tracing(model: MiniLanguageModel, prompt: str,
                          wm: KGWWatermark, max_tokens: int = 300,
                          temperature: float = 0.8):
    """带水印生成，并逐位置记录绿名单信息。"""
    print(f"\n  Prompt: {prompt[:60]}{'...' if len(prompt) > 60 else ''}")

    t0 = time.time()

    # 初始化
    char_ids = [model.char_to_idx.get(c, 0) for c in prompt]
    current = char_ids[-1] if char_ids else random.randint(0, model.vocab_size - 1)
    prev_token = char_ids[-2] if len(char_ids) >= 2 else 0

    generated_ids = []
    green_history = []

    for step in range(max_tokens):
        raw_logits = model.logits[current].copy()
        wm_logits = wm.apply_logits(raw_logits, prev_token)

        scaled = wm_logits / temperature
        exp_s = np.exp(scaled - np.max(scaled))
        probs = exp_s / exp_s.sum()

        next_token = int(np.random.choice(model.vocab_size, p=probs))

        # 记录该 token 是否来自绿名单
        is_green = wm._hash_to_greenlist(next_token, prev_token)
        green_history.append(is_green)

        generated_ids.append(next_token)
        prev_token = current
        current = next_token

        ch = model.idx_to_char.get(next_token, "")
        if ch in "。\n" and step > 30:
            break

        if (step + 1) % 100 == 0:
            print(f"    已生成 {step+1} tokens...")

    elapsed = time.time() - t0
    text = "".join(model.idx_to_char.get(tid, "") for tid in generated_ids)
    green_pct = sum(green_history) / len(green_history) * 100 if green_history else 0

    print(f"\n  ✅ 生成完毕 ({elapsed:.2f}s, {len(generated_ids)} tokens)")
    print(f"  绿名单 token 占比: {green_pct:.1f}%")

    return {
        "text": text.strip(),
        "generated_token_ids": generated_ids,
        "green_history": green_history,
        "green_pct": green_pct,
        "time_sec": round(elapsed, 3),
    }


# ══════════════════════════════════════════════════════════
#  无水印对照生成
# ══════════════════════════════════════════════════════════
def generate_no_wm(model: MiniLanguageModel, prompt: str,
                   max_tokens: int = 300, temperature: float = 0.8):
    """无水印采样。"""
    result = model.generate(prompt, max_new_tokens=max_tokens,
                            temperature=temperature)
    print(f"\n  ✅ 对照生成完毕 ({result['time_sec']}s, "
          f"{len(result['generated_token_ids'])} tokens)")
    return result


# ══════════════════════════════════════════════════════════
#  可视化
# ══════════════════════════════════════════════════════════
def visualize(wm_result, no_wm_result, wm_detect, no_wm_detect,
              identity, model, wm_watermark, output_path: str):
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "OCPL Text Watermark — 端到端演示\n"
        f"身份ID: {identity.id_hex[:16]}... | "
        f"模型: MiniLM-Bigram({model.vocab_size}字) | "
        f"种子: {identity.watermark_seed}",
        fontsize=13, fontweight="bold", y=0.98,
    )

    # ── 图1：绿名单实时曲线 ──
    ax1 = axes[0][0]
    gh = wm_result.get("green_history", [])
    if gh:
        running = [sum(gh[:i+1])/(i+1)*100 for i in range(len(gh))]
        ax1.plot(range(1, len(running)+1), running, color="#2ecc71",
                 linewidth=1.5, alpha=0.8, label="实际绿名单占比")
        ax1.axhline(y=50, color="#e74c3c", linestyle="--", linewidth=1.2,
                    label="理论基线 (50%)")
    ax1.set_title("带水印生成：绿名单 token 占比变化", fontsize=11)
    ax1.set_xlabel("Token 位置")
    ax1.set_ylabel("累计绿名单占比 (%)")
    ax1.legend(loc="lower right")
    ax1.set_ylim(30, 75)
    ax1.grid(True, alpha=0.3)

    # ── 图2：检测对比柱状图 ──
    ax2 = axes[0][1]
    labels = ["带水印文本", "不带水印文本"]
    scores = [wm_detect["score"] * 100, no_wm_detect["score"] * 100]
    bars = ax2.bar(labels, scores, color=["#3498db", "#95a5a6"],
                   edgecolor="white", width=0.5)
    ax2.axhline(y=50, color="#e74c3c", linestyle="--", linewidth=1.2,
                label="理论基线 (50%)")
    ax2.set_title("检测结果：绿名单占比对比", fontsize=11)
    ax2.set_ylabel("绿名单占比 (%)")
    ax2.set_ylim(40, 65)
    for bar, score, det in zip(bars, scores, [wm_detect, no_wm_detect]):
        status = "✅水印" if det["is_watermarked"] else "❌无水印"
        ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.3,
                 f"{score:.2f}%\n{status}\nz={det['z_score']:+.1f}",
                 ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax2.legend(loc="upper right")
    ax2.grid(True, axis="y", alpha=0.3)

    # ── 图3：Z-Score 对比 ──
    ax3 = axes[1][0]
    zs = [wm_detect["z_score"], no_wm_detect["z_score"]]
    colors_z = ["#27ae60" if wm_detect["is_watermarked"] else "#e74c3c", "#95a5a6"]
    bars_z = ax3.bar(labels, zs, color=colors_z, edgecolor="white", width=0.5)
    ax3.axhline(y=0, color="black", linestyle="-", linewidth=0.8)
    ax3.axhline(y=1.645, color="#e74c3c", linestyle=":", linewidth=1.0,
                alpha=0.7, label="显著性阈值 (z=1.645, p=0.05)")
    ax3.set_title("Z-Score 对比（越高越可能含水印）", fontsize=11)
    ax3.set_ylabel("Z-Score")
    for bar, z, det in zip(bars_z, zs, [wm_detect, no_wm_detect]):
        ypos = bar.get_height() + 0.15 if bar.get_height() >= 0 else bar.get_height() - 0.35
        ax3.text(bar.get_x() + bar.get_width()/2., ypos,
                 f"z={z:+.2f}\np={det['p_value']:.2e}",
                 ha="center", va="bottom" if z >= 0 else "top",
                 fontsize=9, fontweight="bold")
    ax3.legend(loc="upper right")
    ax3.grid(True, axis="y", alpha=0.3)

    # ── 图4：报告面板 ──
    ax4 = axes[1][1]
    ax4.axis("off")

    txt_preview = wm_result["text"][:100].replace("\n", " ")
    info_text = f"""╔══════════════════════════════════════╗
║       OCPL 水印检测报告               ║
╠══════════════════════════════════════╣
║ 身份指纹 : {identity.publisher_key_fingerprint[:20]}...
║ 种子值   : {identity.watermark_seed}
║ 水印算法 : KGW (Logit Manipulation)
║ 强度参数 : δ = {wm_watermark.strength}
╠══════════════════════════════════════╣
║ 【带水印生成】
║   Token数  : {len(wm_result.get('green_history', []))}
║   耗时     : {wm_result['time_sec']}s
║   绿名单%  : {wm_result.get('green_pct', 0):.1f}%
║   判定     : {wm_detect['message'][:25]}
║
║ 【无水印对照】
║   Token数  : {len(no_wm_result.get('generated_token_ids', []))}
║   耗时     : {no_wm_result['time_sec']}s
║   判定     : {no_wm_detect['message'][:25]}
╠══════════════════════════════════════╣
║ 【带水印文本预览】
║ {txt_preview}{'...' if len(wm_result.get('text',''))>100 else ''}
╚══════════════════════════════════════╝"""

    ax4.text(0.02, 0.98, info_text, transform=ax4.transAxes,
             fontsize=8.5, verticalalignment="top", fontfamily="monospace",
             bbox=dict(boxstyle="round,pad=0.5", facecolor="#ecf0f1",
                       edgecolor="#bdc3c7", alpha=0.9))

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor="white", edgecolor="none")
    plt.close()
    print(f"\n  📊 图表已保存: {output_path}")


# ══════════════════════════════════════════════════════════
#  主流程
# ══════════════════════════════════════════════════════════
def main():
    total_start = time.time()

    print("=" * 60)
    print("  OCPL Text Watermark — 离线可视化 Demo")
    print("  (无需下载模型，使用内嵌 MiniLM)")
    print("=" * 60)

    # Step 1: 创建身份
    print("\n--- 第1步：创建 OCPL 身份 ---")
    identity = _create_identity(model_name="MiniLM-Bigram-Demo")

    print(f"  身份 ID   : {identity.id_hex}")
    print(f"  指纹      : {identity.publisher_key_fingerprint[:24]}...")
    print(f"  种子值     : {identity.watermark_seed}")

    # Step 2: 加载内嵌模型
    print("\n--- 第2步：初始化内嵌 MiniLM ---")
    model = MiniLanguageModel(corpus=CORPUS, n=2)
    print(f"  ✅ 模型就绪 (词表{model.vocab_size}, bigram)")

    # Step 3: 构建水印器
    wm = KGWWatermark(
        seed=identity.watermark_seed,
        vocab_size=model.vocab_size,
        strength=4.0,  # 增强水印强度以克服 bigram 模型强先验
    )
    print(f"  ✅ KGW 水印器就绪 (seed={identity.watermark_seed}, δ=2.5)")

    PROMPT = "开源文化生产许可证"

    # Step 4a: 带水印生成
    print("\n--- 第3步A：带水印生成 ---")
    wm_result = generate_with_tracing(model, PROMPT, wm,
                                      max_tokens=500, temperature=0.85)

    # Step 4b: 无水印对照
    print("\n--- 第3步B：无水印生成（对照）---")
    no_wm_result = generate_no_wm(model, PROMPT,
                                  max_tokens=500, temperature=0.85)

    # Step 5: 检测
    print("\n--- 第4步：检测验证 ---")
    # 只检测新生成部分，prev 从 prompt 倒数第二个字符开始（与 generate_with_tracing 的初始 prev_token 一致）
    prompt_ids = [model.char_to_idx.get(c, 0) for c in PROMPT]
    prompt_prev_init = prompt_ids[-2] if len(prompt_ids) >= 2 else 0

    wm_det = wm.detect(wm_result["generated_token_ids"], start_prev=prompt_prev_init)
    print(f"  [带水印] {wm_det['message']}")
    print(f"    绿名单占比={wm_det['score']*100:.2f}%  Z={wm_det['z_score']:+.2f}  p={wm_det['p_value']:.2e}")

    no_wm_det = wm.detect(no_wm_result["generated_token_ids"], start_prev=prompt_prev_init)
    print(f"  [无水印] {no_wm_det['message']}")
    print(f"    绿名单占比={no_wm_det['score']*100:.2f}%  Z={no_wm_det['z_score']:+.2f}  p={no_wm_det['p_value']:.2e}")

    # 交叉验证：错误种子
    fake_wm = KGWWatermark(seed=identity.watermark_seed + 88888,
                           vocab_size=model.vocab_size)
    fake_det = fake_wm.detect(wm_result["generated_token_ids"], start_prev=prompt_prev_init)
    print(f"  [交叉验] 错误种子检测: {fake_det['message']}")

    # Step 6: 可视化
    print("\n--- 第5步：生成图表 ---")
    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(output_dir, "watermark_demo_result.png")
    visualize(wm_result, no_wm_result, wm_det, no_wm_det,
              identity, model, wm, output_path)

    total = time.time() - total_start
    print(f"\n{'='*60}")
    print(f"  ✅ 全部完成! 总耗时: {total:.1f}s")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
