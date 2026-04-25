# -*- coding: utf-8 -*-
"""扫描哪些 seed 在 Model-B 词表下能产生显著 z 值"""
import hashlib, math
import numpy as np

CORPUS_B = "人工智能生成内容的版权归属是当代法律体系面临的最大挑战之一传统版权法建立在人类创作者的基础上而AI系统的涌现彻底重塑了这一假设我们需要一种全新的框架来处理机器辅助创作的所有权问题数字公地的概念提供了一种可能的解决方案当创作者选择将其作品贡献给数字公地时他们保留追踪和溯源的权利但放弃独占控制这种模式既尊重创作者的劳动也促进了知识的自由流通区块链技术可以为每一份贡献提供不可篡改的时间戳和身份证明"
PROMPT = "开源文化"

chars = sorted(set(CORPUS_B))
c2i = {c:i for i,c in enumerate(chars)}
V = len(chars)

trans = np.ones((V,V))*0.1
for i in range(len(CORPUS_B)-1):
    trans[c2i.get(CORPUS_B[i],0), c2i.get(CORPUS_B[i+1],0)] += 1
probs = trans / trans.sum(axis=1, keepdims=True)
logits_m = np.log(probs + 1e-10)

DELTA = 6.0

def is_green(tid, prev, seed):
    h = hashlib.sha256()
    h.update(f"kgw-ocpl-{seed}-{prev}".encode())
    h.update(str(tid).encode())
    return (int(h.hexdigest(),16) % 100) < 50

def run(seed, n_runs=3):
    np.random.seed(seed % (2**32))
    zs = []
    for _ in range(n_runs):
        ids = [c2i.get(c,0) for c in PROMPT]
        current = ids[-1]; prev_tok = ids[-2] if len(ids)>=2 else 0
        prev_init = prev_tok
        generated = []
        for _ in range(300):
            lg = logits_m[current].copy()
            for i in range(V):
                if is_green(i, prev_tok, seed): lg[i] += DELTA
            sc = lg/1.1; ex=np.exp(sc-np.max(sc)); p=ex/ex.sum()
            next_t = int(np.random.choice(V, p=p))
            generated.append(next_t)
            prev_tok = current; current = next_t
        
        prev = prev_init; gc = 0
        for tid in generated:
            if is_green(tid, prev, seed): gc += 1
            prev = tid
        n = len(generated)
        ratio = gc/n; z = (ratio-0.5)/math.sqrt(0.25/n)
        zs.append(z)
    return sum(zs)/len(zs)

candidates = [12345678, 99887766, 55443322, 13579246, 24681357,
              31415926, 27182818, 16180339, 99999999, 11111111,
              42424242, 77777777, 10000001, 98765432, 11223355]

print("seed         avg_z   status")
for seed in candidates:
    z = run(seed)
    status = "<<< SIGNIFICANT" if z > 1.645 else ""
    print(f"{seed:12d}  {z:+.3f}  {status}")
