path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    lines = f.readlines()

count = 0
for idx in [315, 316, 331, 332, 399, 400, 416, 417]:
    line = lines[idx]
    stripped = line.lstrip()
    leading = len(line) - len(stripped)
    
    if 'det' in stripped[:10] and '= trial_wm.detect' in stripped:
        # This is a det assignment - should be 8-space indent (same level as 'r = ...')
        new_line = '        ' + stripped  # 8 spaces
        lines[idx] = new_line
        count += 1
        print(f"Fixed line {idx+1}: indent {leading} -> 8 | {new_line.rstrip()[:70]}")
    else:
        print(f"Line {idx+1}: indent={leading} | {line.rstrip()[:70]}")

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(lines)
print(f"\nTotal fixed: {count}")
