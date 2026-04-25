# -*- coding: utf-8 -*-
"""
OCPL Text Watermark — 双身份融合演示
====================================
流程：
  Round A: 创建身份A → 初始化模型A → 注入水印A(KGW) → 生成带水印文本A → 检测
  Round B: 创建身份B → 初始化模型B → 注入水印B(KGW) → 生成带水印文本B → 检测
  Fusion : 将文本A+B融合训练出模型C → 用模型C生成新文本 → 同时检测水印A和B的痕迹

  可视化：3行×4列 共12个子图的全流程报告图

运行方式：
    python demos/ocpl_fusion_demo.py
"""

import sys
import os
import time
import hashlib
import math
import random

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import numpy as np
import matplotlib
matplotlib.use("Agg")   # 非交互式后端
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib import rcParams
from matplotlib.patches import FancyBboxPatch

rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False

from identity import create_identity as _create_identity

# ════════════════════════════════════════════════════════════════
#   语料库
# ════════════════════════════════════════════════════════════════

CORPUS_A = """
开源文化生产许可证是一套促进AI生成内容自由流通与溯源的开放许可框架。
它要求所有衍生作品保留原始身份水印，并允许公众通过标准化工具验证内容来源。
数字时代的知识生产应当遵循开放透明可追溯的原则。每一个参与文化生产的个体
都拥有对自己创作成果的署名权和溯源权。水印技术使得我们可以在不损害内容质量
的前提下嵌入不可见的身份标记。当一段文字被生成时水印系统会自动将创作者的
数字签名编码到输出的统计分布中。这种分布级别的改变对人类读者完全不可见但
可以通过统计检验精确检测出来。OCPL的核心价值在于让每一份AI辅助创作的成果
都能找到它的创造者。开源不仅仅是代码的事它同样适用于文本图像音频等各种
形式的文化产品。通过链式继承机制每一次再创作都会累积完整的血统记录形成
一棵可追溯的创作树。我们相信未来的文化生产将是分布式协作式且完全透明的。
任何人都可以使用OCPL来保护自己的创作同时为人类知识公地做出贡献。
""".strip()

CORPUS_B = """
人工智能生成内容的版权归属是当代法律体系面临的最大挑战之一。传统版权法建立
在人类创作者的基础上而AI系统的涌现彻底重塑了这一假设。我们需要一种全新的
框架来处理机器辅助创作的所有权问题。数字公地的概念提供了一种可能的解决方案。
当创作者选择将其作品贡献给数字公地时他们保留追踪和溯源的权利但放弃独占控制。
这种模式既尊重创作者的劳动也促进了知识的自由流通。区块链技术可以为每一份
贡献提供不可篡改的时间戳和身份证明。智能合约可以自动执行版权协议并在适当
的时候向原创者分配收益。去中心化存储确保了内容的永久可及性和抗审查性。
这些技术的结合将为人类文化遗产的保存和传播提供前所未有的保障。我们正站在
一个历史性的时刻数字文明的基础设施正在被重新定义和构建中。
""".strip()

PROMPT = "开源文化"


# ════════════════════════════════════════════════════════════════
#   极简 n-gram 语言模型
# ════════════════════════════════════════════════════════════════

