"""Adds hand-written templates that the extractor cannot see (text built from several pieces). Lines: `English ::: Spanish`."""
import sys, re
path = '/home/claude/work/src/pokebot/locales/es_data.py'
ns = {}
exec(open(path, encoding='utf-8').read(), {}, ns)
data = ns['TEMPLATES']
added = 0
for line in open(sys.argv[1], encoding='utf-8'):
    line = line.rstrip('\n')
    if not line.strip() or line.startswith('#'): continue
    en, sep, es = line.partition(' ::: ')
    assert sep, line
    es = es.replace('\\n', '\n')
    if sorted(re.findall(r'\{\d+\}', en)) != sorted(re.findall(r'\{\d+\}', es)): print('PLACEHOLDER MISMATCH', en, '=>', es)
    data[en] = es; added += 1
with open(path, 'w', encoding='utf-8') as f:
    f.write('# Generated/maintained with tools/compile_batch.py and tools/add_extra.py - English template -> Spanish template.\nTEMPLATES = {\n')
    for k, v in data.items(): f.write(f'    {k!r}: {v!r},\n')
    f.write('}\n')
print(added, 'extras;', len(data), 'total')
