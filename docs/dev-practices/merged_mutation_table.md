# The mutation report's merged table: SNV / InDel, SV and copy-number rows in one table

**Status: design agreed 2026-11-17 and 2026-11-20; short-variant and SV rows built 2026-11-20 (build order step 3), CNV rows built 2026-11-23 (step 4).** This page holds what the merged table of `index.html` must do,
as decided with the user, and what is still open. Update it whenever a need is added or a decision changes; the
template contract ([`docs/igvreports/templates/README.md`](../igvreports/templates/README.md)) describes what is
built, this page what is wanted. The research behind the gene columns is
[`cn_sv_gene_annotation.md`](cn_sv_gene_annotation.md).

Today the index has an SNV / InDel table (every PASS site, ALEdb-style columns, a row detail on click) and separate
sections for structural variants, changed copy-number windows and whole chromosomes. The merged table puts SV and
copy-number rows next to the SNV / InDel rows, with filters, so that one table answers "what changed in this
cohort", and its CSV export is ready for in-depth analysis.

## 1. Columns

**Class + Type** (decided 2026-11-17). Class says what kind of evidence a row is, Type what the event is:

| Class | Called by (shown on hover) | Type values |
|---|---|---|
| `Short variant` | GATK HaplotypeCaller, joint calling | `SNP`, `INS`, `DEL`, `SUB` (from REF and ALT lengths, as today) |
| `SV` | Manta + TIDDIT, merged by SVDB | `DEL`, `DUP`, `INV`, `BND`, `INS` |
| `CNV` | CNVKit | `gain`, `loss`, `mixed` (one sample gains, another loses over the same region; the regions never overlap, `cn_event_definition.md` §5.10) |

Class comes before Type in the row. Type stays plain: a deletion is `DEL` in either class. The CSV export carries
both as columns (`class`, `type`). The class was first named `SNV/InDel`; renamed `Short variant` on 2026-11-20 (user)
because it also holds substitutions (`SUB`, several bases replaced), which are neither; GATK's own term is "short
variants". A short deletion and an SV deletion near 50 bp can name the same event in two rows; not merged, to be
counted on the pilot.

**Callers** (decided 2026-11-25). One row-level column for SV rows, not caller choices in each sample's filter:
the question asked is "which SV rows have two callers behind them", and on the pilot the row-level and the
per-sample answer are the same (5 two-caller rows, both callers in the same sample in each; no row with Manta in
one sample and TIDDIT in another). The other classes have one caller each; the column names it (`HaplotypeCaller`, `CNVKit`) rather than staying
empty, so that a reader need not know which tool is behind a Class (user, 2026-11-25).
A toolbar toggle was the alternative: no width, but one more button and no "Manta only". With this column the
separate *Structural variants* section had no filter of its own left (it was taken out the same day).

**Columns that stay when scrolling** (decided 2026-11-25). The sample columns make the table wider than the page
from four samples on. Class, Type, Locus and Gene are frozen, with Gene moved in front of Change (frozen columns
must be the leftmost; freezing Change too would leave room for fewer than three sample columns on the pilot page).
Nothing is frozen in a window under 900 px. A tick list to hide sample columns was considered the same day and not
built: it answers a cohort of 20 or more samples, which has not been looked at yet.

**Locus and the chromosome** (decided 2026-11-23). No separate chromosome column on the page: it would repeat Locus,
and one column cannot hold both contigs of a breakend. Built: the filter under Locus is a list of the contigs with
rows that still takes free text; a contig name keeps the rows with either end on it, so a breakend is found from
both of its contigs (genomic order shows it near its first end only). One row per event: showing a breakend at both
positions would count it twice. To do with the CSV export (§5, step 5): separate chromosome, start, end and
second-chromosome columns. A breakend's cell is written on two lines (its text was cut off at the column's width; widening
the column would not hold a long name twice), and a contig name over 14 characters is shortened in the middle in the
cell only (accession-style names fit uncut; scaffold names differ at their ends). The filter compares the names
stored with the row and searches the full text. Checked by renaming two contigs of the pilot page in the browser;
not tested on a real reference with long contig names or many contigs.

**Found in** (decided 2026-11-20): `n / N`, carriers among the samples with reads at the site (short variant), samples
where a caller found it among all samples (SV). Sortable and filterable; the CSV carries it.

