// Color utilities: WCAG 2.x contrast, OKLab, color-blindness simulation (Machado et al. 2009, severity 1.0)
export const hex2rgb = h => { h = h.replace('#',''); return [0,2,4].map(i => parseInt(h.slice(i,i+2),16)/255); };
const lin = c => c <= 0.04045 ? c/12.92 : ((c+0.055)/1.055)**2.4;
const unlin = c => c <= 0.0031308 ? 12.92*c : 1.055*c**(1/2.4)-0.055;
export const luminance = h => { const [r,g,b] = hex2rgb(h).map(lin); return 0.2126*r+0.7152*g+0.0722*b; };
export const contrast = (a,b) => { const [x,y] = [luminance(a),luminance(b)].sort((p,q)=>q-p); return (x+0.05)/(y+0.05); };
export const over = (fg, alpha, bg) => { const f=hex2rgb(fg), b=hex2rgb(bg); return '#'+f.map((c,i)=>Math.round((c*alpha+b[i]*(1-alpha))*255).toString(16).padStart(2,'0')).join(''); };
const M = {
  protan: [[0.152286,1.052583,-0.204868],[0.114503,0.786281,0.099216],[-0.003882,-0.048116,1.051998]],
  deutan: [[0.367322,0.860646,-0.227968],[0.280085,0.672501,0.047413],[-0.011820,0.042940,0.968881]],
  tritan: [[1.255528,-0.076749,-0.178779],[-0.078411,0.930809,0.147602],[0.004733,0.691367,0.303900]],
};
export const simulate = (h, type) => { if (type==='normal') return h; const v = hex2rgb(h).map(lin); const m=M[type];
  const o = m.map(r => Math.min(1,Math.max(0,r[0]*v[0]+r[1]*v[1]+r[2]*v[2])));
  return '#'+o.map(c=>Math.round(unlin(c)*255).toString(16).padStart(2,'0')).join(''); };
export const oklab = h => { const [r,g,b] = hex2rgb(h).map(lin);
  const l=Math.cbrt(0.4122214708*r+0.5363325363*g+0.0514459929*b), m=Math.cbrt(0.2119034982*r+0.6806995451*g+0.1073969566*b), s=Math.cbrt(0.0883024619*r+0.2817188376*g+0.6299787005*b);
  return [0.2104542553*l+0.7936177850*m-0.0040720468*s, 1.9779984951*l-2.4285922050*m+0.4505937099*s, 0.0259040371*l+0.7827717662*m-0.8086757660*s]; };
export const dE = (a,b) => { const p=oklab(a), q=oklab(b); return 100*Math.hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2]); };
