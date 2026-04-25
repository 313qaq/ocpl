path = 'E:/ocpl-text-watermark/demos/ocpl_dewatermark_demo.py'
with open(path, encoding='utf-8') as f:
    content = f.read()

fixes = [
    # Line 316: "           = trial_wm.detect" -> "        det  = trial_wm.detect"
    ("           = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)  # [D/E main loop]",
     "        det  = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)"),
    
    # Line 332: "               = trial_wm.detect" -> "            det  = trial_wm.detect"
    ("               = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)  # fallback",
     "            det  = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)"),
    
    # Line 400: "           = trial_wm.detect" -> "        det  = trial_wm.detect"
    ("           = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)  # E-WM loop",
     "        det  = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)"),
    
    # Line 417: "               = trial_wm.detect" -> "            det  = trial_wm.detect"
    ("               = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)  # E-WM fallback",
     "            det  = trial_wm.detect(r[\"generated_token_ids\"], start_prev=prev_init)"),
]

count = 0
for old, new in fixes:
    if old in content:
        content = content.replace(old, new, 1)
        count += 1
        print(f"Fixed: {new[:50]}...")
    else:
        print(f"NOT FOUND: {old[:60]}...")

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print(f"\nTotal fixes applied: {count}")
