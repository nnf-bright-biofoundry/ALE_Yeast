#!/usr/bin/env python
"""Compare CNVKit bins and mosdepth windows of one yAMP outdir: spread per window size, gaps, and how SV deletions show."""
import csv, gzip, statistics as st, sys, os, collections
O = sys.argv[1]; W = 500
D = os.path.join(O, 'mutation_reports', 'data')
cn = list(csv.DictReader(open(os.path.join(D, 'cn_cohort_full.csv'))))
S = [c[:-12] for c in cn[0] if c.endswith('_fold_change')]
mos = {s: collections.defaultdict(list) for s in S}; L = {}
for s in S:
    for l in gzip.open(os.path.join(O, 'reports', 'mosdepth', s, s + '.md.regions.bed.gz'), 'rt'):
        c, a, b, d = l.split('\t'); mos[s][c].append(float(d)); L[c] = max(L.get(c, 0), int(b))
contigs = list(mos[S[0]]); nuc = [c for c in contigs if c != 'Mito']
val = {'mosdepth': {}, 'cnvkit': {}}
for s in S:
    med = st.median(v for c in contigs for v in mos[s][c])
    val['mosdepth'][s] = {c: [v / med for v in mos[s][c]] for c in contigs}
    g = {c: [None] * len(mos[s][c]) for c in contigs}
    for r in cn:
        c = r['chromosome']; g[c][min(len(g[c]) - 1, (int(r['start']) + int(r['end'])) // 2 // W)] = float(r[s + '_fold_change'])
    val['cnvkit'][s] = g
def agg(a, k):
    out = []
    for i in range(0, len(a), k):
        x = [v for v in a[i:i + k] if v is not None]; out.append(sum(x) / len(x) if x else None)
    return out
def rsd(x):
    m = st.median(x); return 1.4826 * st.median(abs(v - m) for v in x)
print('## robust spread of the windows (1.4826 x MAD, nuclear contigs), per sample')
print('source\twindow\t' + '\t'.join(S))
for src in val:
    for k in (1, 2, 4, 10):
        print(f'{src}\t{k*W}\t' + '\t'.join(f"{rsd([v for c in nuc for v in agg(val[src][s][c], k) if v is not None]):.3f}" for s in S))
print('\n## windows without a value at 500 bp')
for src in val:
    s = S[0]; n = sum(len(val[src][s][c]) for c in nuc); m = sum(v is None for c in nuc for v in val[src][s][c])
    mi = sum(v is not None for v in val[src][s]['Mito'])
    print(f'{src}\tnuclear {m} of {n} ({100*m/n:.1f} %)\tMito with value {mi} of {len(val[src][s]["Mito"])}')
print('\n## Mito, median of the windows with a value')
for src in val:
    print(src + '\t' + '\t'.join(f"{s}={st.median([v for v in val[src][s]['Mito'] if v is not None]):.1f}" for s in S))
print('\n## PASS SV deletions: lowest overlapping 500 bp window, carriers vs non-carriers')
print('pos\tsize\tcarriers\tcnvkit_carrier\tcnvkit_other\tmosdepth_carrier\tmosdepth_other')
rows = [r for r in csv.DictReader(open(os.path.join(D, 'mutations_all.csv'))) if r['class'] == 'SV' and r['type'] == 'DEL']
res = []
for r in sorted(rows, key=lambda r: int(r['size_bp'])):
    c, a, b = r['chromosome'], int(r['start']), int(r['end']); i0, i1 = a // W, min(len(mos[S[0]][c]) - 1, b // W)
    car = [s for s in S if r[s + '_SV_caller']]; oth = [s for s in S if s not in car]
    out = []
    for src in ('cnvkit', 'mosdepth'):
        for grp in (car, oth):
            x = [min([v for v in val[src][s][c][i0:i1 + 1] if v is not None], default=None) for s in grp]; x = [v for v in x if v is not None]
            out.append(st.mean(x) if x else None)
    res.append((int(r['size_bp']), out, len(car)))
    print(f"{c}:{a}\t{r['size_bp']}\t{len(car)}/4\t" + '\t'.join('-' if v is None else f'{v:.2f}' for v in out))
print('\n## deletions whose lowest window in carriers is below 0.5, by size')
for lo, hi in ((0, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 10**9)):
    x = [r for r in res if lo <= r[0] < hi]
    print(f'{lo}-{hi if hi < 10**9 else ""} bp\tn={len(x)}\tcnvkit {sum(r[1][0] is not None and r[1][0] < 0.5 for r in x)}\tmosdepth {sum(r[1][2] is not None and r[1][2] < 0.5 for r in x)}\tcnvkit no value {sum(r[1][0] is None for r in x)}')
print('\n## nuclear windows below 0.25 (would look deleted), per sample; and how many of those lie outside every changed region and SV deletion')
reg = [(r['chromosome'], int(r['start']), int(r['end'])) for r in csv.DictReader(open(os.path.join(D, 'cn_changed_regions.csv')))]
reg += [(r['chromosome'], int(r['start']), int(r['end'])) for r in rows]
def called(c, a, b): return any(c == rc and a < re and b > rs for rc, rs, re in reg)
for src in val:
    for k in (1, 2, 4, 10):
        tot = []; un = []
        for s in S:
            t = u = 0
            for c in nuc:
                for i, v in enumerate(agg(val[src][s][c], k)):
                    if v is not None and v < 0.25:
                        t += 1; u += not called(c, i * k * W, (i + 1) * k * W)
            tot.append(t); un.append(u)
        print(f'{src}\t{k*W}\tbelow 0.25: {tot}\toutside any call: {un}')
