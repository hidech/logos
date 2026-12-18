// Checks that the literal values repeated in tailwind.v4.css match tokens.css.
import {readFileSync} from 'node:fs';
const read = f => readFileSync(new URL('../'+f, import.meta.url), 'utf8');
const grab = (css, k) => (css.match(new RegExp(`--${k}:\\s*([^;]+);`)) || [])[1]?.trim();
const t = read('tokens.css'), w = read('tailwind.v4.css'); let bad = 0;
for (const k of ['font-display','font-sans','font-mono','radius-xs','radius-sm','radius-md','radius-lg','radius-xl','ease-out','ease-in-out']) {
  const a = grab(t,k), b = grab(w.slice(w.indexOf('@theme {')),k); if (a !== b) { bad++; console.log('OUT OF SYNC', k, a, '!=', b); }
}
console.log(bad ? `${bad} differences` : 'tokens.css and tailwind.v4.css are in sync'); process.exitCode = bad ? 1 : 0;