**Views** (decided 2026-11-20; the toggles are named here as the page names them since 2026-11-25, *Shared by 2+* and *Protein-changing or CNV* before; the user found that the old name did not say a CNV row has to cover a gene): *All* and *Shared by 2+ samples* (found in two or more samples; the team also wants SVs seen
across samples), plus the independent *Changes a protein or gene copy number* toggle (HIGH or MODERATE; for an SV, the highest impact over
its hit genes; a CNV row over at least one gene, since 2026-11-23). *Shared by 2+ samples* replaced *Differ between samples* on 2026-11-20; since 2026-11-25 both are toggles of the toolbar (the separate SV and Changed regions tables each had a *Differ between samples* toggle, and *Found in* filters one count at a time). ALEdb's *Converged* (a gene hit in two or more lineages) and *Fixed* (in the last two time points of a lineage) need a lineage and a time point per sample, which the samplesheet does not have: not built, the user prefers no new samplesheet column for now (2026-11-25); a gene-level count also has to decide what a CNV or a large SV over many genes counts for. What could be built without that information was built the same day as the toggle *Gene hit in 2+ samples*: short variants and one-gene SVs of any effect not carried by every sample (the user chose every effect over protein-changing rows only; the *Changes a protein or gene copy number* toggle narrows it, and on the pilot most of the rows are upstream variants at sub-telomeric genes), a gene kept when such rows have two or more different carrier sets, each sample taken as a lineage, CNV rows left out. It is named for what it computes, not *Converged*: a parent's own mutations and two clones of one lineage can make a gene appear. A mutation-level version (the identical mutation in two or more but not all samples) is the two toggles *Shared by 2+ samples* and *Differ between samples* together and was not added: without a known parent most such rows are background the parent carries. On the pilot (*ad hoc*) short variants by carriers
1 / 2 / 3 / 4 samples are 172 / 31 / 12 / 184, SVs 33 / 8 / 6 / 6, so *Shared by 2+ samples* is mostly the strain background
for short variants; Found in tells "in every sample" from "in two or three". On 2026-11-26 the user widened *Gene hit in 2+ samples* to every class (an SV or CNV row counts for every gene it covers; with the strong copy-number filter on, only the CNV rows it shows), added *Gene hit in 2+ samples, short variants only* beside it, and took *Differ between samples* out of the toolbar to keep it short. The cost of the wide form was counted first: on the pilot a few SVs of several hundred kb (engineered junctions typed as inversions) bring in more than 250 genes; a limit on the genes a row may count for was offered and not chosen. Since 2026-11-26 another toggle, *Strong copy-number changes only*, is on when the page opens: it lists a CNV row only when a called sample reaches fold change 0.5 or 2.0 (editable in the page), because at CNVKit's 500 bp bins most changed regions are weak gains (`cn_event_definition.md` §5.12); the CSVs keep every region.

**Shared columns only** (decided 2026-11-20, after a review build with both layouts): the visible columns are the ones
every class fills; a class-only field (alleles, HGVS, per-sample GT / AD / DP; SV end, breakpoint, merge, read support)
is in the row detail and is a column of the *rows shown* CSV.

**The CSV export** (built 2026-11-24, layout agreed with the user on a mock-up of the pilot). One typed column per
value instead of the page's mixed cells: `chromosome`, `start`, `end` (1-based, inclusive), `chromosome_2` and
`position_2` for a breakend's far end, `size_bp`, and per sample nine columns (VAF, GT, AD, DP; SV caller, SV
support; CN fold change, log2, call), so 24 + 9 per sample (60 on the 4-sample pilot). The full column list and
rules are in the template contract (`docs/igvreports/templates/README.md`). Decided: the CSV covers what the page
shows and the VCFs stay the source for anything deeper; no per-caller coordinate columns (5 of the pilot's 53 PASS
SV rows have both callers and they differ by 1 to 9 bases, *ad hoc*; the other caller's position is in the VCF's
`INFO/tiddit_POS`), but `sv_position_from` names the caller whose position the row shows. The table itself no longer
carries hidden export columns.