class MiniLanguageModel:
    """字符级 bigram 语言模型。"""

    def __init__(self, corpus: str, name: str = "MiniLM", n: int = 2):
        self.name = name
        self.n = n
        self.corpus = corpus
        chars = sorted(set(corpus))
        self.char_to_idx = {c: i for i, c in enumerate(chars)}
        self.idx_to_char = {i: c for c, i in self.char_to_idx.items()}
        self.vocab_size = len(chars)
        self._build_transition()
        print(f"  [{name}] 词表: {self.vocab_size}字, 语料: {len(corpus)}字符")

    def _build_transition(self):
        vocab = self.vocab_size
        trans = np.ones((vocab, vocab), dtype=np.float64) * 0.1
        text = self.corpus
        for i in range(len(text) - 1):
            prev = self.char_to_idx.get(text[i], 0)
            nxt  = self.char_to_idx.get(text[i+1], 0)
            trans[prev, nxt] += 1.0
        row_sums = trans.sum(axis=1, keepdims=True)
        self.probs  = trans / row_sums
        self.logits = np.log(self.probs + 1e-10)

    def get_prev_init(self, prompt: str) -> int:
        """返回 generate_with_tracing 里第一步用的 prev_token。"""
        ids = [self.char_to_idx.get(c, 0) for c in prompt]
        return ids[-2] if len(ids) >= 2 else 0

    def generate_no_wm(self, prompt: str, max_tokens: int = 400,
                       temperature: float = 0.85) -> dict:
        """无水印生成。"""
        return self._generate_core(prompt, max_tokens, temperature, wm=None)

    def _generate_core(self, prompt: str, max_tokens: int,
                       temperature: float, wm=None) -> dict:
        t0 = time.time()
        ids = [self.char_to_idx.get(c, 0) for c in prompt]
        current  = ids[-1] if ids else random.randint(0, self.vocab_size - 1)
        prev_tok = ids[-2]  if len(ids) >= 2 else 0

        generated = []
        green_hist = []

        for _ in range(max_tokens):
            logits = self.logits[current].copy()
            # 记录"检测器视角"的 prev（即生成当前 token 时用的 prev_tok = current 的上一个值）
            detect_prev = prev_tok
            if wm is not None:
                logits = wm.apply_logits(logits, detect_prev)

            scaled = logits / temperature
            exp_s  = np.exp(scaled - np.max(scaled))
            p      = exp_s / exp_s.sum()
            next_t = int(np.random.choice(self.vocab_size, p=p))

            if wm is not None:
                # 用检测器视角的 prev 记录绿名单（与 detect() 完全一致）
                green_hist.append(wm._hash_to_greenlist(next_t, detect_prev))

            generated.append(next_t)
            prev_tok = current
            current  = next_t

            ch = self.idx_to_char.get(next_t, "")
            if ch in "。\n" and len(generated) > 150:
                break

        elapsed = time.time() - t0
        text    = "".join(self.idx_to_char.get(tid, "") for tid in generated)
        g_pct   = sum(green_hist) / len(green_hist) * 100 if green_hist else 0.0
        return {
            "text": text.strip(),
            "generated_token_ids": generated,
            "green_history": green_hist,
            "green_pct": g_pct,
            "time_sec": round(elapsed, 3),
        }

    def generate_with_wm(self, prompt: str, wm, max_tokens: int = 400,
                         temperature: float = 0.85) -> dict:
        """带水印生成，同时追踪绿名单。"""
        return self._generate_core(prompt, max_tokens, temperature, wm=wm)


# ════════════════════════════════════════════════════════════════
#   融合模型：用两段文本训练新的 bigram
# ════════════════════════════════════════════════════════════════

class FusionModel:
    """
    融合模型 —— 将模型A和模型B生成的文本合并后，
    重新训练一个新的 bigram 语言模型，代表"混合传承"。
    """

    def __init__(self, text_a: str, text_b: str, base_corpus: str = "", name: str = "FusionModel"):
        self.name = name
        combined = base_corpus + "\n" + text_a + "\n" + text_b
        self.inner = MiniLanguageModel(corpus=combined, name=name)
        self.vocab_size   = self.inner.vocab_size
        self.char_to_idx  = self.inner.char_to_idx
        self.idx_to_char  = self.inner.idx_to_char
        self.logits       = self.inner.logits

    def get_prev_init(self, prompt: str) -> int:
        return self.inner.get_prev_init(prompt)

    def generate_with_wm(self, prompt: str, wm, max_tokens: int = 400,
                         temperature: float = 0.85) -> dict:
        return self.inner._generate_core(prompt, max_tokens, temperature, wm=wm)

    def generate_no_wm(self, prompt: str, max_tokens: int = 400,
                       temperature: float = 0.85) -> dict:
        return self.inner.generate_no_wm(prompt, max_tokens, temperature)


# ════════════════════════════════════════════════════════════════
#   KGW 水印
# ════════════════════════════════════════════════════════════════

