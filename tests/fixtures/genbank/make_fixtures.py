#!/usr/bin/env python
"""Regenerate the synthetic GenBank fixtures of tests/genbank_reference.nf.test and tests/snpeff_build.nf.test.

Run in the pipeline's BioPython container from the repo root (deterministic: seeded random sequences,
BioPython 1.81 writer, the date field is fixed by SeqIO):

    docker run --rm -u $(id -u):$(id -g) -v $PWD:/r -w /r quay.io/biocontainers/biopython:1.81 \
        python -I tests/fixtures/genbank/make_fixtures.py tests/fixtures/genbank

mito_ncbi.gbff is the real NC_001224 record of the NCBI S288C R64 assembly (data/ottilie/S288C_reference/
S288C_R64.gbff, cut at the record terminator); mito_ncbi.gbff.gz is its gzip. Both are inputs here, not
outputs. What this script derives, and why each exists, is in tests/fixtures/README.md.
"""
import re, random, sys
F = sys.argv[1]
# ---- lab-style draft from the NCBI Mito record: LOCUS mito_draft, no ACCESSION/VERSION, /chromosome="M"
#      on the source feature (snpEff would name the contig "M" without the VERSION rewrite), no
#      /transl_table and no /translation (a draft annotated by a gene caller that writes neither)
txt = open(f'{F}/mito_ncbi.gbff').read()
out = []
skip_translation = False
for l in txt.splitlines():
    if skip_translation:
        # continuation lines of a multi-line /translation are 21 spaces + residues (no '/');
        # a new qualifier (21 spaces + '/') or a new feature (5 spaces + type) ends it
        if l.startswith('                     ') and not l.startswith('                     /'):
            continue
        skip_translation = False
    if l.startswith('LOCUS'):
        l = l.replace('NC_001224  ', 'mito_draft ', 1)
    if l.startswith('ACCESSION') or l.startswith('VERSION') or l.startswith('DBLINK'):
        continue
    if '/transl_table=' in l:
        continue
    if l.startswith('                     /translation='):
        skip_translation = not l.rstrip().endswith('"')
        continue
    if l.startswith('                     /organelle='):
        out.append(l); out.append('                     /chromosome="M"'); continue
    out.append(l)
open(f'{F}/mito_draft.gb', 'w').write('\n'.join(out) + '\n')
print('mito_draft: translations left', open(f'{F}/mito_draft.gb').read().count('/translation='), 'transl_table left', open(f'{F}/mito_draft.gb').read().count('/transl_table'))

# ---- the NCBI Mito record renamed by a user to LOCUS chrM, everything else kept (ACCESSION, VERSION
#      NC_001224.1, /transl_table=3, /translation): snpEff stores the contig as "M" (it strips a
#      leading "chr"), the codonTable line is keyed on the LOCUS name chrM, and a VCF with CHROM chrM
#      must still annotate with the mitochondrial code (measured 2026-11-09; pinned by
#      tests/snpeff_codon_table.nf.test and tests/genbank_reference.nf.test)
out = []
for l in txt.splitlines():
    if l.startswith('LOCUS'):
        l = l.replace('NC_001224', 'chrM     ', 1)
    out.append(l)
open(f'{F}/mito_chrM.gbff', 'w').write('\n'.join(out) + '\n')
print('mito_chrM:', [l for l in out if l.startswith('LOCUS') or l.startswith('VERSION')])

# ---- synthetic two-record file (BioPython-written, deterministic)
from Bio.Seq import Seq
from Bio.SeqRecord import SeqRecord
from Bio.SeqFeature import SeqFeature, SimpleLocation, CompoundLocation
from Bio import SeqIO
random.seed(11)
def rnd(n): return ''.join(random.choice('ACGT') for _ in range(n))
def orf(n_codons):   # ATG + random sense codons (no stop) + TAA
    stops = {'TAA','TAG','TGA'}
    body = []
    while len(body) < n_codons - 2:
        c = rnd(3)
        if c not in stops: body.append(c)
    return 'ATG' + ''.join(body) + 'TAA'
