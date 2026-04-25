path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

# Fix the 4 broken lines - they start with spaces then '='
# Line 316: "           = trial_wm.detect..." -> "        det  = trial_wm.detect..."
# Use regex to find and fix these patterns

import re

def fix_line(match):
    full_match = match.group(0)
    # The match includes some leading context. Find the actual assignment line.
    lines = full_match.split('\n')
    new_lines = []
    for line in lines:
        stripped = line.lstrip()
        if stripped.startswith('= trial_wm.detect('):
            indent = line[:len(line) - len(stripped)]
            new_lines.append(indent + 'det  ' + stripped)
        else:
            new_lines.append(line)
    return '\n'.join(new_lines)

# Pattern: find lines that start with whitespace then = trial_wm.detect
count = 0
new_content = re.sub(
    r'^(\s+)=(\s+trial_wm\.detect\(.*\)$',
    lambda m: m.group(1) + 'det  =' + m.group(2),
    content,
    flags=re.MULTILINE
)

with open(path, 'w', encoding='utf-8') as f:
    f.write(new_content)

# Verify
with open(path, encoding='utf-8') as f:
    verify = f.read()
for m in re.finditer(r'.*trial_wm\.detect.*', verify):
    line_start = verify.rfind('\n', 0, m.start()) + 1
    line_end = verify.find('\n', m.start())
    line = verify[line_start:line_end]
    line_num = verify[:m.start()].count('\n') + 1
    print(f"Line {line_num}: {repr(line)}")