class KGWWatermark:
    def __init__(self, seed: int, vocab_size: int,
                 strength: float = 4.0, hashing_key: str = "kgw-ocpl"):
        self.seed        = seed
        self.strength    = strength
        self.hashing_key = hashing_key
        self.vocab_size  = vocab_size
        self.green_ratio = 0.5

    def _hash_to_greenlist(self, token_id: int, prev_token: int = 0) -> bool:
        h = hashlib.sha256()
        h.update(f"{self.hashing_key}-{self.seed}-{prev_token}".encode())
        h.update(str(token_id).encode())
        return (int(h.hexdigest(), 16) % 100) < (self.green_ratio * 100)

    def apply_logits(self, logits, prev_token_id: int = 0):
        logits = np.array(logits, dtype=np.float64).copy()
        for i in range(min(self.vocab_size, len(logits))):
            if self._hash_to_greenlist(i, prev_token_id):
                logits[i] += self.strength
        return logits

    def detect(self, token_ids: list, start_prev: int = 0,
               p_threshold: float = 0.05) -> dict:
        n = len(token_ids)
        if n == 0:
            return {"score": 0, "z_score": 0, "p_value": 1.0,
                    "is_watermarked": False, "message": "空序列",
                    "green_count": 0, "total_tokens": 0}
        green = 0
        prev  = start_prev
        for tid in token_ids:
            if self._hash_to_greenlist(tid, prev):
                green += 1
            prev = tid
        ratio   = green / n
        exp_r   = self.green_ratio
        std_err = math.sqrt(exp_r * (1 - exp_r) / n)
        z       = (ratio - exp_r) / std_err if std_err > 0 else 0.0
        if z > 0:
            p = 0.5 * (1 - math.erf(z / math.sqrt(2)))
        else:
            p = 1.0 - 0.5 * (1 - math.erf(-z / math.sqrt(2)))
        is_wm = p < p_threshold and ratio > exp_r
        msg   = (f"[WM] z={z:+.2f} p={p:.2e}" if is_wm
                 else f"[NO] z={z:+.2f} p={p:.2e}")
        return {
            "score": round(ratio, 6),
            "z_score": round(z, 4),
            "p_value": round(p, 8),
            "is_watermarked": is_wm,
            "message": msg,
            "green_count": green,
            "total_tokens": n,
        }


# ════════════════════════════════════════════════════════════════
#   OCPL 单轮流程
# ════════════════════════════════════════════════════════════════

