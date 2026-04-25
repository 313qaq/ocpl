path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

# Show exact bytes around the problematic areas
import re
# Find all lines that have "= trial_wm.detect" but don't start with "det" after stripping
for m in re.finditer(r'.*trial_wm\.detect.*', content):
    start = max(0, m.start() - 20)
    end = min(len(content), m.end() + 20)
    snippet = content[start:end]
    line_num = content[:m.start()].count('\n') + 1
    # Check if this line has a variable name before =
    line_start = content.rfind('\n', 0, m.start()) + 1
    line = content[line_start:content.find('\n', m.start())]
    print(f"Line {line_num}: {repr(line)}")
