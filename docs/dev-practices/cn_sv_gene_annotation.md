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

| | Changed windows (167) | Runs of consecutive changed windows, gaps allowed (49) |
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

**Correction (2026-11-17): the 49 runs are not adjacent windows.** No two rows of `cn_cohort_collapsed.csv` touch
(the cohort builder already merges touching bins), so a run here joins changed windows that FOLLOW each other on a
contig across gaps of normal copy number (median gap about 35 kb on the pilot; *ad hoc* count, no committed script). They are not a usable event; the
gene counts of the right-hand column describe those bridged spans. The copy-number event is now its own research
task ([`merged_mutation_table.md`](merged_mutation_table.md) §4).

**Since 2026-11-18 the report's rows are changed regions, not windows** ([`cn_event_definition.md` §5](cn_event_definition.md)).
The same script on the pilot's `cn_changed_regions.csv` (6 regions since the rows are cut so as not to overlap,
2026-11-23, 5 before; output `results_pilot_2026-09-09/cn_gene_overlap_regions.txt`, re-run that day, its first
line names the input md5; read its "changed windows" block, every region passes the rule; its "runs" block joins
regions that do not touch and does not apply): span median 37 kb, max 230 kb (chr I whole); genes overlapped
median 27, max 126; 5 of 6 regions hold more than 10 genes, 1 more than 50; 4 cut one gene at an edge.
*Measured.* The conclusion above holds for
regions: a row needs a gene count and a few names, the full list elsewhere. The window figures in this section,
§5 and §6 describe the report before that date.

The 167 include many windows that cross the threshold in one sample by a small margin; they are the rows the
index shows today, not 167 biological events. Decided 2026-11-18: the report's copy-number rows become
"changed regions" built from CNVKit's segments ([`cn_event_definition.md` §5](cn_event_definition.md)); the
counts here are per window and are re-measured on regions when those are built.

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

For the user to decide; nothing is built. **Read §6 with it:** since this was written the user has taken item 1,
kept the CSV matrices for copy number, with the gene-name source of item 2 still to be chosen (§6.3), and
dropped the arm label of item 3's sources.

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

## 6. Decisions, discussion and measurements after the note (2026-11-13 to 2026-11-17)

Numbers marked *ad hoc* were counted in the session with throwaway code: no committed script produced them.
Re-measure with a script before quoting them anywhere else.

### 6.1 Decided by the user

- **SV rows: a new snpEff task on the merged cohort SV VCF** (2026-11-17), read with the two rules of §5 item 1.
  The alternative, lifting `ANN` from the per-sample annotated files, was looked at: it saves one task of about
  8 s, needs a join on contig, position and ALT form across callers and samples, and on the pilot finds a
  per-sample record with the same key for 49 of the 53 PASS cohort records; the other 4 have a record at the same
  position with a different ALT form (*ad hoc*; the 4 were not inspected).
- **Which genes count: every `gene` feature of the user's GenBank, no filtering** (2026-11-17). On the GenBank
  route the report GFF3 has one `gene` row per `gene` feature of the file (2,116 of 2,116 on the test GenBank,
  contract-test output of `3ecbef7`) carrying `ID`, `Name` and `locus_tag` only: no biotype, no product. Dubious
  ORFs were a property of the Ensembl pre-built files and are absent from RefSeq, so the curator of the GenBank
  decides, not the pipeline. The user sees this as one more reason to make the GenBank route, with a public file,
  the main one.
- **A large copy-number row shows its coordinates, its size and its share of the contig. No chromosome-arm
  label for now** (2026-11-16). An arm label would need a `centromere` feature, which is optional in GenBank and
  absent for bacteria, plasmids and the mitochondrion, and the GenBank route's report GFF3 keeps only `gene`,
  `mRNA`, `CDS` and `exon` rows today (same output: 2,116 / 1,968 / 2,086 / 2,086 rows, no other type; the test
  GenBank itself has 16 `centromere` features). Passing centromeres and breakpoint features (Ty, repeats, tRNA)
  through the builder stays an open idea, not planned.

### 6.2 Leaning, not final

(The gene cell below was decided on 2026-11-17: [`merged_mutation_table.md`](merged_mutation_table.md) §1.)

- **Gene cell: the gene list first, with a breseq-style expand.** breseq's HTML (source, `output.cpp`) prints
  the gene column as a range, first gene to last gene, with brackets round a gene the event starts or ends in,
  and the description as the list of names: in full below 15 genes, as "N genes" with a Show button from 15 on.
  The 15 is hard-coded; the hidden list stays in the page. The user's condition is the storage cost on the
  2-sample and 4-sample runs. Gene-name lists of the changed copy-number windows (*ad hoc*): 41 windows, 201
  names, 1.3 KB on the test set (index 623 KB); 167 windows, 856 names, 5.7 KB on the pilot (index 958 KB). The
  lists are per event, so they do not grow with the number of samples; SV rows are not in these counts.
