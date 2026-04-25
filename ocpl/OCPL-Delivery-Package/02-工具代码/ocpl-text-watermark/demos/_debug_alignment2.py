# -*- coding: utf-8 -*-
"""
修正版诊断：理清 prev 链语义
"""
import sys, os, hashlib, math, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np

np.random.seed(0); random.seed(0)

CORPUS = "开源文化生产许可证是一套促进AI生成内容自由流通与溯源的开放许可框架它要求所有衍生作品保留原始身份水印并允许公众通过标准化工具验证内容来源数字时代的知识生产应当遵循开放透明可追溯的原则每一个参与文化生产的个体都拥有对自己创作成果的署名权和溯源权"
PROMPT = "开源文化"

chars = sorted(set(CORPUS))
c2i = {c:i for i,c in enumerate(chars)}
i2c = {i:c for c,i in c2i.items()}
V = len(chars)

trans = np.ones((V,V)) * 0.1
for i in range(len(CORPUS)-1):
    trans[c2i.get(CORPUS[i],0), c2i.get(CORPUS[i+1],0)] += 1
probs = trans / trans.sum(axis=1, keepdims=True)
logits = np.log(probs + 1e-10)

SEED = 12345678
DELTA = 4.0

def is_green(tid, prev, seed=SEED):
    h = hashlib.sha256()
    h.update(f"kgw-ocpl-{seed}-{prev}".encode())
    h.update(str(tid).encode())
    return (int(h.hexdigest(),16) % 100) < 50

def apply_wm(raw_logits, prev):
    lg = raw_logits.copy()
    for i in range(V):
        if is_green(i, prev):
            lg[i] += DELTA
    return lg

# 生成，同时记录每步的 current（用于检测器的 prev）
ids = [c2i.get(c,0) for c in PROMPT]
current = ids[-1]
prev_tok = ids[-2] if len(ids)>=2 else 0

generated = []
current_history = []  # 每步采样时的 current（即检测器的 prev）
green_gen = []

for _ in range(200):
    lg = apply_wm(logits[current], prev_tok)
    sc = lg / 0.85
    ex = np.exp(sc - np.max(sc)); p = ex/ex.sum()
    next_t = int(np.random.choice(V, p=p))

    green_gen.append(is_green(next_t, prev_tok))  # prev_tok == current (before swap)
    current_history.append(current)               # 记录本步的 current
    generated.append(next_t)

    prev_tok = current
    current  = next_t

# 方案1：用 current_history 作为 prev（正确的检测方式）
green_det_correct = []
for i, tid in enumerate(generated):
    prev = current_history[i]
    green_det_correct.append(is_green(tid, prev))

# 方案2：用 generated[i-1] 作为 prev（错误的方式）
green_det_wrong = []
prev = ids[-2] if len(ids)>=2 else 0
for tid in generated:
    green_det_wrong.append(is_green(tid, prev))
    prev = tid  # <-- 这里 prev 变成了 next_t，而不是 current

print("=== 一致性分析 ===")
print(f"生成时记录 (green_gen):      {sum(green_gen)}/{len(green_gen)} = {sum(green_gen)/len(green_gen)*100:.1f}%")
print(f"检测方案1 (current_history): {sum(green_det_correct)}/{len(green_det_correct)} = {sum(green_det_correct)/len(green_det_correct)*100:.1f}%")
print(f"检测方案2 (generated[i-1]):  {sum(green_det_wrong)}/{len(green_det_wrong)} = {sum(green_det_wrong)/len(green_det_wrong)*100:.1f}%")
print()
m1 = sum(a==b for a,b in zip(green_gen, green_det_correct))
m2 = sum(a==b for a,b in zip(green_gen, green_det_wrong))
print(f"green_gen vs 方案1 一致率: {m1}/{len(generated)} = {m1/len(generated)*100:.1f}%")
print(f"green_gen vs 方案2 一致率: {m2}/{len(generated)} = {m2/len(generated)*100:.1f}%")

n = len(generated)
for name, gd in [("方案1(correct)", green_det_correct), ("方案2(wrong)", green_det_wrong)]:
    ratio = sum(gd)/n
    std = math.sqrt(0.5*0.5/n)
    z = (ratio - 0.5) / std
    print(f"\n{name}: ratio={ratio*100:.1f}% z={z:+.3f} {'[WM检出]' if z>1.645 else '[未检出]'}")
