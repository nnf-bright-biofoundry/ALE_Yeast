# How a mutation gets its annotation, and how to check one

For anyone who looks at a row of the mutation report and asks "why does it say that?". The page says where
the gene, the effect and the protein change of an SNV or indel come from, how to look one variant up in a
run's own files, what the annotation cannot tell you, and where to read on. Every command runs on the
output directory of a run (`<outdir>`); nothing needs the pipeline to run again.

Scope: SNVs and indels (HaplotypeCaller, annotated by snpEff 5.1). Structural variants and copy-number calls
are annotated by the same database, per sample and per caller, and that is where their annotation stops:

| Where | SV / copy-number annotation |
|---|---|
| `<outdir>/annotation/{manta,tiddit,cnvkit}/<sample>/*_snpEff.ann.vcf.gz` | yes, the `ANN` field (a breakend joining two genes reads `gene_fusion`, a whole-chromosome gain lists every gene on it) |
| The per-sample pages `mutation_reports/samples/<sample>_{manta,tiddit,cnvkit}_report.html` | yes, columns GENE, EFFECTS, IMPACT |
| The merged cohort SV VCFs `mutation_reports/data/sv_cohort_merged_{union,union_pass}.vcf.gz` | yes, the `ANN` field, since 2026-11-17, when the run annotates with snpEff (the same database and arguments as the per-sample VCFs) |
| The *Mutations* table of `index.html`, SV rows (since 2026-11-20) | yes: the genes hit (all `ANN` entries, upstream / downstream / intergenic ones excluded), the strongest effect, the impact; a row that hits no gene says which gene it is up- or downstream of. A breakend's genes come from the gene track at its two ends; `[gene]` marks a gene the event starts or ends inside (`docs/dev-practices/merged_mutation_table.md`) |
| The *Mutations* table of `index.html`, CNV rows (since 2026-11-23) | gene names only: every gene of the run's GFF3 that the region overlaps (a list up to 15 genes, else the first, the last and the count; the full list in the row detail). No effect, and Impact reads `n/a`: copy number is not annotated by SnpEff. Without a GFF3 the gene cell is empty |
| The *Chromosome copy number* table of `index.html` and the cohort CSVs (`sv_cohort_matrix_*.csv`, `cn_*.csv`) | **no gene column**: position, type and per-sample support or fold change only |

So to ask which genes a copy-number region touches, open the sample's CNVKit page, or use the gene-model command of
§2 on its coordinates.

## 1. Where the annotation comes from

```
your GenBank file ──► snpEff database ──► ANN field of every VCF record ──► the report's gene / effect columns
   (--genbank)        (built in the run)        (snpEff, all genes nearby)        (one annotation per variant)
```

