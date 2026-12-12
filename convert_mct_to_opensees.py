filepath = r"D:\PhD\Opensees_Files\Zone_4\Class_D\M9\M9_3x100_EQX-Y.txt"

with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
    lines = f.readlines()

target_secs = ['*MATERIAL', '*SECTION', '*FIBER-DIVISION', '*DGN-CONC', '*DGN-SECT', '*THLDCASE', '*GROUND-ACC', '*TIME-HISTORY-GLOBAL']
curr = None
samples = {k: [] for k in target_secs}

for line in lines:
    s = line.strip()
    if not s or s.startswith(';'):
        continue
    if s.startswith('*'):
        curr = s.split(',')[0].split(';')[0].strip().upper()
    elif curr in samples:
        samples[curr].append(s)

for k, v in samples.items():
    if v:
        print(f"\n=== {k} ===")
        for row in v[:20]:
            print(" ", row)
