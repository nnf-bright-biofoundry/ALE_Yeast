# yAMP mutation report: the `index.html.j2` contract

`index.html.j2` is the template of the mutation report's `index.html`, rendered by `../generate_index.py` (process `GENERATE_INDEX`). Tabulator 6.3 is inlined from `vendor/`, the data is injected as JSON; one offline HTML file, no CDN. The design was handed over on 2026-10-06 as `report.html.j2`, restyled to the agreed mockup (`Mutation Report.dc.html` in the design project), and adapted here. This file is the contract between the renderer and the template: the context below is what `template_context()` builds.

## How it is rendered
1. `generate_index.py` loads the MultiQC tables, the prepared cohort VCF and the CN / SV CSVs as before (`build_context()`), then maps them onto the context below (`template_context()`), and renders with `autoescape=True` (the template marks the inlined Tabulator files `| safe` and injects data with `| tojson`).
2. `summary_data[].breadth_20x_pct` comes from MultiQC general stats (`mosdepth-20_x_pc`, a whole percent); no extra process input.
3. `qc_thresholds` are the `params.report_qc_*` values, written by the module to `qc_thresholds.json` (`--qc-thresholds`); `QC_THRESHOLD_DEFAULTS` in the script apply to a standalone render. `cn_thresholds` are the script's constants, shared with its Summary counts.
4. The per-sample IGV locus URL (`igv_locus_template`, `?locus=chrom:pos`) is handled by `custom_template_sample.html`; the link is shown only for non-reference genotypes.
5. A render needs no network; `load_web_fonts` stays `False` (decided 2026-10-06).
6. Methods holds the eight sections of the previous template's Methodology after *QC thresholds*. Keep the *SV event matrix* section in sync with `docs/variant-calling/sv_merge.md` (a Jinja comment says so).
7. The page holds every PASS row, with no cap (since 2026-11-10; 1,000 before, 300 before 2026-10-06). Since 2026-11-20 `snv_rows` is the **merged table**: the short-variant rows of the prepared cohort VCF and the SV rows of the annotated `data/sv_cohort_merged_union_pass.vcf.gz` (`load_sv_events()`), in genomic order (contig order, then position; differing first before). The SV rows' sample cells are joined from `sv_cohort_matrix_union_pass.csv`, so the caller rule stays in `bin/sv_cohort_matrix.py`. The renderer passes `counts.snv_listed` / `snv_coding` / `snv_all` (short variants only), `snv_single_sample` and `snv_has_ann`. Page size and load time on a large synthetic cohort: CHANGELOG, entry of 2026-11-10.
8. **Full list in the data, limit in the view** (2026-11-20). A row always carries everything it describes (an SV row's `genes` holds every hit gene); how much a cell shows is the template's rule (the 15-gene limit of the Gene cell, `GENE_LIMIT`). Changing such a limit is a template edit and needs no pipeline run; never truncate in the renderer.
9. `--gff3` (the run's bgzipped GFF3 from `PREPARE_GFF3`, optional) gives the SV rows gene coordinates: `genes_cut` (the brackets), the genes at a breakend's two ends, and the flanking genes of an intergenic row. Without it those three are absent and the page still renders.

## Context
```python
ctx = dict(
  report=dict(
    title="yAMP mutation report", pipeline_name="yAMP", version="1.0.0",
    run_name="special_lumiere", started="2026-10-02 12:42 UTC", generated="2026-10-02 13:05",
    commit="51356a5e43…", commit_url="https://github.com/…/commit/…", branch="main",
    nextflow_version="25.10.4", seqera_run_id="15SDWs75bsHeyg", seqera_url="https://cloud.seqera.io/…",
    session_id="da63393b-…", output_dir="az://aletest/seqera-runs/…",   # any of these may be None
    report_dir=None,   # the bundle's own folder, only when report_outdir moved it out of <outdir>/mutation_reports; shown as a "report" row
  ),
  tools=[  # header caller line
    dict(label="SNV/InDel", links=[dict(name="GATK HaplotypeCaller", url="…")]),
    dict(label="CNV",       links=[dict(name="CNVKit", url="…")]),
    dict(label="SV",        links=[dict(name="Manta", url="…"), dict(name="TIDDIT", url="…")]),
    dict(label="annotation",links=[dict(name="SnpEff", url="…")]),
  ],
  multiqc_href="multiqc_report.html",
  load_web_fonts=False,        # True = IBM Plex from Google Fonts; False = system fallback (offline-safe)
  tabulator_css="<contents of tabulator.min.css>",
  tabulator_js="<contents of tabulator.min.js>",

  samples=["CBR110-15-R3a", "NODRUG-GM2"],   # display order everywhere
  chromosomes=["I", "II", …, "Mito"],         # contig order for sorting (optional): the reference's contig manifest when the run had one (--genbank route), else the order of first appearance in the cohort VCF, else the TIDDIT table's rows; all three are reference (.fai) order
  multi_copy_contigs=["Mito"],                # coloured vs the cohort median of their fold change, not vs 1: the contigs whose manifest `type` is neither `chromosome` nor `other` (an /organelle value such as mitochondrion, or plasmid). [] without a manifest (pre-built route: a FASTA names no organelle), and then every contig, Mito included, is coloured vs 1; the legend and Methods say which applied. No name list, no template fallback (2026-11-09; was mito_contigs=["Mito","chrM","MT"])
  has_contig_manifest=False,                  # True when the run had a contig manifest (--genbank route). Only wording: with a manifest and an empty multi_copy_contigs the legend and Methods say the GenBank reference marks no organelle or plasmid, where without one they say a FASTA has no manifest
  igv_locus_template="samples/{sample}_hc_report.html?locus={chrom}:{pos}",

  qc_thresholds=dict(cov_pass=30, cov_fail=15, breadth_pass=95, breadth_fail=90,
                     map_pass=95, map_fail=90, dup_pass=20, dup_fail=40,
                     cohort_cov_frac=0.5, min_dp=8),
  cn_thresholds=dict(loss=-0.4, gain=0.3, amp=2.3, deep_loss=-1.0),   # log2

  counts=dict(snv_called=100, snv_pass=83,   # sites in the prepared cohort VCF, and PASS among them
              snv_listed=24, snv_coding=5,   # rows of the differing views (PASS sites that differ between samples; with one sample, every PASS site it carries) and the HIGH + MODERATE rows among ALL PASS rows (since 2026-11-12; among the differing rows before)
              snv_all=83),                   # rows of the All PASS sites view = every PASS site (None with one sample)
  snv_single_sample=False,   # True = one sample in the run: lede, toggle and Summary row say "PASS sites it carries" instead of "differ between samples"
  snv_has_ann=True,          # False = no SnpEff: Gene, Details, Impact and the Protein-changing or CNV toggle are hidden (cohort toggle: All PASS sites / Differ between samples; one sample: no toggle)

  summary_data=[ {  # one per sample — existing fields + breadth_20x_pct
    "sample", "median_coverage", "breadth_20x_pct", "mapped_pct", "mapped_reads_m", "dup_pct",
    "hc_variants", "cnvkit_events", "manta_svs", "manta_pass", "tiddit_svs", "tiddit_pass",
    "igv_link", "cnvkit_igv_link", "manta_igv_link", "tiddit_igv_link" } ],
  snv_rows=[ {  # the merged table (since 2026-11-20): every short-variant PASS site (one sample: every PASS site it carries) and every PASS SV, genomic order; no cap
    "cls",      # "Short variant" | "SV"; the Class column, and what the class-specific fields below mean
    "found_n", "found_of",  # Found in: carriers / samples with reads (short variant), samples with a caller / all samples (SV); Shared by 2+ filters on found_n >= 2
    "differs",  # bool: at least one called sample carries the ALT and at least one is called REF (no-reads samples count as neither); the Differ between samples toggle filters on it (Protein-changing or CNV does not, since 2026-11-12); rows without it are treated as differing
    "chrom", "pos", "ref", "alt", "orig_alt",
    "mut_type", "seq_change",  # SNP / INS / DEL / SUB and `C→T` / `+A` / `Δ12 bp` / `2 bp→AC`, from the bases that change after the shared prefix and suffix are dropped (`_mutation_type()`); mut_type is "" for a symbolic allele
    "gene", "effect", "impact", "hgvs_c", "hgvs_p",
    "details",  # effect, then hgvs_p or, without one, hgvs_c (`_details()`); None without SnpEff. A row without it gets effect + hgvs_p in the page
    "filter"?,  # optional, defaults to PASS
    "<sample>_gt", "<sample>_ad", "<sample>_dp", "<sample>_vaf",
    # SV rows only (cls == "SV"); mut_type is DEL / DUP / INV / INS / BND, seq_change the size ("–" for a breakend)
    "chrom2", "end", "svlen",
    "genes",       # every hit gene, GFF3 order (a breakend: the genes at its two ends); upstream / downstream / intergenic entries are not hits
    "genes_cut",   # genes the event starts or ends inside (needs --gff3); the cell brackets them only in a list of two or more
    "gene_effects",  # {gene: [impact, effect]}, the strongest SnpEff entry per gene
    "near",        # [[gene, distance, "upstream"|"downstream"]] from SnpEff's flanking entries, hit genes excluded, nearest first
    "position_from",  # "manta" | "tiddit": the caller whose POS / END the row shows (svdb --priority manta,tiddit); row detail and the CSV's sv_position_from
    "precision",   # Manta's part first when Manta contributed (the position is Manta's): "Manta, estimated from read pairs, ±264 bp" (IMPRECISE) | "Manta, exact (split reads)" | "Manta, exact (split reads); 7 bp of identical sequence at the breakpoint" (CIPOS of a precise call is the junction homology); then, when TIDDIT contributed, "; TIDDIT read-pair window a–b (n bp)"
    "merged_from", # SVDB's svdb_origin, e.g. "manta + tiddit"
    "<sample>_sv",     # "Manta" | "TIDDIT" | "Manta+TIDDIT" | "-", from the SV matrix
    "<sample>_svsup",  # {"manta": {GT, FT, PR, SR}, "tiddit": {GT, DV, RV}}, per sample, for the row detail
    # CNV rows only (cls == "CNV", one per row of cn_changed_regions.csv); mut_type is gain / loss / mixed, pos the
    # region's first base (1-based), seq_change its size, impact None
    "chrom2", "end", "svlen", "bins", "chr_length", "whole", "source",
    "genes",        # every GFF3 gene the region overlaps, genome order; no cut marks (the ends are bin edges)
    "genes_known",  # False without --gff3: the genes are unknown, and the row stays under Protein-changing or CNV
    "details",      # "10 bins · 11 % of IX", "· contig start" / "· contig end" when it reaches one, "whole contig · 46 bins"
    "<sample>_cn_fc", "<sample>_cn_l2", "<sample>_cn_call" (gain | loss | none),
    "cn_plot",      # {start[], end[], lo, hi, first, last, log2: {sample: []}}: the bins of the region (lo..hi) and up to 10
                    # on either side, for the row detail's plot; first / last = the plot reaches the contig's first / last bin
  } ],
  sv_rows=[ { "chrom", "pos", "chrom2", "end", "svtype", "svlen", "<sample>": "Manta"|"TIDDIT"|"Manta+TIDDIT"|"-" } ],
  contig_cn_rows=[ { "chromosome", "<sample>_fold_change", "<sample>_log2",
                     "<sample>_tiddit_ploidy", "<sample>_n", "<sample>_median_cov" } ],   # TIDDIT, incl. Mito
  cn_chr_rows=[ { "chromosome", "length", "<sample>_fold_change", "<sample>_log2" } ],     # CNVKit
  cn_reg_rows=[ { "chromosome", "start", "end", "chr_length", "bins", "direction", "differs", "source", "<sample>_fold_change", "<sample>_log2", "<sample>_ci" } ],  # CNVKit changed regions (cn_changed_regions.csv), all of them, never overlapping; direction = gain / loss / mixed; <sample>_ci = [lo, hi] or null
  downloads=dict(),  # optional path overrides: snv_csv, snv_vcf, sv_csv, sv_vcf, contig_cn_csv, cn_chr_csv, cn_reg_csv, cohort_igv (default cohort_report.html), cn_full_csv (default data/cn_cohort_full.csv, the uncollapsed bin matrix)
)
```
Set `snv_rows` / `sv_rows` to `None` (and leave all three CN lists empty) to hide a section. Section numbers and nav update to match.

## What changed vs the template before 2026-10-06
- **Header:** run line plus a provenance block (commit, Nextflow/Seqera, session, output path with a Copy button, the report bundle's folder when it differs). The theme toggle and dark mode are gone (it's a light document style now).
- **Sticky section nav.**
- **Summary:** a ruled count table instead of cards, built in JS from the rows. The Samples row shows how many samples failed QC or have warnings, with a reason line for each failure. This replaces the separate failure banner.
- **Samples:** a QC status column. Pass/warn/fail colouring comes from `qc_thresholds`, which are also shown under each header. A sample below `cohort_cov_frac` × the cohort median coverage gets a warning. Mapped reads (M) and CNVKit events are kept (informational, not graded).
- **SNV / InDel:** Locus is a single column (sorts by chromosome order, then position). VAF cells also show depth, in amber below `min_dp`. Clicking a row opens a per-sample panel (GT, AD, DP, VAF, IGV link at that locus). Columns since 2026-11-10: Locus, Type, Change, Gene, Details, Impact, then one VAF column per sample (Type and Change replace *Ref › Alt*, Details replaces *Effect* and *Protein*; the alleles and the three SnpEff fields stay as hidden export columns). The view toggles show counts; a cohort has three: *All PASS sites* (opening view since 2026-11-10: every PASS row, the shared strain background and the carried sites with no sample to compare against, whose other cells read *no reads*, included), *Differ between samples*, *Protein-changing* (HIGH or MODERATE, shared sites included since 2026-11-12; differing and HIGH or MODERATE before). An empty view reads "No sites match this filter", "No PASS sites" only when the run has none. An *IGV, all samples* button (*IGV, short variants* since 2026-11-20) opens the cohort igv-report. Three wordings as before: cohort with SnpEff, cohort without SnpEff (no gene columns, no Protein-changing toggle), one sample (every PASS site it carries; *All PASS sites* / *Protein-changing*). The *CSV, rows shown* export carries a hidden *Differs between samples* column on a cohort.
- **Mutations (since 2026-11-20; was *SNV / InDel*):** short-variant and SV rows in one table. Columns: Class (`Short variant` / `SV`), Type, Locus (`chr:pos`, an SV range `chr:a–b`, a breakend `A:p → B:q`), Change (an SV's size), Gene (SV: names up to 15, else first–last and the count; `[gene]` = cut at an end, only in a list of two or more), Details (a flanking or intergenic row: `upstream of PDR5 (1.2 kb)`, `intergenic, between A and B`; a breakend: `III: intergenic ↔ XV: in ADH1`; several genes: strongest effect and the count), Impact, Found in, then one column per sample (VAF + depth, or the SV caller(s)). Views (until 2026-11-25, see *Mutations toolbar* below): *All*, *Shared by 2+* (found_n ≥ 2) and the independent *Protein-changing or CNV* toggle (*Protein-changing* until 2026-11-23); the Class / Type / Found in header filters do the rest. The SV row detail holds FILTER, both ends, size, breakpoint precision, the SVDB merge, every gene with its effect (cut genes marked), up to four nearby genes, and per sample the caller(s), genotype, read support and links to the Manta / TIDDIT IGV pages. Class-only fields (alleles, HGVS, per-sample GT / AD / DP, SV end / breakpoint / merge / support) are hidden columns the *CSV, rows shown* export carries. The cohort igv-report button reads *IGV, short variants*. The section below (*SV*) stays until the merged table is reviewed (`docs/dev-practices/merged_mutation_table.md`).
- **Locus filter in *Mutations* (since 2026-11-23):** a list of the contigs that have rows (reference order, type to search) that also takes free text. A contig name (the whole name, any case when only one contig has it) keeps the rows with either end on that contig, so a breakend is kept under both of its contigs; any other text is searched in the locus as shown. Nothing is parsed out of the name, so long names, dots, colons and dashes are safe.
- **Column order and frozen columns in *Mutations* (since 2026-11-25):** the order is Class, Type, Locus, Gene, Change, Details, Impact, Found in, Callers, then the samples (Gene came after Change before; the CSV export's column order is its own and did not move). The row marker, Class, Type, Locus and Gene are frozen (`frozen: true`): they stay in place while the rest scrolls sideways. Frozen columns must be the leftmost ones, which is why Gene moved. In a window narrower than 900 px a style rule (`@media (max-width:899px)` on `#snv-table .tabulator-frozen`) lets them scroll again; it follows a resize without a reload, and applies to this table only (the Samples and Whole chromosomes tables keep their frozen first column). Template trap: a style rule must not be written as `{#id …}` on one line, Jinja reads `{#` as the start of a comment and drops everything up to the next `#}`. An open row detail is part of the row, which is as wide as all the columns; since 2026-11-25 (second change of that day) it is pinned: `position: sticky; left: 0` at the width of the visible part of the table (`--mut-w` on `#snv-table`, set from the table holder's width when the table is built and by a `ResizeObserver`), so it stays in view when the table is scrolled sideways.
- **Mutations toolbar (since 2026-11-25):** three independent toggles, *Shared by 2+* (`#mut-shared`, absent with one sample), *Differ between samples* (`#mut-differ`, absent with one sample; filters on the row's `differs`, which every class carries; back in the toolbar the same day, it was a view until 2026-11-20) and *Protein-changing or CNV* (`#mut-coding`, absent without SnpEff); the *All* button is gone, no toggle pressed is "all". `#mut-count` reads `N rows`, or `n of N rows` when fewer are listed (updated on Tabulator's `dataFiltered`). `#mut-clear` (*Clear filters*) is shown while a toggle or any header filter is on; it switches the toggles off and empties the header filters, and leaves the sort. One download, *CSV of this table* (`#snv-csv`, the rows listed; named *CSV, rows shown* before). The cohort IGV button and the two short-variant source links moved to the section below.
- **Files and read-level views (section `#views`, since 2026-11-25, before Methods; jump bar *Files and views*):** one table, columns *Mutations table* (only with a Mutations table), *Short variants*, *SV*, *CNV*. Row 1 *All samples, files*: every cohort file the page links, each one holding all samples (`downloads.snv_csv`, `snv_vcf`, `sv_csv`, `sv_vcf`, `cn_reg_csv`, `cn_full_csv`, `cn_chr_csv`, `contig_cn_csv`; a copy-number link only when its file exists), and under *Mutations table* `#mut-csv-all`: `mutationsCsv()` over every row in genomic order, whatever the table's filters and sort, saved as `mutations_all.csv`. That one is written in the browser and is not a file of the outdir. Row 2 *All samples, overview*: the cohort IGV page (`downloads.cohort_igv`). Then one row per sample, in the order of the table's sample columns, with the pages the Samples table's counts link (`igv_link`, `manta_igv_link`, `tiddit_igv_link`, `cnvkit_igv_link`; `–` where a page is missing). A view link is `<caller> (<viewer>) ↗`, today always `(IGV)`: if a view moves to another viewer, its tag and the note above the table change, nothing else. The SV and copy-number sections keep their own download links while they exist. In presentation mode the files row is hidden (`tr.files`), like the download links of the toolbars. In a framed preview the browser-written CSV links are hidden and the download hint is shown, as for the toolbar.
- **Callers column in *Mutations* (since 2026-11-25):** after *Found in*; the caller(s) behind the row: `HaplotypeCaller` on a short variant, `CNVKit` on a CNV row, and on an SV row `Manta`, `TIDDIT` or `Manta + TIDDIT` over all samples, written from the row's `merged_from` (the record's `svdb_origin`). The two fixed names are typed in the template and must follow if a class ever gets a second caller. List filter with the values present, exact match (`Manta` does not keep `Manta + TIDDIT`). Each sample's cell still names that sample's own caller(s); the CSV has it as `sv_merged_from`. It replaces the only thing the separate *Structural variants* section could do alone, a filter by caller.
- **Sample filters in *Mutations* (since 2026-11-25):** each sample column has a list filter with `found`, `not found` and `no reads` (`sampleState()`), and the filters of several columns combine with "and". `found` is the state *Found in* counts: a carrier genotype (short variant), a caller in the cell (SV), a call in the row's direction (CNV). `not found` for a short variant means reads at the site and a reference genotype; a sample with no reads there is `no reads`, never `not found`, so "found in a clone, not found in the parent" does not return the junction artefacts. SV and CNV rows have no `no reads` state. The page never names a parent: the reader picks the columns.
- **Locus cell in *Mutations* (since 2026-11-23):** a breakend is written on two lines (`A:p`, then `→ B:q`), so both positions are always shown in full at the column's width. A contig name over 14 characters is shown as its first 6 and last 6 characters around `…` (`scaffo…v_58.2`); the hover, the row detail, the filter and the CSV use the full name.
- **CSV, rows shown (rewritten 2026-11-24):** built by `mutationsCsv()` from the table's active rows, not by Tabulator's download, so the table holds no hidden export columns. Columns, in order: `class, type, chromosome, start, end, chromosome_2, position_2, size_bp, change, gene, details, effect, impact, found_in, found_of, ref, alt, hgvs_c, hgvs_p, sv_position_from, sv_merged_from, sv_breakpoint, sv_filter, cn_bins`, then per sample `<s>_VAF, _GT, _AD, _DP, _SV_caller, _SV_support, _CN_fold_change, _CN_log2, _CN_call`. Rules: positions 1-based inclusive (a short variant's `start` is the VCF POS, `end` = POS + len(REF) - 1; a breakend has `end` = `start` and its far end in `chromosome_2` / `position_2`); `size_bp` empty for a breakend; `change` in plain characters (`C>A`, `+CT`, `del 1248 bp`) and empty for SV and CNV rows; genes of an SV or CNV row joined with `;`; a value a class does not have is empty, as is `_SV_caller` where the SV was not found; the same columns with or without SnpEff. Plain characters only, so that Excel opens the file as it is (users open it in Excel, power users in Python; user, 2026-11-24): in every text field ` · ` becomes `; `, ` ↔ ` becomes ` <-> `, `±` becomes `+/-`, an en dash becomes `-`, `→` becomes `>`. No byte-order mark (a script would read it into the first header).
- **CNV row detail footnote (since 2026-11-24):** six short lines; the two fold-change thresholds in it are computed from `cn_thresholds` (`2^gain`, `2^loss`), never typed. The segmentation p-value (0.000001) is a fixed text: it is what `cnvkit.py batch --method wgs` sets, and must follow if the CNVKit call ever changes.
- **CNV rows in *Mutations* (since 2026-11-23):** Class `CNV`, one row per changed region. `impact` is the string `n/a` (since 2026-11-24, `None` before; shown muted with a hover text), never a SnpEff grade. Type `gain` / `loss` / `mixed`, Change the size, Gene a list up to 15 and else first–last with the count (no brackets), Details the bins, the share of the contig and `contig start` / `contig end`, Impact empty. A sample cell is the fold change over the region, coloured when that sample is called and grey when it is not. *Found in* counts the samples called in the row's direction. A CNV row over at least one gene passes *Protein-changing or CNV* (also when no GFF3 was given). The row detail has the gene list and, per sample, fold change, call (log2 and the 50 % interval were shown until 2026-11-23, removed the same day: the plot and the fold change carry it, both stay in the Regions CSV, the log2 in the table's CSV), an inline SVG plot of the CNVKit bins (region shaded, thresholds dotted, a thick line at a contig end; one scale per row, set by the region's bins) and a link to the sample's CNVKit page. The *Changed regions* section stays until the table is reviewed.
- **SV:** the Type / Location / Length layout. New "Differ between samples" toggle.
- **Copy number:** the three tabs are gone.
  - *Whole chromosomes:* samples as rows. A source toggle switches between TIDDIT (incl. Mito) and CNVKit. A contig in `multi_copy_contigs` has its column headed *vs median* and its cells graded against the cohort median of its fold change; the event label then names the contig as is (no "chr" prefix).
  - *Changed regions:* one row per changed region (every row of `cn_changed_regions.csv`), plus a per-sample strip (values shown up to 8 samples, compact blocks with hover above that). Chromosome chips and a *Differ between samples* filter (off on opening, so the strain background shows).
  - The Fold change / log2 ratio toggle and "Only samples with a change" apply to both tables.
  - Downloads: TIDDIT CSV, CNVKit CSV, Regions CSV (`data/cn_changed_regions.csv`) and *All bins CSV* (every bin, `data/cn_cohort_full.csv`).
- **Methods:** the QC thresholds text is generated from `qc_thresholds`; the eight sections of the old Methodology follow it (filter tables, counting pipeline, SV merge, CNVKit, TIDDIT contig CN, IGV report generation, Samples table sources), with *Card counts* and *Tabs* rewritten for the new page.
- The Seqera iframe download hint is kept.

## Presentation mode (tutorials, screen sharing, slide screenshots)
- Turn it on with `report.html?present`, the **Present ⤢** link in the nav, or the **P** key (P again exits). It keeps the current `#section`.
- **Text:** larger type throughout and a wider page (max 1600 px).
- **Tables:** all at full height with every row drawn (`renderVertical: "basic"`), so a full-page or "Capture node screenshot" gets the whole table.
- **Hidden:** downloads, the copy button and the Seqera hints. The nav stops being sticky.
- **Window strip:** shows values for up to 12 samples (8 in normal mode).
- **Deep links:** use one per tutorial step, e.g. `report.html?present#cn-chr`, `#cn-win`, `#snv`. The page scrolls there after the tables render.
- **Slide captures:** set the browser window to 1600×900 at 100–125 % zoom.

## Checks
- Render with the two-sample test run (the e2e contract test does; `index.html` itself is name-only in its snapshot, but its merged-table rows are pinned as `index_mutations`: rows per class and every SV row's gene cell, Details, impact and Found in; open the page in a browser for the rest).
- Render a run with ≥ 60 samples. Check that the window strip switches to compact blocks and the chromosome table gets a fixed height and scrolls.
- Force a QC failure (e.g. `cov_fail=50`). The Summary should show the failure line, and that sample's QC cell should be red.
- Render a full-genome bundle twice, with `--contig-manifest` (a manifest typing Mito `mitochondrion`) and without. With it the Mito column reads *vs median* and the legend names Mito; without it the legend says every contig is coloured against 1 and a Mito value of 10 shows as an amplification (done 2026-11-09 on the 4-sample pilot bundle, `index.html` of `output_ottilie_pilot_2026-09-09`).
