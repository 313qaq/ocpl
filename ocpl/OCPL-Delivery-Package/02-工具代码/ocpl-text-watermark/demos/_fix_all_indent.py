path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    lines = f.readlines()

# Fix all indentation in the file by running auto-formatter logic
# The issue: lines inside for/if blocks that were at wrong indent levels

count = 0
for idx in range(len(lines)):
    line = lines[idx]
    stripped = line.lstrip()
    
    # Fix lines that should be at 12-space indent (inside if block)
    # but are currently at wrong indent due to our earlier fixes
    if stripped.startswith(('wm_a_ho', 'best_result', 'best_det_fa',
                             'best_z', 'wm_e', 'identity_e.',
                             'best_det')):
        # These should be at 12-space indent (inside 'if best_result is None' block)
        if not stripped.startswith('        '):  # not already 8-space
            new_line = '            ' + stripped  # 12 spaces
            if new_line != line:
                lines[idx] = new_line
                count += 1
                print(f"Fixed line {idx+1} -> 12sp: {stripped[:60]}")

with open(path, 'w', encoding='utf-8') as f:
    f.writelines(lines)

print(f"\nTotal fixed: {count}")

# Now verify by trying to compile
import py_compile
try:
    py_compile.compile(path, doraise=True)
    print("Syntax OK!")
except py_compile.PyCompileError as e:
    print(f"Compile error: {e}")
