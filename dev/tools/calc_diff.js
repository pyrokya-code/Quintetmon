// Compares calc_cases.jsonl (calc_diff.py) with Smogon's damage calculator. See calc_diff.py.
const fs = require('fs'), path = require('path');
const { calculate, Generations, Pokemon, Move, Field } = require('@smogon/calc');
const gen = Generations.get(9);
const STAT = { hp: 'hp', attack: 'atk', defense: 'def', 'special-attack': 'spa', 'special-defense': 'spd', speed: 'spe' };
const conv = (o) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [STAT[k] || k, v]));
const WX = { rain: 'Rain', sun: 'Sun', sand: 'Sand', snow: 'Snow' };
const TR = { electric: 'Electric', grassy: 'Grassy', psychic: 'Psychic', misty: 'Misty' };
const lines = fs.readFileSync(path.join(__dirname, 'calc_cases.jsonl'), 'utf8').trim().split('\n').filter(Boolean);
let stats = 0, dmg = 0, ok = 0, skipped = 0;
const tally = {};
const mk = (s) => {
  const name = gen.species.get(s.species) ? s.species : s.species.split('-')[0];
  if (!gen.species.get(name)) return null;
  // the calc compares proper names ("Levitate", "Life Orb"), not ids
  const item = s.item && gen.items.get(s.item) ? gen.items.get(s.item).name : undefined;
  const ab = s.ability && gen.abilities.get(s.ability) ? gen.abilities.get(s.ability).name : undefined;
  return new Pokemon(gen, name, { level: s.level, nature: s.nature[0].toUpperCase() + s.nature.slice(1), ivs: conv(s.ivs),
    evs: conv(s.evs), ability: ab, item, boosts: s.boosts, status: s.status || '' });
};
for (const line of lines) {
  const c = JSON.parse(line);
  const a = mk(c.att), d = mk(c.dfn);
  if (!a || !d || !gen.moves.get(c.move)) { skipped++; continue; }
  // stats first: the formula's inputs
  let statBad = false;
  for (const [who, p, s] of [['att', a, c.att], ['dfn', d, c.dfn]]) {
    for (const [k, v] of Object.entries(s.stats)) {
      if (p.rawStats[STAT[k]] !== v) { statBad = true; console.log(`STAT ${who} ${s.name} (${s.species}) ${k}: ours ${v}, calc ${p.rawStats[STAT[k]]}`); }
    }
  }
  if (statBad) { stats++; continue; }
  const field = new Field({ weather: WX[c.field.weather], terrain: TR[c.field.terrain],
    defenderSide: { isReflect: c.field.reflect, isLightScreen: c.field.light_screen } });
  let r;
  try { r = calculate(gen, a, d, new Move(gen, c.move, { isCrit: c.crit }), field); } catch (e) { skipped++; continue; }
  const theirs = Array.isArray(r.damage) ? r.damage : [r.damage];
  if (theirs.length !== 16 || theirs.some((x) => Array.isArray(x))) { skipped++; continue; }
  const ours = [...c.ours].sort((x, y) => x - y), th = [...theirs].map((x) => Math.max(x, x === 0 ? 0 : 1));
  if (JSON.stringify(ours) === JSON.stringify(th)) { ok++; continue; }
  dmg++;
  const key = `${c.move_name} | ${c.att.ability} | ${c.att.item} -> ${c.dfn.ability} | ${c.dfn.item}`;
  tally[key] = (tally[key] || 0) + 1;
  console.log(`DMG ${c.att.name} -> ${c.dfn.name}: ${c.move_name}${c.crit ? ' (crit)' : ''} [${c.att.ability}/${c.att.item || '-'} vs ${c.dfn.ability}/${c.dfn.item || '-'}] wx=${c.field.weather} tr=${c.field.terrain} refl=${c.field.reflect} ls=${c.field.light_screen} brn=${!!c.att.status} boosts=${JSON.stringify(c.att.boosts)}/${JSON.stringify(c.dfn.boosts)}\n    ours ${ours[0]}-${ours[15]}  calc ${th[0]}-${th[15]}  (${r.desc()})`);
}
console.log(`\n${ok} match, ${dmg} damage mismatches, ${stats} stat mismatches, ${skipped} skipped`);
