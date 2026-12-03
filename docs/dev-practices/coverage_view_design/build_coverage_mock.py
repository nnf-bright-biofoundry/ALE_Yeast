#!/usr/bin/env python
"""Mock of a whole-genome coverage page, built from a yAMP outdir. No pipeline change.

usage: python build_coverage_mock.py <outdir> <out.html> [--per-sample-dir DIR]
Reads   mutation_reports/data/cn_cohort_full.csv      CNVKit bins (fold change)
        reports/mosdepth/<s>/<s>.md.regions.bed.gz    mosdepth windows (mean depth)
        mutation_reports/data/cn_changed_regions.csv  changed copy-number regions
        mutation_reports/data/mutations_all.csv       PASS SV rows
"""
import base64, csv, gzip, json, statistics, struct, sys, os

W = 500
MISSING = 65535


def main():
    outdir, out_html = sys.argv[1], sys.argv[2]
    per_sample_dir = sys.argv[sys.argv.index('--per-sample-dir') + 1] if '--per-sample-dir' in sys.argv else None
    data = os.path.join(outdir, 'mutation_reports', 'data')

    with open(os.path.join(data, 'cn_cohort_full.csv')) as fh:
        cn_rows = list(csv.DictReader(fh))
    samples = [c[:-len('_fold_change')] for c in cn_rows[0] if c.endswith('_fold_change')]

    # mosdepth: contig order, lengths, depth per window
    contigs, lengths, mos, medians = [], {}, {}, {}
    for s in samples:
        per = {}
        with gzip.open(os.path.join(outdir, 'reports', 'mosdepth', s, f'{s}.md.regions.bed.gz'), 'rt') as fh:
            for line in fh:
                c, a, b, d = line.split('\t')
                per.setdefault(c, []).append(float(d))
                lengths[c] = max(lengths.get(c, 0), int(b))
        if not contigs:
            contigs = list(per)
        mos[s] = per
        medians[s] = statistics.median(v for c in per for v in per[c])
    nwin = {c: -(-lengths[c] // W) for c in contigs}

    def pack(values):
        q = [MISSING if v is None else min(65534, int(round(v * 1000))) for v in values]
        return base64.b64encode(struct.pack(f'<{len(q)}H', *q)).decode()

    series = {'cnvkit': {}, 'mosdepth': {}}
    collisions = 0
    for s in samples:
        series['mosdepth'][s] = pack([v / medians[s] for c in contigs for v in (mos[s][c] + [None] * nwin[c])[:nwin[c]]])
        grid = {c: [None] * nwin[c] for c in contigs}
        for r in cn_rows:
            c = r['chromosome']
            i = min(nwin[c] - 1, (int(r['start']) + int(r['end'])) // 2 // W)
            if grid[c][i] is not None:
                collisions += 1
            v = r[f'{s}_fold_change']
            grid[c][i] = float(v) if v not in ('', 'NA', 'nan') else None
        series['cnvkit'][s] = pack([v for c in contigs for v in grid[c]])
    print(f'samples {len(samples)}, windows {sum(nwin.values())}, CNVKit bins {len(cn_rows)}, grid collisions {collisions}',
          file=sys.stderr)

    regions = []
    with open(os.path.join(data, 'cn_changed_regions.csv')) as fh:
        for r in csv.DictReader(fh):
            regions.append({'c': r['chromosome'], 's': int(r['start']), 'e': int(r['end']), 'dir': r['direction'],
                            'call': [r[f'{s}_call'] for s in samples],
                            'fc': [r[f'{s}_fold_change'] for s in samples]})
    svs = []
    with open(os.path.join(data, 'mutations_all.csv')) as fh:
        for r in csv.DictReader(fh):
            if r['class'] != 'SV':
                continue
            svs.append({'t': r['type'], 'c': r['chromosome'], 's': int(r['start']), 'e': int(r['end'] or r['start']),
                        'c2': r['chromosome_2'], 'p2': int(r['position_2']) if r['position_2'] else None,
                        'gene': r['gene'][:60], 'in': [bool(r[f'{s}_SV_caller']) for s in samples]})

    def page(sel, title):
        payload = {'window': W, 'samples': [samples[i] for i in sel],
                   'contigs': [{'name': c, 'len': lengths[c], 'n': nwin[c]} for c in contigs],
                   'median': [round(medians[samples[i]], 1) for i in sel],
                   'series': {k: [v[samples[i]] for i in sel] for k, v in series.items()},
                   'regions': [dict(r, call=[r['call'][i] for i in sel], fc=[r['fc'][i] for i in sel]) for r in regions],
                   'svs': [dict(v, **{'in': [v['in'][i] for i in sel]}) for v in svs],
                   'run': os.path.basename(os.path.normpath(outdir))}
        tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'coverage_template.html')).read()
        return tpl.replace('__TITLE__', title).replace('__DATA__', json.dumps(payload, separators=(',', ':')))

    html = page(range(len(samples)), 'Coverage along the genome')
    open(out_html, 'w').write(html)
    print(f'{out_html}: {len(html) / 1024:.0f} KB', file=sys.stderr)
    if per_sample_dir:
        os.makedirs(per_sample_dir, exist_ok=True)
        for i, s in enumerate(samples):
            h = page([i], f'Coverage along the genome: {s}')
            p = os.path.join(per_sample_dir, f'{s}_coverage.html')
            open(p, 'w').write(h)
            print(f'{p}: {len(h) / 1024:.0f} KB', file=sys.stderr)


main()
