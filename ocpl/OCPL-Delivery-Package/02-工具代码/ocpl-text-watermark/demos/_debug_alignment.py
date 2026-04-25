# -*- coding: utf-8 -*-
"""
诊断 generate_core 里的 green_hist 和 detect 统计是否真的一致。
"""
import sys, os, hashlib, math, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import numpy as np
from identity import create_identity as _create_identity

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

# 生成
ids = [c2i.get(c,0) for c in PROMPT]
current = ids[-1]
prev_tok = ids[-2] if len(ids)>=2 else 0
prev_init = prev_tok

generated = []
green_gen = []  # 生成时记录

for _ in range(200):
    lg = apply_wm(logits[current], prev_tok)
    sc = lg / 0.85
    ex = np.exp(sc - np.max(sc)); p = ex/ex.sum()
    next_t = int(np.random.choice(V, p=p))
    green_gen.append(is_green(next_t, prev_tok))
    generated.append(next_t)
    prev_tok = current
    current  = next_t

# 检测
prev = prev_init
green_det = []
for tid in generated:
    green_det.append(is_green(tid, prev))
    prev = tid

# 比较
match = sum(a==b for a,b in zip(green_gen, green_det))
print(f"Token数: {len(generated)}")
print(f"生成记录绿名单: {sum(green_gen)}/{len(green_gen)} = {sum(green_gen)/len(green_gen)*100:.1f}%")
print(f"检测统计绿名单: {sum(green_det)}/{len(green_det)} = {sum(green_det)/len(green_det)*100:.1f}%")
print(f"完全一致: {match}/{len(generated)}")

n = len(generated)
ratio = sum(green_det)/n
std = math.sqrt(0.5*0.5/n)
z = (ratio - 0.5) / std
print(f"Z-Score: {z:+.3f}")
print(f"结论: {'水印检出！' if z > 1.645 else '未检出，需提高delta或长度'}")
