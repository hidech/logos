// EXPLORATORY palette search (random, non-deterministic): generates N OKLCH combinations within hue
// ranges, discards those below the minimum contrast on the background, and keeps the one that maximizes
// the minimum pairwise distance (ΔE OKLab) under normal vision and simulated protan/deutan/tritan.
// It was a starting point; the final values were tuned by hand and are MEASURED with contraste.mjs.
// Usage: node scripts/buscar-paleta.mjs '#0E0E0F' '[[230,265],[60,90],[340,375],[170,200]]' '[0.55,0.92,5.5]' 60000
import {contrast, simulate, dE} from './color.mjs';
const toHex = (L,C,h) => { const a=C*Math.cos(h*Math.PI/180), b=C*Math.sin(h*Math.PI/180);
  const l=(L+0.3963377774*a+0.2158037573*b)**3, m=(L-0.1055613458*a-0.0638541728*b)**3, s=(L-0.0894841775*a-1.2914855480*b)**3;
  const rgb=[4.0767416621*l-3.3077115913*m+0.2309699292*s, -1.2684380046*l+2.6097574011*m-0.3413193965*s, -0.0041960863*l-0.7034186147*m+1.7076147010*s];
  if (rgb.some(c=>c<-0.001||c>1.001)) return null;
  return '#'+rgb.map(c=>{c=Math.min(1,Math.max(0,c)); c=c<=0.0031308?12.92*c:1.055*c**(1/2.4)-0.055; return Math.round(c*255).toString(16).padStart(2,'0');}).join(''); };
const [bg, hues, Lr, N=60000] = [process.argv[2], JSON.parse(process.argv[3]), JSON.parse(process.argv[4]), Number(process.argv[5]||60000)];
const score = cs => { let mn=1e9; for (const t of ['normal','protan','deutan','tritan']) for (let i=0;i<cs.length;i++) for (let j=i+1;j<cs.length;j++) mn=Math.min(mn,dE(simulate(cs[i],t),simulate(cs[j],t))); return mn; };
let best=null, bs=-1;
for (let it=0; it<N; it++) {
  const cs=[]; let ok=true;
  for (const [h0,h1] of hues) { const x=toHex(Lr[0]+Math.random()*(Lr[1]-Lr[0]), 0.07+Math.random()*0.11, h0+Math.random()*(h1-h0)); if(!x||contrast(x,bg)<Lr[2]){ok=false;break;} cs.push(x);}
  if(ok){ const s=score(cs); if(s>bs){bs=s;best=cs;} }
}
console.log(best ? `${bs.toFixed(1)} ${best.join(' ')}` : 'no combination meets the constraints');
