# Design: coverage along the genome in the mutation report

**Status: decided with the user on 2026-12-02 and built the same day as a block of the index's Mutations section**
(what is built: [`docs/igvreports/templates/README.md`](../igvreports/templates/README.md) note 10). This page holds
the decision, the measurements behind it and the first mock they were judged on, a separate page. The mock and the scripts are in
[`coverage_view_design/`](coverage_view_design/).

## 1. The request

A view of read depth along the whole genome, every sample, in the mutation report: to compare a sample against
its usual level, and to see whether a called copy-number change or structural variant shows in the depth. It has
to open from disk with no server, like the rest of the report. The idea came from the coverage plot of
[StrainQC-nf](https://github.com/Digibio-UT/StrainQC-nf).

## 2. Decision

| Point | Decision |
|---|---|
| Data | **CNVKit bins** (`mutation_reports/data/cn_cohort_full.csv`, fold change). The report process receives this file already: no new input. |
| Resolution stored in the page | **500 bp**, the pipeline's CNVKit bin size (`cnvkit_bin_size`). |
| Coarser view | **1,000 bp as an option in the page**, computed there from pairs of 500 bp bins. CNVKit runs once. |
| Layout | One track per sample, stacked, all contigs on one axis; a contig opens on a click, a drag zooms. |
| Marks | The changed copy-number regions and the SV rows of the Mutations table, per sample. Breakends are joined by an arc, or labelled with their other end when it is off screen. |
| Colours | Okabe-Ito palette for the marks (deletion against inversion was red against green before). |

**The 1,000 bp view is a display smoothing, not a second analysis.** Calls, table and CSVs stay on the one 500 bp
run. A CNVKit run at 1,000 bp would give slightly different numbers, since it corrects GC per bin. When the page
joins bins it must average log2 and derive the fold change from that, as the pipeline does when it joins bins
(the mock averages fold change directly: a known difference).

Decided later the same day (user): the plot is part of the index, below the Mutations table, and follows the
table's filters, so it also marks short variants and the regions no sample is called on; each track names the
sample's median depth; the scale opens at 3, with a mark for a value above it. Still open: what happens above
some number of samples (§5; a roadmap row).

Changed on 2026-12-03 (user, after a look at the pilot render): the plot sits above the table, between the filter
buttons and the table, since the buttons act on both. The colour keys are three blocks (CNV, SV, short variants)
with the explaining sentences in a closed list, under the plot and under the table.

Added on 2026-12-03 (user): buttons to move and zoom inside a contig and a *Go to* box for a contig, a region or a
BED line. Left out on purpose: arrow keys and wheel zoom (the wheel scrolls the page).
Pasted BED regions (a filter of the table, keep only or hide) are bars with their names under the axis.

## 3. Why CNVKit and not mosdepth

Both are in an outdir at 500 bp: CNVKit's bins and mosdepth's windows
(`reports/mosdepth/<sample>/<sample>.md.regions.bed.gz`, mean depth, shown as depth over the sample's median).
MEASURED on the 4-sample pilot run of 2026-11-26 (`output_ottilie_pilot_2026-11-26_branch/`, dev VM only, commit
`54d0fb5`, trimming on, 500 bp bins) with
[`compare_sources.py`](coverage_view_design/compare_sources.py); output
[`compare_sources_pilot_2026-11-26.txt`](coverage_view_design/compare_sources_pilot_2026-11-26.txt).

| | CNVKit fold change | mosdepth depth / median |
|---|---|---|
| Spread of the 500 bp windows around 1 (1.4826 x MAD, nuclear contigs), per sample | 0.25, 0.18, 0.22, 0.09 | 0.37, 0.21, 0.37, 0.10 |
| Nuclear windows with no value | 350 of 24,150 (1.4 %) | 0 |
| Windows below 0.25 outside every changed region and SV deletion, per sample | 8, 8, 13, 6 | 63, 10, 63, 6 |
| Mito windows with a value | 3 of 172 | 172 of 172 |
| The numbers behind the CNV rows of the table | yes | no |
| Wiring | none | a new input of the report process |

- CNVKit is the quieter source in the two noisy libraries and equal in the cleanest one. The cleanest sample is
  the shallowest (43x), so the spread is a property of the library, not of the read count. INFERRED: it is what
  CNVKit's GC correction removes.
- CNVKit's three Mito bins read 8 to 16 times the nuclear level in all four samples; mosdepth over the whole contig
  reads 0.4 to 9.8. Mito stays out of this plot and is read from the contig copy-number table, as before
  ([`cnvkit_gc_bin_mask.md`](../variant-calling/cnvkit/cnvkit_gc_bin_mask.md)). If Mito is ever wanted in the plot,
  the route is mosdepth for that contig only.

## 4. Why 500 bp

Same script, CNVKit, bins joined by the arithmetic mean of fold change:

| Window | Spread per sample | Windows below 0.25 outside any call, per sample |
|---|---|---|
| 500 bp | 0.25, 0.18, 0.22, 0.09 | 8, 8, 13, 6 |
| 1,000 bp | 0.21, 0.15, 0.18, 0.07 | 1, 1, 2, 1 |
| 2,000 bp | 0.16, 0.11, 0.14, 0.06 | 1, 1, 1, 1 |
| 5,000 bp | 0.12, 0.08, 0.09, 0.04 | 0, 0, 0, 0 |

- Ten times the window halves the spread: neighbouring bins share their bias.
- A deletion empties one whole window once it is twice the window long: 1 kb at 500 bp, 4 kb at 2 kb.
- 500 bp is what the pipeline already makes, so the plot adds no CNVKit setting. Nothing finer than 500 bp is in
  an outdir.

**How small a change shows is NOT answered by the pilot.** Of its 32 PASS SV deletions, 28 are on Mito (one
sample). The six nuclear ones: 190 bp, not visible (lowest window 0.76 CNVKit, 0.90 mosdepth); 1.6 kb at
I:25,519, not visible (0.77, 0.93), a TIDDIT-only call with 7 supporting reads that may not be real; 2.4 kb,
7.7 kb and 33 kb, all down to 0 in both sources. One case either side of the limit, and the sources agree on
every one.

## 5. Size and drawing

MEASURED on the mock (4 samples, both sources): 544 KB; one sample with both sources 156 KB; so about 65 KB per
sample per source (16-bit values in base64). The index of the same run is 1,232 KB and holds no whole-genome bins,
so a plot inside the index adds about 260 KB at 4 samples for the values, and about 65 KB once for the bins' own
coordinates (the built page: 1,612 KB). The mock put the bins on a regular grid of 500 bp; CNVKit's bins are not
on one, so the built plot carries each bin's start and length (`docs/igvreports/templates/README.md` note 10).

ESTIMATED, not rendered: 86 samples are about 5.6 MB of bins, next to an index that has to stay below 10 MB.
The way out is coarser bins above a sample count, and drawing only the tracks on screen. To decide when a large
cohort is tried.

The plot is drawn on canvas. In the whole-genome view one pixel covers about 9 kb, so each pixel shows the lowest
to highest value of its bins and their mean; inside a contig every bin is its own step.

## 6. What the plot expects from the CNVKit bin size

The plot makes `cnvkit_bin_size` a value with one more dependant. The bin size was already fixed at 500 bp for
every experiment ([`cn_event_definition.md` §5.12](cn_event_definition.md)); the parameter is hidden and stays so.

- The page must read the bin size from the data, never assume 500. The coarser option is then "two bins", whatever
  the size.
- What moves with the bin size, and so has to be looked at again if it changes: the changed regions and the
  *Strong copy-number changes only* filter (`cn_event_definition.md` §5.12), the per-sample CNVKit IGV pages, the
  page size (§5), and every number on this page.
- A run with another bin size is a run outside the validated recipe: a warning, not an error (user, 2026-12-02;
  a low-coverage library is a reason to raise it). Since 2026-12-02 `cnvkit_bin_size` is in the recipe list of the
  start-up preflight, so such a run prints a recipe-drift line (`docs/usage/preflight_checks.md`), and the
  parameter's help text names the report as a dependant. The page was rendered once from a 5 kb outdir (the pilot of
  2026-09-09): the plot offered 5 kb and 10 kb and its mouse tests passed. Nothing below 500 bp was tried.

## 7. Set aside

- **mosdepth as the source:** noisier, not the numbers behind the calls, needs wiring (§3).
- **One page per sample:** not needed for size at this scale, and it removes the comparison between samples. Kept
  as a fallback for large cohorts.
- **StrainQC-nf's approach** (read from its code on 2026-11-25, not run): `samtools depth -a` per base, a server
  that returns about 2,000 single-base depths per request, a line chart that zooms on those same points. On yeast
  that is one base per 6 kb for the whole genome, so a deletion shorter than the stride can be missed, and it
  needs a server.
- **A connected line:** it would draw values across CNVKit's masked bins, and 24,000 bins per track fill a band
  at whole-genome scale.

## 8. The mock

[`coverage_view_design/coverage_mock_pilot_2026-11-26.html`](coverage_view_design/coverage_mock_pilot_2026-11-26.html)
opens from disk. It is kept as it was judged: both data sources behind a toggle, windows of 500 bp to 10 kb, and a
red MOCK line. It is not the final design and not a pipeline output.

| File | What |
|---|---|
| [`build_coverage_mock.py`](coverage_view_design/build_coverage_mock.py) | Builds the page from an outdir: `python build_coverage_mock.py <outdir> <out.html>` |
| [`coverage_template.html`](coverage_view_design/coverage_template.html) | The page, data placeholder included |
| [`compare_sources.py`](coverage_view_design/compare_sources.py) | The numbers of §3 and §4: `python compare_sources.py <outdir>` |
| `mock_genome.png`, `mock_chrVII.png`, `mock_leu2_mosdepth.png` | Whole genome; one contig with an insertion and a breakend label; a 21 kb zoom on the LEU2 deletion in mosdepth |

![Whole-genome view of the mock](coverage_view_design/mock_genome.png)

Seen on the mock, not followed up:
- Three of the four samples carry a fan of breakends into XV:159.6 kb (the ADH1 terminator of the deletion
  cassettes).
- The breakend VII:1,052,933 (YOR1) to XV is PASS in two samples; the other two show a called loss at the same
  place and Manta read pairs below its threshold (9 of 37 and 3 of 37). *Found in* undercounts there.
- Six of the 110 changed regions have no sample called: every sample's fold change is inside 0.76 to 1.23.
  INFERRED from the `source` column: pieces left when a longer segment is cut at other samples' ends.
- The 7.7 kb LEU2 deletion (III:84,801-92,480, all four samples) reads 0 only over its last 2 kb in mosdepth.
