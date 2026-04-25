path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    lines = f.readlines()

# Show lines 314-320 (1-indexed 315-321) with visible whitespace
for i in range(313, 321):
    line = lines[i]
    print(f"Line {i+1} ({len(line)} chars): {repr(line)}")
