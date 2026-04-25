import subprocess, sys
result = subprocess.run(
    [sys.executable, '-X', 'utf8',
     'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'],
    capture_output=True, text=True, encoding='utf-8', errors='replace'
)
print("=== STDOUT ===")
print(result.stdout[-3000:] if len(result.stdout) > 3000 else result.stdout)
print("\n=== STDERR (last 2000) ===")
print(result.stderr[-2000:] if result.stderr and len(result.stderr) > 2000 else result.stderr)
print(f"\nReturn code: {result.returncode}")
