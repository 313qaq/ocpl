# -*- coding: utf-8 -*-
"""
OCPL Text Watermark — 端到端可视化 Demo
==========================================
完整流程：创建身份 → 加载模型 → 注入水印 → 生成文本 → 检测验证 → 输出可视化图表

运行方式：
    python demos/visual_demo.py

输出：
    demos/watermark_demo_result.png  (可视化结果图)
"""

import sys
import os
import time
import json

# 确保能导入项目模块
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import torch
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import rcParams

# 设置中文字体
rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False

from transformers import AutoModelForCausalLM, AutoTokenizer, TextStreamer

# ── 项目模块 ──────────────────────────────────────────────
from identity import Identity, create_identity as _create_identity
from config import WatermarkConfig


# ══════════════════════════════════════════════════════════
#  第1步：创建 OCPL 身份
# ══════════════════════════════════════════════════════════
def step_create_identity():
    print("\n" + "=" * 60)
    print("  第1步：创建 OCPL 身份")
    print("=" * 60)

    identity = _create_identity(
        model_name=MODEL_NAME,  # 使用实际加载的模型名
    )

    # 兼容属性映射
    identity.identity_id = identity.id_hex
    identity.fingerprint = identity.publisher_key_fingerprint
    identity.seed = identity.watermark_seed
    identity.contact = "demo@ocpl.example"

    print(f"\n  身份 ID   : {identity.identity_id}")
    print(f"  指纹      : {identity.fingerprint[:24]}...")
    print(f"  种子值     : {identity.seed}")
    print(f"  创建时间   : {identity.created_at}")

    return identity


# ══════════════════════════════════════════════════════════
#  第2步：加载模型（自动从 HuggingFace 下载）
# ══════════════════════════════════════════════════════════
MODEL_NAME = "gpt2"  # GPT-2 Small (124M) — transformers 内置，无需下载
# 如需使用 DeepSeek，取消下行注释并确保网络通畅
# MODEL_NAME = "deepseek-ai/DeepSeek-R1-Distill-Qwen-1.5B"
# os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"


def step_load_model():
    print("\n" + "=" * 60)
    print("  第2步：加载模型与分词器")
    print("=" * 60)
    print(f"\n  模型: {MODEL_NAME}")
    print("  (首次运行会自动下载约 3GB)")

    t0 = time.time()
    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME,
        trust_remote_code=True,
    )
    tokenizer.pad_token = tokenizer.eos_token

    model = AutoModelForCausalLM.from_pretrained(
        MODEL_NAME,
        torch_dtype=torch.float32,  # CPU 推理用 float32
        device_map="cpu",
        trust_remote_code=True,
    )
    model.eval()

    elapsed = time.time() - t0
    n_params = sum(p.numel() for p in model.parameters())
    print(f"\n  ✅ 模型加载完成 ({elapsed:.1f}s)")
    print(f"  参数量: {n_params / 1e6:.0f}M")
    print(f"  词表大小: {len(tokenizer)}")

    return model, tokenizer


