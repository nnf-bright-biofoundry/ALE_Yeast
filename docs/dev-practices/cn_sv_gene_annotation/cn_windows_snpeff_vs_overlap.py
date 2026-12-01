#!/usr/bin/env python
"""Measurement, not pipeline code: gene names of changed copy-number windows, snpEff vs the GFF3 overlap.

Re-measures, with a committed script, the ad hoc check of the note §6.3: the changed windows of a run's
cn_cohort_collapsed.csv are written as <DUP> / <DEL> records (a window gained in one sample and lost in
another gives one record of each), annotated by snpEff 5.1 with the pipeline's image and arguments
(-nodownload -canon -v), and the genes snpEff names are compared with the genes the GFF3 overlaps.

  changed window   index rule (generate_index.py, CN_THRESHOLDS): any sample with log2 < -0.4 or > 0.3,
                   the same rule as measure_cn_gene_overlap.py
  snpEff genes     ANN field 4 (name) / 5 (id) of entries whose effect is not upstream / downstream /
                   intergenic (the reading rule of the note §5)
  GFF3 genes       rows whose type ends in "gene" overlapping the window by at least 1 bp; name = Name,
                   else gene_id, else ID; id = locus_tag, else gene_id, else ID (minus a "gene:" prefix)

Usage: cn_windows_snpeff_vs_overlap.py <cn_cohort_collapsed.csv> <GFF3> <snpeff_cache dir> <db> <result dir>
"""
import collections
import csv
import os
import subprocess
import sys
import time

LOSS, GAIN = -0.4, 0.3
FLANK = {'upstream_gene_variant', 'downstream_gene_variant', 'intergenic_region'}
IMG = 'quay.io/biocontainers/snpeff:5.1--hdfd78af_2'


def load_genes(path):
    genes = collections.defaultdict(list)
    for line in open(path):
        if line.startswith('#'):
            continue
        f = line.rstrip('\n').split('\t')
        if len(f) > 8 and f[2].endswith('gene'):
            a = dict(kv.split('=', 1) for kv in f[8].split(';') if '=' in kv)
            gid = (a.get('locus_tag') or a.get('gene_id') or a.get('ID', '')).removeprefix('gene:')
            name = a.get('Name') or a.get('gene_id') or gid
            genes[f[0]].append((int(f[3]) - 1, int(f[4]), name, gid, f[2]))
    return genes


def main():
    cn, gff, cache, db, res = sys.argv[1:6]
    os.makedirs(res, exist_ok=True)
    cache, res = os.path.realpath(cache), os.path.realpath(res)
    rows = list(csv.DictReader(open(cn)))
    samples = [c[:-5] for c in rows[0] if c.endswith('_log2')]
    recs = []
    for r in rows:
        l2 = [float(r[f'{s}_log2']) for s in samples]
        for alt, hit in (('<DUP>', any(x > GAIN for x in l2)), ('<DEL>', any(x < LOSS for x in l2))):
            if hit:
                recs.append((r['chromosome'], int(r['start']), int(r['end']), alt))
    vcf = os.path.join(res, 'cn_windows.vcf')
    with open(vcf, 'w') as fh:
        fh.write('##fileformat=VCFv4.2\n'
                 '##INFO=<ID=END,Number=1,Type=Integer,Description="End">\n'
                 '##INFO=<ID=SVTYPE,Number=1,Type=String,Description="Type">\n'
                 '##INFO=<ID=SVLEN,Number=1,Type=Integer,Description="Length">\n'
                 '#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\n')
        for c, s, e, alt in recs:
            fh.write(f'{c}\t{s + 1}\t.\tN\t{alt}\t.\tPASS\tEND={e};SVTYPE={alt[1:4]};SVLEN={e - s}\n')
    t = time.time()
    with open(os.path.join(res, 'cn_windows.ann.vcf'), 'w') as out, \
            open(os.path.join(res, 'cn_windows.snpeff.log'), 'w') as err:
        subprocess.run(['docker', 'run', '--rm', '-u', f'{os.getuid()}:{os.getgid()}', '-v', f'{cache}:/cache:ro',
                        '-v', f'{res}:/res', '-w', '/res', IMG, 'snpEff', '-Xmx4g', db, '-nodownload', '-canon',
                        '-v', '-noStats', '-dataDir', '/cache', '/res/cn_windows.vcf'],
                       stdout=out, stderr=err, check=True)
    secs = time.time() - t

    genes = load_genes(gff)
    effects, same_n, same_i, diffs = collections.Counter(), 0, 0, []
    only_snpeff_types, only_gff_types = collections.Counter(), collections.Counter()
    n = n_ann = 0
    for line in open(os.path.join(res, 'cn_windows.ann.vcf')):
        if line.startswith('#'):
            continue
        f = line.rstrip('\n').split('\t')
        c, pos, alt = f[0], int(f[1]), f[4]
        end = int(next(x[4:] for x in f[7].split(';') if x.startswith('END=')))
        ann = next((x[4:] for x in f[7].split(';') if x.startswith('ANN=')), None)
        n += 1
        n_ann += ann is not None
        s_names, s_ids = set(), set()
        for e in (ann.split(',') if ann else []):
            e = e.split('|')
            effs = set(e[1].split('&'))
            effects.update(effs - FLANK)
            if not effs <= FLANK:
                s_names.update(x for x in e[3].split('&') if x)
                s_ids.update(x for x in e[4].split('&') if x)
        hits = [g for g in genes.get(c, ()) if g[0] < end and g[1] > pos - 1]
        g_names, g_ids = {g[2] for g in hits}, {g[3] for g in hits}
        same_n += s_names == g_names
        same_i += s_ids == g_ids
        if s_ids != g_ids:
            types = {g[3]: g[4] for g in hits}
            only_gff_types.update(types[i] for i in g_ids - s_ids)
            only_snpeff_types.update('in snpEff only' for _ in s_ids - g_ids)
            diffs.append((c, pos, end, alt, sorted(s_ids - g_ids), sorted(g_ids - s_ids)))

    print(f'database {db}; GFF3 {os.path.basename(gff)}: {sum(len(v) for v in genes.values())} gene rows')
    print(f'{len(rows)} windows, {len(samples)} samples; {n} records written ({n_ann} with ANN); snpEff {secs:.0f} s')
    print(f'same gene names as the GFF3 overlap: {same_n} of {n}; same gene ids: {same_i} of {n}')
    print(f'records whose ids differ: {len(diffs)}; GFF3 types of the ids snpEff misses: {dict(only_gff_types)}; '
          f'ids in snpEff only: {sum(only_snpeff_types.values())}')
    print('non-flanking effects, counted per ANN entry:')
    for k, v in effects.most_common():
        print(f'  {k}\t{v}')
    print('\nrecords whose gene ids differ (contig, start, end, ALT, ids in snpEff only, ids in GFF3 only):')
    for d in diffs:
        print('\t'.join([d[0], str(d[1]), str(d[2]), d[3], ','.join(d[4]) or '-', ','.join(d[5]) or '-']))


if __name__ == '__main__':
    main()