1. **The gene models are the ones in your GenBank file**, nothing else. The run builds the snpEff database
   from the file's `CDS` features (`/gene`, `/locus_tag`, `/product`, `/translation`, `/transl_table`) and
   publishes the file, the database and the build log under `<outdir>/reference/<db>/`. A gene is named by
   its `/gene` symbol, else by its `/locus_tag`, never by a `/gene_synonym` (since 2026-11-17; before, snpEff
   printed the synonym, which can be another gene's symbol). On the pre-built
   route (`--fasta` + `--snpeff_cache`) the gene models are whatever that cache was built from.
   What the file must contain: [`prepare_reference.md`](prepare_reference.md).
2. **snpEff annotates each variant against every gene near it** and writes all of them into the record's
   `ANN` field, most severe first: the gene the variant is in, then every gene within 5 kb as
   `upstream_gene_variant` or `downstream_gene_variant` (snpEff's default distance). The pipeline runs
   `snpEff -nodownload -canon`: one transcript per gene (the canonical one; yeast genes have one anyway).
3. **The report shows the first annotation only.** The short-variant rows of the *Mutations* table of `index.html` and
   `mutation_reports/data/snv_indel_sites.csv` take the first `ANN` entry for the row's allele: columns `gene`,
   `effect`, `impact`, `hgvs_c`, `hgvs_p`. The other entries are in the VCF, not in the table.

The files:

| What | Where |
|---|---|
| The report's *Mutations* table as a file: PASS short variants, SVs and changed copy-number regions, one row each | `<outdir>/mutation_reports/data/mutations_all.csv` |
| The short-variant table behind the report, every site (any FILTER), one annotation each | `<outdir>/mutation_reports/data/snv_indel_sites.csv` |
| The annotated cohort VCF, every annotation | `<outdir>/annotation/haplotypecaller/joint_variant_calling/HaplotypeCaller_joint_calling_soft_filtered_snpEff.ann.vcf.gz` |
| snpEff's own summary and per-gene counts | `<outdir>/reports/snpeff/haplotypecaller/joint_variant_calling/` |
| The reference the run used: GenBank, FASTA, gene track, contig table, snpEff database, build log | `<outdir>/reference/<db>/` (GenBank route) |
| What the run checked about the reference (genetic code, protein check, contig names) | `<outdir>/reports/preflight/*.tsv`, and the *yAMP input checks* table of the MultiQC report |

## 2. Checking one variant yourself

The example is a real row of the test set: `IV:1184212 G>T`, reported as `TRR1`, `missense_variant`,
`p.Cys305Phe`. Replace contig and position with yours.

**All annotations of the variant, not only the first:**

```bash
VCF=<outdir>/annotation/haplotypecaller/joint_variant_calling/HaplotypeCaller_joint_calling_soft_filtered_snpEff.ann.vcf.gz
zcat $VCF | awk -F'\t' '$1=="IV" && $2==1184212 {
    n = split($8, a, ";")
    for (i = 1; i <= n; i++) if (a[i] ~ /^ANN=/) { sub(/^ANN=/, "", a[i]); m = split(a[i], b, ","); for (j = 1; j <= m; j++) print j": "b[j] } }'
```

```
1: T|missense_variant|MODERATE|TRR1|YDR353W|transcript|NM_001180661.1|protein_coding|1/1|c.914G>T|p.Cys305Phe|914/960|914/960|305/319||
2: T|upstream_gene_variant|MODIFIER|TRP4|YDR354W|transcript|NM_001180662.3|protein_coding||c.-535G>T|||||535|
3: T|upstream_gene_variant|MODIFIER|SPC110|YDR356W|transcript|NM_001180664.3|protein_coding||c.-1895G>T|||||1895|
...
```

The fields, in order: allele, effect, impact, gene name, gene id, feature type, transcript id, biotype,
exon rank, DNA change, protein change, position in the cDNA / CDS / protein, distance to the gene.
The last number of line 2 says the variant is 535 bp upstream of TRP4: a promoter candidate that the report's
table does not show, because line 1 is more severe.

**The gene models at that position**, as the run saw them (GenBank route):

```bash
awk -F'\t' '$1=="IV" && $4<=1184212 && $5>=1184212' <outdir>/reference/<db>/<db>.gff3
```

```
IV  genbank  gene  1183299  1184258  .  +  .  ID=YDR353W;Name=TRR1;locus_tag=YDR353W
IV  genbank  CDS   1183299  1184258  .  +  0  ID=NP_010640.1-CDS;Parent=NP_010640.1
```

(two of the four lines; the mRNA and exon lines are left out here)

No line means the variant is in no gene of your GenBank file: its first annotation is then an upstream,
downstream or intergenic one. If you expected a gene there, the GenBank file is where to look.

**The same variant annotated again, by hand, with the run's own database** (Docker, about 10 seconds; the
image is the pipeline's):

```bash
printf '##fileformat=VCFv4.2\n#CHROM\tPOS\tID\tREF\tALT\tQUAL\tFILTER\tINFO\nIV\t1184212\t.\tG\tT\t.\t.\t.\n' > one.vcf
docker run --rm -v $(realpath <outdir>)/reference/<db>/snpeff_cache:/cache:ro -v $PWD:/w -w /w \
    quay.io/biocontainers/snpeff:5.1--hdfd78af_2 \
    snpEff -nodownload -canon -noStats -noLog -dataDir /cache <db> one.vcf | grep -v '^#'
```

Use it to ask "what if": another allele, a neighbouring base, the same change without `-canon`.

**Was the database itself verified?**

```bash
grep -v '^#' <outdir>/reports/preflight/snpeff_build_mqc.tsv <outdir>/reports/preflight/preflight_genbank_mqc.tsv
```

`snpEff build: protein check  OK  1965 CDS translate to the file's /translation` means snpEff translated every
CDS of the database and got the protein your GenBank file states: gene coordinates, strand, introns and
genetic code agree. `SKIPPED` means the file carries no `/translation` and nothing was verified.
`GenBank genetic code` lists the contigs that use a non-standard code (`Mito=3 (Yeast_Mitochondrial)`).

## 3. What the annotation cannot tell you

Each line names where it was measured.

| Limit | What you see | Read on |
|---|---|---|
| One annotation per variant in the report | A coding change in one gene hides that the variant is also 200 bp upstream of the next gene | §2, first command |
| The reference is not your strain | The annotation describes the change relative to the GenBank file. In an engineered strain a deleted or replaced gene is still annotated as if it were there (by construction, not measured); a GenBank file of the engineered genome changes that | [`prepare_reference.md`](prepare_reference.md) |
| Gene models differ between annotation sources | The same site can name another gene or model with a RefSeq GenBank than with an Ensembl-built cache: 12 of 100 sites differed in their first annotation (dubious ORFs, tRNAs, Ty elements) when the test set moved from one to the other on 2026-11-11; no site, genotype or truth mutation changed | [`genbank_reference_input.md`](../dev-practices/genbank_reference_input.md) §2, §7 |
| Non-coding genes have no model on the GenBank route | A variant inside a tRNA, rRNA or ncRNA gene is annotated against the neighbouring protein-coding genes | [`genbank_noncoding_models.md`](../dev-practices/genbank_noncoding_models.md) |
| The genetic code is per contig, from `/transl_table` | A mitochondrial or plasmid CDS without the qualifier is translated with the standard code: wrong amino-acid changes on that contig, flagged as a WARN row for an organelle | [`prepare_reference.md`](prepare_reference.md); [`genbank_reference_input.md`](../dev-practices/genbank_reference_input.md) §4 |
| Genetic code 11 (bacteria) is not verified by the protein check | The check does not compare the first residue, and code 11 differs from the standard code in start codons only | [`genbank_reference_input.md`](../dev-practices/genbank_reference_input.md) §7 |
| A feature without `/gene` or `/locus_tag` has no readable name | Plasmid-editor exports: the gene is named by position (`Gene_200_499`) | [`prepare_reference.md`](prepare_reference.md) |
| A breakend's ALT is upper-cased in the annotated SV VCFs | `]Mito:85779]N` reads `]MITO:85779]N`: the mate's contig name no longer matches the header when it has lower-case letters. The report maps it back; a script reading the VCF must compare the name without case | measured 2026-11-23 on the 4-sample pilot, the cohort SV VCF before and after snpEff |
| Up- and downstream calls reach 5 kb | In a compact genome most variants list several neighbouring genes; this is distance, not evidence of an effect | snpEff default |

Not annotation, but often behind the same question:

- **Is the variant real?** The `filter` column: `PASS`, or the name of the soft filter that flagged it. Nothing
  is removed. [`SOFT_FILTER_HAPLOTYPECALLER_JOINT.md`](../variant-calling/haplotypecaller/SOFT_FILTER_HAPLOTYPECALLER_JOINT.md)
- **Is it a mutation of this experiment or the strain's background?** The `differs_between_samples` column
  and the per-sample `GT` / `AD` / `VAF` columns. A site every sample carries is background relative to the
  reference. A site carried by some samples where the others have *no reads at all* (`AD 0,0`) is not counted
  as differing: on the test strain those are cassette junctions (`CHANGELOG.md`, entry of 2026-10-07).
- **Several alleles at one site:** the `multiallelic_site_alleles` column.

## 4. For a coding agent

A session opened in this repository reads `CLAUDE.md` first. For an annotation question give it the outdir
and the variant, and point it here. The code, in the order a variant passes through it:

| Step | Code |
|---|---|
| GenBank to FASTA, gene track, contig table, snpEff input | `bin/genbank_to_reference.py` (`modules/local/genbank_reference/`) |
| snpEff database build and its two gates | `modules/local/snpeff_build/`, `bin/snpeff_build_gates.sh` |
| Annotation | `modules/nf-core/snpeff/snpeff/`, options in `conf/modules/annotate.config` |
| The report's table and CSV (first `ANN` entry, the differing-sites rule) | `docs/igvreports/generate_index.py` |
| Tests that pin the behaviour | `tests/genbank_reference.nf.test`, `tests/snpeff_build.nf.test`, `tests/snpeff_codon_table.nf.test`, `tests/ottilie_e2e.nf.test` |

The four truth mutations of the test set (`IV:205738` RPO21, `IV:1184212` TRR1, `VII:233903` ROG1,
`XV:639861` YRR1; Ottilie et al. 2022) are a known-good reference point for any check.
