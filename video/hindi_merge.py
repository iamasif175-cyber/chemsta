import json, sys, re, glob
ch, pref = sys.argv[1], sys.argv[2]
keys = list(json.load(open(f'hindi/{ch}.todo.json')))
M = {}
for f in sorted(glob.glob(f'/tmp/hi/{pref}_*.txt')):
    for ln in open(f, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln.strip(): continue
        i, t = ln.split('|', 1); M[keys[int(i)]] = t.strip()
missing = [i for i, k in enumerate(keys) if k not in M]
assert not missing, missing
bad = [v for v in M.values() if re.search(r'[A-Za-z0-9]', v)]
print(len(M), 'lines; with latin/digits:', len(bad), bad[:3])
json.dump(M, open(f'hindi/{ch}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
