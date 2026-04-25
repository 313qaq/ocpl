import py_compile
try:
    py_compile.compile(r'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py', doraise=True)
    print('SYNTAX OK')
except py_compile.PyCompileError as e:
    print(f'SYNTAX ERROR: {e}')
