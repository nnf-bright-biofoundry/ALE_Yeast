# Genes affected by cohort SV and copy-number rows: research note

**Status: research only, nothing built, nothing decided** (`PLAN_next_checklist.md` §P, hand-over of 2026-11-12).
Written 2026-11-13 on branch `cn-sv-annotation`. It answers two questions before any code is written:

1. Which existing tools name the genes under a copy-number segment or window, and does one fit a microbial
   genome whose only annotation is the user's GenBank file?
2. What does snpEff write on the SVDB-merged cohort SV VCF (option A of the plan), and how do tools, papers and
   ALEdb present the affected genes?

The recommendation is in §5. Every number below names its script and run; labels follow
`testing_best_practices.md` §13 (*measured* / *inferred* / *assumed*).

## 1. Where the pipeline stands today

| Fact | Evidence | Label |
|---|---|---|
| The per-sample SV and CNVKit VCFs under `annotation/` carry snpEff `ANN`; the cohort SV VCF and the cohort CSVs carry no gene | `PLAN_next_checklist.md` §P, contract-test output of `8543faf`; [`docs/usage/mutation_annotation.md`](../usage/mutation_annotation.md) | measured (earlier session) |
| CNVKit's bins have no gene name: every `.cnr` / `.cns` row of the pilot has `-` in the `gene` column | `variant_calling/cnvkit/NODRUG-GM2/NODRUG-GM2.md.cnr`: 2,414 of 2,414 bins | measured |
| `CNVKIT_GENEMETRICS` therefore publishes an **empty table** (header only) for every sample | `NODRUG-GM2.md.genemetrics.tsv`: 1 line | measured |
| The snpEff-annotated CNVKit VCF puts **799 `ANN` entries (87,750 characters of INFO)** on one 629 kb duplication call | `annotation/cnvkit/NODRUG-GM2/NODRUG-GM2.cnvcall_snpEff.ann.vcf.gz`, record XII:449240 | measured |

Run: the 4-sample full-genome pilot `output_ottilie_pilot_2026-09-09/` (pre-built reference files, database
`R64-1-1.105`, 17 contigs, 7,127 genes in the report GFF3). Its CRAMs and VCFs are on the current recipe.

## 2. Measured: snpEff on the merged cohort SV VCF (option A)

Scripts: [`cn_sv_gene_annotation/run_snpeff_on_cohort_sv.sh`](cn_sv_gene_annotation/run_snpeff_on_cohort_sv.sh)
and `summarise_sv_ann.py` (commit `44824f3`). Same image and arguments as the pipeline's `SNPEFF_SNPEFF`
(`biocontainers/snpeff:5.1`, `-nodownload -canon -v`). Outputs:
[`cn_sv_gene_annotation/results_pilot_2026-09-09/`](cn_sv_gene_annotation/results_pilot_2026-09-09/)
(`summary.txt`, `timing.txt`, one row per record in `*.records.tsv`).

**It works, and it is cheap.** 52 of 53 PASS records and 336 of 339 union records get `ANN`; 7 to 8 s per file
on the dev VM; the PASS file grows from 84 KB to 357 KB of text, the union file from 535 KB to 1.2 MB.

PASS cohort VCF (`sv_cohort_merged_union_pass.vcf.gz`, 53 records), by ALT form:

| ALT | Records | With `ANN` | `ANN` entries, median / max | Genes under the variant, median / max | Records with no gene under them | Longest `ANN` |
|---|---|---|---|---|---|---|
| `<DEL>` | 30 | 30 | 9 / 36 | 0 / 15 | 22 | 4.4 KB |
| breakend (`BND`) | 13 | 12 | 1 / 8 | 2 / 2 | 1 | 0.9 KB |
| `<INV>` | 5 | 5 | 233 / 941 | 115 / 469 | 1 | **100 KB** |
| sequence-resolved | 3 | 3 | 9 / 10 | 1 / 1 | 1 | 3.0 KB |
| `<DUP:TANDEM>` | 2 | 2 | 207 / 207 | 55 / 55 | 0 | 29 KB |

"Genes under the variant" counts gene names in entries whose effect is something other than
`upstream_gene_variant`, `downstream_gene_variant` or `intergenic_region`.

What the records show:

1. **Flanking genes dominate.** snpEff reports every gene within 5 kb on either side (its default), and yeast
   has a gene every 2 kb. A 1.6 kb deletion inside *FLO9* gets four entries, one of them the hit; 22 of the 30
   PASS deletions (most of them on Mito, between genes) list up to 19 genes and touch none. A gene column fed
   from every `ANN` entry would be noise. It has to keep only the entries that are not flanking ones.