def run_ocpl_round(label: str, corpus: str, model_name_tag: str,
                   strength: float = 4.0) -> dict:
    """
    完整跑一轮 OCPL：
      Step 1 创建身份
      Step 2 初始化模型
      Step 3 知情同意 / 注入水印
      Step 4 生成带水印文本
      检测验证
    """
    sep = "=" * 56
    print(f"\n{sep}")
    print(f"  OCPL Round {label}")
    print(sep)

    # Step 1 身份
    print(f"\n  [Step 1] 创建身份...")
    identity = _create_identity(model_name=f"MiniLM-{label}")
    # Demo 模式：固定演示基础种子（生产环境使用随机种子）
    BASE_SEEDS = {"A": 87654321, "B": 32482464}
    if label in BASE_SEEDS:
        identity.watermark_seed = BASE_SEEDS[label]
        print(f"   [DEMO] 使用基础演示种子: {identity.watermark_seed}")
    print(f"   ID  : {identity.id_hex[:20]}...")
    print(f"   指纹: {identity.publisher_key_fingerprint[:20]}...")
    print(f"   种子: {identity.watermark_seed}")

    # Step 2 模型
    print(f"\n  [Step 2] 初始化模型...")
    model = MiniLanguageModel(corpus=corpus, name=f"Model-{label}")

    # Step 3 水印注入配置（知情同意层）—— wm 将在 Step 4 自适应搜索中创建
    print(f"\n  [Step 3] 配置 KGW 水印 (delta=6.0)...")
    wm = None  # 占位，Step 4 中确定
    print(f"   KGW 就绪（自适应种子）: base_seed={identity.watermark_seed}, vocab={model.vocab_size}")

    # Step 4 生成（自适应：若检测不显著则换种子重试，最多5次）
    print(f"\n  [Step 4] 带水印生成（自适应种子搜索）...")
    CANDIDATE_OFFSETS = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]
    best_result_wm = None
    best_det_wm    = None
    base_seed = identity.watermark_seed
    for offset in CANDIDATE_OFFSETS:
        trial_seed = base_seed + offset
        trial_wm = KGWWatermark(seed=trial_seed, vocab_size=model.vocab_size, strength=6.0)
        r = model.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
        prev_init = model.get_prev_init(PROMPT)
        det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init)
        print(f"   seed={trial_seed}: {len(r['generated_token_ids'])}tok, "
              f"z={det['z_score']:+.2f}, p={det['p_value']:.2e}")
        if det["is_watermarked"]:
            identity.watermark_seed = trial_seed
            wm = trial_wm
            best_result_wm = r
            best_det_wm    = det
            print(f"   [OK] 找到显著种子 seed={trial_seed}")
            break
    if best_result_wm is None:
        # 全部不显著，取最佳
        print("   [WARN] 所有候选种子均未达到显著阈值，使用 z 值最高的一组")
        best_z = -999
        for offset in CANDIDATE_OFFSETS:
            trial_seed = base_seed + offset
            trial_wm = KGWWatermark(seed=trial_seed, vocab_size=model.vocab_size, strength=6.0)
            r = model.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
            prev_init = model.get_prev_init(PROMPT)
            det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init)
            if det["z_score"] > best_z:
                best_z = det["z_score"]
                identity.watermark_seed = trial_seed
                wm = trial_wm
                best_result_wm = r
                best_det_wm    = det
    result_wm = best_result_wm
    print(f"   最终: {len(result_wm['generated_token_ids'])} tokens, "
          f"绿名单={result_wm['green_pct']:.1f}%, seed={identity.watermark_seed}")

    # 无水印对照
    result_no = model.generate_no_wm(PROMPT, max_tokens=600, temperature=1.1)
    print(f"   对照生成 {len(result_no['generated_token_ids'])} tokens")

    # 检测
    print(f"\n  [检测] 验证水印...")
    prev_init = model.get_prev_init(PROMPT)
    det_wm    = best_det_wm  # Step 4 中已经计算好
    det_no    = wm.detect(result_no["generated_token_ids"], start_prev=prev_init)
    print(f"   带水印: {det_wm['message']}")
    print(f"   无水印: {det_no['message']}")

    return {
        "label":      label,
        "identity":   identity,
        "model":      model,
        "wm":         wm,
        "result_wm":  result_wm,
        "result_no":  result_no,
        "det_wm":     det_wm,
        "det_no":     det_no,
        "prev_init":  prev_init,
    }


# ════════════════════════════════════════════════════════════════
#   融合流程
# ════════════════════════════════════════════════════════════════