**Order** (decided 2026-11-20): genomic, contig order then position, as breseq and ALEdb list mutations; neighbouring
events sit together (the pilot's FLO9 deletion between its two SNPs). The first build sorted differing first, then
impact; it read as two impact rankings with no visible break. Column headers sort as usual.

**Gene cell** (decided 2026-11-16 to 2026-11-17):

- The data always holds the full list of genes a row affects; how much of it the cell shows is a display rule only,
  so changing it is a template edit and needs no pipeline run.
- **SV rows:** up to 15 hit genes the cell shows the names (the effect is in Details); above 15 it shows the gene range, the count
  and a Show control for the full list (breseq's limit and layout). The range uses breseq's brackets for a gene the
  event starts or ends inside: `[geneA]–geneN` = starts inside geneA, covers the rest whole. "Hit" excludes snpEff's
  upstream, downstream and intergenic entries, and names are collected over all `ANN` entries, not the first one
  (research note §5 item 1), a combined gene field (`A&B&C`, SnpEff's whole-event entry of a large inversion) split.
  Brackets only in a list of two or more genes: a deletion inside one gene is written plainly, as breseq does, and its
  Details give the effect (2026-11-20). A gene is bracketed when the **reported** breakpoint lies inside it; the
  uncertainty (Manta `CIPOS`, TIDDIT's read-pair window) is in the hover text and the row detail. On the pilot the
  uncertainty is wide (Manta median about 600 bp, TIDDIT about 850 bp, *ad hoc*), so a rule on the whole interval
  would remove nearly every bracket (2026-11-20).
- **Breakend rows:** the genes at the two ends, from the GFF3 (`III: intergenic ↔ XV: in ADH1`): SnpEff names the
  mate's gene as a `transcript_ablation` and leaves the other end's `feature_fusion` entries without a gene name
  (2026-11-20). The impact stays SnpEff's.
- **Rows that hit no gene** (2026-11-20): an empty Gene cell; Details say where the row is, from SnpEff's flanking
  entries (`upstream of PDR5 (1.2 kb)`, distance as SnpEff writes it) or, with no gene within SnpEff's 5 kb window,
  `intergenic, between A and B` from the GFF3. Short-variant rows get the same flanking wording. Pilot SV rows
  (*ad hoc*): 26 hit a gene, 22 only up / downstream, 4 intergenic, 1 unannotated (the Mito breakend whose mate is
  written `MITO`). On the pilot (GenBank-route database, research note §6.5) every PASS deletion (at most 12 genes), breakend (2) and
  sequence-resolved event (1) falls under the limit; the whole-Mito duplication (46) and the large XV inversions (105 to 425) above it.
- **CNV rows:** a plain range (`geneA–geneN`) and the count, **no brackets**: their edges are bin edges, not
  breakpoints (144 of the pilot's 167 changed windows cut a gene at a bin edge, research note §3.1). Large rows show
  coordinates, size, share of the contig and the count, names behind the same Show control; the threshold for
  "large" waits for the copy-number event definition (§4).
- **Whole-chromosome rows:** no gene annotation at all; every gene of the contig is affected.

**Sources of the gene names:** SV rows from a snpEff task on the merged cohort SV VCF (decided 2026-11-17); CNV rows
from the overlap with the run's GFF3 (on the GenBank route snpEff and the overlap name the same genes, research note
§6.5). Every gene feature of the user's GenBank counts. A gene is named by `/gene`, else by its locus tag, in every
output (the `/gene_synonym` fix of 2026-11-17, [`genbank_reference_input.md`](genbank_reference_input.md) §4b).

**Sample cells** (decided 2026-11-17): one column per sample, holding the class's own value.

| Class | Cell | Source |
|---|---|---|
| `Short variant` | allele fraction (VAF) | as today; GT, AD, DP in the row detail |
| `SV` | the caller(s) that found it in the sample: `Manta+TIDDIT`, `Manta`, `TIDDIT`, `–` | as `sv_cohort_matrix_union_pass.csv` |
| `CNV` | fold change, 2 decimals (log2 in the CSV) | the cohort CN table |

Cells are shaded by value per class (VAF and fold change by value, SV present / absent). The CSV export writes one
value column per sample; the `class` column says what the value is.

## 2. Row detail (click a row)

The SNV / InDel detail is the pattern: a summary line, then a per-sample table with IGV links. First version for the
two new classes (decided 2026-11-17):

**SV** (built 2026-11-20; the read-support column's field names are explained in one line under the table, so a
sample is one line): summary line with FILTER, both ends (`chrA:pos → chrB:pos` for a breakend), size, breakpoint precision as
"± N bp" (Manta `CIPOS`, TIDDIT's breakpoint windows) and the number of caller records SVDB merged into the row; the
full gene list, each gene marked whole or cut, with snpEff's effect per gene, or the nearest gene on each side when
none is hit; per sample: caller(s), genotype, read support (Manta paired and split reads; TIDDIT discordant and split
pairs, local coverage), per-sample filter, IGV links to that sample's Manta / TIDDIT page at both ends. The
per-sample caller records are already in the merged VCF's INFO (SVDB copies them); TIDDIT's fields were looked at,
Manta's are not checked yet.

**CNV** (built 2026-11-23, decisions of that day): summary line with region, size, share of the contig, number of
bins and the samples whose segment made the row; the gene count and full list; per sample: fold change, call, and **a plot of the CNVKit bins instead of
their values** (user: easier to read than numbers): one bar per bin from `cn_cohort_full.csv`, the region shaded,
up to 10 bins on either side for context, the gain and loss thresholds, a thick line where the contig starts or
ends, one scale per row set by the region's bins; a link to the sample's CNVKit page (it jumps to the region only
when one of that page's records starts at the region's first base).

Decided with it (user, 2026-11-23):
- Type `gain` / `loss` / `mixed`; the rows never overlap (`cn_event_definition.md` §5.10).
- Change = the region's size. Details = `10 bins · 11 % of IX`, with `contig start` / `contig end` when the region
  reaches one (reference coordinates: not `left` / `right`, a yeast convention, and not 5' / 3', which name the
  ends of one strand), or `whole contig · 46 bins`.
- Found in = samples called in the row's direction by the page's thresholds.
- Sample cells show every sample's fold change, coloured when that sample is called, grey when it is not.
  **To review later:** whether to blank the uncalled samples.
- log2 and the 50 % interval were in the row detail at first and were removed on 2026-11-23 (user: they may confuse
  users). log2 repeats the fold change, and the interval exists only where a sample's segment is exactly the region,
  so the column was mostly empty. Both stay in `cn_changed_regions.csv`; the log2 is a column of the table's CSV.
- Impact reads `n/a` (user decision 2026-11-24; empty before): copy number does not go through snpEff
  (`cn_sv_gene_annotation.md` §6.3), and a region over several genes does not say which gene matters. Considered and
  not built: a grade assigned by the report (gain MODERATE, loss HIGH, as snpEff grades an SV that contains whole
  genes). snpEff's grades for duplications, pilot cohort SV VCF, *ad hoc*: `duplication` MODERATE when whole genes
  are inside (3 of 43 records), HIGH when an end falls inside a gene (11), MODIFIER otherwise (29); the HIGH comes
  from the breakpoint, which a region with bin edges does not have. The other classes show one strongest grade
  too (short variant: the first ANN entry; SV: the highest over its genes, each gene's effect in the row detail).
  A CNV row over
  at least one gene passes *Changes a protein or gene copy number*: a copy-number change alters a gene's dosage, and the filter is used
  as "what could matter". Without a GFF3 the genes are unknown and the row passes too. The button reads
  *Changes a protein or gene copy number* (decided 2026-11-23; *Protein-changing* before). Short variants keep the HIGH or MODERATE
  rule: adding LOW would bring in the synonymous changes, and MODIFIER nearly every row.
- **Built 2026-12-02:** every row's detail has *Show in coverage plot*, which opens the row's place in the coverage
  plot above the table (under it until 2026-12-03; every row class; the plot holds every bin of the genome and takes the table's listed rows as
  its marks: [`coverage_view_design.md`](coverage_view_design.md)). Was "wanted, not built" until then.
- **Built 2026-12-03 (user: hide only):** a *Samples* list hides a sample's column in the table and its track in
  the plot. The rows listed do not change (the filters under a sample's name already do found / not found), and
  the buttons, row count and *Clear filters* stay in view while the section scrolls.
- **Built 2026-12-03 (user: paste only, combines with the other filters, keep or hide):** the coordinate filter.
  Pasted BED regions keep only, or hide, the rows that overlap them; a typed single region is the plot's *Go to*
  box with *List only the rows in view*.

**The bin plot's colours and the footnote** (2026-11-24). A bar is coloured on its own value, the Call column on the
region's average, so a sample that is not called can show a coloured bar; a reader took one (chr I,
Carmaphycin-R9-2, fold change 0.75) for a deletion. Decided with the user: colours and the grey stay; the footnote is
rewritten in short sentences, with the call rule's numbers and the reason a single bar is not a call (CNVKit's
segmentation, p < 0.000001 for whole-genome data, read in the 0.9.10 source: `batch.py` passes `threshold=1e-6`
for `--method wgs`). Colouring by CNVKit's bin test is on hold (`roadmap.md`, CNV section).

**Later:** the sample's CNVKit segment value over a CNV row and whether that segment is changed (after §4); a link to
CNVKit's scatter plot (check first that the page can reach it); read counts in more depth.

## 3. Sections

**Files and read-level views** (built 2026-11-25, with the user on the preview). The cohort IGV button sat among
the buttons that filter the table and served short variants only; the cohort files were spread over three
sections. One table before Methods now holds both, a column per class plus one for the merged table. Choices of
that day: files first, since every file is cohort-level (the per-sample files of the outdir are not listed: a long
list for calls the cohort files hold); the per-sample IGV pages are listed although the Samples table's counts link
them too, because a link behind a number is easy to miss; a view is named `caller (viewer)`, because all four are
IGV pages today and the CNVKit view may move to a coverage viewer; the cohort page's row is "overview" (a list of
sites with every sample's reads on click), not "preview". The *Mutations table* CSV there is all rows. It was
written by the page at first; since 2026-11-25 (user's word) it is a file of the run, `data/mutations_all.csv`,
written by the renderer with the same columns as the page's own export, so that it can be read without opening the
page (Excel, Python, a coding agent).
The toolbar keeps what acts on the table: two toggles, the row count, *Clear filters*, the table's CSV.

The whole-chromosome section stays separate (decided 2026-11-17; headed *Chromosome copy number* since 2026-11-25). The separate SV section and the *Changed regions*
table were taken out on 2026-11-25, after a comparison with the merged table shown to the user. One gap was closed
first (*Differ between samples*, a toggle of the toolbar). Moved: the two Summary lines (now counted from the merged
rows) and the resolution note of the regions (legend, CNV row detail, Methods). Given up with the user's agreement:
the fold change / log2 switch for regions and the 50 % interval in a hover (both in the Regions CSV), and a caller
filter on each sample column (the *Callers* column filters per row). Also gone: the compact per-sample strip for
many samples, which is the same open point as hiding sample columns in a cohort of 20 or more. The cohort CSVs in
`mutation_reports/data/` stay either way.

## 4. Open

- **What a copy-number event is.** The user's first choice was the rows of `cn_cohort_collapsed.csv` (221 on the
  pilot), shown as fold change. A look at them showed the cohort builder merges touching bins by position only,
  whatever their direction, and that most rows lie where CNVKit's own segmentation sees no change (an *ad hoc* look,
  to be re-measured by the research task). Its own research
  task, started 2026-11-17: options are events from CNVKit's segments, the regions with an "inside a changed
  segment" flag, or the regions merged by direction only. CNV rows join the table after it. **Closed:** the event
  is the changed region of `cn_event_definition.md` §5, non-overlapping since 2026-11-23 (§5.10); the rows were
  built that day.
- **"Present in a sample"** per class, for the filter "only mutations in selected samples" (with the table controls):
  SNV non-reference genotype with reads; SV any caller; CNV beyond the fold-change threshold. To confirm there.
  **Closed 2026-11-25:** built as a list filter on each sample column (*found* / *not found* / *no reads*), the
  same reading as *Found in*. No "selected samples" control and no parent: a run does not always have a parent,
  and the page cannot know which sample it is (user, 2026-11-25), so the reader sets the columns. Not covered, by
  choice: "found in A or B" (the filters combine with "and"; the CSV in Excel or Python does the rest).
- **A Methods sentence on the changed-window rows** (bin-level, small fold changes near 1 are often noise): reviewed
  once the copy-number event is settled, not before (user, 2026-11-17).
- **Page size:** measured 2026-11-20 on the pilot: 958 KB before step 3, 1,074 KB with the 53 SV rows (most of it
  the per-sample read support of the row detail). The short-variant rows are still the part that grows.
- **SV call filtering** (per-caller PASS rules, caller agreement) is its own research task: plan §S, opened
  2026-11-20. The table shows calls; it does not choose them.

## 5. Build order

1. Done 2026-11-17: the `/gene_synonym` fix of the GenBank builder.
2. Done 2026-11-17: the snpEff task on the merged cohort SV VCFs (the published copies carry `ANN`, same names).
3. Done 2026-11-20: the merged table with short-variant and SV rows, Class + Type, gene cell, sample cells, the SV row detail, and the
   run's GFF3 as an input of `GENERATE_INDEX` (for the whole / cut brackets, with its first use); the template
   contract gains the rule "full list in the data, limit in the view".
4. Done 2026-11-23: CNV rows and their detail with the bin plot, after the changed regions were made non-overlapping.
5. Table controls (sort, sample column chooser, only mutations in selected samples), then the CSV export of the merged
   table.