2. **Deletions and small duplications read well.** `XII:732282 <DEL>` 2.4 kb: `transcript_ablation` of *MET17*;
   `III:84801 <DEL>` 7.7 kb: *LEU2* and the tRNA next to it; `XV:722249` 190 bp: frameshift in *HIS3*. These are
   the strain's known markers, named correctly.
3. **Breakends name both partners.** Eight of the 13 PASS breakends read `gene_fusion` with `ADH1&YCF1`,
   `ADH1&PDR15`, `ADH1&YOR1`, `ADH1&VMR1`, `ADH1&NFT1`, `ADH1&YBT1`, `ADH1&BPT1`, `ADH1&PDR12`: the Green
   Monster cassette junctions with the deleted ABC transporters named, which is what a reader needs. The effect
   text is a model, not an observation: snpEff calls it a fusion with a frameshift and rates it HIGH, where the
   biology is a cassette replacing the gene. Three more cassette junctions, whose far end falls between genes,
   read `transcript_ablation` of *ADH1* plus several `feature_fusion` entries, which is misleading.
4. **Large events explode.** The three PASS inversions on XV (190 kb to 772 kb, the cassette "star" paired
   across the chromosome) carry 233 to 941 entries, one `inversion` entry per gene inside, up to 100 KB in one
   INFO field (188 KB in the union file). The whole-Mito tandem duplication carries 207 entries, with all 55
   gene names joined by `&` in one field. This is the same behaviour as the 799-entry CNVKit record of §1.
5. **The first entry is not always the useful one.** `XV:159660 <DEL>` (33 kb) opens with
   `chromosome_number_variation` and an empty gene field, flagged `ERROR_OUT_OF_CHROMOSOME_RANGE`; the genes are
   in the 35 entries after it. A reader that takes the first entry, as `generate_index.py` does for the SNV table,
   shows no gene for it.
6. **Three records get nothing.** `XIV:6633 <INS>` (a symbolic insertion), the TIDDIT breakend `XIV:784037`
   whose mate `XV:1091292` lies one base past the end of the contig, and the PASS breakend
   `Mito:1 → ]MITO:85779]`, where the mate's contig name is in upper case in the ALT string. Why snpEff skips
   each is inferred from the record, not from snpEff's log; where the upper-case name comes from was not looked
   into.
7. **The cohort record agrees with the per-sample ones.** Joined on contig, position and ALT form: all 53 Manta
   and all 37 TIDDIT per-sample records that sit at a PASS cohort site have the same effect, impact, gene and
   feature fields. The full `ANN` string is identical for 52 of 53 (Manta) and 2 of 37 (TIDDIT), because the
   merged record keeps Manta's ALT spelling (`--priority manta,tiddit`) and `ANN` echoes the ALT in its first
   field and in the HGVS text. Nothing is gained or lost by annotating after the merge; it only saves reading
   several per-sample files.

Not measured: the GenBank route's database (the pilot uses the pre-built one; gene models differ slightly, see
[`genbank_noncoding_models.md`](genbank_noncoding_models.md)), snpEff newer than 5.1, and `-ud 0` (which would
drop the flanking entries at the source but would also change what users see in the per-sample files if applied
to the shared process).

## 3. Measured: genes under copy-number windows

### 3.1 Overlap with the report GFF3 (option C)

Script: [`cn_sv_gene_annotation/measure_cn_gene_overlap.py`](cn_sv_gene_annotation/measure_cn_gene_overlap.py)
(commit `44824f3`), output `results_pilot_2026-09-09/cn_gene_overlap.txt`. Input: the pilot's
`cn_cohort_collapsed.csv` (221 windows) and the report GFF3. A window is "changed" by the index's own rule (any
sample with log2 below -0.4 or above 0.3): 167 windows, the number on the index card.

| | Changed windows (167) | Runs of adjacent changed windows (49) |
|---|---|---|
| Span | median 5.0 kb, max 65 kb | median 80 kb, max 534 kb |
| Genes overlapped | median 4, max 48 | median 42, max 350 |
| Rows with more than 10 genes | 7 | 40 |
| Rows with more than 50 genes | 0 | 22 |
| Rows where a gene is cut by the row's edge | 144 | 39 |