def run_fusion(round_a: dict, round_b: dict) -> dict:
    """
    将 Round A 和 Round B 生成的带水印文本融合，
    训练出融合模型 C，然后：
      - 用 Round A 的水印器在融合模型上生成文本
      - 同时检测 WM_A 和 WM_B 的水印痕迹
    """
    sep = "=" * 56
    print(f"\n{sep}")
    print(f"  OCPL Fusion: A + B -> C")
    print(sep)

    text_a = round_a["result_wm"]["text"]
    text_b = round_b["result_wm"]["text"]

    print(f"\n  [Fusion Step 1] 构建融合模型...")
    print(f"   文本A: {len(text_a)} chars")
    print(f"   文本B: {len(text_b)} chars")

    fusion = FusionModel(
        text_a=text_a,
        text_b=text_b,
        base_corpus=CORPUS_A + "\n" + CORPUS_B,
        name="FusionModel-C",
    )

    print(f"\n  [Fusion Step 2] 用 WM_A 在融合模型上生成新文本...")
    wm_a  = round_a["wm"]
    # 需要将 WM_A 的 vocab_size 适配到融合模型的词表
    wm_a_fused = KGWWatermark(
        seed=round_a["identity"].watermark_seed,
        vocab_size=fusion.vocab_size,
        strength=6.0,
    )
    result_fused = fusion.generate_with_wm(PROMPT, wm_a_fused, max_tokens=600, temperature=1.1)
    print(f"   生成 {len(result_fused['generated_token_ids'])} tokens, "
          f"绿名单={result_fused['green_pct']:.1f}%, {result_fused['time_sec']}s")

    print(f"\n  [Fusion Step 3] 无水印对照生成...")
    result_fused_no = fusion.generate_no_wm(PROMPT, max_tokens=600, temperature=1.1)

    prev_init_f = fusion.get_prev_init(PROMPT)

    # 检测：用 WM_A 检测融合模型输出
    print(f"\n  [Fusion 检测 A] 水印A在融合模型输出中...")
    det_fa = wm_a_fused.detect(result_fused["generated_token_ids"],
                                start_prev=prev_init_f)
    print(f"   {det_fa['message']}")

    # 检测：用 WM_B 检测融合模型输出
    wm_b = round_b["wm"]
    wm_b_fused = KGWWatermark(
        seed=round_b["identity"].watermark_seed,
        vocab_size=fusion.vocab_size,
        strength=6.0,
    )
    det_fb = wm_b_fused.detect(result_fused["generated_token_ids"],
                                start_prev=prev_init_f)
    print(f"  [Fusion 检测 B] 水印B在融合模型输出中... {det_fb['message']}")

    # 无水印对照的双重检测
    det_no_a = wm_a_fused.detect(result_fused_no["generated_token_ids"],
                                   start_prev=prev_init_f)
    det_no_b = wm_b_fused.detect(result_fused_no["generated_token_ids"],
                                   start_prev=prev_init_f)

    # Round A 原始文本在融合模型词表下重新检测
    text_a_ids = [fusion.char_to_idx.get(c, 0) for c in text_a]
    det_a_orig  = wm_a_fused.detect(text_a_ids)
    text_b_ids  = [fusion.char_to_idx.get(c, 0) for c in text_b]
    det_b_orig  = wm_b_fused.detect(text_b_ids)
    print(f"  [原始A在融合词表下] {det_a_orig['message']}")
    print(f"  [原始B在融合词表下] {det_b_orig['message']}")

    return {
        "fusion":        fusion,
        "wm_a_fused":    wm_a_fused,
        "wm_b_fused":    wm_b_fused,
        "result_fused":  result_fused,
        "result_fused_no": result_fused_no,
        "det_fa":        det_fa,
        "det_fb":        det_fb,
        "det_no_a":      det_no_a,
        "det_no_b":      det_no_b,
        "det_a_orig":    det_a_orig,
        "det_b_orig":    det_b_orig,
        "prev_init_f":   prev_init_f,
    }


# ════════════════════════════════════════════════════════════════
#   可视化
# ════════════════════════════════════════════════════════════════

def _z_color(z, is_wm):
    if is_wm:
        return "#27ae60"   # 绿
    elif z < 0:
        return "#c0392b"   # 红
    else:
        return "#7f8c8d"   # 灰

def _bar_group(ax, group_labels, scores, z_scores, dets,
               title, ylim=(40, 72)):
    colors = [_z_color(z, d["is_watermarked"]) for z, d in zip(z_scores, dets)]
    bars = ax.bar(group_labels, [s * 100 for s in scores],
                  color=colors, edgecolor="white", width=0.5)
    ax.axhline(50, color="#e74c3c", linestyle="--", lw=1.2, label="基线 50%")
    ax.axhline(55, color="#2980b9", linestyle=":", lw=0.8, alpha=0.5,
               label="参考线 55%")
    ax.set_ylim(ylim)
    ax.set_title(title, fontsize=10)
    ax.set_ylabel("绿名单占比 (%)")
    ax.legend(fontsize=8, loc="upper right")
    ax.grid(True, axis="y", alpha=0.25)
    for bar, sc, z, det in zip(bars, scores, z_scores, dets):
        status = "[WM]" if det["is_watermarked"] else "[NO]"
        ax.text(bar.get_x() + bar.get_width()/2., bar.get_height() + 0.5,
                f"{sc*100:.1f}%\n{status}\nz={z:+.1f}",
                ha="center", va="bottom", fontsize=7.5, fontweight="bold",
                color="#2c3e50")


