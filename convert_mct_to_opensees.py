filepath = r"D:\PhD\Opensees_Files\Zone_4\Class_D\M9\M9_3x100_EQX-Y.txt"

with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
    text = f.read()

for sec in ['*MATERIAL', '*NL-PROP', '*IHINGE-PROP', '*THLDCASE', '*GROUND-ACC']:
    idx = text.find(sec)
    if idx != -1:
        end_idx = text.find('\n*', idx + 1)
        print(text[idx:end_idx])
        print("-" * 40)