Two things follow. A window row holds a readable number of genes (a median of 4), but its edges are bin edges,
not breakpoints: 144 of 167 rows cut a gene, so "partial overlap" at window level says where a bin ends, not
that a gene is half duplicated. And as soon as windows are joined into events, the gene list is unreadable (a
median of 42, up to 350): a row needs a count and a few names, with the full list elsewhere.

The 167 include many windows that cross the threshold in one sample by a small margin; they are the rows the
index shows today, not 167 biological events.

### 3.2 CNVKit's own gene naming and `genemetrics`

Script: [`cn_sv_gene_annotation/try_cnvkit_annotate.sh`](cn_sv_gene_annotation/try_cnvkit_annotate.sh) (commit
`44824f3`), output `results_pilot_2026-09-09/cnvkit_annotate.txt`. CNVKit 0.9.10; the run's own bins named with
`cnvkit.py target --annotate <GFF3>`, the names put into the run's `.cnr` files, then `genemetrics` with its
default threshold (log2 0.2) and minimum of 3 bins.

- CNVKit reads the GFF3 ("Detected file format: gff") and names 2,427 of 2,431 bins.
- The names are every GFF3 feature that touches the bin, not genes: gene names, exon ids
  (`YJL225C_mRNA-E1`) and, for genes without a name, a piece of the description text
  (`[Source:SGD%3BAcc:S000003754]`). The longest name field is 330 characters. A gene-only file (BED or a
  filtered GFF3) would be needed.
- `genemetrics` then writes one row per name per sample: 136 to 620 rows without segments, 54 to 887 with
  `-s`, for one sample each. With 5 kb bins and the 3-bin minimum, a gene's "own" value is the mean of three
  bins covering 15 kb, so neighbours share values. There is no cohort form of this table.

## 4. Research: tools and presentation

Read on 2026-11-13 from tool documentation, source code and paper text; nothing in this section was run. *Source*
= the code or text at the link was read; *doc* = read through a page summary, so check the wording before quoting
it further; *not verified* = from memory, listed in §4.4.

### 4.1 Tools that name the genes under a segment, window or SV

