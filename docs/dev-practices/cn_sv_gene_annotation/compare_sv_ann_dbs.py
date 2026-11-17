#!/usr/bin/env python
"""Measurement, not pipeline code: the same SV VCF annotated by snpEff against two databases, record by record.

Compares, per record (CHROM, POS, ALT; both files come from one input VCF, so records pair one to one):
whether it has ANN, the top impact, the effects, and the genes HIT (ANN field 4 = gene name and field 5 =
gene id, in entries whose effect is not upstream / downstream / intergenic: the reading rule of the note §5).
Prints a summary and then every record whose hit genes or top impact differ.

Usage: compare_sv_ann_dbs.py <A.ann.vcf> <B.ann.vcf> [label A] [label B]
"""
import sys
from collections import Counter

FLANK = {'upstream_gene_variant', 'downstream_gene_variant', 'intergenic_region'}
RANK = {'HIGH': 3, 'MODERATE': 2, 'LOW': 1, 'MODIFIER': 0}


def read(path):
    recs = []
    for line in open(path):
        if line.startswith('#'):
            continue
        f = line.rstrip('\n').split('\t')
        ann = next((x[4:] for x in f[7].split(';') if x.startswith('ANN=')), None)
        entries = [e.split('|') for e in ann.split(',')] if ann else []
        names, ids, effects, impacts = set(), set(), Counter(), []
        for e in entries:
            effs = e[1].split('&')
            effects.update(effs)
            impacts.append(e[2])
            if not set(effs) <= FLANK:
                names.update(n for n in e[3].split('&') if n)
                ids.update(n for n in e[4].split('&') if n)
        top = max(impacts, key=lambda i: RANK.get(i, -1)) if impacts else 'none'
        recs.append(dict(key=(f[0], f[1], f[4][:40]), n=len(entries), names=names, ids=ids,
                         effects=effects, top=top))
    return recs


def main():
    a, b = read(sys.argv[1]), read(sys.argv[2])
    la = sys.argv[3] if len(sys.argv) > 3 else 'A'
    lb = sys.argv[4] if len(sys.argv) > 4 else 'B'
    assert [r['key'] for r in a] == [r['key'] for r in b], 'the two files do not hold the same records'
    n = len(a)
    same_names = sum(x['names'] == y['names'] for x, y in zip(a, b))
    same_ids = sum(x['ids'] == y['ids'] for x, y in zip(a, b))
    same_top = sum(x['top'] == y['top'] for x, y in zip(a, b))
    same_eff = sum(set(x['effects']) == set(y['effects']) for x, y in zip(a, b))
    print(f'{n} records; with ANN: {la} {sum(r["n"] > 0 for r in a)}, {lb} {sum(r["n"] > 0 for r in b)}')
    print(f'ANN entries in total: {la} {sum(r["n"] for r in a)}, {lb} {sum(r["n"] for r in b)}')
    print(f'same hit gene names: {same_names}; same hit gene ids: {same_ids}; same top impact: {same_top}; '
          f'same set of effects: {same_eff}')
    print(f'hit gene names in total (sum over records): {la} {sum(len(r["names"]) for r in a)}, '
          f'{lb} {sum(len(r["names"]) for r in b)}')
    print('\nrecords whose hit genes or top impact differ:')
    print('\t'.join(['chrom', 'pos', 'alt', f'top_{la}', f'top_{lb}', f'n_hit_{la}', f'n_hit_{lb}',
                     f'only_{la} (names)', f'only_{lb} (names)', f'only_{la} (ids)', f'only_{lb} (ids)']))
    for x, y in zip(a, b):
        if x['names'] != y['names'] or x['ids'] != y['ids'] or x['top'] != y['top']:
            cut = lambda s: ','.join(sorted(s)[:8]) + (f',…(+{len(s) - 8})' if len(s) > 8 else '')
            print('\t'.join([*x['key'], x['top'], y['top'], str(len(x['names'])), str(len(y['names'])),
                             cut(x['names'] - y['names']), cut(y['names'] - x['names']),
                             cut(x['ids'] - y['ids']), cut(y['ids'] - x['ids'])]))


if __name__ == '__main__':
    main()