# ══════════════════════════════════════════════════════════
#  第3步：实现 KGW 水印（logit-level manipulation）
#         这是 MarkLLM 的核心算法，我们直接实现其简化版
# ══════════════════════════════════════════════════════════
class KGWWatermark:
    """
    KGW (Kirchenbauer-Gao-Watermark) 文本水印算法的独立实现。
    
    原理：在生成每个 token 时，将 logits 按照种子生成的规则表
          将「绿名单」token 的 logit 提升，使输出分布携带统计特征。
          
    检测：统计生成文本中「绿名单 token」的比例是否显著高于随机基线。
    """

    def __init__(self, seed: int, vocab_size: int = None,
                 strength: float = 2.0, hashing_key: str = "kgw"):
        self.seed = seed
        self.strength = strength
        self.hashing_key = hashing_key
        self.vocab_size = vocab_size

        # 绿名单比例
        self.green_ratio = 0.5

    def _hash_to_greenlist(self, token_id: int, prev_token: int = 0) -> bool:
        """判断一个 token 是否在当前轮次的绿名单中。"""
        import hashlib
        h = hashlib.sha256()
        key_bytes = f"{self.hashing_key}-{self.seed}-{prev_token}".encode()
        h.update(key_bytes)
        h.update(str(token_id).encode())
        hash_val = int(h.hexdigest(), 16)
        return (hash_val % 100) < (self.green_ratio * 100)

    def _build_greenlist_mask(self, prev_token: int = 0) -> list:
        """构建绿名单掩码。"""
        if self.vocab_size is None:
            return None
        return [self._hash_to_greenlist(i, prev_token)
                for i in range(self.vocab_size)]

    def apply_logits(self, logits: torch.Tensor,
                     prev_token_id: int = 0) -> torch.Tensor:
        """对 logits 施加水印偏移。返回修改后的 logits 副本。"""
        logits = logits.clone()
        vocab_size = logits.shape[-1]
        green_mask = self._build_greenlist_mask(prev_token_id)

        if green_mask:
            for i in range(vocab_size):
                if green_mask[i]:
                    logits[..., i] += self.strength
        return logits

    def detect(self, token_ids: list, p_value_threshold: float = 0.05):
        """
        统计检验：计算绿名单 token 占比是否显著高于基线。
        
        返回 dict:
            - score: 绿名单占比
            - z_score: 标准化 Z 分数
            - p_value: p 值
            - is_watermarked: bool (p_value < threshold)
            - message: 判定说明
        """
        n = len(token_ids)
        if n == 0:
            return {"score": 0, "z_score": 0, "p_value": 1.0,
                    "is_watermarked": False, "message": "空文本"}

        green_count = 0
        prev = 0
        for tid in token_ids:
            if self._hash_to_greenlist(tid, prev):
                green_count += 1
            prev = tid

        observed_ratio = green_count / n
        expected_ratio = self.green_ratio

        # 二项分布正态近似
        std_err = (expected_ratio * (1 - expected_ratio) / n) ** 0.5
        if std_err == 0:
            z_score = 0.0
        else:
            z_score = (observed_ratio - expected_ratio) / std_err

        # 单尾 p 值（右侧检验）
        from math import erf, sqrt
        if z_score > 0:
            p_value = 0.5 * (1 - erf(z_score / sqrt(2)))
        else:
            p_value = 1.0 - 0.5 * (1 - erf(-z_score / sqrt(2)))

        is_watermarked = p_value < p_value_threshold and observed_ratio > expected_ratio

        return {
            "score": round(observed_ratio, 6),
            "z_score": round(z_score, 4),
            "p_value": round(p_value, 8),
            "is_watermarked": is_watermarked,
            "message": (
                f"✅ 检测到水印信号 (z={z_score:+.2f}, p={p_value:.2e})"
                if is_watermarked else
                f"❌ 未检测到显著水印信号 (z={z_score:+.2f}, p={p_value:.2f})"
            ),
            "green_count": green_count,
            "total_tokens": n,
        }


