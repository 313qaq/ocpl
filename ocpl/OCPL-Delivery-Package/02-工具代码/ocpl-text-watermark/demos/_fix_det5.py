path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

import re
count = 0

def replacer(m):
    global count
    indent = m.group(1)
    rest = m.group(2)
    count += 1
    return f"{indent}det  = {rest}"

# Match: start of line, spaces, '=', then spaces and trial_wm.detect(...)
new_content = re.sub(
    r'^(\s+)=(\s+trial_wm\.detect\(.*)$',
    replacer,
    content,
    flags=re.MULTILINE
)

with open(path, 'w', encoding='utf-8') as f:
    f.write(new_content)

print(f"Fixed {count} lines")

# Verify
with open(path, encoding='utf-8') as f:
    v = f.read()
for m in re.finditer(r'trial_wm\.detect', v):
    ls = v.rfind('\n', 0, m.start()) + 1
    le = v.find('\n', m.start())
    ln = v[ls:le]
    num = v[:m.start()].count('\n') + 1
    print(f"  Line {num}: {repr(ln)}")
