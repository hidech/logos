// Reads tokens.css and measures WCAG 2.x contrast of text/markers on surfaces,
// and color separation under simulated color blindness (Machado 2009, severity 1.0).
// Usage: node scripts/contraste.mjs   (exits with code 1 if anything is below the minimum)
import {readFileSync} from 'node:fs';
import {contrast, simulate, dE, over} from './color.mjs';
const css = readFileSync(new URL('../tokens.css', import.meta.url), 'utf8');
const block = sel => { const i = css.indexOf(sel+' {'); const s = css.indexOf('{', i), e = css.indexOf('}', s); const o = {};
  for (const m of css.slice(s, e).matchAll(/--([\w-]+):\s*(#[0-9A-Fa-f]{6})/g)) o[m[1]] = m[2].toUpperCase(); return o; };
const themes = { Dark: block(':root, [data-theme="dark"]'), Light: block('[data-theme="light"]') };
const fmt = r => r.toFixed(2).padStart(5);
const lvl = (r, min) => r >= 7 ? 'AAA' : r >= 4.5 ? 'AA' : r >= 3 ? (min===3?'AA (UI)':'large text only') : 'FAIL';
let fails = 0;
for (const [name, t] of Object.entries(themes)) {
  console.log(`\n### ${name} theme\n`);
  console.log('| Foreground | Background | Ratio | Level |\n|---|---|---|---|');
  const row = (fg, bg, min=4.5) => { const r = contrast(t[fg], t[bg]); if (r < min) fails++; console.log(`| ${fg} ${t[fg]} | ${bg} ${t[bg]} | ${fmt(r)} | ${lvl(r,min)}${r<min?' ❌':''} |`); };
  for (const fg of ['text','text-2','text-3']) for (const bg of ['bg','surface-1','surface-2','surface-3']) row(fg, bg);
  row('on-primary','primary');
  for (const fg of ['spk-1','spk-2','spk-3','spk-4','mk-fallacy','mk-argument','mk-evidence','mk-tactic','ans-yes','ans-dodge','ans-other','ok','warn','danger','info','measured','observed']) { row(fg,'bg'); row(fg,'surface-2'); }
  row('focus','bg',3); row('focus','surface-2',3);
  row('line-input','bg',3); row('line-input','surface-1',3); row('on-well','well');
  console.log('\n| Text on tinted chip | Ratio |\n|---|---|');
  for (const k of ['mk-fallacy','mk-argument','mk-evidence','mk-tactic','spk-1','spk-2','spk-3','spk-4']) {
    const chip = over(t[k], name==='Dark'?0.14:0.08, t['surface-2']); const r1 = contrast(t[k], chip), r2 = contrast(t.text, chip);
    if (r1 < 4.5) fails++; console.log(`| ${k} on its chip ${chip} | ${fmt(r1)} (${lvl(r1)}) · body text ${fmt(r2)} |`);
  }
  console.log('\n| Group | Vision | Minimum pairwise ΔE (OKLab) | Closest pair |\n|---|---|---|---|');
  for (const [g, keys] of [['Speakers',['spk-1','spk-2','spk-3','spk-4']],['Markers',['mk-fallacy','mk-argument','mk-evidence','mk-tactic']]])
    for (const v of ['normal','protan','deutan','tritan']) { let mn=1e9, p=''; for (let i=0;i<keys.length;i++) for (let j=i+1;j<keys.length;j++){ const d=dE(simulate(t[keys[i]],v),simulate(t[keys[j]],v)); if(d<mn){mn=d;p=keys[i]+' / '+keys[j];} }
      console.log(`| ${g} | ${v} | ${mn.toFixed(1)} | ${p} |`); }
}
console.log(`\nFailures: ${fails}`);
process.exitCode = fails ? 1 : 0;
