path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    lines = f.readlines()

count = 0
for idx in [316, 332, 400, 417]:
    line = lines[idx]
    # Check if it starts with extra indentation (more than the 8-space block indent)
    stripped = line.lstrip()
    if stripped.startswith('det'):
        # Fix: use 8-space indent (standard for this level)
        lines[idx] = '        ' + stripped
        count += 1
        print(f"Fixed line {idx+1}: {repr(lines[idx].rstrip())}")

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(lines)
print(f"\nTotal fixed: {count}")
