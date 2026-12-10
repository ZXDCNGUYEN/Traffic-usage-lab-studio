// Usage: node tools/style-diff.mjs <before/styles.json> <after/styles.json> [maxPerPage]
import fs from 'node:fs';
const [a, b, maxArg] = process.argv.slice(2); const max = +maxArg || 8;
const A = JSON.parse(fs.readFileSync(a)), B = JSON.parse(fs.readFileSync(b));
let total = 0;
for (const key of Object.keys(A)) {
  if (!B[key]) { console.log('MISSING', key); total++; continue; }
  const ma = new Map(A[key].styles), mb = new Map(B[key].styles); const diffs = [];
  for (const [el, sa] of ma) { const sb = mb.get(el); if (!sb) { diffs.push(`- element gone: ${el}`); continue; } for (const p in sa) if (sa[p] !== sb[p]) diffs.push(`${el} { ${p}: ${sa[p]}  ->  ${sb[p]} }`); }
  for (const el of mb.keys()) if (!ma.has(el)) diffs.push(`+ new element: ${el}`);
  if (B[key].errors?.length) diffs.push(...B[key].errors.map(e => `JS error: ${e}`));
  if (diffs.length) { total += diffs.length; console.log(`\n## ${key}: ${diffs.length} diffs`); diffs.slice(0, max).forEach(d => console.log('  ' + d)); }
}
console.log(`\nTOTAL DIFFS: ${total}`); process.exit(total ? 1 : 0);