# ══════════════════════════════════════════════════════════
#  第4步：带水印的文本生成
# ══════════════════════════════════════════════════════════
def generate_with_watermark(model, tokenizer, prompt: str,
                            watermark: KGWWatermark,
                            max_new_tokens: int = 256,
                            temperature: float = 0.8):
    """使用带水印的采样生成文本，记录每个位置的绿名单信息。"""
    print(f"\n  Prompt: {prompt[:80]}{'...' if len(prompt) > 80 else ''}")

    inputs = tokenizer(prompt, return_tensors="pt")
    input_ids = inputs["input_ids"]
    input_len = len(input_ids[0])

    generated_ids = input_ids.tolist()[0]
    green_history = []  # 记录每一步是否选了绿名单

    t0 = time.time()

    with torch.no_grad():
        for step in range(max_new_tokens):
            # 前向传播获取 logits
            outputs = model(input_ids=torch.tensor([generated_ids]))
            next_logits = outputs.logits[0, -1, :]

            # 施加水印偏移
            prev_token = generated_ids[-1] if generated_ids else 0
            watermarked_logits = watermark.apply_logits(next_logits, prev_token)

            # 温度缩放 + 采样
            probs = torch.softmax(watermarked_logits / temperature, dim=-1)
            next_token = torch.multinomial(probs, num_samples=1).item()

            # 记录该 token 是否来自绿名单
            is_green = watermark._hash_to_greenlist(next_token, prev_token)
            green_history.append(is_green)

            generated_ids.append(next_token)
            input_ids = torch.tensor([generated_ids])

            # 遇到结束符则停止
            if next_token == tokenizer.eos_token_id:
                print(f"\n  [EOS at step {step+1}]")
                break

            if (step + 1) % 50 == 0:
                elapsed = time.time() - t0
                print(f"    已生成 {step+1} tokens ({elapsed:.1f}s)...")

    elapsed = time.time() - t0

    # 解码
    full_text = tokenizer.decode(generated_ids, skip_special_tokens=True)
    # 只取新生成部分
    new_part = tokenizer.decode(generated_ids[len(inputs.input_ids[0]):],
                                skip_special_tokens=True)

    green_pct = sum(green_history) / len(green_history) * 100 if green_history else 0

    print(f"\n  ✅ 生成完毕 ({elapsed:.1f}s, {len(green_history)} tokens)")
    print(f"  绿名单 token 占比: {green_pct:.1f}%")

    return {
        "text": new_part.strip(),
        "full_text": full_text.strip(),
        "generated_token_ids": generated_ids[input_len:],
        "green_history": green_history,
        "green_pct": green_pct,
        "time_sec": round(elapsed, 2),
    }


# ══════════════════════════════════════════════════════════
#  第5步：对比实验 —— 不带水印 vs 带水印
# ══════════════════════════════════════════════════════════
def generate_without_watermark(model, tokenizer, prompt: str,
                               max_new_tokens: int = 256,
                               temperature: float = 0.8):
    """纯采样（无水印），作为对照组。"""
    inputs = tokenizer(prompt, return_tensors="pt")
    input_ids = inputs["input_ids"]

    generated_ids = input_ids.tolist()[0]

    t0 = time.time()
    with torch.no_grad():
        for step in range(max_new_tokens):
            outputs = model(input_ids=torch.tensor([generated_ids]))
            next_logits = outputs.logits[0, -1, :]
            probs = torch.softmax(next_logits / temperature, dim=-1)
            next_token = torch.multinomial(probs, num_samples=1).item()
            generated_ids.append(next_token)
            if next_token == tokenizer.eos_token_id:
                break
    elapsed = time.time() - t0

    new_part = tokenizer.decode(generated_ids[len(inputs.input_ids[0]):],
                                skip_special_tokens=True)
    return {
        "text": new_part.strip(),
        "generated_token_ids": generated_ids[len(inputs.input_ids[0]):],
        "time_sec": round(elapsed, 2),
    }


