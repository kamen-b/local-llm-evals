export function compareSemver(a, b) {
  const parse = (v) => { const [core, pre] = v.split(/-(.*)/s); return [core.split('.').map(Number), pre ? pre.split('.') : null]; };
  const [ca, pa] = parse(a), [cb, pb] = parse(b);
  for (let i = 0; i < 3; i++) if (ca[i] !== cb[i]) return ca[i] < cb[i] ? -1 : 1;
  if (!pa && !pb) return 0; if (!pa) return 1; if (!pb) return -1;
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    if (pa[i] === undefined) return -1; if (pb[i] === undefined) return 1;
    const na = /^\d+$/.test(pa[i]), nb = /^\d+$/.test(pb[i]);
    if (na && nb) { const x = Number(pa[i]), y = Number(pb[i]); if (x !== y) return x < y ? -1 : 1; }
    else if (na !== nb) return na ? -1 : 1;
    else if (pa[i] !== pb[i]) return pa[i] < pb[i] ? -1 : 1;
  }
  return 0;
}
