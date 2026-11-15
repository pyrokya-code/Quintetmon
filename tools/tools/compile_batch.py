import json, sys, re
num = {n: t for n, t, _ in json.load(open('/tmp/num.json'))}
out = {}
for line in open(sys.argv[1], encoding='utf-8'):
    line = line.rstrip('\n')
    if not line.strip() or line.startswith('#'): continue
    n, _, es = line.partition('|')
    n = int(n); es = es.replace('\\n', '\n')
    en = num[n]
    a = sorted(re.findall(r'\{\d+\}', en)); b = sorted(re.findall(r'\{\d+\}', es))
    if a != b: print('PLACEHOLDER MISMATCH', n, en, '=>', es)
    out[en] = es
existing = {}
try:
    exec(open('/home/claude/work/src/pokebot/locales/es_data.py', encoding='utf-8').read(), {}, existing)
    existing = existing.get('TEMPLATES', {})
except FileNotFoundError: pass
existing.update(out)
with open('/home/claude/work/src/pokebot/locales/es_data.py', 'w', encoding='utf-8') as f:
    f.write('# Generated/maintained with tools/compile_batch.py - English template -> Spanish template.\nTEMPLATES = {\n')
    for k, v in existing.items(): f.write(f'    {k!r}: {v!r},\n')
    f.write('}\n')
print(len(out), 'added;', len(existing), 'total')
