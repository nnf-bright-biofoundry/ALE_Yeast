#!/usr/bin/env python
"""Measurement, not pipeline code: genes that snpEff 5.1 names by a synonym on the GenBank route.

snpEff's GenBank reader takes a gene's name from /gene and, when there is none, from /gene_synonym; the
builder's GFF3 (bin/genbank_to_reference.py) names such a gene by its locus tag. Counts the `gene` features
with a /gene_synonym and no /gene (the genes whose name differs between the snpEff output and the GFF3),
and lists them with the name snpEff writes (the synonym text, "; " written as "%3B_").

Usage: count_synonym_named_genes.py <GenBank> [<GenBank> ...]
"""
import re
import sys


def main():
    for path in sys.argv[1:]:
        text = open(path).read()
        rows, n_genes = [], 0
        for feat in re.split(r'\n {5}(?=\S)', text):
            if not feat.startswith('gene '):
                continue
            n_genes += 1
            q = lambda k: re.search(rf'/{k}="([^"]*)"', feat)
            if q('gene') is None and q('gene_synonym') is not None:
                tag = q('locus_tag').group(1) if q('locus_tag') else '-'
                syn = ' '.join(q('gene_synonym').group(1).split())
                rows.append((tag, syn.replace('; ', '%3B_'), 'pseudo' if '/pseudo' in feat else ''))
        print(f'{path.split("/")[-1]}: {n_genes} gene features, {len(rows)} with /gene_synonym and no /gene')
        for r in rows:
            print('\t' + '\t'.join(r))


if __name__ == '__main__':
    main()