- **The user's earlier thought: no gene annotation at all for large copy-number changes.** Compatible with the
  above as a limit beyond which a row shows no genes, or the count only. No limit chosen.
- **`genemetrics.tsv`: leave it and document it** (proposed by the assistant, not confirmed). It comes from
  upstream sarek's CNVKit subworkflow, is header-only on both routes (the contract-test output on the GenBank
  route has the same empty file, every bin named `-`), and nothing in the report reads it: the index script, the
  templates and `tower.yml` do not mention it.

### 6.3 Decided: copy number stays in the CSV matrices

**Decision (user, 2026-11-17): the CSV matrices stay the copy-number record; the windows are not converted to a
cohort VCF.** A cohort VCF of copy-number *events*, derived from the matrix, can follow once an event is defined.

The check behind it, run once on the pilot (*ad hoc*, code not kept; re-measured with a committed script in §6.5, same numbers): the 167 changed windows written as `<DUP>` /
`<DEL>` records with each sample's fold change, then snpEff 5.1 (`R64-1-1.105`). 168 records, all with `ANN`, 6 s,
23 KB to 574 KB.

- **snpEff's effects on windows are artefacts**: 125 `transcript_ablation`, 39 `gene_fusion`, 27
  `frameshift_variant`, all from bin edges or from a log2 dip read as a deletion. Only the gene names are usable.
- **The names differ from the GFF3 overlap of §3.1 in 42 of 168 records**: transposable-element genes
  (`EXON_X_472760_474082` for `YJR027W`), tRNAs, one pseudogene.
- **Windows are measurements, not calls**, and their value is fold change, which has no standard VCF field
  (CNVKit's own VCF writes `CN=3` for a fold change of 1.16).
- **Not a problem:** a window gained in one sample and lost in another is 1 of the 167; two records at the same
  position, both annotated.

Left for the P.3 design: (1) define the copy-number event (joined windows or segments, a size or amplitude floor;
the hard case is samples changing over the same region with different boundaries); (2) choose the gene-name source,
GFF3 overlap or snpEff on an event VCF, after the same check on the GenBank route.

### 6.4 Still not measured or checked

snpEff newer than 5.1; how ALEdb's own page renders a multi-gene deletion; whether the fork's CNVKit annotation
line is listed in `SAREK_MODIFICATIONS.md`. (The GenBank-route database, listed here until 2026-11-17, is §6.5.)

### 6.5 Measured: the same pilot records on the GenBank route's database (2026-11-17)

The pilot's own SV VCFs and copy-number windows, annotated against the database the GenBank route builds from the
full-genome file `data/ottilie/S288C_reference/S288C_R64_ensembl_chrnames.gb` (17 contigs, 6,477 genes, the file the
test GenBank was cut from). Only the database changes, so every difference against §2 and §6.3 is the route's. No
pipeline run: the reference was built outside a run with the pipeline's own scripts, images and commands. Scripts in
[`cn_sv_gene_annotation/`](cn_sv_gene_annotation/), outputs in
[`results_genbank_route_2026-11-17/`](cn_sv_gene_annotation/results_genbank_route_2026-11-17/) (the built database and
the annotated VCFs are not committed; the scripts rebuild them in under a minute). All numbers *measured*.

**The full-genome GenBank is ready for the route** (`build_genbank_route_db.sh` → `verdicts.txt`,
`fasta_compare.txt`). Both steps pass every check: identifiers OK with the lab-made note (LOCUS == VERSION on 17 of
17), genetic code Mito = 3 and 16 standard, protein check 6,021 CDS with Errors: 0, 17 of 17 contig names in the cache.
Extract 3 s, build 15 s. The derived FASTA is identical to the pilot's `S288C_R64.fa` on all 17 contigs (length and
md5, same order), so the pilot's coordinates hold on this database and a re-alignment would not change them. This is
the first time the full-genome file went through the builder; the contract test runs only the 5-contig cut.

**SV rows** (`run_snpeff_on_cohort_sv.sh` on the new database, then `compare_sv_ann_dbs.py` against a re-run on
`R64-1-1.105`, which reproduces the committed §2 records exactly; `sv/*.compare_prebuilt.tsv`):

| PASS cohort VCF, 53 records | Pre-built `R64-1-1.105` | GenBank route |
|---|---|---|
| Records with `ANN` | 52 | 52 |
| `ANN` entries in total | 2,347 | 1,852 |
| Largest inversion, entries | 941 | 827 |

Between the two, 45 of 53 records hit the same genes and 50 have the same top impact. The 8 records that differ do so by **which features are genes**, not by error. Only the pre-built database names
transposable elements as invented `EXON_<contig>_<start>_<end>` genes and the dubious ORFs (`YOL013W-A`…, Mito
`Q0010`, `Q0032`, `Q0144`…); only the GenBank route names non-coding RNA genes (snoRNAs `SNR*`, tRNAs `SUP3`, `SUF17`,
`SUP53`, `YNCO*`), the Mito rRNAs and `RPM1`. Two small Mito deletions fall from HIGH to MODIFIER: their one hit gene
was a dubious ORF that RefSeq does not carry. A Mito inversion over a tRNA was HIGH on the pre-built database, which
models the tRNA as a protein-coding transcript (`inversion` + `WARNING_TRANSCRIPT_MULTIPLE_STOP_CODONS`), and is
`intragenic_variant` MODIFIER on the GenBank route. Union file (339 records): same hit gene names in 290, same top
impact in 327.

