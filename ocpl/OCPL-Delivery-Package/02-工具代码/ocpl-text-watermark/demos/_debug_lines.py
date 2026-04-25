lines = open('E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py', encoding='utf-8').readlines()
# Check lines around 316, 332, 400, 417
for i in [315, 316, 331, 332, 399, 400, 416, 417]:
    print(f"Line {i+1}: {repr(lines[i])}")