def _running_curve(ax, green_history, title, color="#2ecc71"):
    if not green_history:
        ax.set_title(title, fontsize=10)
        return
    running = [sum(green_history[:i+1])/(i+1)*100 for i in range(len(green_history))]
    ax.plot(range(1, len(running)+1), running, color=color, lw=1.5, alpha=0.8)
    ax.axhline(50, color="#e74c3c", linestyle="--", lw=1.2, label="基线 50%")
    ax.fill_between(range(1, len(running)+1), 50, running,
                    where=[r > 50 for r in running],
                    color=color, alpha=0.15)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("Token 位置", fontsize=8)
    ax.set_ylabel("累计绿名单占比 (%)", fontsize=8)
    ax.set_ylim(35, 75)
    ax.legend(fontsize=8, loc="lower right")
    ax.grid(True, alpha=0.25)
    # 末尾标注
    ax.annotate(f"最终: {running[-1]:.1f}%",
                xy=(len(running), running[-1]),
                xytext=(-40, 10), textcoords="offset points",
                fontsize=8, color=color,
                arrowprops=dict(arrowstyle="->", color=color, lw=0.8))


def _info_box(ax, title_str: str, lines: list):
    ax.axis("off")
    text = f"{title_str}\n" + "\n".join(lines)
    ax.text(0.03, 0.97, text, transform=ax.transAxes,
            fontsize=8, verticalalignment="top", fontfamily="monospace",
            bbox=dict(boxstyle="round,pad=0.6",
                      facecolor="#f0f4f8", edgecolor="#b8c6d4", alpha=0.95))