# plasmidA: 2400 bp. CDS1 + strand 101..400 (100 codons, table 11). CDS2 - strand, join of two exons
# (intron 1201..1260): exon parts 1001..1200 and 1261..1460, codon_start 1. CDS3 + strand 1801..2101
# with codon_start=2 (phase 1): 300 bp starting one base early.
seqA = rnd(100) + orf(100) + rnd(600)                       # 1..1000
cds2 = orf(133)                                             # 399 bp -> two exons 200 + 199
intron = 'GT' + rnd(56) + 'AG'
rc2 = str(Seq(cds2).reverse_complement())
seqA += rc2[:200] + intron + rc2[200:] + rnd(2400 - 1000 - 200 - 60 - 199)
seqA = seqA[:1800] + 'G' + orf(100) + seqA[1800 + 301:]
seqA = seqA[:2400]
recA = SeqRecord(Seq(seqA), id='plasmidA', name='plasmidA', description='synthetic test plasmid')
recA.annotations.update(molecule_type='DNA', topology='circular', data_file_division='SYN')
recA.features.append(SeqFeature(SimpleLocation(0, 2400, 1), type='source', qualifiers={'organism': ['synthetic construct'], 'mol_type': ['genomic DNA'], 'plasmid': ['pTest']}))
def gene_cds(loc, tag, gene, table, codon_start=1):
    recA.features.append(SeqFeature(loc, type='gene', qualifiers={'gene': [gene], 'locus_tag': [tag]}))
    q = {'gene': [gene], 'locus_tag': [tag], 'codon_start': [str(codon_start)], 'product': [f'{gene} protein']}
    if table: q['transl_table'] = [str(table)]
    recA.features.append(SeqFeature(loc, type='CDS', qualifiers=q))
gene_cds(SimpleLocation(100, 400, 1), 'TST_001', 'tstA', 11)
gene_cds(CompoundLocation([SimpleLocation(1260, 1459, -1), SimpleLocation(1000, 1200, -1)]), 'TST_002', 'tstB', 11)
gene_cds(SimpleLocation(1800, 2101, 1), 'TST_003', 'tstC', 11, codon_start=2)
# chrB: 1500 bp, one CDS with NO transl_table (standard assumed -> WARN), source with /chromosome="B"
seqB = rnd(200) + orf(150) + rnd(1500 - 200 - 450)
recB = SeqRecord(Seq(seqB), id='chrB', name='chrB', description='synthetic test chromosome')
recB.annotations.update(molecule_type='DNA', topology='linear', data_file_division='SYN')
recB.features.append(SeqFeature(SimpleLocation(0, 1500, 1), type='source', qualifiers={'organism': ['synthetic construct'], 'mol_type': ['genomic DNA'], 'chromosome': ['B']}))
recB.features.append(SeqFeature(SimpleLocation(200, 650, 1), type='gene', qualifiers={'gene': ['tstD'], 'locus_tag': ['TST_004']}))
recB.features.append(SeqFeature(SimpleLocation(200, 650, 1), type='CDS', qualifiers={'gene': ['tstD'], 'locus_tag': ['TST_004'], 'codon_start': ['1'], 'product': ['tstD protein']}))
SeqIO.write([recA, recB], f'{F}/synthetic_two_records.gb', 'genbank')
# duplicate LOCUS: plasmidA twice
SeqIO.write([recA, recA], f'{F}/synthetic_duplicate_locus.gb', 'genbank')
# mixed tables: plasmidA with CDS3 on table 4
import copy
recM = copy.deepcopy(recA)
for f in recM.features:
    if f.type == 'CDS' and f.qualifiers['locus_tag'] == ['TST_003']: f.qualifiers['transl_table'] = ['4']
SeqIO.write([recM], f'{F}/synthetic_mixed_tables.gb', 'genbank')
# name collision: LOCUS chr1 and LOCUS 1 are both stored as "1" by snpEff (it strips the chr prefix)
seqC = rnd(100) + orf(50) + rnd(100)
recs = []
for nm in ('chr1', '1'):
    r = SeqRecord(Seq(seqC), id=nm, name=nm, description='synthetic name collision')
    r.annotations.update(molecule_type='DNA', topology='linear', data_file_division='SYN')
    r.features.append(SeqFeature(SimpleLocation(0, 350, 1), type='source', qualifiers={'organism': ['synthetic construct'], 'mol_type': ['genomic DNA']}))
    r.features.append(SeqFeature(SimpleLocation(100, 250, 1), type='CDS', qualifiers={'locus_tag': [f'g_{nm}'], 'codon_start': ['1'], 'transl_table': ['11']}))
    recs.append(r)
SeqIO.write(recs, f'{F}/synthetic_name_collision.gb', 'genbank')
print('synthetic written')

