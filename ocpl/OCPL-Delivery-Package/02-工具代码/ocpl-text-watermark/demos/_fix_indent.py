path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

import re

# Fix "det  =  " -> "det  = " (double space before =)
old_count = content.count('det  =  ')
new_content = content.replace('det  =  ', 'det  = ')

# Also check for other variations
print(f"Fixed {old_count - new_content.count('det  =  ') if old_count > new_content.count('det  =  ') else 0} double-space issues")

with open(path, 'w', encoding='utf-8') as f:
    f.write(new_content)

# Verify the problematic lines
with open(path, encoding='utf-8') as f:
    v = f.read()
for idx in [315, 316, 331, 332, 399, 400, 416, 417]:
    line = v.split('\n')[idx]
    print(f"Line {idx+1}: {repr(line)}")
