path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    lines = f.readlines()

count = 0
# Lines to check (0-indexed): 316, 332, 400, 417
for idx in [316, 332, 400, 417]:
    line = lines[idx]
    if '= trial_wm.detect(' in line and not line.lstrip().startswith('det'):
        # Find the indentation and add 'det  '
        stripped = line.lstrip()
        indent = line[:len(line) - len(stripped)]
        new_line = indent + 'det  ' + stripped
        lines[idx] = new_line
        count += 1
        print(f"Fixed line {idx+1}: {new_line.rstrip()}")
    else:
        print(f"Line {idx+1}: OK or no match: {line.rstrip()[:70]}")

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f"\nTotal fixes applied: {count}")