**Copy-number windows** (`cn_windows_snpeff_vs_overlap.py`, the §6.3 check, now in a committed script; the pre-built
run reproduces its numbers: `cn_prebuilt.txt`, `cn_genbank.txt`):

| 168 window records | Pre-built + `S288C_R64.gff3` | GenBank route + its GFF3 |
|---|---|---|
| Same gene names as the GFF3 overlap | 126 | 160 |
| Same gene ids as the GFF3 overlap | 132 | **168** |
| What differs | 74 transposable-element genes: `YJR027W` in the GFF3, `EXON_X_…` in snpEff | 8 records: the name only, see below |

On the GenBank route snpEff and the GFF3 overlap find **exactly the same genes** under every window; the choice of
source no longer decides gene identity. snpEff's effects on windows remain the bin-edge artefacts of §6.3.

**New finding: snpEff names a gene by its synonym when it has no `/gene`** (`count_synonym_named_genes.py` →
`synonym_named_genes.txt`). snpEff 5.1 reads the gene name from `/gene` and, if there is none, from `/gene_synonym`;
the builder's GFF3 names such a gene by its locus tag. 32 of the 6,477 genes of the full file (6 of them `/pseudo`)
and 10 of the 2,116 of the test GenBank have a synonym and no `/gene`. What snpEff writes for them:

| Locus tag (GFF3 name) | snpEff's name | The synonym is |
|---|---|---|
| `YKR104W` | `NFT1` | a gene name, fair |
| `YAR061W` | `YAR062W` | a retired locus tag, which reads as another gene |
| `YLR157W-E` | `YLR157W-B%3B_YLR157W-C` | two synonyms, escaped into one string |
| `YDR341C` | `RRS1` | **the standard name of another gene**: `YOR294W` has `/gene="RRS1"`, so two loci share one name |

This is not P.3-specific: snpEff names genes for the SNV table and every per-sample annotated VCF, so the GenBank
route shows these names today. The contract-test output of 2026-11-12 carries `RRS1` (for `YDR341C`), `YAR062W`,
`YDR210W-C` and `YDR210W-D` in the per-sample HaplotypeCaller VCFs, and `YDR210W-D` in a soft-filtered row of
`snv_indel_sites.csv`. The pre-built route is not affected (Ensembl's database carries its own names). The fix belongs
in the builder: give snpEff an explicit name in the copy it builds from (the locus tag, as the GFF3 does), so both
outputs agree. **Fixed 2026-11-17** by removing every `/gene_synonym` from snpEff's copy:
[`genbank_reference_input.md`](genbank_reference_input.md) §4b. After the fix the 168 copy-number records agree
on the name as well as the id.

**Recommendation after §6.5 (assistant, not decided):**

1. **Builder fix first, own commit:** `/gene` = locus tag in snpEff's copy where a gene has none, so snpEff, the GFF3
   and every table name a gene the same way. Small, on the GenBank route only, and P.3 then inherits one naming.
2. **Copy-number gene names: the GFF3 overlap** (§5 item 2). It now gives the same genes as snpEff, needs no event VCF
   and no artefact effects, and once item 1 is in it uses the same names as the SNV and SV rows. Costs a GFF3 input to
   `GENERATE_INDEX` (the route's `reference/<db>/<db>.gff3`, or `report_gff3` on the pre-built route).
3. **SV rows: the snpEff task on the merged cohort VCF** as decided (§6.1), read with the two rules of §5 item 1.
   Cut-off for the effect: show effect and names up to 15 hit genes (breseq's limit, §4.3), above it the gene range and
   the count. On the pilot that puts every PASS deletion (max 12), breakend (2) and sequence-resolved record (1) under
   the limit, and the whole-Mito duplication (46) and the large inversions (105 to 425) above it.
4. **Copy-number event, a starting definition to test:** a run of adjacent changed windows on one contig, changed in
   the same direction in at least one sample, one row per run, each sample's cell its median fold change over the
   run's windows; no floor beyond the index's own thresholds until the rows are seen on the pilot. The
   hard case, samples with different boundaries over one region, becomes one row whose cells show it.
   **Withdrawn the same day:** the collapsed rows already join adjacent bins, and the 49 of §3.1 bridge gaps (see the
   correction there). The event is its own research task; the table's design is in
   [`merged_mutation_table.md`](merged_mutation_table.md), which records the decisions taken since.
5. **`genemetrics.tsv`:** leave it and say in `mutation_annotation.md` that it is empty by design (§6.2).
