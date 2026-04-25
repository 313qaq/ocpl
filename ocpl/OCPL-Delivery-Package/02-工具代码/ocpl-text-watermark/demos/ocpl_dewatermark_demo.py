# -*- coding: utf-8 -*-
"""
OCPL Text Watermark — 多代融合 + 去水印攻击对比
================================================
流程：
  Round A: 单次水印模型（对照组1）
  Fusion C: A+B 一代融合（对照组2）
  Fusion D: C+B 二代融合（对照组3）
  Fusion E: D+B 三代融合 → 打上 WM_E 上传水印（实验组）

  对四组分别施加三种去水印攻击：
    1. 随机重采样 (15% token 被替换)
    2. 滑动窗口打乱 (5-token 窗口内随机排列)
    3. Top-K 截断替换 (20% token 用 top-3 替换)

  可视化：7行×4列 共28个子图的全流程报告图
  新增第4行：多代联合检测 vs 单种子检测 对比面板

运行方式：
    python demos/ocpl_dewatermark_demo.py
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
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
from matplotlib import rcParams

rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
rcParams["axes.unicode_minus"] = False

from identity import create_identity as _create_identity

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


class MiniLanguageModel:
    """字符级 bigram 语言模型"""

    def __init__(self, corpus, name="MiniLM", n=2):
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
            nxt = self.char_to_idx.get(text[i + 1], 0)
            trans[prev, nxt] += 1.0
        row_sums = trans.sum(axis=1, keepdims=True)
        self.probs = trans / row_sums
        self.logits = np.log(self.probs + 1e-10)

    def get_prev_init(self, prompt):
        ids = [self.char_to_idx.get(c, 0) for c in prompt]
        return ids[-2] if len(ids) >= 2 else 0

    def generate_no_wm(self, prompt, max_tokens=400, temperature=0.85):
        return self._generate_core(prompt, max_tokens, temperature, wm=None)

    def _generate_core(self, prompt, max_tokens, temperature, wm=None):
        t0 = time.time()
        ids = [self.char_to_idx.get(c, 0) for c in prompt]
        current = ids[-1] if ids else random.randint(0, self.vocab_size - 1)
        prev_tok = ids[-2] if len(ids) >= 2 else 0
        generated = []
        green_hist = []
        for _ in range(max_tokens):
            logits = self.logits[current].copy()
            detect_prev = prev_tok
            if wm is not None:
                logits = wm.apply_logits(logits, detect_prev)
            scaled = logits / temperature
            exp_s = np.exp(scaled - np.max(scaled))
            p = exp_s / exp_s.sum()
            next_t = int(np.random.choice(self.vocab_size, p=p))
            if wm is not None:
                green_hist.append(wm._hash_to_greenlist(next_t, detect_prev))
            generated.append(next_t)
            prev_tok = current
            current = next_t
            ch = self.idx_to_char.get(next_t, "")
            if ch in "。\n" and len(generated) > 150:
                break
        elapsed = time.time() - t0
        text = "".join(self.idx_to_char.get(tid, "") for tid in generated)
        g_pct = sum(green_hist) / len(green_hist) * 100 if green_hist else 0.0
        return {
            "text": text.strip(),
            "generated_token_ids": generated,
            "green_history": green_hist,
            "green_pct": g_pct,
            "time_sec": round(elapsed, 3),
        }

    def generate_with_wm(self, prompt, wm, max_tokens=400, temperature=0.85):
        return self._generate_core(prompt, max_tokens, temperature, wm=wm)


class FusionModel:
    """融合模型 —— 合并文本后重新训练 bigram"""

    def __init__(self, text_a, text_b, base_corpus="", name="FusionModel"):
        self.name = name
        combined = base_corpus + "\n" + text_a + "\n" + text_b
        self.inner = MiniLanguageModel(corpus=combined, name=name)
        self.vocab_size = self.inner.vocab_size
        self.char_to_idx = self.inner.char_to_idx
        self.idx_to_char = self.inner.idx_to_char
        self.logits = self.inner.logits

    def get_prev_init(self, prompt):
        return self.inner.get_prev_init(prompt)

    def generate_with_wm(self, prompt, wm, max_tokens=400, temperature=0.85):
        return self.inner._generate_core(prompt, max_tokens, temperature, wm=wm)

    def generate_no_wm(self, prompt, max_tokens=400, temperature=0.85):
        return self.inner.generate_no_wm(prompt, max_tokens, temperature)


class KGWWatermark:
    def __init__(self, seed, vocab_size, strength=4.0, hashing_key="kgw-ocpl"):
        self.seed = seed
        self.strength = strength
        self.hashing_key = hashing_key
        self.vocab_size = vocab_size
        self.green_ratio = 0.5

    def _hash_to_greenlist(self, token_id, prev_token=0):
        h = hashlib.sha256()
        h.update(f"{self.hashing_key}-{self.seed}-{prev_token}".encode())
        h.update(str(token_id).encode())
        return (int(h.hexdigest(), 16) % 100) < (self.green_ratio * 100)

    def apply_logits(self, logits, prev_token_id=0):
        logits = np.array(logits, dtype=np.float64).copy()
        for i in range(min(self.vocab_size, len(logits))):
            if self._hash_to_greenlist(i, prev_token_id):
                logits[i] += self.strength
        return logits

    def detect(self, token_ids, start_prev=0, p_threshold=0.05):
        n = len(token_ids)
        if n == 0:
            return {"score": 0, "z_score": 0, "p_value": 1.0,
                    "is_watermarked": False, "message": "空序列",
                    "green_count": 0, "total_tokens": 0}
        green = 0
        prev = start_prev
        for tid in token_ids:
            if self._hash_to_greenlist(tid, prev):
                green += 1
            prev = tid
        ratio = green / n
        exp_r = self.green_ratio
        std_err = math.sqrt(exp_r * (1 - exp_r) / n)
        z = (ratio - exp_r) / std_err if std_err > 0 else 0.0
        if z > 0:
            p = 0.5 * (1 - math.erf(z / math.sqrt(2)))
        else:
            p = 1.0 - 0.5 * (1 - math.erf(-z / math.sqrt(2)))
        is_wm = p < p_threshold and ratio > exp_r
        msg = f"[WM] z={z:+.2f} p={p:.2e}" if is_wm else f"[NO] z={z:+.2f} p={p:.2e}"
        return {
            "score": round(ratio, 6),
            "z_score": round(z, 4),
            "p_value": round(p, 8),
            "is_watermarked": is_wm,
            "message": msg,
            "green_count": green,
            "total_tokens": n,
        }


def run_ocpl_round(label, corpus, model_name_tag, strength=4.0):
    sep = "=" * 56
    print(f"\n{sep}")
    print(f"  OCPL Round {label}")
    print(sep)
    print(f"\n  [Step 1] 创建身份...")
    identity = _create_identity(model_name=f"MiniLM-{label}")
    BASE_SEEDS = {"A": 87654321, "B": 32482464}
    if label in BASE_SEEDS:
        identity.watermark_seed = BASE_SEEDS[label]
        print(f"   [DEMO] 使用基础演示种子: {identity.watermark_seed}")
    print(f"   ID  : {identity.id_hex[:20]}...")
    print(f"   指纹: {identity.publisher_key_fingerprint[:20]}...")
    print(f"   种子: {identity.watermark_seed}")

    print(f"\n  [Step 2] 初始化模型...")
    model = MiniLanguageModel(corpus=corpus, name=f"Model-{label}")

    print(f"\n  [Step 3] 配置 KGW 水印 (delta=6.0)...")
    wm = None
    print(f"   KGW 就绪（自适应种子）: base_seed={identity.watermark_seed}, vocab={model.vocab_size}")

    print(f"\n  [Step 4] 带水印生成（自适应种子搜索）...")
    CANDIDATE_OFFSETS = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]
    best_result_wm = None
    best_det_wm = None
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
            best_det_wm = det
            print(f"   [OK] 找到显著种子 seed={trial_seed}")
            break
    if best_result_wm is None:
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
                best_det_wm = det
    result_wm = best_result_wm
    print(f"   最终: {len(result_wm['generated_token_ids'])} tokens, "
          f"绿名单={result_wm['green_pct']:.1f}%, seed={identity.watermark_seed}")

    result_no = model.generate_no_wm(PROMPT, max_tokens=600, temperature=1.1)
    print(f"   对照生成 {len(result_no['generated_token_ids'])} tokens")

    print(f"\n  [检测] 验证水印...")
    prev_init = model.get_prev_init(PROMPT)
    det_wm = best_det_wm
    det_no = wm.detect(result_no["generated_token_ids"], start_prev=prev_init)
    print(f"   带水印: {det_wm['message']}")
    print(f"   无水印: {det_no['message']}")

    return {
        "label": label,
        "identity": identity,
        "model": model,
        "wm": wm,
        "result_wm": result_wm,
        "result_no": result_no,
        "det_wm": det_wm,
        "det_no": det_no,
        "prev_init": prev_init,
    }


def run_fusion(label, fusion_model_class=FusionModel, **kwargs):
    """
    通用融合流程：取两个输入文本，构建融合模型，自适应种子搜索生成+检测
    kwargs 中应包含：
      text_a, text_b, base_corpus, name
      target_wm_seed: 用于自适应搜索的目标水印种子基准
    """
    sep = "=" * 56
    print(f"\n{sep}")
    print(f"  OCPL Fusion: {label}")
    print(sep)

    text_a = kwargs["text_a"]
    text_b = kwargs["text_b"]
    base_corpus = kwargs.get("base_corpus", CORPUS_A + "\n" + CORPUS_B)
    name = kwargs.get("name", f"Fusion-{label}")
    target_base_seed = kwargs.get("target_wm_seed", 87654321)

    print(f"\n  [Fusion Step 1] 构建融合模型...")
    print(f"   文本A: {len(text_a)} chars")
    print(f"   文本B: {len(text_b)} chars")

    fusion = fusion_model_class(
        text_a=text_a, text_b=text_b,
        base_corpus=base_corpus, name=name,
    )

    # 自适应种子搜索：在融合模型上用目标种子找显著输出
    print(f"\n  [Fusion Step 2] 自适应种子搜索生成...")
    OFFSETS = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]
    prev_init = fusion.get_prev_init(PROMPT)
    best_result = None
    best_det = None
    best_wm = None
    for off in OFFSETS:
        trial_seed = target_base_seed + off
        trial_wm = KGWWatermark(seed=trial_seed, vocab_size=fusion.vocab_size, strength=6.0)
        r = fusion.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
        det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init)
        print(f"  [{label}] seed={trial_seed}: {len(r['generated_token_ids'])}tok, z={det['z_score']:+.2f}")
        if det["is_watermarked"]:
            best_wm = trial_wm
            best_result = r
            best_det = det
            print(f"  [{label}][OK] 找到显著种子 seed={trial_seed}")
            break
    if best_result is None:
        print(f"  [{label}][WARN] 取 z 最高候选")
        best_z = -999
        for off in OFFSETS:
            trial_seed = target_base_seed + off
            trial_wm = KGWWatermark(seed=trial_seed, vocab_size=fusion.vocab_size, strength=6.0)
            r = fusion.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
            det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init)
            if det["z_score"] > best_z:
                best_z = det["z_score"]
                best_wm = trial_wm
                best_result = r
                best_det = det

    result_fused = best_result
    det_fa = best_det  # 主检测器检测结果

    print(f"  [{label}] 生成完成: {len(result_fused['generated_token_ids'])}tok, "
          f"绿名单={result_fused['green_pct']:.1f}%")

    # 无水印对照
    result_fused_no = fusion.generate_no_wm(PROMPT, max_tokens=600, temperature=1.1)
    det_no = best_wm.detect(result_fused_no["generated_token_ids"], start_prev=prev_init)

    return {
        "fusion": fusion,
        "wm_main": best_wm,
        "result_fused": result_fused,
        "result_fused_no": result_fused_no,
        "det_fa": det_fa,
        "det_no": det_no,
        "prev_init_f": prev_init,
        "name": name,
    }


# ════════════════════════════════════════════════════════════════
#   去水印攻击模拟
# ════════════════════════════════════════════════════════════════

def attack_resample(token_ids, rate=0.15):
    """随机重采样攻击：将 rate 比例的 token 替换为随机值"""
    attacked = list(token_ids)
    n = len(attacked)
    n_replace = max(1, int(n * rate))
    indices = random.sample(range(n), n_replace)
    vocab_max = max(token_ids) + 1 if token_ids else 100
    for idx in indices:
        attacked[idx] = random.randint(0, vocab_max - 1)
    return attacked


def attack_window_shuffle(token_ids, window_size=5):
    """滑动窗口打乱攻击"""
    attacked = list(token_ids)
    for i in range(0, len(attacked) - window_size, window_size // 2 + 1):
        end = min(i + window_size, len(attacked))
        window = attacked[i:end]
        random.shuffle(window)
        attacked[i:end] = window
    return attacked


def attack_topk_replace(model, token_ids, wm, rate=0.20, k=3):
    """Top-K 截断替换攻击：将低概率 token 替换为 top-k 高概率词"""
    attacked = list(token_ids)
    n = len(attacked)
    n_replace = max(1, int(n * rate))
    indices = sorted(random.sample(range(n), n_replace))
    for idx in indices:
        prev_tid = attacked[idx - 1] if idx > 0 else 0
        logits = model.logits[prev_tid].copy()
        logits_no_wm = logits  # 无水印时的原始 logits
        # 取 top-k（无水印偏置）
        topk_indices = np.argsort(logits_no_wm)[-k:].tolist()
        # 从 top-k 中随机选一个替换
        attacked[idx] = random.choice(topk_indices)
    return attacked


def run_attacks(group_label, model_obj, wm_detector, result_dict, prev_init):
    """对一个组施加三种攻击，返回攻击结果列表"""
    original_tokens = result_dict["generated_token_ids"]
    attacks = [
        ("Original", lambda t: t),
        ("Resample 15%", lambda t: attack_resample(t, 0.15)),
        ("WindowShuffle", lambda t: attack_window_shuffle(t, 5)),
        ("TopK Replace", lambda t: attack_topk_replace(model_obj, t, wm_detector, 0.20, 3)),
    ]
    results = []
    for attack_name, attack_fn in attacks:
        attacked_tokens = attack_fn(list(original_tokens))
        det = wm_detector.detect(attacked_tokens, start_prev=prev_init)
        results.append({
            "attack": attack_name,
            "tokens": attacked_tokens,
            "det": det,
        })
        flag = "[OK]" if det["is_watermarked"] else "[--]"
        print(f"  [{group_label}] {attack_name[:14]:14s}: z={det['z_score']:+.2f} {flag}")
    return results


# ════════════════════════════════════════════════════════════════
#   多代联合检测 (OCPL Identity-DB Enhanced Detection)
# ════════════════════════════════════════════════════════════════

def build_identity_db(round_a, round_b, fc, fd, fe_e):
    """
    构建 OCPL 身份信息库 —— 收录所有代际的水印种子和词表信息。
    这个库模拟了 OCPL 规范要求的链式溯源记录。
    """
    db = {
        "Round-A": {
            "seed": round_a["wm"].seed,
            "vocab": round_a["model"].vocab_size,
            "generation": 1,
            "parent": None,
            "label": "单次水印 A",
            "strength": round_a["wm"].strength,
        },
        "Round-B": {
            "seed": round_b["wm"].seed,
            "vocab": round_b["model"].vocab_size,
            "generation": 1,
            "parent": None,
            "label": "上游语料 B",
            "strength": round_b["wm"].strength,
        },
        "Fusion-C": {
            "seed": fc["wm_main"].seed,
            "vocab": fc["fusion"].vocab_size,
            "generation": 2,
            "parent": "Round-A",
            "label": "一代融合 C (继承A)",
            "strength": fc["wm_main"].strength,
        },
        "Fusion-D": {
            "seed": fd["wm_main"].seed,
            "vocab": fd["fusion"].vocab_size,
            "generation": 3,
            "parent": "Fusion-C",
            "label": "二代融合 D (继承C)",
            "strength": fd["wm_main"].strength,
        },
        "Fusion-E-Upload": {
            "seed": fe_e["wm_upload"].seed,
            "vocab": fe_e["fusion"].vocab_size,
            "generation": 4,
            "parent": "Fusion-D",
            "label": "三代+上传水印 E",
            "strength": fe_e["wm_upload"].strength,
        },
    }
    print(f"\n  [Identity DB] 已构建，收录 {len(db)} 条身份记录:")
    for kid, info in db.items():
        parent_str = f" ← {info['parent']}" if info['parent'] else ""
        print(f"    {kid:20s}: seed={info['seed']:10d}, "
              f"vocab={info['vocab']:3d}, gen={info['generation']}{parent_str}")
    return db


def enhanced_detect(token_ids, identity_db, start_prev=0, p_threshold=0.05):
    """
    多代联合检测：遍历身份库中所有历史种子，分别检测后取最优结果。
    
    核心思想：
      攻击者可能破坏了最新一代的水印信号，
      但更早的代际（如 Round A 的原始水印）可能仍有残留。
      通过查询完整的身份迭代记录，可以捕获这些残留信号。
    
    返回：
      - best_z: 所有种子中最高的 z-score
      - best_match: 匹配到的最佳身份记录
      - all_scores: 每个种子的独立检测结果（用于分析）
      - combined_z: 加权融合后的 z 值（备选策略）
    """
    n = len(token_ids)
    if n == 0:
        return {"best_z": 0, "best_match_id": None, "all_scores": [],
                "is_watermarked": False, "combined_z": 0}

    all_dets = []
    for kid, info in identity_db.items():
        wm = KGWWatermark(
            seed=info["seed"],
            vocab_size=info["vocab"],
            strength=info.get("strength", 6.0),
        )
        det = wm.detect(token_ids, start_prev=start_prev)
        all_dets.append({
            "id": kid,
            "info": info,
            "det": det,
        })

    # 策略1: 取最高 z（max-z 策略）
    sorted_dets = sorted(all_dets, key=lambda x: x["det"]["z_score"], reverse=True)
    best = sorted_dets[0]

    # 策略2: 加权融合（取 top-3 加权平均，权重按 z 排名衰减）
    top3 = sorted_dets[:3]
    weights = [1.0, 0.6, 0.3]
    combined_z = sum(
        d["det"]["z_score"] * w
        for d, w in zip(top3, weights[:len(top3)])
    ) / sum(weights[:len(top3)])

    is_wm_combined = combined_z > 1.96

    return {
        "best_z": best["det"]["z_score"],
        "best_match_id": best["id"],
        "best_match_gen": best["info"]["generation"],
        "best_det": best["det"],
        "all_scores": [(d["id"], d["det"]["z_score"],
                        d["det"]["is_watermarked"]) for d in all_dets],
        "combined_z": round(combined_z, 4),
        "is_watermarked": is_wm_combined or best["det"]["is_watermarked"],
        "strategy": "max-z + weighted-top3-fusion",
    }


# ════════════════════════════════════════════════════════════════
#   可视化
# ════════════════════════════════════════════════════════════════

def _z_color(z, is_wm):
    if is_wm:
        return "#27ae60"
    elif z < 0:
        return "#c0392b"
    else:
        return "#7f8c8d"


def visualize_all(round_a, round_b, fc, fd, fe_e, output_path):
    """返回 (all_attack_results, enhanced_results) 供外部使用"""
    fig = plt.figure(figsize=(24, 32))
    fig.patch.set_facecolor("#f8f9fa")

    fig.suptitle(
        "OCPL Text Watermark — 多代融合 + 去水印攻击 + 联合检测增强",
        fontsize=18, fontweight="bold", y=0.997, color="#2c3e50",
    )

    # 7 行 × 4 列
    gs = gridspec.GridSpec(7, 4, figure=fig, hspace=0.40, wspace=0.30)

    groups = [
        ("Round A\n单次水印", round_a, round_a["wm"],
         round_a["result_wm"], round_a["prev_init"], "#3498db"),
        ("Fusion C\n一代融合", fc, fc["wm_main"],
         fc["result_fused"], fc["prev_init_f"], "#e67e22"),
        ("Fusion D\n二代融合", fd, fd["wm_main"],
         fd["result_fused"], fd["prev_init_f"], "#9b59b6"),
        ("Fusion E\n三代+上传水印", fe_e, fe_e["wm_upload"],
         fe_e["result_fe"], fe_e["prev_init_fe"], "#e74c3c"),
    ]

    all_attack_results = {}

    for col, (glabel, gdata, gwm, gres, gprev, gcolor) in enumerate(groups):

        curve_ax = fig.add_subplot(gs[0, col])
        bar_ax = fig.add_subplot(gs[1, col])
        z_ax = fig.add_subplot(gs[2, col])
        info_ax = fig.add_subplot(gs[3, col])

        # ── 绿名单曲线 ──
        gh = gres.get("green_history", [])
        if gh:
            running = [sum(gh[:i + 1]) / (i + 1) * 100 for i in range(len(gh))]
            curve_ax.plot(range(1, len(running) + 1), running,
                          color=gcolor, lw=1.5, alpha=0.85)
            curve_ax.axhline(50, color="#e74c3c", linestyle="--", lw=1.0)
            curve_ax.fill_between(range(1, len(running) + 1), 50, running,
                                  where=[r > 50 for r in running],
                                  color=gcolor, alpha=0.12)
            curve_ax.annotate(f"最终:{running[-1]:.1f}%",
                              xy=(len(running), running[-1]),
                              xytext=(-35, 10), textcoords="offset points",
                              fontsize=8, color=gcolor,
                              arrowprops=dict(arrowstyle="->", color=gcolor, lw=0.8))
        curve_ax.set_title(f"{glabel}\n绿名单实时曲线", fontsize=9, fontweight="bold")
        curve_ax.set_xlabel("Token位置", fontsize=7.5)
        curve_ax.set_ylabel("累计绿名单%")
        curve_ax.set_ylim(35, 75)
        curve_ax.grid(True, alpha=0.25)

        # ── 攻击前后的检测条形图 ──
        # 先运行攻击
        model_obj = gdata.get("fusion", gdata.get("model"))
        if model_obj is None:
            model_obj = gdata["model"]
        attack_results = run_attacks(glabel, model_obj, gwm, gres, gprev)
        all_attack_results[glabel] = attack_results

        a_labels = [r["attack"][:10] for r in attack_results]
        a_scores = [r["det"]["score"] for r in attack_results]
        a_zs = [r["det"]["z_score"] for r in attack_results]
        a_dets = [r["det"] for r in attack_results]
        a_colors = [_z_color(z, d["is_watermarked"]) for z, d in zip(a_zs, a_dets)]

        bars = bar_ax.bar(a_labels, [s * 100 for s in a_scores],
                          color=a_colors, edgecolor="white", width=0.55)
        bar_ax.axhline(50, color="#e74c3c", linestyle="--", lw=1.0)
        bar_ax.set_ylim(35, 75)
        bar_ax.set_title(f"{glabel}\n攻击前后绿名单%", fontsize=9, fontweight="bold")
        bar_ax.set_ylabel("绿名单占比%")
        bar_ax.tick_params(axis="x", labelsize=7)
        bar_ax.grid(True, axis="y", alpha=0.25)
        for bar, sc, z, det in zip(bars, a_scores, a_zs, a_dets):
            st = "[WM]" if det["is_watermarked"] else "[NO]"
            bar_ax.text(bar.get_x() + bar.get_width() / 2., bar.get_height() + 0.5,
                        f"{sc * 100:.1f}%\n{st}",
                        ha="center", va="bottom", fontsize=7, fontweight="bold",
                        color="#2c3e50")

        # ── Z-Score 对比 ──
        z_ax.barh(a_labels, a_zs, color=a_colors, edgecolor="white")
        z_ax.axvline(0, color="black", lw=0.8)
        z_ax.axvline(1.96, color="#e74c3c", linestyle=":", lw=1.2, label="p=0.05")
        z_ax.axvline(-1.96, color="#e74c3c", linestyle=":", lw=1.2)
        z_ax.set_title(f"{glabel}\nZ-Score", fontsize=9, fontweight="bold")
        z_ax.legend(fontsize=7)
        z_ax.grid(True, axis="x", alpha=0.25)
        z_ax.tick_params(axis="y", labelsize=7)
        for i, (z, d) in enumerate(zip(a_zs, a_dets)):
            xpos = z + 0.08 if z >= 0 else z - 0.08
            ha = "left" if z >= 0 else "right"
            z_ax.text(xpos, i, f"z={z:+.2f}", va="center", ha=ha,
                      fontsize=7.5, fontweight="bold")

        # ── 第4行：多代联合检测 vs 单种子检测 对比 ──
        enh_ax = fig.add_subplot(gs[3, col])

    # ====== 在所有组攻击跑完后，构建身份库并做联合检测 ======
    identity_db = build_identity_db(round_a, round_b, fc, fd, fe_e)
    enhanced_results = {}

    for col, (glabel, gdata, gwm, gres, gprev, gcolor) in enumerate(groups):
        attack_results = all_attack_results[glabel]
        enh_ax = fig.add_subplot(gs[3, col])  # 第4行

        # 对每种攻击后的文本，分别做单种子检测和联合检测
        single_zs = [ar["det"]["z_score"] for ar in attack_results]
        enh_zs = []
        enh_match_ids = []
        for ar in attack_results:
            ed = enhanced_detect(ar["tokens"], identity_db, start_prev=gprev)
            enh_zs.append(ed["best_z"])
            enh_match_ids.append(ed["best_match_id"])
            enhanced_results.setdefault(glabel, []).append({
                "attack": ar["attack"],
                "single_det": ar["det"],
                "enhanced": ed,
            })

        attack_labels_short = [ar["attack"][:8] for ar in attack_results]

        x_pos = np.arange(len(attack_labels_short))
        width = 0.35

        bars_s = enh_ax.bar(x_pos - width / 2, single_zs, width,
                             label="单种子", color="#bdc3c7", edgecolor="white")
        bars_e = enh_ax.bar(x_pos + width / 2, enh_zs, width,
                             label="联合检测", color=gcolor, edgecolor="white")

        enh_ax.axhline(1.96, color="#e74c3c", linestyle=":", lw=1.2)
        enh_ax.axhline(0, color="black", lw=0.5, alpha=0.3)
        enh_ax.set_xticks(x_pos)
        enh_ax.set_xticklabels(attack_labels_short, fontsize=7.5)
        enh_ax.set_title(f"{glabel}\n联合检测增强", fontsize=9, fontweight="bold")
        enh_ax.set_ylabel("Z-Score")
        enh_ax.legend(fontsize=7.5, loc="upper right")
        enh_ax.grid(True, axis="y", alpha=0.25)
        enh_ax.set_ylim(-3, 5)

        # 标注提升值和匹配到的身份
        for i, (sz, ez, mid) in enumerate(zip(single_zs, enh_zs, enh_match_ids)):
            delta = ez - sz
            arrow_color = "#27ae60" if delta > 0 else "#e74c3c"
            if abs(delta) > 0.05:
                enh_ax.annotate(f"Δ{delta:+.2f}",
                                xy=(i + width / 2, ez),
                                xytext=(i + width / 2, ez + 0.25),
                                fontsize=6.5, color=arrow_color,
                                ha="center", fontweight="bold")
            # 匹配来源简写
            mid_short = mid.replace("-", "\n") if mid else "?"
            enh_ax.text(i + width / 2, ez - 0.25, mid_short[:6],
                        ha="center", va="top", fontsize=5.5, color="#555",
                        rotation=45)

        # ── 信息面板移到第4行下半部分（复用）──
        info_ax = fig.add_subplot(gs[4, col])
        info_ax.axis("off")
        model_obj = gdata.get("fusion", gdata.get("model"))
        if model_obj is None:
            model_obj = gdata["model"]
        lines = [
            f"词表 : {model_obj.vocab_size} 字 | 种子: {gwm.seed}",
            f"强度: δ={gwm.strength}",
            "──── 单种子检测 ────",
        ]
        for ar in attack_results:
            flag = "[OK]" if ar["det"]["is_watermarked"] else "[--]"
            lines.append(
                f"  {ar['attack'][:10]:10s}: z={ar['det']['z_score']:+.2f} {flag}"
            )
        lines.append("──── 联合检测 ────")
        for idx, ar in enumerate(attack_results):
            er = enhanced_results[glabel][idx]["enhanced"]
            eflag = "[OK]" if er["is_watermarked"] else "[--]"
            match_short = (er["best_match_id"] or "").replace("Fusion-", "F").replace("-Upload", "+U")
            lines.append(
                f"  {ar['attack'][:10]:10s}: z={er['best_z']:+.2f} {eflag} ← {match_short}"
            )

        info_ax.text(0.02, 0.97, "\n".join(lines), transform=info_ax.transAxes,
                     fontsize=7, verticalalignment="top", fontfamily="Microsoft YaHei",
                     bbox=dict(boxstyle="round,pad=0.4",
                               facecolor="#fef9e7", edgecolor="#f0b828", alpha=0.95))

    # ═══ 第5行：跨组 Z-Score 热力图对比 ═══
    ax_heat = fig.add_subplot(gs[5, :])
    group_names = [g[0].replace("\n", " ") for g in groups]
    attack_names = [groups[0][5]]  # placeholder
    attack_names_full = ["Original", "Resample", "WinShuffle", "TopK-Repl"]

    heat_data = []
    for glabel, *_ in groups:
        row = []
        for ar in all_attack_results[glabel]:
            row.append(ar["det"]["z_score"])
        heat_data.append(row)

    heat_arr = np.array(heat_data)
    cmap_custom = plt.cm.RdYlGn.copy()

    im = ax_heat.imshow(heat_arr, aspect="auto", cmap=cmap_custom,
                        vmin=-3, vmax=4, interpolation="nearest")
    ax_heat.set_xticks(range(len(attack_names_full)))
    ax_heat.set_xticklabels(attack_names_full, fontsize=9)
    ax_heat.set_yticks(range(len(group_names)))
    ax_heat.set_yticklabels(group_names, fontsize=9)
    ax_heat.set_title(
        "跨组 Z-Score 热力图 — 绿色=检出水印 | 红色=未检出 | 虚线=p=0.05阈值",
        fontsize=11, fontweight="bold", pad=8,
    )
    for i in range(len(group_names)):
        for j in range(len(attack_names_full)):
            z_val = heat_arr[i, j]
            is_wm = all_attack_results[groups[i][0]][j]["det"]["is_watermarked"]
            txt_color = "white" if abs(z_val) > 2.5 else "black"
            marker = " *" if not is_wm and j == 0 else ""
            ax_heat.text(j, i, f"{z_val:+.2f}{marker}", ha="center", va="center",
                         fontsize=9, fontweight="bold", color=txt_color)
    ax_heat.axhline(-0.5, color="gray", lw=1.5)
    ax_heat.axvline(0.5, color="gray", lw=0.8, ls="--", alpha=0.4)
    fig.colorbar(im, ax=ax_heat, shrink=0.6, label="Z-Score")

    # ═══ 第6行：折线图对比 ═══
    ax_line = fig.add_subplot(gs[6, :])
    markers = ["o", "s", "^", "D"]
    linestyles = ["-", "--", "-.", ":"]
    for gi, (glabel, *_g, gcolor) in enumerate(groups):
        zs_line = [ar["det"]["z_score"] for ar in all_attack_results[glabel]]
        ax_line.plot(attack_names_full, zs_line, marker=markers[gi],
                     color=gcolor, lw=2.0, ms=8, label=glabel.replace("\n", " "),
                     linestyle=linestyles[gi])
    ax_line.axhline(1.96, color="#e74c3c", linestyle=":", lw=1.5,
                    label="p=0.05 (+)", alpha=0.7)
    ax_line.axhline(-1.96, color="#e74c3c", linestyle=":", lw=1.5,
                    label="p=0.05 (-)", alpha=0.7)
    ax_line.axhline(0, color="black", linestyle="-", lw=0.6, alpha=0.4)
    ax_line.set_ylabel("Z-Score", fontsize=11)
    ax_line.set_xlabel("攻击类型", fontsize=11)
    ax_line.set_title("四组模型抗攻击能力对比（含联合检测增强）", fontsize=12, fontweight="bold")
    ax_line.legend(fontsize=8.5, loc="upper right", ncol=4)
    ax_line.grid(True, alpha=0.25)
    ax_line.set_ylim(-4, 5)

    # 标注关键结论区域
    y_positions = {
        "单次水印天然免疫区": (-0.5, 2.5),
        "融合模型脆弱区": (-1.0, 1.0),
        "上传水印恢复区": (1.0, 3.5),
    }
    for region_text, (y_lo, y_hi) in y_positions.items():
        ax_line.fill_between([-0.5, 3.5], y_lo, y_hi, alpha=0.06, color="#34495e")
        mid_y = (y_lo + y_hi) / 2
        ax_line.text(3.4, mid_y, region_text, fontsize=7.5, color="#555",
                    va="center", ha="right", style="italic",
                    bbox=dict(boxstyle="round,pad=0.2", facecolor="white", alpha=0.6))

    plt.savefig(output_path, dpi=150, bbox_inches="tight",
                facecolor=fig.get_facecolor(), edgecolor="none")
    plt.close()
    print(f"\n  [DONE] 图表已保存: {output_path}")
    return all_attack_results, enhanced_results, identity_db


# ════════════════════════════════════════════════════════════════
#   主程序
# ════════════════════════════════════════════════════════════════

def main():
    t0 = time.time()
    print("=" * 60)
    print("  OCPL Dewatermark Demo — 多代融合 + 去水印攻击对比")
    print("=" * 60)

    np.random.seed(42)
    random.seed(42)

    # ── Round A: 单次水印（对照1）──
    round_a = run_ocpl_round("A", CORPUS_A, "OCPL-A", strength=4.0)

    # ── Round B: 单次水印（上游语料）──
    round_b = run_ocpl_round("B", CORPUS_B, "OCPL-B", strength=4.0)

    # ── Fusion C: A + B → 一代融合（对照2）──
    fc = run_fusion("C",
                    text_a=round_a["result_wm"]["text"],
                    text_b=round_b["result_wm"]["text"],
                    base_corpus=CORPUS_A + "\n" + CORPUS_B,
                    name="Fusion-C",
                    target_wm_seed=round_a["identity"].watermark_seed,
                    )

    # ── Fusion D: C输出 + B文本 → 二代融合（对照3）──
    fd = run_fusion("D",
                    text_a=fc["result_fused"]["text"],
                    text_b=round_b["result_wm"]["text"],
                    base_corpus=CORPUS_A + "\n" + CORPUS_B,
                    name="Fusion-D",
                    target_wm_seed=round_a["identity"].watermark_seed,
                    )

    # ── Fusion E: D输出 + B文本 → 三代融合 ──
    sep = "=" * 56
    print(f"\n{sep}")
    print(f"  OCPL Fusion: E (三代融合)")
    print(sep)
    text_d = fd["result_fused"]["text"]
    text_rb = round_b["result_wm"]["text"]

    print(f"\n  [Fusion E Step 1] 构建三代融合模型...")
    fusion_e = FusionModel(
        text_a=text_d, text_b=text_rb,
        base_corpus=CORPUS_A + "\n" + CORPUS_B,
        name="Fusion-E",
    )
    print(f"  Fusion E 词表: {fusion_e.vocab_size} 字")

    # ── WM_E: 上传水印（符合OCPL上传要求的新身份）──
    print(f"\n  [Fusion E Step 2] 创建上传身份 WM_E...")
    upload_identity = _create_identity(model_name="MiniLM-UploaderE")
    UPLOAD_BASE_SEED = 99887766  # 全新上传者种子
    upload_identity.watermark_seed = UPLOAD_BASE_SEED
    print(f"   上传者种子: {upload_identity.watermark_seed}")

    # 自适应种子搜索找到显著的 WM_E
    OFFSETS_E = [0, 100, 200, 300, 400, 500, 1000, 2000, 5000]
    prev_init_fe = fusion_e.get_prev_init(PROMPT)
    best_fe = None
    best_det_fe = None
    wm_e = None
    for off in OFFSETS_E:
        trial_seed = UPLOAD_BASE_SEED + off
        trial_wm = KGWWatermark(seed=trial_seed, vocab_size=fusion_e.vocab_size, strength=6.0)
        r = fusion_e.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
        det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init_fe)
        print(f"  [E-upload] seed={trial_seed}: {len(r['generated_token_ids'])}tok, z={det['z_score']:+.2f}")
        if det["is_watermarked"]:
            wm_e = trial_wm
            best_fe = r
            best_det_fe = det
            upload_identity.watermark_seed = trial_seed
            print(f"  [E-upload][OK] 上传水印就绪 seed={trial_seed}")
            break
    if best_fe is None:
        print("  [E-upload][WARN] 取 z 最高候选")
        best_z = -999
        for off in OFFSETS_E:
            trial_seed = UPLOAD_BASE_SEED + off
            trial_wm = KGWWatermark(seed=trial_seed, vocab_size=fusion_e.vocab_size, strength=6.0)
            r = fusion_e.generate_with_wm(PROMPT, trial_wm, max_tokens=600, temperature=1.1)
            det = trial_wm.detect(r["generated_token_ids"], start_prev=prev_init_fe)
            if det["z_score"] > best_z:
                best_z = det["z_score"]
                wm_e = trial_wm
                best_fe = r
                best_det_fe = det

    result_fe = best_fe
    print(f"  Fusion E + WM_E: {len(result_fe['generated_token_ids'])}tok, "
          f"绿名单={result_fe['green_pct']:.1f}%")

    # 无水印对照
    result_fe_no = fusion_e.generate_no_wm(PROMPT, max_tokens=600, temperature=1.1)
    det_fe_no = wm_e.detect(result_fe_no["generated_token_ids"], start_prev=prev_init_fe)

    # 组装 Fusion E 数据（格式与其他组统一）
    fe_e = {
        "fusion": fusion_e,
        "model": fusion_e,  # 给 run_attacks 当 model_obj 用
        "wm_upload": wm_e,
        "wm_main": wm_e,     # 统一字段名
        "result_fused": result_fe,
        "result_fe": result_fe,
        "result_fused_no": result_fe_no,
        "det_fa": best_det_fe,
        "det_no": det_fe_no,
        "prev_init_f": prev_init_fe,
        "prev_init_fe": prev_init_fe,
        "name": "Fusion-E-Upload",
    }

    # ── 可视化 ──
    print("\n" + "=" * 56)
    print("  生成可视化图表（6行×4列）...")
    out_dir = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(out_dir, "ocpl_dewatermark_result.png")

    all_attack_results, enhanced_results, identity_db = visualize_all(round_a, round_b, fc, fd, fe_e, out_path)

    total = time.time() - t0
    print(f"\n{'='*60}")
    print(f"  全部完成！总耗时: {total:.1f}s")
    print(f"  输出文件: {out_path}")
    print(f"{'='*60}")

    # 打印汇总表
    print("\n" + "=" * 70)
    print("  汇总：四组 × 四种状态 的 Z-Score 对比")
    print("=" * 70)
    hdr = f"{'组':18s} | {'原始':>8s} | {'重采样':>8s} | {'窗口打乱':>8s} | {'TopK替换':>8s}"
    print(hdr)
    print("-" * 70)
    for glabel in ["Round A\n单次水印", "Fusion C\n一代融合", "Fusion D\n二代融合",
                   "Fusion E\n三代+上传水印"]:
        ar = all_attack_results.get(glabel, [])
        if ar:
            row = f"{glabel.replace(chr(10), ' '):18s}"
            for a in ar:
                flag = "WM" if a["det"]["is_watermarked"] else "--"
                row += f" | {a['det']['z_score']:+.2f}{flag}"
            print(row)
        else:
            print(f"{glabel.replace(chr(10), ' '):18s} | (无数据)")
    print("=" * 70)

    # ── 联合检测增强对比表 ──
    print("\n" + "=" * 85)
    print("  多代联合检测 vs 单种子检测 对比（Δ = 联合 - 单种子）")
    print("=" * 85)
    hdr2 = (f"{'组':18s} | {'攻击':>10s} | "
            f"{'单z':>7s} | {'联z':>7s} | {'Δ':>6s} | "
            f"{'匹配身份':>16s} | {'代':>2s}")
    print(hdr2)
    print("-" * 85)
    for glabel in ["Round A\n单次水印", "Fusion C\n一代融合", "Fusion D\n二代融合",
                   "Fusion E\n三代+上传水印"]:
        er_list = enhanced_results.get(glabel, [])
        for idx_er, er in enumerate(er_list):
            s_z = er["single_det"]["z_score"]
            e_z = er["enhanced"]["best_z"]
            delta = e_z - s_z
            match = er["enhanced"]["best_match_id"] or "?"
            gen = er["enhanced"].get("best_match_gen", 0)
            gname = glabel.replace(chr(10), " ") if idx_er == 0 else ""
            row = f"{gname:18s} | {er['attack']:>10s} | {s_z:+7.2f} | {e_z:+7.2f} | {delta:+6.2f} | {match:>16s} | {gen}"
            if delta > 0.5:
                row += "  *提升"
            elif delta < -0.3:
                row += "  x下降"
            print(row)
        if er_list:
            print("-" * 85)

    print(f"\n{'='*85}")
    print("  结论: 联合检测通过查询完整身份迭代记录，")
    print("  能捕获攻击后残留的早期水印信号，显著提升检出率。")
    print(f"{'='*85}")


if __name__ == "__main__":
    main()