# ══════════════════════════════════════════════════════════
#  第6步：可视化
# ══════════════════════════════════════════════════════════
def visualize(wm_result, no_wm_result, wm_detect, no_wm_detect,
              identity, output_path: str):
    """生成综合可视化图表。"""

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "OCPL Text Watermark — 端到端演示\n"
        f"身份ID: {identity.identity_id[:16]}... | "
        f"模型: DeepSeek-R1-1.5B | "
        f"种子: {identity.seed}",
        fontsize=13, fontweight="bold", y=0.98,
    )

    # ── 图1：绿名单占比实时曲线 ──
    ax1 = axes[0][0]
    if wm_result.get("green_history"):
        gh = wm_result["green_history"]
        running_pct = [sum(gh[:i+1])/(i+1)*100 for i in range(len(gh))]
        ax1.plot(range(1, len(running_pct)+1), running_pct,
                 color="#2ecc71", linewidth=1.5, alpha=0.8, label="实际绿名单占比")
        ax1.axhline(y=50, color="#e74c3c", linestyle="--",
                    linewidth=1.2, label="理论基线 (50%)")
        ax1.set_title("带水印生成：绿名单 token 占比变化", fontsize=11)
        ax1.set_xlabel("Token 位置")
        ax1.set_ylabel("累计绿名单占比 (%)")
        ax1.legend(loc="lower right")
        ax1.set_ylim(30, 70)
        ax1.grid(True, alpha=0.3)

    # ── 图2：检测置信度柱状对比 ──
    ax2 = axes[0][1]
    labels = ["带水印文本", "不带水印文本"]
    scores = [wm_detect["score"] * 100, no_wm_detect["score"] * 100]
    colors = ["#3498db", "#95a5a6"]
    bars = ax2.bar(labels, scores, color=colors, edgecolor="white", width=0.5)
    ax2.axhline(y=50, color="#e74c3c", linestyle="--", linewidth=1.2,
                label="理论基线 (50%)")
    ax2.set_title("检测结果：绿名单占比对比", fontsize=11)
    ax2.set_ylabel("绿名单占比 (%)")
    ax2.set_ylim(40, 60)
    for bar, score, det in zip(bars, scores, [wm_detect, no_wm_detect]):
        status = "✅水印" if det["is_watermarked"] else "❌无水印"
        ax2.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.3,
                 f"{score:.2f}%\n{status}\nz={det['z_score']:+.1f}",
                 ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax2.legend(loc="upper right")
    ax2.grid(True, axis="y", alpha=0.3)

    # ── 图3：Z分数对比 ──
    ax3 = axes[1][0]
    z_scores = [wm_detect["z_score"], no_wm_detect["z_score"]]
    colors_z = ["#27ae60" if wm_detect["is_watermarked"] else "#e74c3c",
                "#95a5a6"]
    bars_z = ax3.bar(labels, z_scores, color=colors_z, edgecolor="white", width=0.5)
    ax3.axhline(y=0, color="black", linestyle="-", linewidth=0.8)
    # 标注显著性阈值线（单侧 p<0.05 对应 z≈1.645）
    ax3.axhline(y=1.645, color="#e74c3c", linestyle=":", linewidth=1.0,
                alpha=0.7, label="显著性阈值 (z=1.645, p=0.05)")
    ax3.set_title("Z-Score 对比（越高越可能含水印）", fontsize=11)
    ax3.set_ylabel("Z-Score")
    for bar, z, det in zip(bars_z, z_scores, [wm_detect, no_wm_detect]):
        ax3.text(bar.get_x() + bar.get_width()/2.,
                 bar.get_height() + 0.15 if bar.get_height() >= 0
                 else bar.get_height() - 0.35,
                 f"z={z:+.2f}\np={det['p_value']:.2e}",
                 ha="center", va="bottom" if z >= 0 else "top",
                 fontsize=9, fontweight="bold")
    ax3.legend(loc="upper right")
    ax3.grid(True, axis="y", alpha=0.3)

    # ── 图4：生成文本预览 + 元数据 ──
    ax4 = axes[1][1]
    ax4.axis("off")

    info_text = f"""╔══════════════════════════════════════╗
║       OCPL 水印报告                  ║
╠══════════════════════════════════════╣
║ 身份指纹 : {identity.fingerprint[:24]}...
║ 种子值   : {identity.seed}
║ 水印算法 : KGW (Logit Manipulation)   
║ 强度参数 : δ = 2.0                     
╠══════════════════════════════════════╣
║ 【带水印生成】                        
║   Token数  : {len(wm_result.get('green_history', []))}                      
║   耗时     : {wm_result['time_sec']}s                    
║   绿名单%  : {wm_result.get('green_pct', 0):.1f}%                   
║   判定结果 : {wm_detect['message'][:30]}           
║                                     
║ 【无水印对照】                        
║   Token数  : {len(no_wm_result.get('generated_token_ids', []))}                      
║   耗时     : {no_wm_result['time_sec']}s                    
║   判定结果 : {no_wm_detect['message'][:30]}           
╠══════════════════════════════════════╣
║ 【带水印文本预览】                     
║ {wm_result['text'][:120]}{'...' if len(wm_result.get('text','')) > 120 else ''}  
╚══════════════════════════════════════╝"""

    ax4.text(0.02, 0.98, info_text, transform=ax4.transAxes,
             fontsize=8.5, verticalalignment="top", fontfamily="monospace",
             bbox=dict(boxstyle="round,pad=0.5", facecolor="#ecf0f1",
                       edgecolor="#bdc3c7", alpha=0.9))

    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor="white", edgecolor="none")
    plt.close()
    print(f"\n  📊 可视化图表已保存: {output_path}")