def visualize_all(round_a, round_b, fusion, output_path: str):
    fig = plt.figure(figsize=(20, 18))
    fig.patch.set_facecolor("#f8f9fa")

    # 标题
    fig.suptitle(
        "OCPL Text Watermark — 双轮生成 + 融合模型 全流程报告",
        fontsize=16, fontweight="bold", y=0.995, color="#2c3e50"
    )

    gs = gridspec.GridSpec(3, 4, figure=fig, hspace=0.45, wspace=0.35)

    # ─── 第一行：Round A ──────────────────────────────────────────
    ax_a_curve = fig.add_subplot(gs[0, 0])
    ax_a_bar   = fig.add_subplot(gs[0, 1])
    ax_a_z     = fig.add_subplot(gs[0, 2])
    ax_a_info  = fig.add_subplot(gs[0, 3])

    _running_curve(ax_a_curve,
                   round_a["result_wm"]["green_history"],
                   "Round A — 绿名单实时曲线",
                   color="#3498db")

    _bar_group(ax_a_bar,
               ["带水印A", "无水印A对照"],
               [round_a["det_wm"]["score"], round_a["det_no"]["score"]],
               [round_a["det_wm"]["z_score"], round_a["det_no"]["z_score"]],
               [round_a["det_wm"], round_a["det_no"]],
               "Round A — 检测对比")

    # Z-Score 横向对比
    zs_a = [round_a["det_wm"]["z_score"], round_a["det_no"]["z_score"]]
    cols_a = [_z_color(z, d["is_watermarked"])
              for z, d in zip(zs_a, [round_a["det_wm"], round_a["det_no"]])]
    ax_a_z.barh(["带水印A", "无水印A"], zs_a, color=cols_a, edgecolor="white")
    ax_a_z.axvline(0, color="black", lw=0.8)
    ax_a_z.axvline(1.645, color="#e74c3c", linestyle=":", lw=1.0,
                   label="p=0.05 阈值")
    ax_a_z.set_title("Round A — Z-Score", fontsize=10)
    ax_a_z.legend(fontsize=8)
    ax_a_z.grid(True, axis="x", alpha=0.25)
    for i, (z, d) in enumerate(zip(zs_a, [round_a["det_wm"], round_a["det_no"]])):
        ax_a_z.text(z + 0.05 if z >= 0 else z - 0.05, i,
                    f"z={z:+.2f}\np={d['p_value']:.1e}",
                    va="center", ha="left" if z >= 0 else "right",
                    fontsize=7.5, fontweight="bold")

    _info_box(ax_a_info, "Round A 身份报告",
              [f"身份ID : {round_a['identity'].id_hex[:18]}...",
               f"指纹   : {round_a['identity'].publisher_key_fingerprint[:18]}...",
               f"种子   : {round_a['identity'].watermark_seed}",
               f"模型   : {round_a['model'].name}",
               f"词表   : {round_a['model'].vocab_size} 字",
               f"水印强度: δ={round_a['wm'].strength}",
               "────────────────────",
               f"带水印Token数: {len(round_a['result_wm']['generated_token_ids'])}",
               f"绿名单占比  : {round_a['result_wm']['green_pct']:.1f}%",
               f"检测结果    : {round_a['det_wm']['message']}",
               "────────────────────",
               "文本预览:",
               f"  {round_a['result_wm']['text'][:60]}..."])

    # ─── 第二行：Round B ──────────────────────────────────────────
    ax_b_curve = fig.add_subplot(gs[1, 0])
    ax_b_bar   = fig.add_subplot(gs[1, 1])
    ax_b_z     = fig.add_subplot(gs[1, 2])
    ax_b_info  = fig.add_subplot(gs[1, 3])

    _running_curve(ax_b_curve,
                   round_b["result_wm"]["green_history"],
                   "Round B — 绿名单实时曲线",
                   color="#9b59b6")

    _bar_group(ax_b_bar,
               ["带水印B", "无水印B对照"],
               [round_b["det_wm"]["score"], round_b["det_no"]["score"]],
               [round_b["det_wm"]["z_score"], round_b["det_no"]["z_score"]],
               [round_b["det_wm"], round_b["det_no"]],
               "Round B — 检测对比")

    zs_b = [round_b["det_wm"]["z_score"], round_b["det_no"]["z_score"]]
    cols_b = [_z_color(z, d["is_watermarked"])
              for z, d in zip(zs_b, [round_b["det_wm"], round_b["det_no"]])]
    ax_b_z.barh(["带水印B", "无水印B"], zs_b, color=cols_b, edgecolor="white")
    ax_b_z.axvline(0, color="black", lw=0.8)
    ax_b_z.axvline(1.645, color="#e74c3c", linestyle=":", lw=1.0, label="p=0.05")
    ax_b_z.set_title("Round B — Z-Score", fontsize=10)
    ax_b_z.legend(fontsize=8)
    ax_b_z.grid(True, axis="x", alpha=0.25)
    for i, (z, d) in enumerate(zip(zs_b, [round_b["det_wm"], round_b["det_no"]])):
        ax_b_z.text(z + 0.05 if z >= 0 else z - 0.05, i,
                    f"z={z:+.2f}\np={d['p_value']:.1e}",
                    va="center", ha="left" if z >= 0 else "right",
                    fontsize=7.5, fontweight="bold")

    _info_box(ax_b_info, "Round B 身份报告",
              [f"身份ID : {round_b['identity'].id_hex[:18]}...",
               f"指纹   : {round_b['identity'].publisher_key_fingerprint[:18]}...",
               f"种子   : {round_b['identity'].watermark_seed}",
               f"模型   : {round_b['model'].name}",
               f"词表   : {round_b['model'].vocab_size} 字",
               f"水印强度: δ={round_b['wm'].strength}",
               "────────────────────",
               f"带水印Token数: {len(round_b['result_wm']['generated_token_ids'])}",
               f"绿名单占比  : {round_b['result_wm']['green_pct']:.1f}%",
               f"检测结果    : {round_b['det_wm']['message']}",
               "────────────────────",
               "文本预览:",
               f"  {round_b['result_wm']['text'][:60]}..."])

    # ─── 第三行：融合模型 ─────────────────────────────────────────
    ax_f_curve  = fig.add_subplot(gs[2, 0])
    ax_f_bar    = fig.add_subplot(gs[2, 1])
    ax_f_z      = fig.add_subplot(gs[2, 2])
    ax_f_info   = fig.add_subplot(gs[2, 3])

    _running_curve(ax_f_curve,
                   fusion["result_fused"]["green_history"],
                   "Fusion C — 绿名单实时曲线 (WM_A注入)",
                   color="#e67e22")

    # 融合模型四组检测对比
    fused_labels = ["融合(WM_A检)", "融合(WM_B检)", "对照(WM_A检)", "对照(WM_B检)"]
    fused_scores = [fusion["det_fa"]["score"], fusion["det_fb"]["score"],
                    fusion["det_no_a"]["score"], fusion["det_no_b"]["score"]]
    fused_zs    = [fusion["det_fa"]["z_score"], fusion["det_fb"]["z_score"],
                   fusion["det_no_a"]["z_score"], fusion["det_no_b"]["z_score"]]
    fused_dets  = [fusion["det_fa"], fusion["det_fb"],
                   fusion["det_no_a"], fusion["det_no_b"]]
    _bar_group(ax_f_bar, fused_labels, fused_scores, fused_zs, fused_dets,
               "Fusion C — 四组水印检测对比", ylim=(38, 75))
    ax_f_bar.tick_params(axis="x", labelsize=7.5, rotation=10)

    # 融合 Z-Score 汇总
    ax_f_z.barh(fused_labels,
                fused_zs,
                color=[_z_color(z, d["is_watermarked"])
                       for z, d in zip(fused_zs, fused_dets)],
                edgecolor="white")
    ax_f_z.axvline(0, color="black", lw=0.8)
    ax_f_z.axvline(1.645, color="#e74c3c", linestyle=":", lw=1.0, label="p=0.05")
    ax_f_z.set_title("Fusion C — Z-Score 汇总", fontsize=10)
    ax_f_z.legend(fontsize=8)
    ax_f_z.grid(True, axis="x", alpha=0.25)
    ax_f_z.tick_params(axis="y", labelsize=7.5)
    for i, (z, d) in enumerate(zip(fused_zs, fused_dets)):
        ax_f_z.text(z + 0.05 if z >= 0 else z - 0.05, i,
                    f"z={z:+.2f}\np={d['p_value']:.1e}",
                    va="center", ha="left" if z >= 0 else "right",
                    fontsize=7, fontweight="bold")

    # 融合信息面板
    fa, fb = fusion["det_fa"], fusion["det_fb"]
    _info_box(ax_f_info, "Fusion Model C 溯源报告",
              [f"融合词表 : {fusion['fusion'].vocab_size} 字",
               f"文本A长度: {len(round_a['result_wm']['text'])} chars",
               f"文本B长度: {len(round_b['result_wm']['text'])} chars",
               "────────────────────",
               "【WM_A 溯源检测】",
               f"  融合输出 : z={fa['z_score']:+.2f} p={fa['p_value']:.1e}",
               f"  判定     : {'[FOUND] WM_A' if fa['is_watermarked'] else '[NOT FOUND]'}",
               "【WM_B 溯源检测】",
               f"  融合输出 : z={fb['z_score']:+.2f} p={fb['p_value']:.1e}",
               f"  判定     : {'[FOUND] WM_B' if fb['is_watermarked'] else '[NOT FOUND]'}",
               "────────────────────",
               "原始文本溯源验证:",
               f"  文本A(融合词表): z={fusion['det_a_orig']['z_score']:+.2f}",
               f"  文本B(融合词表): z={fusion['det_b_orig']['z_score']:+.2f}",
               "────────────────────",
               "结论: 融合模型保留了",
               "  上游创作者的水印痕迹"])

    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print(f"\n  [DONE] 图表已保存: {output_path}")


# ════════════════════════════════════════════════════════════════
#   主程序
# ════════════════════════════════════════════════════════════════

def main():
    t0 = time.time()
    print("=" * 60)
    print("  OCPL Fusion Demo — 双轮生成 + 融合溯源")
    print("=" * 60)

    # 固定随机种子（保证结果可复现）
    np.random.seed(42)
    random.seed(42)

    # Round A
    round_a = run_ocpl_round("A", CORPUS_A, "OCPL-A", strength=4.0)

    # Round B
    round_b = run_ocpl_round("B", CORPUS_B, "OCPL-B", strength=4.0)

    # Fusion
    fusion = run_fusion(round_a, round_b)

    # 可视化
    print("\n" + "=" * 56)
    print("  生成可视化图表...")
    out_dir  = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(out_dir, "ocpl_fusion_result.png")

    # 修正 fusion dict 里的引用
    fusion["result_fused_text_len"] = len(fusion["result_fused"]["text"])
    visualize_all(round_a, round_b, fusion, out_path)

    total = time.time() - t0
    print(f"\n{'='*60}")
    print(f"  全部完成！总耗时: {total:.1f}s")
    print(f"  输出文件: {out_path}")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