# =====================================================================================================
# Four mock files in the shapes users bring (2026-11-12). The first two are cut from the real NCBI file
# when it is present (data/ottilie/S288C_reference/S288C_R64.gbff, not in the repo: without it they are
# left as committed); the last two are written line by line here, because BioPython's writer would
# normalise exactly the layout details they exist for.
# =====================================================================================================
import os
NCBI = 'data/ottilie/S288C_reference/S288C_R64.gbff'

def cut_record(lines, n):
    """The first n bases of one NCBI record: header kept, features that end within n kept, ORIGIN cut."""
    out, i = [], 0
    while not lines[i].startswith('FEATURES'):
        l = lines[i]
        if l.startswith('LOCUS'):
            f = l.split()
            l = f'LOCUS       {f[1]:<16} {n:>11} bp    DNA     linear   CON {f[-1]}'
        l = re.sub(r'\(bases 1 to \d+\)', f'(bases 1 to {n})', l)
        out.append(l); i += 1
    out.append(lines[i]); i += 1
    block = []
    def flush():
        if not block: return
        loc = block[0][21:]
        for b in block[1:]:
            if b.startswith(' ' * 21) and not b.startswith(' ' * 21 + '/') and '"' not in b and '..' in b:
                loc += b[21:]
            else:
                break
        if block[0][5:].startswith('source'):
            block[0] = f'     source          1..{n}'
        elif max(int(x) for x in re.findall(r'\d+', loc)) > n:
            return
        out.extend(block)
    while not (lines[i].startswith('CONTIG') or lines[i].startswith('ORIGIN')):
        if re.match(r'^     \S', lines[i]):
            flush(); block = []
        block.append(lines[i]); i += 1
    flush()
    while not lines[i].startswith('ORIGIN'):
        out.append(re.sub(r':1\.\.\d+\)', f':1..{n})', lines[i])); i += 1
    out.append(lines[i]); i += 1
    assert n % 60 == 0
    out.extend(lines[i:i + n // 60])
    out.append('//')
    return out

if os.path.exists(NCBI):
    recs, cur = {}, None
    want = {'NC_001133': 3000, 'NC_001134': 5100}     # chromosome I: two single-exon CDS; II: three, one joined over an intron
    with open(NCBI) as fh:
        for l in fh:
            l = l.rstrip('\n')
            if l.startswith('LOCUS'):
                cur = l.split()[1] if l.split()[1] in want else None
                if cur is None and len(recs) == len(want): break
                if cur: recs[cur] = []
            if cur: recs[cur].append(l)
    # (1) NCBI-style nuclear multi-record file: ACCESSION / VERSION / DBLINK kept, /chromosome, CDS with
    #     /translation and no /transl_table (the INSDC default), mRNA features with partial-end markers
    ncbi = [l for k in want for l in cut_record(recs[k], want[k])]
    open(f'{F}/mock_ncbi_nuclear.gbff', 'w').write('\n'.join(ncbi) + '\n')
    # (2) the same as a lab draft: record 1 with ACCESSION and VERSION equal to its LOCUS name, record 2
    #     with no ACCESSION, VERSION or DBLINK line at all
    lab, rec_no = [], 0
    for l in ncbi:
        if l.startswith('LOCUS'):
            rec_no += 1
            name = f'yMOCK_chr{rec_no}'
            f = l.split()
            l = f'LOCUS       {name:<16} {f[2]:>11} bp    DNA     linear   CON {f[-1]}'
        if l.startswith('DBLINK') or l.startswith('            BioProject') or l.startswith('            Assembly'):
            continue
        if l.startswith('ACCESSION') or l.startswith('VERSION'):
            if rec_no == 2: continue
            l = f'{l.split()[0]:<12}{name}'
        lab.append(l)
    open(f'{F}/mock_lab_draft.gb', 'w').write('\n'.join(lab) + '\n')
    print('mock_ncbi_nuclear / mock_lab_draft written:', [l for l in lab if l.startswith(('LOCUS', 'VERSION'))])
else:
    print(f'{NCBI} not found: mock_ncbi_nuclear.gbff and mock_lab_draft.gb left as committed')

# ---- hand-laid-out records ---------------------------------------------------------------------------
random.seed(12)
def origin(seq):
    seq = seq.lower()
    return ['ORIGIN'] + [f'{i + 1:>9} ' + ' '.join(seq[i:i + 60][j:j + 10] for j in range(0, 60, 10)).rstrip()
                         for i in range(0, len(seq), 60)]
def qual(key, value, quoted=True):
    text = f'/{key}="{value}"' if quoted else f'/{key}={value}'
    return [' ' * 21 + text[i:i + 58] for i in range(0, len(text), 58)]
def feat(kind, loc, quals):
    out = [f'     {kind:<16}{loc}']
    for q in quals:
        out.extend(qual(*q))
    return out
def place(seq, start, cds, strand=1):
    """Put a CDS at 1-based start; on the - strand the reverse complement goes in."""
    s = cds if strand == 1 else str(Seq(cds).reverse_complement())
    return seq[:start - 1] + s + seq[start - 1 + len(s):]
def protein(cds, table):
    p = str(Seq(cds).translate(table=table)).rstrip('*')
    return 'M' + p[1:]          # an alternative start codon (GTG, TTG) is read as Met

# (3) Prokka-style bacterial draft: circular chromosome + plasmid, genetic code 11, CDS with a locus tag
#     and no gene FEATURE (Prokka writes CDS / tRNA only), one CDS without a gene symbol, one starting
#     on GTG (an alternative start under table 11; snpEff's protein check does not compare the first
#     residue, so it passes with or without the codonTable line, measured 2026-11-12),
#     empty ACCESSION and VERSION lines: with trailing blanks on the chromosome, bare on the plasmid.
cdsA, cdsB, cdsC, cdsP = orf(100), 'GTG' + orf(120)[3:], orf(80), orf(90)
chrom = place(place(place(rnd(3000), 101, cdsA), 601, cdsB, -1), 1501, cdsC)
plasm = place(rnd(1200), 201, cdsP)
def prokka_head(name, n, acc, ver):
    return [f'LOCUS       {name:<16} {n:>11} bp    DNA     circular     12-NOV-2026',
            'DEFINITION  Genus species strain mock.', acc, ver, 'KEYWORDS    .',
            'SOURCE      Genus species', '  ORGANISM  Genus species', '            Unclassified.',
            'COMMENT     Annotated using prokka 1.14.6 from', '            https://github.com/tseemann/prokka.',
            'FEATURES             Location/Qualifiers']
def prokka_cds(loc, tag, cds, gene=None, product='hypothetical protein'):
    q = ([('gene', gene)] if gene else []) + [('locus_tag', tag), ('inference', 'ab initio prediction:Prodigal:2.6'),
         ('codon_start', '1', False), ('transl_table', '11', False), ('product', product), ('translation', protein(cds, 11))]
    return feat('CDS', loc, q)
pk = prokka_head('MOCKDRAFT_1', 3000, 'ACCESSION   ', 'VERSION     ')
pk += feat('source', '1..3000', [('organism', 'Genus species'), ('mol_type', 'genomic DNA'), ('strain', 'mock')])
pk += prokka_cds('101..400', 'MOCK_00001', cdsA, 'dnaA', 'Chromosomal replication initiator protein DnaA')
pk += prokka_cds('complement(601..960)', 'MOCK_00002', cdsB)
pk += feat('tRNA', '1201..1276', [('locus_tag', 'MOCK_00003'), ('inference', 'COORDINATES:profile:Aragorn:1.2'), ('product', 'tRNA-Ala(tgc)')])
pk += prokka_cds('1501..1740', 'MOCK_00004', cdsC, 'recF', 'DNA replication and repair protein RecF')
pk += origin(chrom) + ['//']
pk += prokka_head('MOCKDRAFT_2', 1200, 'ACCESSION', 'VERSION')
pk += feat('source', '1..1200', [('organism', 'Genus species'), ('mol_type', 'genomic DNA'), ('strain', 'mock'), ('plasmid', 'pMOCK')])
pk += prokka_cds('201..470', 'MOCK_00005', cdsP, 'repA', 'Replication protein RepA')
pk += origin(plasm) + ['//']
open(f'{F}/mock_prokka_style.gbk', 'w').write('\n'.join(pk) + '\n')

# (4) two plasmid-editor exports in one file. Record 1 in SnapGene's layout: "ds-DNA", ACCESSION and
#     VERSION a single dot, an unquoted /label, a CDS with /gene and /translation but no locus_tag.
#     Record 2 in Benchling's: no ACCESSION, VERSION or source feature, a narrower LOCUS line, features
#     that carry a /label and nothing else.
cdsS, cdsK = orf(100), orf(100)
snap = place(rnd(1500), 121, cdsS)
bench = place(rnd(1200), 201, cdsK, -1)
ed = ['LOCUS       pMOCK_snap              1500 bp ds-DNA     circular SYN 12-NOV-2026',
      'DEFINITION  synthetic circular DNA.', 'ACCESSION   .', 'VERSION     .', 'KEYWORDS    .',
      'SOURCE      synthetic DNA construct', '  ORGANISM  synthetic DNA construct',
      'REFERENCE   1  (bases 1 to 1500)', '  AUTHORS   .', '  TITLE     Direct Submission',
      '  JOURNAL   Exported Nov 12, 2026 from SnapGene 7.0.2', '            https://www.snapgene.com',
      'FEATURES             Location/Qualifiers']
ed += feat('source', '1..1500', [('mol_type', 'other DNA'), ('organism', 'synthetic DNA construct')])
ed += feat('promoter', '50..120', [('label', 'AmpR promoter', False)])
ed += feat('CDS', '121..420', [('codon_start', '1', False), ('gene', 'bla'), ('product', 'beta-lactamase'),
                              ('label', 'AmpR', False), ('note', 'confers resistance to ampicillin'), ('translation', protein(cdsS, 1))])
ed += feat('rep_origin', '700..1288', [('direction', 'RIGHT', False), ('label', 'ori', False)])
ed += origin(snap) + ['//']
ed += ['LOCUS       pMOCK_bench        1200 bp ds-DNA     circular      12-NOV-2026', 'DEFINITION  .',
       'FEATURES             Location/Qualifiers']
ed += feat('CDS', 'complement(201..500)', [('label', 'KanR')])
ed += feat('misc_feature', '600..650', [('label', 'MCS')])
ed += origin(bench) + ['//']
open(f'{F}/mock_snapgene_benchling.gb', 'w').write('\n'.join(ed) + '\n')
print('mock_prokka_style / mock_snapgene_benchling written')

# (5) gene names snpEff would take from /gene_synonym (2026-11-17). snpEff 5.1 names a gene from /gene, then
#     /gene_synonym, then the locus tag; NCBI's S288C file has 32 genes with a synonym and no /gene, one of
#     them (YDR341C, synonym RRS1) named after another gene. The record mirrors that: YSYN001W carries the
#     synonym SYN1 and no /gene, YSYN002W is /gene="SYN1"; YSYN003C (- strand) has two synonyms in a value
#     long enough to wrap onto a continuation line. The extract task removes every /gene_synonym from
#     snpEff's copy, so the three genes are stored as YSYN001W, SYN1 and YSYN003C, the GFF3's names.
random.seed(13)
cds1, cds2, cds3 = orf(100), orf(100), orf(100)
syn = place(place(place(rnd(3000), 101, cds1), 1001, cds2), 1601, cds3, -1)
sy = ['LOCUS       yMOCK_syn               3000 bp    DNA     linear   CON 17-NOV-2026',
      'DEFINITION  Saccharomyces cerevisiae mock chromosome with synonym-only gene names.',
      'ACCESSION   yMOCK_syn', 'VERSION     yMOCK_syn', 'KEYWORDS    .',
      'SOURCE      Saccharomyces cerevisiae S288C', '  ORGANISM  Saccharomyces cerevisiae S288C',
      'FEATURES             Location/Qualifiers']
sy += feat('source', '1..3000', [('organism', 'Saccharomyces cerevisiae S288C'), ('mol_type', 'genomic DNA')])
def syn_gene(loc, tag, cds, gene=None, synonym=None):
    names = ([('gene', gene)] if gene else []) + [('locus_tag', tag)] + ([('gene_synonym', synonym)] if synonym else [])
    out = feat('gene', loc, names) + feat('mRNA', loc, names + [('product', 'uncharacterized protein')])
    return out + feat('CDS', loc, names + [('codon_start', '1', False), ('product', 'uncharacterized protein'),
                                           ('translation', protein(cds, 1))])
sy += syn_gene('101..400', 'YSYN001W', cds1, synonym='SYN1')
sy += syn_gene('1001..1300', 'YSYN002W', cds2, gene='SYN1')
sy += syn_gene('complement(1601..1900)', 'YSYN003C', cds3,
               synonym='YSYN003C-A; YSYN003C-B; YSYN003C-C; YSYN003C-D; YSYN003C-E')
sy += origin(syn) + ['//']
open(f'{F}/mock_gene_synonym.gb', 'w').write('\n'.join(sy) + '\n')
print('mock_gene_synonym written')