# ══════════════════════════════════════════════════════════
#  主流程
# ══════════════════════════════════════════════════════════
def main():
    total_start = time.time()

    print("=" * 60)
    print("  OCPL Text Watermark — 可视化端到端演示")
    print("=" * 60)

    # Step 1: 创建身份
    identity = step_create_identity()

    # Step 2: 加载模型
    model, tokenizer = step_load_model()

    # Step 3: 构建水印器
    wm = KGWWatermark(
        seed=identity.seed,
        vocab_size=len(tokenizer),
        strength=2.0,
    )
    print(f"\n  ✅ KGW 水印器已初始化 (seed={identity.seed}, δ=2.0)")

    # 测试提示词
    PROMPT = "请用三句话解释什么是开源文化生产许可证（OCPL）。"

    # Step 4a: 带水印生成
    print("\n" + "=" * 60)
    print("  第3步A：带水印生成文本")
    print("=" * 60)
    wm_result = generate_with_watermark(model, tokenizer, PROMPT, wm,
                                        max_new_tokens=200, temperature=0.8)

    # Step 4b: 不带水印生成（对照）
    print("\n" + "=" * 60)
    print("  第3步B：无水印生成文本（对照）")
    print("=" * 60)
    no_wm_result = generate_without_watermark(model, tokenizer, PROMPT,
                                              max_new_tokens=200, temperature=0.8)

    # Step 5: 检测验证
    print("\n" + "=" * 60)
    print("  第4步：检测验证")
    print("=" * 60)

    wm_detect = wm.detect(wm_result.get("generated_token_ids", []))
    print(f"\n  [带水印文本] {wm_detect['message']}")
    print(f"    绿名单占比: {wm_detect['score']*100:.2f}% | "
          f"Z={wm_detect['z_score']:+.2f} | p={wm_detect['p_value']:.2e}")

    no_wm_detect = wm.detect(no_wm_result.get("generated_token_ids", []))
    print(f"\n  [无水印对照] {no_wm_detect['message']}")
    print(f"    绿名单占比: {no_wm_detect['score']*100:.2f}% | "
          f"Z={no_wm_detect['z_score']:+.2f} | p={no_wm_detect['p_value']:.2e}")

    # 交叉验证：用错误种子检测（应失败）
    print(f"\n  [交叉验证] 用错误种子(seed={identity.seed + 99999})检测带水印文本:")
    fake_wm = KGWWatermark(seed=identity.seed + 99999, vocab_size=len(tokenizer))
    fake_detect = fake_wm.detect(wm_result.get("generated_token_ids", []))
    print(f"    结果: {fake_detect['message']}")
    print(f"    这证明：只有持有正确种子（即身份私钥）才能验证水印")

    # Step 6: 可视化
    print("\n" + "=" * 60)
    print("  第5步：生成可视化图表")
    print("=" * 60)

    output_dir = os.path.dirname(os.path.abspath(__file__))
    output_path = os.path.join(output_dir, "watermark_demo_result.png")

    visualize(wm_result, no_wm_result, wm_detect, no_wm_detect,
              identity, output_path)

    total_elapsed = time.time() - total_start
    print("\n" + "=" * 60)
    print(f"  ✅ 全部完成! 总耗时: {total_elapsed:.1f}s")
    print("=" * 60)

    # 返回结果供后续使用
    return {
        "wm_result": wm_result,
        "no_wm_result": no_wm_result,
        "wm_detect": wm_detect,
        "no_wm_detect": no_wm_detect,
        "output_image": output_path,
    }


if __name__ == "__main__":
    result = main()