| Tool | What it needs | Fits a GenBank-only microbe? | Output shape | Partial overlap |
|---|---|---|---|---|
| **CNVKit `--annotate`** (0.9.10, the pinned version) | refFlat, BED or GFF, auto-detected ([target.py](https://github.com/etal/cnvkit/blob/v0.9.10/cnvlib/target.py), [gff.py](https://github.com/etal/cnvkit/blob/v0.9.10/skgenome/tabio/gff.py); source) | Yes, with a gene-only file (§3.2) | Names in the `gene` column of `.cnr` / `.cns`, comma-joined | Any overlap names the bin |
| **CNVKit `genemetrics`** | Bins with names ([reports](https://cnvkit.readthedocs.io/en/stable/reports.html); doc) | Only after the above | One row per gene per sample; a large event lists every gene | A gene with a breakpoint gets one row per segment |
| **snpEff 5.1 on an SV VCF** | The run's snpEff database | Yes, already in the run (§2) | One `ANN` entry per gene, transcript and exon effect, in one INFO field | Whole or partial at exon level only; a gene the edge clips is still "deleted" or "duplicated" ([SnpEffectPredictor.java](https://github.com/pcingola/SnpEff/blob/v5.1/src/main/java/org/snpeff/snpEffect/SnpEffectPredictor.java); source) |
| **Ensembl VEP `--gff --fasta`** | Sorted, indexed GFF with a biotype per transcript, plus FASTA ([options](https://www.ensembl.org/info/docs/tools/vep/script/vep_options.html); doc) | Yes, as a second annotator to build and maintain | One block per transcript | `--overlaps`: share and length of the transcript covered |
| **bedtools intersect** | Rows as BED, genes as GFF3 or BED ([doc](https://bedtools.readthedocs.io/en/latest/content/tools/intersect.html)) | Yes | One row per row-gene pair with the overlap in bp | Whatever the caller defines |
| **GATK SVAnnotate** | A GATK-SV style VCF and a GTF ([source](https://github.com/broadinstitute/gatk/blob/master/src/main/java/org/broadinstitute/hellbender/tools/walkers/sv/SVAnnotate.java)) | Poor fit as a tool | A gene list per consequence | The most careful definitions found: copy gain = the whole transcript is duplicated; partial = one breakpoint inside; separate terms for a breakend in an exon and for the nearest gene |
| **AnnotSV** | Its own data bundle; the code accepts only human and mouse builds ([config](https://github.com/lgmgeo/AnnotSV/blob/master/share/tcl/AnnotSV/AnnotSV-config.tcl); source) | No | Both shapes at once: a `full` row per SV and a `split` row per gene | In the split rows (not verified) |
| **ClassifyCNV** | `--GenomeBuild {hg19,hg38}` ([README](https://github.com/Genotek/ClassifyCNV); source) | No | One row per CNV with gene-list columns | |
| **bcftools csq** | Ensembl GFF3 only; symbolic alleles are left unannotated ([manual](https://samtools.github.io/bcftools/bcftools.html); doc) | No | | |
| **PURPLE (nf-core/oncoanalyser)** | Human resources only | No | One row per gene with the minimum and maximum copy number | |
| **breseq** | GenBank ([output format](https://github.com/barricklab/breseq/blob/master/docs/output.md); source) | Yes by design, but it annotates its own calls, not CNVKit's or Manta's | One row per mutation with a gene range and list | Bracket notation, §4.3 |

What nf-core ships: sarek 3.5.1 sends the Manta and TIDDIT VCFs through snpEff / VEP and runs CNVKit without
`--annotate` (`--method wgs --diagram --scatter`, the fork's line is the same), so upstream's `genemetrics` table
is empty on WGS too; raredisease annotates SVs with SVDB query and VEP; oncoanalyser is human-only (all *doc*).
No nf-core pipeline was found that names genes under copy-number segments for a non-model genome.

Two source-level facts about snpEff 5.1 that explain §2:

- An event larger than 1 Mb, or larger than 1 % of a contig that is itself longer than 1 Mb, takes a separate
  "huge" path (`HUGE_DELETION_SIZE_THRESHOLD`, `HUGE_DELETION_RATIO_THRESHOLD` in
  [Variant.java](https://github.com/pcingola/SnpEff/blob/v5.1/src/main/java/org/snpeff/interval/Variant.java)).
  On S288C that is four contigs (IV, VII, XII, XV): an event of 10 to 15 kb there is annotated differently from
  the same event on any other contig. The 33 kb deletion on XV of §2 item 5 is the measured case; that the rule
  explains it is inferred.
- The ALT parser has branches for `<DEL`, `<INV`, `<DUP` and breakends only
  ([VcfEntry.java](https://github.com/pcingola/SnpEff/blob/v5.1/src/main/java/org/snpeff/vcf/VcfEntry.java)),
  which fits the unannotated `<INS>` of §2 item 6.

### 4.2 How the affected genes are presented

Two shapes recur, and AnnotSV's default emits both:

- **One row per event, with a gene list**: breseq, ClassifyCNV, SVAnnotate, AnnotSV `full`, snpEff `ANN`.
- **One row per gene**: CNVKit `genemetrics`, PURPLE, AnnotSV `split`.

Yeast evolution papers use the per-event shape and almost never list genes:

| Paper | How a copy-number event is shown |
|---|---|
| Dunham et al. 2002, PNAS | Region plus one named gene ("adjacent to CIT1", the region "that includes the high-affinity hexose transporters"); breakpoints at transposon sequences (abstract only) |
| Gresham et al. 2008, PLoS Genet ([PMC2586090](https://europepmc.org/article/PMC/PMC2586090)) | Genome-wide copy-number figures; the text names the driver (SUL1, HXT6/7); transposon and tRNA sequences at the breakpoints in a supplementary table |
| Selmecki et al. 2015, Nature ([PMC4497379](https://europepmc.org/article/PMC/PMC4497379)) | Per-clone copy-number figures; HXT6/7 named; breakpoints at transposable elements; no gene lists |
| Fisher et al. 2018, PLoS Genet ([PMC5991770](https://europepmc.org/article/PMC/PMC5991770)), Table 2 | One row per recurrent event: Chr., Start, End, Length, Copy Number, Description, Type, Clones. **No gene column** |
| Lauer et al. 2018, PLoS Biol ([PMC6298651](https://europepmc.org/article/PMC/PMC6298651)) | Read-depth plots with the driver (GAP1) marked; boundaries in a supplement |
| Sunshine et al. 2015, PLoS Biol ([PMC4444335](https://europepmc.org/article/PMC/PMC4444335)) | Events named by chromosome arm and structure, then candidate driver genes per amplicon |

The pattern: a whole-chromosome or arm event is a row with coordinates, size and copy number, and no gene list.
A segmental event names one to three candidate genes and the feature at the breakpoint (Ty, LTR, tRNA). The full
list goes to a supplement.

### 4.3 breseq and ALEdb

ALEdb's mutations come from breseq (Phaneuf et al. 2019, [PMC6323966](https://europepmc.org/article/PMC/PMC6323966)),
so its gene cell follows breseq's notation. From breseq's output documentation (source): the gene column "may be
a single gene, multiple overlapping genes (gene1|gene2), an intergenic region (gene1/gene2), or a range that
covers several genes (gene1–geneN). Brackets around a [gene] in a range mean that the mutation begins or ends
within that gene." In the code, the description lists the affected gene names up to a cutoff of 15; from 15 on
the page shows "N genes" with a control that reveals the list. The ALEdb table measured for §P (experiment 2621)
shows the same family of cells (`Δ1,248 bp`, `coding (5‑1252/1254 nt)`). How ALEdb's page writes a deletion of
many genes was not looked at on the site (§4.4).

### 4.4 Not verified from a primary source

AnnotSV's row wording and overlap columns; how GISTIC, cBioPortal, DECIPHER and ClinVar present genes (not used
above for that reason); that CNVnator, Control-FREEC and GATK's gCNV post-processing write no gene; ALEdb's
on-site rendering of a multi-gene deletion or amplification; the supplementary tables of Gresham 2008 and Lauer
2018; snpEff releases after 5.1 and CNVKit 0.9.11; the *doc* quotes of VEP, bedtools, bcftools and CNVKit.

## 5. Recommendation

For the user to decide; nothing is built.

1. **Structural variants: option A, with two rules for reading `ANN`.** One snpEff task on the merged cohort SV
   VCF costs seconds, needs no new input, and gives the same genes as the per-sample files (§2 item 7). The
   table must not show `ANN` as it comes: (a) drop the flanking entries (upstream, downstream, intergenic), and
   (b) collect gene names over all remaining entries, not from the first one (§2 items 1 and 5). Show the effect
   only for events small enough to mean something (a deletion or duplication of a few genes, a breakend); for a
   large inversion or a contig-scale duplication show a gene count. Where the cut-off lies is a design choice for
   P.3.
2. **Copy number: option C, the overlap against the run's own GFF3, in the report code.** No existing tool fits:
   the clinical ones are tied to human builds, CNVKit's naming needs a gene-only file, changes `.cnr` / `.cns` for
   every run and ends in a per-sample, per-gene table (§3.2), and the CNVKit VCF through snpEff gives 799 entries
   for one call (§1). The overlap is a few lines, uses the gene names the SNV table already shows, and is the
   only route that works on the cohort windows, which have no VCF. The same lookup can give SV rows their gene
   names if option A is not taken, without effects.
3. **Presentation: one row per event, breseq's cell.** A gene range with brackets for a gene the edge cuts
   (`[geneA]–geneN`), a gene count, the names listed up to a limit (breseq uses 15) and collapsed beyond it, the
   full list in the CSV. A whole-contig or arm-scale row gets the count only, as in the papers of §4.2. This is
   the notation ALEdb's readers know.
4. **Do not read partial overlap into window edges.** 144 of the 167 changed windows cut a gene at a bin edge
   (§3.1). Brackets mean "the row's edge falls in this gene", nothing about function. A functional reading of
   partial overlap belongs to SV rows with base-level breakpoints.
5. **Left for later, each needs its own decision:** which genes count (dubious ORFs, tRNAs, Ty elements); the
   feature at each breakpoint (Ty, LTR, tRNA), which the papers report as often as genes and which depends on the
   GenBank carrying those features; joining windows into events before naming genes (the lists are unreadable
   without a collapse rule, §3.1); a per-gene export (AnnotSV's `split` shape); `GENERATE_INDEX` has no GFF3
   input today; the GenBank route's gene models; the empty `genemetrics.tsv` that every run publishes.

## 6. Decisions

- **2026-11-16 (user): a large copy-number row shows its coordinates, its size and its share of the contig. No
  chromosome-arm label for now.** An arm label would need a `centromere` feature, which is optional in GenBank
  and absent for bacteria, plasmids and the mitochondrion, and the GenBank route's report GFF3 keeps only
  `gene`, `mRNA`, `CDS` and `exon` rows today (measured on the contract-test output of `3ecbef7`: 2,116 / 1,968 /
  2,086 / 2,086 rows, no other type; the test GenBank itself has 16 `centromere` features). Passing centromeres
  and breakpoint features (Ty, repeats, tRNA) through the builder stays an open idea, not planned.
