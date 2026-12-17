# ALE Yeast pipeline: change log

## Unreleased

### Repository

- **A map of the pipeline in the README (2026-12-17).** The default recipe in one picture, for light and dark
  mode, with its source and the steps to draw it again in `docs/images/pipeline_map/`. Drawn by hand, not
  generated from the code.
- **The Azure and Seqera record is an archive (2026-12-17).** `deploy/azure/seqera-sp/RUNBOOK.md` stays public and
  unchanged below its first note; new entries go into the team's private operations repository, together with
  the steps for replacing a credential. The scripts stay here and are still in use.
- **A Launchpad entry anyone can import, and a check that it is ready (2026-12-16).** An entry made from the
  bare GitHub link has no engine pin, no profile and an empty launch form.
  `deploy/seqera-public/yAMP-test-data.entry.json` carries the three for the public test data (release tag,
  Nextflow 25.10.4, `docker,ottilie_test_ci`, the parameters) and nothing of one workspace: one
  `tw pipelines import`, then `outdir` in the form. `deploy/seqera-public/entry.sh --check`, a step of the
  pull-request checks, fails when the file is out of step with the profile, the manifest version or the engine
  pin, names something private, or an input URL does not answer without credentials. User page:
  `docs/usage/seqera_quickstart.md`. Imported that way into our workspace and launched once (2026-12-17, run
  `4WzOLqdOy8oA20`): 162 tasks, 25 minutes, the first Platform run of the profile `ottilie_test_ci`
  (`RUNBOOK.md`, entry of that date).
- **GitHub Actions: checks on every pull request, and the contract test on a runner (2026-12-16).**
  `pr-checks.yml` runs what the local commit gate runs plus a lint job, with no secret: doc drift, markdown
  links, the agent-context check, shell syntax and shellcheck at error level, Python byte-compile, the
  launch-form schema against its overlay, and `nextflow config` for the three test profiles on 25.10.4. Each
  passes on the tree of this date. `test-data.yml` downloads the public test set and runs
  `tests/ottilie_e2e.nf.test` against the committed snapshot on every pull request and every push to `main`;
  its first run (pull request 19) passed in 12 minutes, so the snapshot recorded on the dev VM holds on a runner. The formatting
  lints of upstream stay roadmap rows.
- **Working rules and a triage table for agent sessions, in the repo (2026-12-16).** `.claude/rules/` holds
  what was until now one developer's session memory: two files every session loads (commits; runs and tests)
  and four that load with the files they are about (Azure and deploy, config, user-facing text, input
  checks). The `triage` skill lists the failures already diagnosed here by symptom, with the first check and
  the doc for each. `bin/check_agent_context.sh` checks these files: `CLAUDE.md` may not grow, a rule's
  `paths:` must match a file, a skill needs its header, a repo path a rule names must exist.
- **Launchpad entry `yAMP`: the default version is the latest release; versions are named by rule (2026-12-08).**
  The version that follows `main` was the default and was listed as `yAMP-ottilie-test-az-6`, a name Platform
  made. It is now `yAMP-main`, and the default is `yAMP-v1.3.0`: a launch that changes nothing runs the release.
  `yAMP-ottilie-test-az-1` to `-5` left the form's list. `15_launch_run.sh` takes `--version` (without it: the
  default, the release); `14_register_pipeline.sh --update` starts from `yAMP-main`; the readback of
  `18_add_tag_version.sh` expects the default's revision as it was. The steps that repeat at every release are
  `docs/dev-practices/release_process.md` §7; the rule is `azure_batch_execution.md` §14.1; record: `RUNBOOK.md`
  2026-12-08.
- **One entry page for the test data, `docs/usage/test_data.md` (2026-12-08).** The 2-sample test set and the
  4-sample pilot side by side: what each is for, the commands to get and run them without Azure access, sizes
  and prerequisites, and pointers to the pages that hold the detail. The existing pages stay; `README.md` and
  the benchmarking README point to it.
- **The subsampled pilot launcher runs on any machine; the Tier 2 launcher is flagged (2026-12-08).**
  `run_ottilie_pilot_subsampled.sh` takes `DATA`, `OUT_BASE`, `PROFILE` and `EXTRA_CONFIG` as
  `run_ottilie_pilot.sh` does; with none set, the command on the dev VM is the one it was. Its samplesheet is
  still written by hand. `run_ottilie_tier2.sh` is unchanged and its header lists what to look at before a run
  elsewhere.
- **Seqera Launchpad: the release `v1.3.0` is a version of the yAMP entry (2026-12-07).** `yAMP-v1.3.0` is
  pinned to the tag and gets no later fixes; the default version still tracks `main`, and `yAMP-v1.2.0` stays
  for the calls of before 2026-11-26. A complete Platform run of `main` just before the tag (`NuGtNQnJXQ5bt`)
  is identical to the local contract test but for the version line (`RUNBOOK.md`, entry of that date).

## v1.3.0 (2026-12-07): one Mutations table with coverage along the genome, CNVKit at 500 bp, LowAltSupport

Everything since `v1.2.0` (2026-11-16). **A run of this release does not give the calls of `v1.2.0`.** Two
changes of the recipe: CNVKit runs at 500 bp bins (5,000 before) and the changed regions come from the plain
segments, and the joint HaplotypeCaller VCF gets a second soft filter, `LowAltSupport` (a site none of whose
carriers shows the change in at least 5 reads). The merged cohort SV VCFs carry snpEff's gene annotation. The
mutation report has one *Mutations* table for short variants, structural variants and changed copy-number
regions, written out as `mutation_reports/data/mutations_all.csv`, with the coverage of every sample along the
genome above it and filters that act on plot and table together (buttons, samples, pasted BED regions, the part
of a contig in view). Known differences against older outputs: `docs/dev-practices/output_comparison.md` §2.10.
Not in this release: the review of the HaplotypeCaller filters on the weak PASS calls of the pilot, left for a
later one. `manifest.version` moves from `1.2.0` to `1.3.0`: the pipeline line of `versions.yml` and of the
MultiQC software table reads `nnf-bright-biofoundry/ALE_Yeast: v1.3.0` (one line of the contract-test
snapshot). The report container stays `ale-reports:1.0.0`: its Dockerfile has not changed since v1.0.0.

### Repository

- **The 4-sample pilot runs on any machine, and both test sets are documented as reachable without Azure access
  (2026-12-07).** `run_ottilie_pilot.sh` named the dev VM's paths, conda environment and resource profile. It now
  finds the checkout it sits in and takes `DATA`, `OUT_BASE`, `PROFILE` and `EXTRA_CONFIG`; with none set, the
  command on the dev VM is the one it was. It checks its input files before the launch and passes further
  arguments to Nextflow. `README.md` names the pilot and the benchmarking README's Quick Start gives the steps:
  the public test-data download, then the four SRA runs. The docs index said the merged Mutations table was not
  built.
- **Seqera Launchpad: the release `v1.2.0` is a version of the yAMP entry (2026-11-16).** `yAMP-v1.2.0` is
  pinned to the tag and gets no later fixes; the default version still tracks `main`.
  `deploy/azure/seqera-sp/18_add_tag_version.sh` now looks the tag up over HTTPS and its readback accepts a
  tag on either reference route (`RUNBOOK.md`, entry of that date).

### Added

- **Mutation report: coverage along the genome, above the Mutations table (2026-12-02; under the table until
  2026-12-03).** `index.html` draws every
  CNVKit bin of every sample (500 bp, fold change against the sample's usual depth), one track per sample with its
  median depth, all contigs on one axis; a click opens a contig, a drag zooms. The marks are the rows the Mutations
  table lists, so every button and filter of the table applies to the plot: CNV rows shade their region in the
  samples called, SV rows and short variants are marked in the samples that carry them, a breakend is joined to its
  other end by an arc, and short variants are named with gene and change once few enough are on screen. *List only
  the rows in view* keeps the table to the part of the contig shown, and a row's detail has *Show in coverage plot*.
  A 1 kb view joins pairs of bins in the page; CNVKit still runs once. No new file and no new process input: the
  data is `cn_cohort_full.csv`, which the report already received. The page grows by about 65 KB per sample (pilot,
  4 samples: 1,232 KB to 1,612 KB, the bins' own coordinates included). Every bin is drawn where it is, and a
  stretch CNVKit has no bin for is an empty band: on the pilot all 330 such gaps have a GC content below 0.30 and
  every kept bin one of 0.30 or more (CNVKit's mask, counted on the reference; *ad hoc*). The first version of the
  day put the bins on a regular grid, which drew a bin up to half a bin from its place and an empty slot at a
  contig's end. The mitochondrial contig is not drawn (CNVKit keeps 3 of its 172 bins). Why
  CNVKit bins and not mosdepth windows, why 500 bp, and what the pilot can and cannot say about small changes:
  [`docs/dev-practices/coverage_view_design.md`](docs/dev-practices/coverage_view_design.md). Not tried on a large
  cohort.
- **Mutation report: the Mutations section reads filter buttons, coverage plot, table (2026-12-03, user).** The
  plot moved from under the table to between the filter buttons and the table. The colour keys under the plot and
  under the table are three blocks, *Copy number (CNV)*, *Structural variants (SV)* and *Short variants (SNV /
  indel)*, one key per line; the sentences that were in the same run-on line are a closed list under each (*How to
  read and use the plot*, *How to read and filter the table*). The section opens with the three counts only: the
  caution about SV rows is one line, *SV rows are an overview, not a final call set*, that opens to its two
  reasons. Template only: no value, call or file changes.
- **Mutation report: zoom, move and *Go to* on the coverage plot (2026-12-03, user).** Inside a contig four
  buttons move the view by half its length and double or halve it. *Go to* takes a contig, a region
  (`XV:150,000-200,000`), a position or a BED line (`XV 150000 200000`, start counted from 0); `chrIV` and lower
  case are read as `IV`; an entry that is not read (unknown contig, past the end, no region) marks the box and
  gives the reason on hover. With *List only the rows in view* ticked the table follows. No keys and no wheel:
  the wheel scrolls the page (user).
- **Mutation report: the filter bar stays in view, and a *Samples* list (2026-12-03, user).** The filter buttons,
  the strong copy-number values, the row count, *Clear filters* and the CSV link are one bar that stays under the
  page's navigation line while the Mutations section scrolls. *Samples* in that bar hides a sample: its track in
  the coverage plot and its column in the table. Hiding is a view, not a filter: the rows listed, *Found in* and
  the CSV do not change, and *Clear filters* does not bring a hidden sample back (*All* does).
- **Mutation report: pasted BED regions filter the Mutations table (2026-12-03, user).** *Regions (BED)* in the
  filter bar takes pasted lines (contig, start, end, optional name; tabs or spaces; start counted from 0) and
  either keeps only the rows that overlap a region or hides them (a switch; keep is the default). A row overlaps
  by the rule of *List only the rows in view*, a breakend with either end. Each region is a named button with the
  number of rows it holds (in hide mode: the rows it takes out, counted before the filters under the column
  names) that opens the region in the plot, and a bar with its name under the plot's axis (a dashed outline in
  hide mode). It combines with every other filter, *Clear filters* removes it, and a line that is not read is
  named while the others apply. Paste only, no file picker. Pilot, three test regions: keep 18 rows, hide 431,
  of 449 listed.
- **Mutation report: the filters as a JSON file (2026-12-03, user).** *Filters (JSON)* next to *CSV of this table*
  saves `mutations_filters.json`: the report's title and the time, rows listed and in total, the four buttons,
  the strong copy-number switch and its two values, the filters under the column names (by the column's field
  name), the pasted regions with their mode, the range the table follows with *List only the rows in view*, and
  the samples hidden and shown. A record to keep with the CSV: the page does not read such a file back.

### Changed

- **Start-up check: a CNVKit bin size other than 500 is recipe drift (2026-12-02).** `cnvkit_bin_size` joins the
  parameters the `[yAMP preflight]` recipe check compares, so a run with another value prints
  `recipe drift: cnvkit_bin_size = 5000 (Tier-1: 500)` and the input-checks table of MultiQC lists it. A warning,
  not an error: the run proceeds, and the report follows the value (its coverage plot offers that size and twice
  that size; rendered once from a 5 kb outdir). The reason for the warning is that the changed regions, the
  report's strong filter and the size of `index.html` were only looked at at 500 bp. The OK row of the table now
  reads "all 17 recipe settings match (callers, joint calling, read preprocessing, CNVKit bin size)" (16 before).
- **Mutation report: the bin plot of a CNV row shows where CNVKit has no bin (2026-12-02).** The small plot in a
  CNV row's detail drew one bar per bin in their order, so a bin CNVKit left out (GC content outside 0.30 to 0.70)
  left no trace: the gain VIII:212,555-215,554 of the pilot spans six bin lengths and showed five bars side by
  side. Each bar now stands at its place on the chromosome, a stretch with no bin is an empty dashed box (hover:
  its coordinates and the reason), and the shaded area is the region's own start and end. Values and calls are
  unchanged. On the pilot 28 of the 110 changed regions contain or touch such a stretch (*ad hoc*).
- **Mutation report: a loss is orange, not red (2026-12-02).** The copy-number colours of `index.html` are the pair
  of the coverage plot: gains blue, losses orange (light for a loss, dark for a deep loss), in the CNV cells of the
  Mutations table, the bin plot of a CNV row and the *Chromosome copy number* table. Blue against orange stays
  apart with the common colour-vision deficiencies, and the plot's shading now reads the same colours as the table.
  The marks of the plot use the Okabe-Ito palette. Not changed: the red of a QC failure and of a HIGH impact.
- **A pilot run with the changes of 2026-11-26 reproduces their hand-built numbers (run 2026-11-26, recorded
  2026-12-01).** The 4-sample full-depth pilot was run on the code of commit `54d0fb5` (282 tasks, 67 min, exit 0,
  local outdir `output_ottilie_pilot_2026-11-26_branch`; the command of `run_ottilie_pilot.sh`). A pilot run is
  evidence, not validation: it has no snapshot. Read from its outputs (*ad hoc*, no committed script):
  `cn_changed_regions.csv` is byte-identical to the file built by hand for the entries below (110 regions, 57
  differing between samples, 35 strong); the per-sample CNVKit pages and the Samples table's CNVKit counts are 102,
  88, 73 and 51; the joint VCF has 353 PASS records and 38 tagged `LowAltSupport`; 40 of the paper's 42 short
  variants are at a PASS record, as before the 5-ALT filter (looked up by position, not by the committed scorer of
  `pilot_results_v3/`). One difference: *Gene hit in 2+ samples* with the strong filter on lists 82 rows (59 short
  variants, 22 SVs, 1 CNV) where the preview had 80 (20 SVs); the preview used another gene annotation file, which
  is the likely cause and was not checked row by row. Short variants only: 31 rows in both.
- **Gene hit in 2+ samples counts every kind of row; a short-variants-only button; Differ between samples leaves
  the toolbar (2026-11-26).** *Gene hit in 2+ samples* now counts an SV or a CNV row for every gene it covers,
  next to the short variants (it counted short variants and SVs over one gene). With *Strong copy-number changes
  only* switched on, a CNV row that filter hides does not count, so the genes follow that filter. A second button,
  *Gene hit in 2+ samples, short variants only*, counts and lists short variants alone; the two are one choice.
  *Differ between samples* is removed to keep the toolbar short: the filters under *Found in* and under each
  sample's name list the rows found in some samples and not in others. 4-sample pilot (500 bp copy number, the
  5-ALT filter applied to the existing calls; counted in the page, *ad hoc*): 80 rows with the strong filter on (59
  short variants, 20 SVs, 1 CNV), 107 with it off, 31 for short variants only (4 of them changing a protein). The
  wide form brings in many genes through a few large SVs (274 genes with every SV, 14 by the rule of before): an
  inversion of several hundred kb at an engineered junction counts for every gene under it. The user chose the wide
  form with the narrow one beside it.
- **A second soft filter on the joint HaplotypeCaller VCF: `LowAltSupport` (2026-11-26).** A site is tagged when
  no sample that carries it shows the change in at least 5 reads (the ALT part of the carrier's AD; hidden
  parameter `hc_min_alt_reads`, `0` switches the rule off). One carrier with 5 or more keeps the site as it is for
  the whole cohort; samples that do not carry it are not looked at. The tag is added to the FILTER column of
  `HaplotypeCaller_joint_calling_soft_filtered.vcf.gz` by a new step after GATK's VariantFiltration
  (`LOW_ALT_SUPPORT_FILTER`, one bcftools expression); no record is removed, and everything that reads PASS
  (the report's Mutations table, PASS counts) follows. Why: GATK's filters look at cohort INFO fields only, so a
  site resting on one or two reads could be PASS (pilot: a `MATALPHA1` stop gained with one ALT read).
  Measured with `docs/benchmarking/ottilie_xenobiotic_ale/04_validate/hc_site_rules.py` (outputs in `hc_site_rules/`): the 4-sample pilot goes from 391 to 353
  PASS records and none of the paper's 40 mutations at a PASS record is tagged (their own ALT reads: at least 9,
  median 79); Tier 2 (86 samples, old untrimmed-read VCF) 255 of 1,286 PASS records, none of 338. A read-level
  count on the pilot's 38 (`hc_tagged_rows_reads.py`) labels 32 artefact-like (27 indels, 23 of them next to a
  run of 15 or more of one base), 3 plausible, 3 unclear; those labels are rules of thumb, not a verdict.
  Published sensitivity is unchanged by this count (pilot PASS-only 40 of 42); no pipeline run of Tier 2 was made with the rule
  (the pilot was run with it the same day, entry above). Limits: set on clonal haploid samples; an absolute read count bites harder on a
  shallow run, and a mutation in a small part of a population sample can have fewer reads.
- **A sample's CNVKit page lists its changed regions, not CNVKit's VCF (2026-11-26).** The row list of
  `samples/<sample>_cnvkit_report.html` came from CNVKit's own VCF export: the calls of its confidence-interval merge
  by integer copy number. At 500 bp bins that is 27 to 48 rows per pilot sample over 22 to 35 % of the genome, with
  whole chromosomes and stretches of several hundred kb called lost around deleted genes (counted on the CNVKit files
  of the bin-size run, *ad hoc*), which contradicted the index. The rows are now the changed regions the sample is
  called on, by the index's rule: new files `mutation_reports/data/cn_regions_vcf/<sample>.cn_regions.vcf`, written
  by `bin/cn_changed_regions.py --vcf-dir` in `BUILD_CN_MATRIX`, with fold change, log2, bins, the number of samples
  called on the region and its genes (from the run's GFF3). Pilot, pages built by hand from those files: 102, 88, 73
  and 51 rows. The page's download button gives the regions CSV; the integer copy number and CNVKit's `CNQ` are no
  longer shown. The Samples table's CNVKit count is the same number of regions (it was the record count of CNVKit's
  VCF). CNVKit's VCF is still published in `variant_calling/cnvkit/` and `vcf/cnvkit/`, and is not the report's
  call set.
- **Chromosome copy number shows TIDDIT's table only (2026-11-26).** The *CNVKit · segments* source and the
  *Chromosomes CSV (CNVKit)* link are gone from the page when the run has the TIDDIT table (they stay in a run
  without it). CNVKit's chromosome value is the length-weighted average log2 of its segments; at 500 bp bins a
  deleted gene is a segment of its own with a log2 far below zero, and a few of them pull a whole chromosome under
  the loss threshold. 4-sample pilot, CNVKit files at 500 bp (`cn_chr_summary_germline.csv`, *ad hoc* read): chr XV
  (four deleted genes) 0.67 to 0.74 in the four samples and chr IX 0.72 to 0.84, where 5,000 bp bins gave 0.97 to
  1.00; Mito 7 to 19 from three bins. TIDDIT's value is a median and does not move. The Summary's aneuploid count
  already came from TIDDIT. The file is still written; making it a median of bins, for runs without TIDDIT, is a
  roadmap item.
- **The report links the Segments CSV (2026-11-26).** *Files and read-level views* gains *Segments CSV*
  (`data/cn_matrices/cn_segments_call.csv`: every CNVKit segment of every sample, changed or not) next to *All bins
  CSV*, so the three layers behind the CNV rows can be reached from the page: bins and segments with no cut-off,
  changed regions, and the strong ones the table opens on. The file was published before, without a link.
- **The Mutations table opens on the strong copy-number changes (2026-11-26).** New toggle *Strong copy-number
  changes only*, on when the page opens: a CNV row is listed when a sample called on it has a fold change of 0.5 or
  less, or of 2.0 or more. Both values can be changed in the page (never looser than the cut-offs of a changed
  region, 0.76 and 1.23), and one click shows every region. It is a filter of the page: `cn_changed_regions.csv` and
  `mutations_all.csv` hold every changed region as before. The sentence above the table and the Summary give the
  strong count and the total ("35 strong copy-number changes, of 110 changed regions" on the 4-sample pilot at
  500 bp bins; 7 of the 57 regions that differ between samples are strong). Why: at 500 bp bins most changed regions
  are weak gains in the evolved libraries, while the changes known to be real read 0.00 or well above 2. A whole
  chromosome gained in part of the cells (the pilot's chr I, 1.3) is not strong and is read from *Chromosome copy
  number*. Methods say what a one-copy change reads at each ploidy: the default values are a haploid's, and from
  tetraploid up the bins and segments files are the place to look for now.
- **CNVKit runs at 500 bp bins, and the changed regions come from the plain segments (2026-11-26).** New hidden
  parameter `cnvkit_bin_size` (default 500, `--target-avg-size`; CNVKit's own default of 5,000 was used before).
  `cn_changed_regions.csv`, and with it the CNV rows of the report, are built from `.md.cns` alone:
  `.md.germline.call.cns` is no longer read for them, because its confidence-interval merge joins a short change to
  the stretch beside it at this bin size. A contig on which CNVKit keeps bins over less than half of its length
  (the mitochondrial contig: 3 of 172 bins pass its GC mask at 500 bp) gives no region. What it buys: a change of a
  few kb is a region. On the 4-sample pilot the strain's 16 deleted transporter genes (3 to 5 kb each) are 16 rows
  at fold change 0.00 in every sample; at 5,000 bp none was (`cn_event_definition.md` §5.11 and §5.12). What it
  costs: more rows, most of them weak gains in the evolved libraries (pilot: 110 regions for 6, 57 that differ
  between samples for 3; test set: 29 for 1), and a gained chromosome can come out as two or more regions (the
  chr I gain of CBR110-15-R3a: two regions over 139 of 230 kb, where it was one row for the whole contig), so
  whole chromosomes are read from the TIDDIT table. Every CNVKit file, the bins CSV (about 10 times the rows) and
  the per-sample CNVKit IGV pages change; `--cnvkit_bin_size 5000` gives the bins of before, for a low-coverage
  library. One output name is new on the test set, `mutation_reports/data/cn_matrices/cn_call_vs_germline.csv`
  (written only when the two segment files disagree somewhere, which they now do). The page's notes on resolution
  take the bin size from the bins CSV.
- **The mutation report's SNV / InDel table becomes the *Mutations* table, with the structural variants in it
  (2026-11-20).** `index.html` lists every PASS short variant and every PASS SV of the merged cohort SV VCF in one
  table, in genomic order (it opened differing sites first, by impact, before). New columns *Class* (`Short variant`,
  `SV`) and *Found in* (`n / N` samples); the views are *All* and *Shared by 2+* (replacing *Differ between samples*),
  with *Protein-changing* as an independent toggle. An SV row shows its range or breakend ends, its size, the genes it
  hits (up to 15, else a range and the count; `[gene]` marks a gene it starts or ends inside), the strongest effect,
  and the caller(s) per sample; clicking it opens breakpoint precision, the SVDB merge, every gene with its effect,
  nearby genes and per-sample read support with links to the Manta and TIDDIT pages. A row that hits no gene says
  where it is (`upstream of PDR5 (1.2 kb)`, `intergenic, between A and B`), for short variants too. `GENERATE_INDEX`
  takes the run's GFF3 for the gene coordinates (optional: without it no brackets and no breakend genes). The cohort
  IGV button reads *IGV, short variants*. The separate SV section stays until the table is reviewed. On the 4-sample
  pilot the page grows from 958 KB to 1,074 KB (53 SV rows). Design: `docs/dev-practices/merged_mutation_table.md`;
  the contract test pins the rows per class and every SV row's gene cell, Details, impact and Found in.

- **The copy-number rows join the *Mutations* table (2026-11-23).** Every changed region of
  `cn_changed_regions.csv` is a row of Class `CNV`, in genomic order with the short variants and the SVs: Type
  `gain` / `loss` / `mixed`, its size, the genes it overlaps (up to 15, else a range and the count), Details such
  as `10 bins · 11 % of IX · contig end` or `whole contig · 46 bins`, and *Found in* = the samples called in the
  row's direction. A sample cell shows the fold change over the region, coloured where that sample is called.
  Clicking the row opens the gene list and, per sample, fold change, call, a small plot of the CNVKit bins (the region shaded, bins on either side
  for context, the thresholds, a line where the contig ends) and a link to the sample's CNVKit page. A CNV row has
  no impact (copy number is not annotated by snpEff) and passes the impact filter when it covers a gene; the button reads *Protein-changing or CNV* for that reason (*Protein-changing* before). Two
  reading aids added: the table's lead says that *Found in* is weaker for SV rows (a sample missing from an SV row
  can have the event with a call that did not pass its filter), and *Changed regions* states what CNVKit's 5 kb
  bins can and cannot show. The *Changed regions* section stays until the table is reviewed. On the 4-sample
  pilot: 6 CNV rows, page 1,001 KB to 1,025 KB. Design and open review points:
  `docs/dev-practices/merged_mutation_table.md`; the contract test pins every CNV row.

- **Changed regions no longer overlap (2026-11-23).** `bin/cn_changed_regions.py` joined the changed segments
  of all samples by direction, so a row took the ends of the longest segment of any sample and a gain in one
  sample over a loss in another gave two overlapping rows. Now a sample's own changed segments are joined
  first, and the rows are cut wherever such a stretch of any sample starts or ends: no two rows overlap, each
  sample's value on a row is the level of its own segment there, and a row where one sample gains and another
  loses has the direction `mixed` (it always counts as differing between samples). The CSV's name and columns
  are unchanged. Measured on the 4-sample pilot: 6 regions, 5 before. The one row that changes is
  XII:449,240-494,164, which read fold change 5.5 to 7.2 and is now the rDNA (to 469,206, fold change 28 to
  53 in the four samples) and the 25 kb to its right (1.45 to 1.63). On the test set nothing changes (1
  region, same file). Not measured: how often samples carrying one event with ends a bin apart give one-bin
  rows in a larger cohort. New module test `tests/build_cn_matrix.nf.test` (hand-made CNVKit files: the cut,
  a `mixed` row, the per-sample join). Design: `docs/dev-practices/cn_event_definition.md` §5.10.

- **The report's copy-number rows are "changed regions" (2026-11-18).** The *Changed windows* table of
  `index.html` is replaced by *Changed regions*: CNVKit segments of each sample (`.md.cns` or
  `.md.germline.call.cns`) with log2 below -0.4 or above +0.3, joined across samples when they overlap or touch and
  change in the same direction. Every sample has a fold change, log2 and call on every row (the mean of its bins over
  the region), and the hover gives the segment's 50 % interval where one segment is the region. The table opens on
  every region, the strain background included; *Differ between samples* keeps the ones called in some samples and
  not others. Why: the windows joined bins without looking at direction or sample and cut one event into many rows
  (the test set's chr I gain was 7 windows; it is 1 region). The download *Regions CSV* is the new
  `mutation_reports/data/cn_changed_regions.csv` (written by `BUILD_CN_MATRIX`, `bin/cn_changed_regions.py`);
  `cn_cohort_collapsed.csv` (the windows) is no longer written. *All bins CSV* and *Whole chromosomes* are unchanged.
  Measured on the 4-sample pilot: 5 regions (3 in one evolved clone, 2 in every sample) against 221 windows; on the
  test set 1 region, the truth chr I gain. What leaves the table: changes shorter than about 15 kb, which CNVKit does
  not cut out as segments. On the test set these are the 14 windows both samples carried, the strain's deleted
  transporter genes (SNQ2, YCF1, PDR15, YOR1, AUS1, PDR5, PDR10) among them; they stay in the *All bins CSV*.
  Decision and evidence: `docs/dev-practices/cn_event_definition.md` §5 (§5.8 for what was dropped).

- **The merged cohort SV VCFs carry gene annotation (2026-11-17).** `mutation_reports/data/sv_cohort_merged_{union,union_pass}.vcf.gz`
  now go through snpEff with the run's database and the per-sample arguments (`-nodownload -canon -v`) when the run
  annotates, and the annotated copy is published under the same name; without snpEff they are published as before.
  Two tasks per run (`SNPEFF_SV_COHORT`, `BGZIPTABIX_SV_COHORT`, one per view, so four). The SV matrix CSVs are
  unchanged: they are built from the SVDB output. Annotating after the merge gives the same genes as the per-sample
  files (`docs/dev-practices/cn_sv_gene_annotation.md` §2 item 7); the first consumer is the merged table of the
  mutation report (`docs/dev-practices/merged_mutation_table.md`). The contract test pins the number of records and
  of records with `ANN` per view.

- **An open row of the *Mutations* table stays in view when the table is scrolled sideways (2026-11-25).** The
  detail under a clicked row moved away with the columns, so after scrolling to the samples only its right-hand part
  was left. It now keeps the width of the visible part of the table and stays in place. Presentation mode also hides
  the files row of *Files and read-level views*, as it hides the other download links.

- **A *Files and read-level views* section, and a shorter *Mutations* toolbar (2026-11-25).** New section before
  *Methods*: one table with a column per class (*Short variants*, *SV*, *CNV*) and one for the *Mutations* table.
  Its first row holds every cohort file the page links (short-variant CSV and VCF, SV CSV and VCF, the four
  copy-number CSVs, and a CSV of all rows of the *Mutations* table, which the page writes itself), its second the
  cohort IGV page, then one row per sample with that sample's IGV pages. A view is named by its caller and viewer
  (*Manta (IGV)*). The per-sample pages are the ones the *Samples* table's counts already link. The toolbar above
  the *Mutations* table loses the *All* button, the IGV button and the two short-variant links: it now has the two
  toggles *Shared by 2+* and *Protein-changing or CNV*, the number of rows listed ("34 of 458 rows"), a *Clear
  filters* button while anything is filtered, and *CSV of this table* (was *CSV, rows shown*).

- **The mutation report has one table for mutations: the separate *Structural variants* section and the *Changed
  regions* table are gone (2026-11-25).** Both have been rows of the *Mutations* table since 2026-11-20 and
  2026-11-23 (Class `SV`, Class `CNV`). The Summary lines *SV events* and *Changed regions* now lead to that table.
  The *Copy number* section keeps *Whole chromosomes*. No longer on the page: the fold change / log2 switch for
  regions and the 50 % interval of a segment (both in the Regions CSV), and a caller filter on each sample column
  (use the *Callers* column). Every file is unchanged and linked in *Files and read-level views*. On the 4-sample
  pilot the page shrinks from 1,038 KB to 1,014 KB (*ad hoc*).

- **The all-samples IGV page opens on every called site (2026-11-25).** `cohort_report.html` opened with its
  *VCF_FILTER* column set to *PASS*; it now lists every site of the joint call, and *PASS* can be chosen in that
  column. The index's *Mutations* table lists PASS sites only, so this page is where the sites that did not pass
  are seen (459 called, 399 PASS on the 4-sample pilot).

- **The Summary of the mutation report leads to the rows it counts (2026-11-25).** *Short variants* now shows the
  PASS sites as its number ("399, PASS, of 459 called" on the 4-sample pilot; the
  number was the differing sites before), *SV found by both callers* and *Changed copy-number regions* follow. A
  click on one of the three opens the *Mutations* table filtered to exactly those rows, after clearing any other
  filter there. The *Copy number* section is headed *Chromosome copy number* (jump bar: *Chromosomes*), since the
  whole-chromosome table is all it holds. The three buttons above the *Mutations* table no longer carry a total:
  with another filter on it did not match the row count next to them, which is the one live number.

- **The *Mutations* table is a file of the report: `mutation_reports/data/mutations_all.csv` (2026-11-25).** Every
  row of the table in genomic order, short variants, SVs and changed copy-number regions together, with the columns
  of the page's *CSV of this table* (class, type, position, size, gene, details, effect, impact, found in, the
  class-specific columns, and per sample VAF / GT / AD / DP, SV caller and support, copy-number fold change, log2
  and call). The link under *Mutations table* in *Files and read-level views* now points at this file; the page
  wrote that CSV itself before, so it could not be read from the output folder. `GENERATE_INDEX` gains the output;
  one new name in the contract test's snapshot. On the 4-sample pilot (*ad hoc*) the file is identical to the CSV
  the page wrote: 458 rows, 111 KB.

- **The *Mutations* toggles: new order, two new names; a narrower *Gene* column (2026-11-25).** The buttons read
  *Gene hit in 2+ samples*, *Shared by 2+ samples* (was *Shared by 2+*), *Changes a protein or gene copy number*
  (was *Protein-changing or CNV*: a CNV row is kept only when it covers a gene, which the old name did not say) and
  *Differ between samples*. What each keeps is unchanged. The frozen *Gene* column opens 130 px wide instead of
  200, so that more of the table scrolls on a laptop screen; it can still be dragged wider, and the full gene
  list of an SV or CNV row is in its hover text and its opened row. The frozen *Locus* column is narrower as well
  (136 px minimum instead of 190): a range is written on two lines, start then end, as a breakend already was.

- **A short variant's opened row shows its depth against the sample's coverage (2026-11-25).** New column *Depth
  vs sample* after DP: the site's DP as a share of the sample's median coverage ("31% of 85×"), amber for a sample
  that carries the variant when it is under 30 % (few reads behind the call) or over 200 % (a repeat or an
  amplified region). A line under the table says that DP counts only the reads HaplotypeCaller kept, so values
  well below 100 % are normal, and that a sample without the variant reads lower still (its DP is the lowest depth
  of a block). On the 4-sample pilot (*ad hoc*, `mutations_all.csv` against the Samples table) the median share
  of carrier calls is 48 to 81 % per sample, of non-carrier calls 5 to 16 %.

- **Mutations table: an SV row's breakpoint text gave one end only (2026-11-25).** TIDDIT reports a read-pair
  window at each breakpoint (`REGIONA`, `REGIONB`); the row detail and the CSV column `sv_breakpoint` printed the
  first, without a contig, so a breakend between two chromosomes read as if TIDDIT knew one side only, and a
  deletion showed nothing for its end (36 of the 53 SV rows of the 4-sample pilot carry the two windows, *ad
  hoc*). The text now reads `TIDDIT read-pair windows V:33,466–33,548 (82 bp) and VI:81,173–81,523 (350 bp)`.
  For a Manta call estimated from read pairs the uncertainty of the end (`CIEND`) is given when it differs from
  the start's: `start ±265 bp, end ±471 bp` (4 pilot rows); an imprecise Manta breakend keeps one value, its far
  end's being in the mate record, which the merge does not keep. Positions, genes and impact are unchanged, as is
  every VCF. Found by the user on the preview.

- **Text in the *Mutations* table can be selected and copied (2026-11-25).** Any click opened or closed the row,
  the release of a drag over text and a double-click on a word included, and the redraw dropped the selection. A
  click that selects text no longer toggles the row; a single click still does, after a fifth of a second. An
  opened row has a *Copy locus* button that copies the position as tools take it (`I:25519-27092`; both positions
  of a breakend).

- **A shorter sentence above the *Mutations* table (2026-11-25).** It gives the three counts (short-variant PASS
  sites, PASS structural variants, changed copy-number regions) and the two remarks on SV rows. The clause on the
  strain background and the totals of rows found in two or more samples and of rows that differ between samples
  are gone: the toggles and the row count give them, and the Methods say that the background is listed.

- **The row count and *Clear filters* of the *Mutations* table have their own line (2026-11-25).** They followed
  the toggles on one line, which four toggles fill on a laptop screen; they now sit under them, above the table.

- **A *Gene hit in 2+ samples* toggle in the *Mutations* table (2026-11-25).** It lists the rows of the genes
  that samples changed in different ways: short variants of any effect and SVs that hit one gene, not found in
  every sample, where the gene has two or more such rows carried by different sets of samples. With
  *Protein-changing or CNV* also on, the protein-changing rows of those genes remain.
  It is the part of ALEdb's *Converged* view that needs no lineage information: each sample counts as a lineage,
  so a parent's own mutations or two clones of one lineage can make a gene appear, and CNV rows are not counted.
  Absent with one sample or without SnpEff annotation.

- **A *Differ between samples* toggle in the *Mutations* table (2026-11-25).** It keeps the rows found in at least
  one sample and not found in at least one other, for every class, and combines with the other two toggles. A
  sample with no reads at a short-variant site counts as neither. The separate SV and *Changed regions* tables each
  had this toggle and the merged table did not. On the 4-sample pilot (*ad hoc*): 251 of 458 rows (201 short
  variants, 47 SV, 3 CNV, the counts of the old tables).

- **A *Callers* column in the *Mutations* table (2026-11-25).** Every row names what called it. An SV row says
  which caller(s) found it, over all samples: *Manta*, *TIDDIT* or *Manta + TIDDIT*, with a list filter, so "the SV
  rows both callers found" is one click. Short-variant rows read *HaplotypeCaller*, CNV rows *CNVKit*. On the 4-sample pilot: 31 TIDDIT, 17 Manta, 5 both (in all 5
  the two callers agree in the same sample). Choosing *Manta* or *TIDDIT* in the filter also keeps the rows both
  callers found (22 and 36 rows on the pilot); *Manta + TIDDIT* keeps those 5 only. The value was already in the row detail ("merged from") and in the
  CSV (`sv_merged_from`).

- **The *Mutations* table keeps Class, Type, Locus and Gene in place when scrolled sideways (2026-11-25).** With
  one column per sample the table is wider than the page (2,273 px in a 1,101 px view on the 4-sample pilot), and
  scrolling to the samples lost the columns that say which row it is. *Gene* moves in front of *Change* so that it
  can be one of the columns that stay (they have to be the leftmost ones). In a window narrower than 900 px nothing
  is frozen, since the fixed part would leave no room to scroll; the page follows the window as it is resized. The CSV export's columns are unchanged.

- **A filter on each sample column of the *Mutations* table (2026-11-25).** Under a sample's name, a list with
  *found*, *not found* and *no reads* keeps the rows where that sample is in that state, for the three classes alike:
  carrier (short variant), found by a caller (SV), called gain or loss (CNV). The filters of several samples combine,
  so "found in this clone and not found in that sample" is two clicks, and no sample has to be declared the parent.
  A short variant with no reads in a sample is *no reads*, not *not found*. *CSV, rows shown* follows the filters as
  before. On the 4-sample pilot, *found* in CBR110-15-R3a keeps 243 of the 458 rows; with *not found* in NODRUG-GM2,
  34 (30 short variants, 1 SV, 3 CNV); with *no reads* in NODRUG-GM2 instead, 4.

- **A contig filter on the *Mutations* table's Locus column (2026-11-23).** The filter under *Locus* is a list of
  the contigs that have rows, in reference order, and can still be typed into. Picking or typing a contig name
  keeps every row with an end on that contig: a breakend between two contigs is kept under both, where the table's
  genomic order shows it near its first end only. The whole name is compared (`I` does not keep `II`), on the
  contig stored with the row, so long or unusual contig names need no special handling. Any other text is searched
  in the locus as before. On the 4-sample pilot `XV` keeps 46 rows, 10 of them breakends that start on another
  chromosome.

- **The *Mutations* table's CSV export has one typed column per value (2026-11-24).** *CSV, rows shown* wrote the
  locus as one text field and one mixed column per sample (VAF, SV caller or fold change, depending on the row).
  It now writes `class`, `type`, `chromosome`, `start`, `end` (1-based, inclusive, as in the VCFs),
  `chromosome_2` and `position_2` for the far end of a breakend, `size_bp`, the change in plain characters, gene,
  details, effect, impact, `found_in` and `found_of`; then the fields one class has (`ref`, `alt`, `hgvs_c`,
  `hgvs_p`; `sv_position_from`, `sv_merged_from`, `sv_breakpoint`, `sv_filter`; `cn_bins`); then nine columns per
  sample (`_VAF`, `_GT`, `_AD`, `_DP`, `_SV_caller`, `_SV_support`, `_CN_fold_change`, `_CN_log2`, `_CN_call`).
  A column a class does not have stays empty. New: `sv_position_from` (`manta` or `tiddit`), the caller whose
  position an SV row shows, also in the SV row detail. It still exports the rows listed after the filters, in the
  current sort; column names and order changed, so a script written against the old file needs updating. Text
  fields use plain characters only (`missense; p.Ala877Ser`, `IV: intergenic <-> XV: in ADH1`, `+/-476 bp`), so the
  file opens in Excel as it is. The VCFs remain the source for anything deeper.

- **A CNV row's Impact reads `n/a` (2026-11-24).** The cell was empty, which looked like missing data and left the
  CNV rows out of the Impact filter's list. `n/a` says the grade is not given: copy number is not annotated by
  SnpEff, and a region over several genes does not say which gene matters (hover text). The
  *Protein-changing or CNV* filter is unchanged. In the table's CSV the column carries `n/a` for these rows.

- **The CNV row detail's footnote is rewritten in short sentences (2026-11-24).** A reader took a single coloured
  bar in a sample that is not called for a deletion. The footnote now gives the call rule with its numbers (gain
  above a fold change of 1.23, loss below 0.76, from the page's thresholds), says that a coloured bar is one bin
  beyond a threshold and not a call, and why: regions come from CNVKit's segmentation, which starts a segment only
  where the depth changes with p < 0.000001 (the value `cnvkit.py batch` sets for whole-genome data). Methods adds
  that this is circular binary segmentation and that the p-value is per change point, not adjusted for multiple
  testing. The plot's hover says that the samples of a row share one scale. Colours are unchanged.

- **A breakend's Locus is shown in full, on two lines (2026-11-23).** A breakend has two positions on two contigs
  (`IV:727,488 → XV:159,688`), and the *Mutations* table cut that text off at the column's width. It is now
  written on two lines, the second starting with `→`. A contig name over 14 characters is shortened in the cell to
  its first and last 6 characters (`scaffo…v_58.2`), so that long names do not widen the column; the full locus is
  on hover and in the row detail, and the filter and the CSV use the full names.

### Fixed

- **Mutation report: five faults of the coverage plot and its filters, found in the review of the pull request
  (2026-12-07).** (1) A place past the end of a contig (a pasted BED region, *Show in coverage plot* on a row
  beyond the last bin) opened a view that started after the contig's end, with a negative length and nothing
  drawn: every view now starts at least four bins before the end. (2) *Filters (JSON)* clicked a link that was
  not in the page and withdrew its address at once, which saves no file in Safari and some Firefox builds: it now
  saves the way *CSV of this table* does. (3) With more tracks than fit and a scrollbar that takes room (Windows,
  Linux), the tracks were narrower than the axis above them, so contig names, ticks and BED regions sat up to a
  scrollbar's width right of their bins: the axis is now inside the tracks' scroll box and stays at its top.
  (4) Hovering a copy-number region listed it for a sample with no value on it (`fold change null`). (5) *Show in
  coverage plot* scrolled the plot's first lines under the filter bar: it now stops below the bar, whatever the
  bar's height. Checked in headless Chromium on the 4-sample pilot page, old template against new (*ad hoc*; for
  (3) a window too short for the four tracks stands in for a large cohort, and for (4) a row altered in the page).

- **Mutation report: the coverage plot took a contig's length from its own bins when it had no other source
  (2026-12-07, review of the pull request).** The plot leaves out a contig with bins over less than half of its
  length. With pre-built reference files (no contig manifest) and no changed region on the contig, the length
  was the end of the last kept bin, so the bins were compared with themselves and the rule could not apply: an
  80 kb low-GC contig of which CNVKit keeps three bins at 0 to 1,500 would have been drawn as a 1.5 kb contig.
  The length now also comes from `cn_chr_summary_germline.csv`, which the report already reads and which lists
  every contig of the `.fai` on both reference routes. No new file and no new process input. Checked on a
  synthetic input with that contig (drawn before, left out after; *ad hoc*); on the pilot and the test set the
  plot's data is identical, since every contig had a known length there.

- **Mutations table: an SV row's breakpoint text described the wrong caller (2026-11-24).** A row found by Manta
  and TIDDIT carries Manta's position, but its breakpoint line (row detail, CSV column *SV breakpoint*) showed one
  caller's evidence only, whichever the record happened to carry: TIDDIT's read-pair window next to an exact Manta
  position (3 of the pilot's 5 both-caller rows), or Manta's interval with no TIDDIT part (the other 2). And
  Manta's `CIPOS` was printed as an uncertainty in every case, while on a precise call it is the homology at the
  junction (it equals `HOMLEN` in the pilot's 4 such rows; the wide, symmetric intervals belong to the 15
  `IMPRECISE` rows, which have no split reads). The line now gives Manta's part first when Manta contributed:
  `Manta, estimated from read pairs, ±476 bp`, `Manta, exact (split reads)`, or
  `Manta, exact (split reads); 7 bp of identical sequence at the breakpoint`, followed by TIDDIT's window when
  TIDDIT found the row too. TIDDIT-only rows are unchanged. Position, genes and impact were never affected, nor
  any VCF. The contract test now pins this text for every SV row.

- **Mutations table: the far end of a breakend on a contig with lower-case letters (2026-11-23).** SnpEff writes
  a breakend's ALT in upper case, the mate's contig name included, so in the annotated cohort SV VCF `]Mito:85779]N`
  reads `]MITO:85779]N`. The index took the far end's contig from that text: the row read `Mito:1 → MITO:85,779`
  and the gene lookup at the far end ran on a contig name the GFF3 does not have. The renderer now maps the name
  back to the spelling of the VCF header (exact name first, else the same name in another case). One row of the
  test set and one of the 4-sample pilot change; a reference with names such as `chrI` would have had every
  breakend's far end wrong. The annotated VCF itself keeps SnpEff's spelling
  (`docs/usage/mutation_annotation.md` §3).

- **GenBank route: a gene without a `/gene` symbol was named by its `/gene_synonym` (2026-11-17).** snpEff
  takes a gene's name from `/gene`, then from `/gene_synonym`, then from the locus tag, so on the `--genbank`
  route a gene with a synonym and no symbol showed the synonym in the SNV / InDel table, the annotated VCFs
  and the report pages, while the report's gene track named it by its locus tag. A synonym can be a retired
  locus tag or another gene's symbol: in NCBI's S288C file `YDR341C` came out as `RRS1`, the name of
  `YOR294W` (32 genes of that file, 10 of the test GenBank). The reference builder now leaves every
  `/gene_synonym` out of the copy snpEff builds from, so a gene is named by `/gene`, else by its locus tag,
  in every output; the user's file is unchanged. The pre-built route is not affected. Found while comparing
  snpEff with the gene track for the report's cohort rows; mechanism, fix and test in
  `docs/dev-practices/genbank_reference_input.md` §4b (new fixture `mock_gene_synonym.gb`, one case each in
  `tests/genbank_reference.nf.test` and `tests/snpeff_build.nf.test`).

## v1.2.0 (2026-11-16): the reference genome as one GenBank file

The reference is given as one GenBank file (`--genbank`): the run derives the FASTA, the snpEff database,
the report's gene track and a contig table from it, checks them, and publishes them under
`reference/<db>/`. The launch form, the user guide, the test profiles and the contract test take this
route; the pre-built files (`fasta`, `snpeff_cache`, `snpeff_db`, `report_gff3`) still work from the
command line, and on Seqera Platform as the Launchpad version pinned to `v1.1.0`. The test data is a new
cut, `ottilie/v2` (SRA reads, Mito included, about 30x parent and 60x evolved), so outputs of this
release are not comparable file by file with those of `v1.1.0` and earlier
(`docs/dev-practices/output_comparison.md` §2.10). The mutation report's SNV / InDel table opens on every
PASS site. `manifest.version` moves from `1.1.0` to `1.2.0`: the pipeline line of `versions.yml` and of
the MultiQC software table reads `nnf-bright-biofoundry/ALE_Yeast: v1.2.0` (one line of the contract-test
snapshot). The report container stays `ale-reports:1.0.0`: its Dockerfile has not changed since v1.0.0.

### Repository

- **A page for questions about a mutation's annotation (2026-11-12).** `docs/usage/mutation_annotation.md`:
  where the gene, effect and protein change of a report row come from (the GenBank file's gene models, the
  snpEff database built from them, the first of snpEff's annotations per variant), commands that list every
  annotation of one variant, the gene models at its position and re-annotate it with the run's own database,
  and the annotation's known limits with their sources. Written for bench scientists and the coding agents
  they bring. The four pages under `docs/usage/variantcalling/`, the nf-core/sarek workshop for human data,
  now say at their top that they do not describe a yAMP run.

### Added

- **The reference genome as one GenBank file: `--genbank` (2026-11-09).** With `--genbank genome.gb[.gz]`
  the pipeline derives the reference itself, before alignment and in a QC-only run too: the extract task
  (`GENBANK_REFERENCE`, BioPython) writes the FASTA and the mutation report's gene track with the LOCUS
  names, the contig manifest and the per-genome `snpEff.config` with one `codonTable` line per
  non-standard contig; the build task (`SNPEFF_BUILD`, `snpEff build -genbank`) makes the snpEff database
  and verifies it with its two gates. Everything downstream is unchanged: the FASTA, the database and the
  GFF3 flow into upstream's channels, so no caller, report or output knows which route ran. `snpeff_db`
  defaults to the file's basename (`--snpeff_db` overrides); the aligned reads' read-group `DS` field names the
  GenBank file (2026-11-10, found in review: FASTQ input had read `DS:null`). `reference/<db>/` holds the GenBank itself,
  the FASTA, the GFF3, the manifest, the database and the build log, in every run. Four rows join the
  *yAMP input checks* table: *GenBank contig identifiers*, *GenBank genetic code*, *snpEff build: protein
  check*, *snpEff build: contig names*. `--genbank` together with `--fasta`, `--snpeff_cache`,
  `--report_gff3` or `--download_cache` is a start-up error, and so is a run with neither `--genbank`
  nor `--fasta`. The pre-built route (`fasta`, `snpeff_cache`, `snpeff_db`, `report_gff3`) is unchanged;
  the contract test, the ottilie test profiles, the launch form and the user guide moved to `--genbank` on
  2026-11-11 (*Changed*, below); the test data follows (`docs/dev-practices/genbank_reference_input.md`,
  status line). Tests: `tests/genbank_route.nf.test` (the route as a QC-only run, both start-up errors),
  a `chrM` case in `tests/genbank_reference.nf.test` and `tests/snpeff_codon_table.nf.test`;
  `tests/qc_gate.sh` adds the two reference tasks to its allow-list when run 1 took this route
  (through 2026-11-10 with `QC_GATE_PARAMS_FILE=tests/qc_gate_genbank_params.yml`; the profile takes this
  route itself since 2026-11-11 and the file became `tests/qc_gate_prebuilt_params.yml`, the other route).
- **The reference preflight compares the FASTA with the pre-built snpEff database (2026-11-09).** A second
  row of `PREFLIGHT_REFERENCE`, *snpEff cache vs FASTA contig names*: the database's chromosome names are
  read from `snpEffectPredictor.bin` and compared with the FASTA headers as snpEff looks them up. ERROR when
  no name is shared, when `--snpeff_db` names no directory of `--snpeff_cache` (the row lists what is
  there; the first visible mistake on an `az://` cache) or when that directory holds no database; WARN when
  some FASTA contigs are not in the database (their variants silently stay unannotated); OK otherwise, noting
  the database's extra contigs (the test set: 4 of 17). SKIPPED without snpEff or on the GenBank route. One
  content line of the contract-test snapshot (`reports/preflight/preflight_reference_mqc.tsv`) moved; the
  task's hash moved with its inputs, so it reruns once under `-resume` (seconds).

### Changed

- **Test data version 2, `ottilie/v2` (2026-11-11).** The release test set is cut again, from the SRA reads
  of the same two samples: read pairs on chromosomes I, IV, VII, XV **and Mito**, a seeded 0.67 of the pairs
  of both samples (`samtools view -s 42.67`: about 30x for the parent, 60x for the evolved clone), 267 MB
  of FASTQ for 370 MB; the test reference has five contigs. Version 1 held every pair of four chromosomes
  taken from the CRAMs of an untrimmed pipeline run; a set cut from today's CRAMs would be trimmed before
  the pipeline sees it, so the generator (`generate_test_data.sh`) now has the SRA route only and runs its
  alignment in one pinned image. **Depth was chosen on the structural-variant calls**: four cuts were run
  through the pipeline, the four published SNVs and the chr I gain hold down to 20x, but at 30x joint Manta
  genotypes the evolved clone hom-ref at five of the strain's ten junction events (its library gives about
  a third of the parent's junction-spanning pairs per unit depth); at 60x it carries all of them
  (`DATA_PROVENANCE.md` → *Truth set*). **New: a truth gate** (`check_test_data_truth.py` +
  `test_set_sv_floor.tsv`): after a cut, one pipeline run must show the four SNVs, the chr I gain, ten
  junction records and the Mito row of the contig manifest; it stamps the FASTQs, and the upload scripts
  refuse an unstamped set. **What the contract test gains with Mito:** the genetic-code row reads
  `Mito=3 (Yeast_Mitochondrial)`, the manifest types the contig `mitochondrion`, the index grades it
  against the cohort median, the TIDDIT contig table has a Mito row and the CNVKit tables none (the GC
  mask). **What moves in the snapshot** (re-recorded, second run green): no output name (1,029), 157
  tasks as before, 129 of 154 file hashes, the cohort VCF (101 records: 86 nuclear for 100 at full depth,
  15 on Mito) and 7 of 9 report tables. One thing to know when reading the SV table: 33 of its 45 PASS
  rows are on Mito, 31 of them small TIDDIT calls in the parent only (its mtDNA is at 300x); that is how
  TIDDIT behaves on this contig, on the full-genome pilot too, and is a roadmap row. Both blob accounts
  carry `ottilie/v2` (every pre-built file too, the snpEff databases with the mitochondrial `codonTable`
  line); every profile, launcher and script reads it; **`ottilie/v1` is frozen** for the `v1.1.0` tag and
  the upload scripts refuse to write there. Outputs of `main` are no longer comparable with any baseline
  cut on v1 (`output_comparison.md` §2.10). Validation: contract test recorded and rerun green (536 s,
  537 s), module tests of the reference route, `qc_gate (a)` on both routes.
- **The reference guide starts from one GenBank file (2026-11-11).** `docs/usage/prepare_reference.md` now
  opens with `--genbank`: the file-name rule (lowercase `.gb`, `.gbk`, `.gbff`, `.genbank`, optionally
  `.gz`; the name without it is the database name unless `--snpeff_db`), what a good file carries and what
  each qualifier becomes (LOCUS, sequence, `/translation`, `/transl_table`, `/organelle`, `/plasmid`,
  VERSION), the two build tasks and their checks, what `reference/<db>/` holds, the route's known limits
  (no transcript for tRNA and ncRNA genes; the file's own gene models), and how to regenerate the reports
  of a GenBank-route output with `generate_mutation_report.nf` (FASTA and GFF3 from `reference/<db>/`, the
  `.fai` from `samtools faidx`; verified on a run of the test set: the same 11 cohort tables and 11 report
  tables as the run's own). The FASTA + snpEff cache + GFF3 route and its two preparation scripts moved to
  an appendix. The launcher's usage header gained the `--skip_tools baserecalibrator` it needs to find the
  CRAMs. `docs/usage/preflight_checks.md` lists the five reference rows of the input-checks table; README
  points at the guide.
- **The launch form asks for the reference as one GenBank file (2026-11-11).** `genbank` is the first and
  only visible field of *Reference genome options*; `fasta`, `snpeff_cache`, `snpeff_db` and `report_gff3`
  are hidden (still settable and validated; the form of the tag `v1.1.0` shows them as the visible route).
  The extension must be lowercase, `.gb`, `.gbk`, `.gbff` or `.genbank`, optionally `.gz`: any other name,
  `x.GB` included, stops at parameter validation, before any task (it would otherwise have run with `x.GB`
  as the database name). The pattern is also the form's file-browser filter, which now offers only these
  files. An account-prefixed `az://<account>.<container>/…` value in `genbank` stops with the same readable
  message as in the other path fields. The parameter's text no longer calls it breseq's reference only.
  Tests: a `.GB` case in `tests/genbank_route.nf.test`.
- **The mutation report's SNV / InDel table opens on every PASS site and describes each one as ALEdb does
  (2026-11-10).** User feedback: the index should give the whole overview, not only the sites that differ between
  samples. The table now opens on *All PASS sites* (the strain background every sample shares included); *Differ
  between samples* and *Protein-changing* remain as filters, and the rows still sort differing first. The 1,000-row
  cap is gone: every PASS row is in the page (measured once, 2026-11-10, with a throwaway script that was not kept: the
  4-sample pilot's prepared cohort VCF with its records repeated 75 times, 29,925 PASS rows, gives a 23.6 MB page whose
  table is up 1.8 s after load in headless Chromium and switches view in 0.45 s).
  Three columns replace *Ref › Alt*, *Effect* and *Protein*: **Type** (SNP / INS / DEL / SUB) and **Change**
  (`C→T`, `+A`, `Δ12 bp`, `2 bp→AC`), both from the bases that change once the bases REF and ALT share are dropped,
  and **Details**, SnpEff's effect with the protein change or, where there is none, the coding-sequence change
  (HGVS c., new in the page rows). The alleles and the three SnpEff fields stay in the *CSV, rows shown* export as
  their own columns. `data/snv_indel_sites.csv` is unchanged, and so is the no-reads rule. Renderer and template
  only (`docs/igvreports/generate_index.py`, `docs/igvreports/templates/index.html.j2`).
- **An index too large for Seqera's preview points to the folder download (2026-11-11).** With no row cap the
  index can pass the 10 MB below which Platform's *Outputs* tab previews a file. Inferred from the two renders of the
  entry above (pilot, 399 PASS rows: 0.96 MB; 29,925 rows: 23.6 MB): about 770 bytes per PASS row at 4 samples with
  SnpEff, so about 12,000 PASS rows at 10 MB; not measured for more samples, where each row is larger. No row is cut
  (shared sites matter as much as differing ones). Instead the tab's entry 1 label now ends "(no preview? download the
  mutation_reports folder in Data Explorer)" (`tower.yml`), and the README says how: *Download current directory*,
  folder structure kept in Chrome and Edge only. Labels and docs only.
- **The index's *Protein-changing* filter no longer depends on *Differ between samples* (2026-11-12).** It keeps
  every PASS site of HIGH or MODERATE impact, the ones every sample shares included (user decision: bench scientists
  read the shared mutations as much as the differing ones); before, it kept only those that also differ. The
  button's count and the section's lead sentence follow (`counts.snv_coding` now counts all PASS rows). Rows still
  sort differing first, so the differing protein-changing sites stay on top. On the 4-sample pilot output of
  2026-09-09 the view goes from 46 rows to 114 (measured on a preview render with the committed renderer; with one
  sample nothing changes). A filter that matches nothing now reads "No sites match this filter"; "No PASS sites" is
  left for a run without any. `data/snv_indel_sites.csv` is unchanged.
- **The cohort tables follow the reference's contig order; the dashboard's multi-copy rule reads the contig
  manifest (2026-11-09).** `sv_cohort_matrix_union{,_pass}.csv` and `contig_copy_number.csv` are written in the
  `.fai` order (the FASTA's, the GenBank's record order on the `--genbank` route; both scripts take `--fai`),
  where they sorted by a hard-coded roman-numeral list that put any other contig name in one bucket. The index's
  *Whole chromosomes* table grades a contig against the cohort median of its fold change, instead of against 1,
  when the reference's contig manifest types it as an organelle (mitochondrion) or a plasmid, which a `--genbank`
  reference states in its qualifiers; the `Mito` / `chrM` / `MT` name list is gone. A reference given as FASTA
  has no manifest, so there every contig, the mitochondrion included, is now graded against 1 (decision 2026-11-09;
  on the 4-sample pilot the Mito column therefore reports an amplification in the parent and a loss in one
  evolved clone, values the table always showed). The legend and the Methods section say which rule applied
  (2026-11-10, found in review: a GenBank reference with chromosomes only was described as a FASTA reference, and
  two or more multi-copy contigs showed stray markup in the Methods sentence; wording only, no cell changed).
  Tests: `tests/build_sv_matrix.nf.test`, `tests/build_contig_cn.nf.test` (fixtures `tests/fixtures/contig_order/`,
  an order that is neither alphabetical nor roman); the e2e snapshot is unchanged (the test set's order equals the
  old list and has no Mito). Template contract: `docs/igvreports/templates/README.md`.
- **A lab-made GenBank is a first-class input: no warning for a missing versioned accession (2026-11-10).**
  The *GenBank contig identifiers* row of the input-checks table read WARN, with a console line, for every
  record whose VERSION is missing or equal to its LOCUS. That is what SnapGene, Benchling and Prokka write, so
  the row is now OK and names those records in a note (a database registration matches them by sequence md5
  from `reference/<db>/contig_manifest.csv`); nothing is printed on the console. The ERROR cases are
  unchanged (duplicate or colliding LOCUS names, reserved characters, a record without sequence). The release
  test GenBank is such a file, so a `--genbank` run of the test set now prints no `[yAMP preflight]` line.
  Tests: `tests/genbank_reference.nf.test` (the draft and the synthetic two-record file), `tests/genbank_route.nf.test`.
- **The contract test and the ottilie test profiles take the reference as one GenBank (2026-11-11).**
  `ottilie_test`, `ottilie_test_ci` and `ottilie_test_az` give `genbank` (the 4-chromosome test GenBank; the
  database is named `S288C_R64_test` after it) where they gave `fasta`, `snpeff_cache` and `report_gff3`;
  `conf/test/ottilie_common.config` no longer sets `snpeff_db`, and `ottilie_pilot_az`, which stays on the
  pre-built full-genome files, sets it itself. Both blob accounts already held the GenBank under
  `ottilie/v1`, identical to the local file, so no test data moved. `bin/test_ottilie_blob.sh` lost its
  pre-launch step: the pre-built snpEff cache was the one input that could not stream from an https URL, and
  the profile no longer uses it, so `-profile ottilie_test_ci` now starts from any machine or platform with
  no file of ours staged first. The Launchpad parameters box in the repo
  (`deploy/azure/seqera-sp/launchpad_params_ottilie_test_az.yml`) is regenerated with `genbank`; the entry on
  Platform must be updated in the same step as the push (`14_register_pipeline.sh --update`), because a box
  that still names `fasta` next to the profile's `genbank` stops at start-up; the script's post-registration
  check now asks for exactly one reference route in the box.
  **What moved in the contract-test snapshot**, against a run of the previous commit: 14 output names added
  (12 under `reference/S288C_R64_test/`, plus `reports/preflight/preflight_genbank_mqc.tsv` and
  `snpeff_build_mqc.tsv`), none removed; 157 tasks for 155; two entries added to the versions manifest; 10 new
  content hashes (8 under `reference/`, where the build log is name-only because it prints its work directory,
  and the 2 new input-checks tables); 20 changed hashes, all annotation or input checks: 11 files
  (`snv_indel_sites.csv`, 12 of 100 rows; eight snpEff `genes.txt`; `preflight_reference_mqc.tsv` and the
  MultiQC input-checks table), the cohort VCF's record hash, and eight of nine report tables (gene,
  transcript, effect and HGVS columns only). The transcript id is a RefSeq accession on every record; the
  first annotation names another gene or effect at 12 of 100 sites, NCBI's gene models against Ensembl's
  (`docs/dev-practices/genbank_noncoding_models.md`). Unchanged: the 100 sites with FILTER and genotypes, the
  four truth SNVs' gene, effect and protein change (RPO21 p.Thr1608Thr, TRR1 p.Cys305Phe, ROG1 p.Ser202Leu,
  YRR1 p.Thr711Asn), every CN and SV cohort table. Dated row: `docs/dev-practices/output_comparison.md` §2.10.
  **The pre-built route stays tested:** `tests/qc_gate_prebuilt_params.yml` runs the gate, or a full run, on
  the pre-built files in `data/ottilie/`; `tests/report_gff3_optional.nf.test` builds its DAG with and without
  a gene track; the last case of `tests/snpeff_codon_table.nf.test` and of `tests/preflight_reference.nf.test`
  hand the builder's database, FASTA and GFF3 to the annotation module and the reference preflight the way
  pre-built files are. New case in `tests/genbank_route.nf.test`: a QC-only run without snpEff in `--tools`
  still builds, gates and publishes the database.

### Fixed

- **Pre-built reference: two FASTA contigs that snpEff reads as one now stop the run (2026-11-12).** snpEff
  looks a contig up by a simplified name (a leading `chr` and leading zeros do not count), so `chr1` and `1`
  are one chromosome to it. The *snpEff cache vs FASTA contig names* check counted such a pair as one contig
  and said OK; variants on both would then be annotated with the same chromosome's gene models. Now an ERROR
  naming both. The GenBank route already stopped on this in its extract task. Rare (a stitched in-house
  FASTA); no shipped reference is affected, and no output of a passing run changes.

- **GenBank reference: an empty `VERSION` line is filled in place (2026-11-12).** The extract task gives
  snpEff a copy of the file with every record's VERSION set to its LOCUS name. A VERSION line with nothing
  after the keyword (Prokka writes one; an editor that trims line ends leaves it bare) was not recognised, so
  the copy got a second VERSION line and kept the empty one. No contig was misnamed by it in the measurement;
  the copy now has one VERSION line per record. Found with four mock GenBank files in the shapes users bring
  (two NCBI nuclear records in one file, the same as a lab draft, a Prokka-style bacterial draft with a
  plasmid, SnapGene and Benchling exports), now cases of `tests/genbank_reference.nf.test` (12) and
  `tests/snpeff_build.nf.test` (7). What else they showed, none of it changed: genetic code 11 is not verified
  by snpEff's protein check, a feature with only a `/label` is named by position, an editor export without
  `/plasmid` is typed `other` (`docs/dev-practices/genbank_reference_input.md` §7; the user page says how to
  avoid the last two).

- **Interval chunk names cut at the first dot (2026-11-09).** `conf/modules/mpileup.config`,
  `conf/modules/prepare_recalibration.config` and `bam_variant_calling_sentieon_dnascope` named a
  per-interval output after `intervals.simpleName`, which cuts a dotted contig name (`NC_001224.1`) at the
  first dot, so two interval chunks of one contig could collide under a user BED; now `baseName`, as every
  other caller's config already read. Inert on the test set (no dotted name, whole-contig intervals).

- **Local test runs: a task that needed the scheduler's whole budget could be stranded (2026-11-09).**
  A contract-test run stopped after 136 completed tasks with four `SNPEFF_SNPEFF` tasks queued and
  nothing running. Replaying the run's log shows the local scheduler never reserved more than 3 of its
  4 CPUs after 19:15:23.900, while each queued task asked for 4 (and 14 GB of a 15.6 GB budget); the
  cause inside Nextflow is inferred, not measured. `tests/ottilie_nftest_resources.config`, the resource
  file of every nf-test, of `tests/qc_gate.sh` and of `tests/nf_coverage.sh`, now sets a CPU budget of
  twice the per-task cap (`executor { cpus = 8 }`) and trims memory requests to measured peaks (labels
  4 / 4 / 4 / 6 GB; `GATK4_MARKDUPLICATES` 8 GB, `BWAMEM1_MEM` 6 GB, `CNVKIT_BATCH`, `MULTIQC` and
  `GATK4_CREATESEQUENCEDICTIONARY` 4 GB),
  so no task needs all of either. `task.cpus` is unchanged, and so is the contract-test snapshot. The
  same for local runs: `conf/azured4as.config` (`executor.cpus` 4 → 8; `CNVKIT_BATCH` 14 → 4 GB, `MULTIQC` and
  `GATK4_CREATESEQUENCEDICTIONARY` 12 → 4 GB, `GATK4_GENOMICSDBIMPORT|GATK4_GENOTYPEGVCFS` 12 → 6 GB,
  the requests that needed most of its 14 GB pool) and the `conf/mymachine.config` template (`executor { cpus = <twice the
  clamp> }` as a third number to edit; README and `new_machine_setup.md` follow). No pipeline default
  or cloud setting moves. Evidence (replay script, event and
  request tables, output): `docs/dev-practices/local_scheduler_stall_2026-11-09/`; the rule and how to
  diagnose it: `docs/usage/nextflow_local_executor_deadlock.md` → *Second occurrence*; the corrected
  claim that a clamp-only setup avoids the deadlock: `docs/dev-practices/compute_resources.md`.

## v1.1.0 (2026-11-09): everything since v1.0.0, reference still given as pre-built files

The state of `main` before the one-GenBank reference route is wired into a run. The reference is
given as pre-built files (`fasta`, `snpeff_cache`, `snpeff_db`, `report_gff3`); the GenBank builder
tasks are in the tree and module-tested, and no run calls them. `manifest.version` moves from
`1.0.0` to `1.1.0`, so the pipeline line of `versions.yml` and of the MultiQC software table reads
`nnf-bright-biofoundry/ALE_Yeast: v1.1.0` (one line of the contract-test snapshot). The report
container stays `ale-reports:1.0.0`: its Dockerfile has not changed since v1.0.0, and the image
version is independent of the pipeline version (`docs/dev-practices/release_process.md`).

### Repository

- **Repository transferred to `nnf-bright-biofoundry/ALE_Yeast` (2026-10-23)**, from
  `Aletechdev/ALE_Yeast`. `manifest.name` and `manifest.homePage` follow the handle (the project rule:
  `nextflow run <name>` resolves against GitHub, and Seqera shows one name per pipeline only when the two
  agree), so the pipeline line of `versions.yml` reads `nnf-bright-biofoundry/ALE_Yeast: v1.0.0` and the
  MultiQC Workflow Summary section is keyed `nnf-bright-biofoundry-ALE_Yeast-summary` (re-keyed in
  `assets/multiqc_config.yml` and the e2e test). The README and new-machine clone commands, the launch
  form's image URLs, the Launchpad registration script and the Launchpad entry itself point at the new
  handle. GitHub redirects the old URL, so existing clones keep working; `git remote set-url origin
  git@github.com:nnf-bright-biofoundry/ALE_Yeast.git` is still the right move. Dated records (RUNBOOK
  entries, baseline comparisons, the sarek 3.5.1 benchmark rows) keep the handle that was current when
  they were written. The ghcr mirror of the report image is named after the repo owner by the CI
  workflow: a manual build on 2026-10-26 created `ghcr.io/nnf-bright-biofoundry/ale-reports` on first
  push with the repo's built-in token, no package set-up needed; the `1.0.0` mirror and the Docker Hub
  image the pipeline pins are unaffected. The Seqera workspace holds no GitHub credential since
  2026-10-26: the public repo clones anonymously (verified by a Platform run), and the expiry hook no
  longer tracks a token (`deploy/azure/seqera-sp/RUNBOOK.md`, *GitHub PAT*).

- **Git history rewritten (2026-08-31)** with `git filter-repo` to purge private experiment data
  before open-sourcing. Every commit SHA changed; SHAs recorded before this date refer to the
  pre-rewrite history. Purge list + full old→new commit map:
  `docs/dev-practices/history_rewrite_2026-08.md`.

### Added

- **GenBank reference route, steps 1 and 2, landed unwired** (2026-11-02; design
  `docs/dev-practices/genbank_reference_input.md` §5). `GENBANK_REFERENCE` (`bin/genbank_to_reference.py`,
  BioPython 1.81 container) derives from one GenBank, gzipped or not: the FASTA and the report GFF3 with
  the LOCUS names in record order (gene > mRNA > exon/CDS with `Parent` links and phase); the contig
  manifest (LOCUS, VERSION, length, sequence md5, type from `/organelle` and `/plasmid`, chromosome,
  transl_table, order, plus the file's sha256); the per-genome `snpEff.config` with one `codonTable` line
  per contig whose `/transl_table` is not 1; the copy snpEff builds from, with every VERSION set to the
  LOCUS name (inserted when the file has none); the names snpEff will store; and two rows of the input-
  checks table. Identifiers: OK when every record has a versioned accession, WARN without one, ERROR on a
  duplicate LOCUS, a reserved character, a record without sequence, or two names snpEff would merge.
  Genetic code: OK, WARN for an organelle contig whose CDS state no table (standard assumed, run
  proceeds), ERROR on mixed tables on one contig or a table snpEff 5.1 has no name for. `SNPEFF_BUILD`
  (nf-core module shape, `bin/snpeff_build_gates.sh`) runs `snpEff build -genbank` on snpEff's bundled
  config plus those lines, skips the protein check only when the file has no `/translation` (snpEff fails
  a build on `OK: 0`), and stops the run with exit 65 unless the check reports `Errors: 0` and the stored
  contig names equal the expected list; the GenBank copy leaves the cache after the build. Three facts
  measured on the way, all in the design note: snpEff stores chromosome names simplified (a leading
  chr/chromo/chromosome and leading zeros stripped, `chrB` becomes `B`) and simplifies a VCF's CHROM the
  same way, so every output keeps the LOCUS name; a record without any feature is dropped from the
  database; NCBI states no `/transl_table` on nuclear CDS (the INSDC default), so absence is the standard
  code and only an organelle without a table warns. Full S288C GenBank in both namings: 6021 CDS verified,
  0 errors, 4 s extract, 20 s build. Tests `tests/genbank_reference.nf.test` (7 cases) and
  `tests/snpeff_build.nf.test` (5 cases, the extract task in each setup, a negative control without the
  codon-table line reading `Errors: 19`); fixtures under `tests/fixtures/genbank/` with a committed
  generator. `conf/modules/genbank_reference.config` is included from `nextflow.config` and inert until the
  `--genbank` wiring, the next step; no run changes.
- **The soft-filter step has a dedicated test on real data** (2026-10-19;
  `tests/variantfiltration_fallback.nf.test`, `nextflow_process`, real GATK, 2 cases, ~35 s). The module
  is stock nf-core; what is ours is the JEXL in `conf/modules/joint_germline.config`, whose failure
  mode is silent (the unquoted `TYPE == SNP` matches nothing and leaves a well-formed VCF), and the e2e
  cannot see a VCF's FILTER column. The test feeds the real unfiltered joint VCF of the 2-sample set
  (new fixture `tests/fixtures/joint_germline_unfiltered.vcf.gz`, 100 records, 61 SNPs / 39 indels) and
  the test set's reference to the module and pins the exact FILTER string of every record (83 PASS,
  14 `MQ_filter`, 2 `SOR_FS_filter`, 1 `MQ_filter;QD_filter`, re-derived from the INFO fields and equal
  to GATK's output of that run), the record count and order, the FS gate on the six SNPs with
  SOR > 3.0 and FS = 0, that no SNP-only tag lands on an indel and vice versa, every `##FILTER`
  Description, the `ext.prefix` name and the GATK version. A negative control (a config next to the
  test) runs the unquoted spelling and asserts what GATK does with it: no type-gated tag, the universal
  `QD_filter` still on one record, a per-record WARN only in the task log. Found on the way: in
  `nextflow_process` isolation the module runs under its own name, so the bare
  `withName: 'VARIANTFILTRATION_FALLBACK'` missed and read exactly like the regression; the selector is
  now `'VARIANTFILTRATION_FALLBACK|GATK4_VARIANTFILTRATION'` (pipeline behaviour unchanged, e2e snapshot
  unchanged). Also: the quoted `TYPE == 'SNP'` resolves on GATK 4.5.0.0, and the 2026-08-31 fixture
  `joint_soft_filtered.vcf.gz` is from a different run than the current `output_ottilie_test/` VCF
  (same count, seven different sites). The commit gate maps the module directory and the config to the
  test (a path may now cite several tests). `testing_best_practices.md` §11 layer 2 item 1.
- **The joint-calling output selection has a dedicated test** (2026-10-16;
  `tests/joint_calling_output_selection.nf.test`, stub mode, 86 s). Three cases drive
  `BAM_JOINT_CALLING_GERMLINE_GATK` as a unit through the three-tier choice
  `recal_vcf ?: fallback_vcf ?: joint_vcf`: no known-variant resources (the ALE route) emits the
  soft-filtered VCF; stub resources launch the four VQSR steps and the recalibrated VCF wins; the
  fallback switched off by `ext.when` (a config next to the test) leaves `genotype_vcf` empty, which the
  case asserts as the current behaviour, intended assertion in its comment. Each case also pins which
  processes launched. Zero-byte placeholders under `tests/fixtures/stub_cram/` (four added). The
  VQSR-wins tier had never run in this fork. GenomicsDBImport and GenotypeGVCFs still run only in the
  e2e. The commit gate maps the subworkflow and `conf/modules/joint_germline.config` to the test.
  Found on the way: the selector trap again (`'.*:BAM_JOINT_…'` never matches in unit isolation, the
  process name there has nothing before it; the no-leading-colon form resolves in both contexts) and
  the join defect (fixed 2026-10-19, under *Fixed*). `testing_best_practices.md` §11 layer 3.
- **Coverage re-measured after it** (2026-10-16, `84e8274`, same versions as 2026-10-13): branch coverage
  of fork code 514 → 516 of 916; the two output-selection lines 2/4 → 3/4 (the ceiling until the join
  is fixed); closures and fully covered decision lines unchanged. Found on the way: with a third `-c`
  config the report maps a short config's class to the wrong file (line denominators only; recorded
  as a limit, fix pending). `nextflow_code_coverage.md` → *Results (2026-10-16)*.
- **SNV / InDel events table: every PASS site is in the page** (2026-10-07; `docs/igvreports/generate_index.py`,
  `docs/igvreports/templates/index.html.j2`). A third view, *All PASS sites*, lists the strain background every sample
  shares and the carried sites with no sample to compare against; the default views (*Protein-changing*, *All differing*)
  and every count are unchanged (test set: 5 / 24 / 83; pilot: 46 / 201 / 399). Rows ship differing first, so the
  1,000-row cut never drops a differing site for a shared one. Found on the way, with read-level evidence: a carried PASS
  site where every other sample has *no reads* is HaplotypeCaller recording a genome-to-cassette junction it assembled in
  one sample only (zero-depth reference block in the others, 30 to 200 soft-clipped reads overlapping); on the test strain
  these are the PDR15, VMR1, HIS3 and CAN1 junctions, so the differing rule rightly leaves them out and the Methods say so.
  Without SnpEff the toggle reads *Differ between samples* / *All PASS sites*. CSV unchanged; `index.html` is name-only in
  the snapshot.
- **Mutation report index redesigned** (2026-10-06; `docs/igvreports/templates/index.html.j2` from the design
  handoff, `docs/igvreports/generate_index.py`, `modules/local/generate_index/main.nf`; contract in
  `docs/igvreports/templates/README.md`). Light document style, sticky section nav, a ruled Summary table instead of
  cards, provenance block in the header (commit, Nextflow and Seqera ids, session, output path with a Copy button, the
  report bundle's folder when it differs). Samples table with a QC status column graded by ten new hidden parameters
  `report_qc_*` (median coverage, breadth at ≥ 20× from MultiQC general stats, mapped %, duplicates %, a relative
  check at 0.33 of the cohort median coverage, the amber depth of the events table); a failed sample is named in the
  Summary. SNV / InDel: one Locus column, VAF cells with depth, a per-sample panel on click with a link into that
  sample's IGV report at the locus, an *IGV, all samples* button, the row cap raised from 300 to 1,000 with the full
  counts printed and a notice when cut, the three wordings kept (annotated, without SnpEff, one sample). SV: Type /
  Location / Length layout, a *Differ between samples* toggle. Copy number: the three tabs replaced by a Whole
  chromosomes table (samples as rows, TIDDIT / CNVKit source toggle, Mito coloured against the cohort median) and a
  Changed windows table with per-sample strips, chromosome chips and a hide-shared toggle; *All bins CSV* download.
  Methods: the eight previous sections after a generated QC-thresholds entry. Presentation mode (`?present`, key P).
  Dark mode and Google Fonts are gone; the page stays offline. Validated by the e2e contract test (snapshot unchanged:
  `index.html` is name-only, `data/snv_indel_sites.csv` identical) and headless Chromium on the 2-sample, pilot and a
  synthetic 60-sample render.
- **Commit gate: report assets count as output-changing paths** (2026-10-06; `bin/check_snapshot_staged.sh`). Every
  `${projectDir}` path a `report_*` param names in `nextflow.config` (the index renderer, its templates, the
  igv-reports templates and filter config under `docs/igvreports/`) now demands the e2e trailer like a `bin/` task
  script; a template-only commit used to pass with no trailer.
- **Mutation report index: readable at a glance, plus an SNV / InDel events table** (2026-09-30;
  `docs/igvreports/templates/index.html.j2`, `docs/igvreports/generate_index.py`). Header with a
  version chip (`--pipeline-version`, the manifest version), four tool chips and jump links; summary
  cards with a note line instead of threshold-laden labels (the QC card is gone, MultiQC is a header
  link; the "CN windows" card now counts windows that cross the threshold; the complete-output folder
  line moved from the header to below the cards); two-line notes above the tables; the three
  copy-number tables as tabs under one fold-change / log2 toggle; short headings.
  New **SNV / InDel events** section: PASS sites where at least one sample carries the variant and at
  least one is called reference (no parent label needed; a sample with no reads at the site is
  neither), protein-changing (SnpEff HIGH / MODERATE) view by default, all differing sites one click
  away, per-sample VAF cells as whole percent with genotype, allele counts and depth on hover or on
  click / tap (*no reads* where the site had no coverage), a ‡ on multi-allelic rows, header filters,
  capped at 300 rows; without SnpEff the gene columns are absent and every differing site is listed;
  with one sample every carried PASS site.
  The *SNV / InDel sites* card jumps to it; the section links the all-samples IGV report. Downloads:
  *CSV · all sites* (new bundle file `mutation_reports/data/snv_indel_sites.csv` — every joint-call
  row with FILTER, the multi-allelic site's alleles, SnpEff gene / effect / impact / HGVS, a
  `differs_between_samples` flag and per-sample GT / AD / DP / VAF), *VCF · all sites* (the cohort
  VCF under `vcf/haplotypecaller/`) and
  *CSV · rows shown* (the table as filtered). Stale Methodology text fixed: the SNP strand-bias
  filter reads `SOR_FS_filter` with its FS gate, the hard filter is described as opt-in, the VCF
  preparation source points at the pipeline's `PREPARE_VCF`. The report container has no bcftools,
  so the prepared cohort VCF is now read in pure Python (the old count helper silently returned
  nothing in every pipeline run). Tabulator 6.3 stalls the page on `maxHeight`, so tables use fixed
  or natural heights only.
- **Seqera Outputs tab: downloads as their own entries** (`tower.yml` 2b / 2c / 3b / 4b). The
  Platform previews a report in an iframe sandboxed without `allow-downloads`, so a page link in the
  index opens but a CSV / VCF link does nothing (the content host serves every file under the bundle
  once the preview's cookie is set — verified with curl; the same cookie refuses `../multiqc/`).
  The index detects the frame, says so beside each download row (right-click → *Open link in new
  tab* works: a browser-opened tab is not sandboxed) and hides the browser-generated export. Runbook
  entry 2026-09-30.
- **Mutation report index names the run that produced it** (2026-10-01). A *Run* line under the
  complete-output folder: run name, start time (UTC), pipeline commit (linked to GitHub; absent on a
  run from a local directory), Nextflow version, session id and — on a run launched by Seqera
  Platform — the Seqera run id, read from the `TOWER_WORKFLOW_ID` variable Platform sets on the head
  job. New optional, hidden parameter **`seqera_workspace_url`**: the workspace's browser URL
  (`https://cloud.seqera.io/orgs/<organisation>/workspaces/<workspace>`); with it the run id links
  `<url>/watch/<run id>`, without it the id is plain text. A run cannot learn that address itself
  (the names are not in its environment; Platform hands the watch URL to the Tower plugin, which
  keeps it private — RUNBOOK 2026-10-01), so it is set once per deployment: in the Launchpad entry's
  parameters or a config file. The `ottilie_test_az` / `ottilie_pilot_az` profiles set it for the
  project workspace. The run metadata is part of `GENERATE_INDEX`'s task hash, so a resumed run
  re-renders the index under its own name.
- **Mutation report index needs no network** (2026-10-01). Tabulator 6.3.0 (MIT) is vendored under
  `docs/igvreports/templates/vendor/tabulator-6.3.0/` (the pristine `dist/` files of
  `tabulator-tables@6.3.0` from unpkg, plus its `LICENSE`) and `generate_index.py` inlines the script
  and stylesheet into `index.html`, which grows from ~110 KB to ~580 KB on the test set. Before, a
  page opened without internet showed its text and no table at all. A templates folder without the
  vendor directory still renders, linking the CDN copy as before. **Only the index**: the
  all-samples report and the per-sample IGV pages still load Tabulator and igv.js from their CDNs.

- **Three MultiQC reports, the early two while the run continues** (`docs/usage/qc_first_run.md` →
  *The three MultiQC reports*). `multiqc/yAMP-read-QC_multiqc_report.html` (input checks, FastQC raw
  and after preprocessing, fastp) is published as soon as read QC ends, and
  `multiqc/yAMP-alignment-QC_multiqc_report.html` (+ duplicate metrics, samtools stats, mosdepth) as
  soon as every sample is aligned. The complete report is titled *yAMP complete-QC* but keeps its
  file names (`multiqc_report.html`, `multiqc_data/`). On Seqera Platform the Outputs tab lists each
  early report within about a minute of publication, while the run is still calling (entries *6a*,
  *6b*; measured on run `5CiOiON5oJuETn`: the tab fills during the run). The read-QC report replaces
  the QC-only run's *yAMP QC-only run* report — a QC-only run now writes the same read-QC report as
  any other run (`yAMP-QC-only-run_multiqc_report.html` is no longer written), and the follow-up run
  rewrites it. `multiqc_title` is now the prefix of all three titles. The two early reports request
  1 CPU / 6 GB (MultiQC is single-threaded; a 4-CPU request would wait for a whole free slot while the
  callers run); the complete one keeps upstream's 4 CPUs / 12 GB.
- **Input checks in every MultiQC report** — the *yAMP input checks* table (first section) lists
  every start-up check with its verdict: samplesheet (experiment ids, files listed once, ploidy and
  clonal flag per experiment), parameters (Tier-1 recipe, `--qc_only`) and the reference check's row
  (formerly the *yAMP preflight: reference* table). OK rows included, so the log is no longer needed
  to see what was checked; also written to `reports/preflight/preflight_samplesheet_params_mqc.tsv`.

- **QC-first run — `--qc_only`** (user page `docs/usage/qc_first_run.md`). A launch with the flag
  stops after read QC — preflight checks, FastQC on the raw reads, fastp, FastQC on the fastp output,
  MultiQC, plus reference preparation — exits 0 and prints where the report is and the exact
  follow-up command: the same command without the flag plus `-resume <session id>`, which continues
  from alignment with every read-QC task cached (on Seqera Platform: *Resume* with `qc_only`
  cleared). The QC-only MultiQC report is titled *yAMP QC-only run*, so it lands as
  `multiqc/yAMP-QC-only-run_multiqc_report.html` next to the final report (a user `multiqc_title`
  names both runs' reports the same, so the final one then replaces it). Refused at start-up
  (`[yAMP preflight]` errors): `--step` other than `mapping`, `multiqc` skipped, `cleanup = true`.
  breseq is not run in a QC-only run. Mechanism: one starvation gate before alignment in
  `workflows/sarek/main.nf` (the alignment input is emptied; everything downstream never gets a task,
  so the DAG is unchanged and the resume is exact). Guarded by `tests/qc_gate.sh` — part (a), minutes:
  the QC-only run of the test set executes exactly the allow-listed processes (17 tasks, 14
  processes; 18 / 15 since the reference preflight task below); part (b), one e2e: the resumed run caches every run-1 task, matches a one-shot run's
  task list and produces identical deliverables (`tests/qc_gate_compare.py`; measured 2026-09-24
  against the e2e output: 16/152 tasks cached, 526 file names equal, 143 files md5-identical, 42/42
  VCFs record-identical). The commit gate now
  requires `Gate test: qc_gate (a) green` for changes under `workflows/` or `subworkflows/`. Default
  path unchanged (e2e snapshot unchanged). Launch-form group *QC-first run*; `tests/preflight.nf.test`
  gains three cases (8 in total). **Verified on Seqera Platform 2026-09-28** (runs `5m9NorL3JmkHFq` →
  `464Scp5QNoznbD`, `deploy/azure/seqera-sp/RUNBOOK.md`): run 1 18 tasks / 15 processes; the Resume
  17/153 cached with deliverables identical to the local e2e of the same commit. Scripted:
  `deploy/azure/seqera-sp/15_launch_run.sh` (launch, or `--resume` = Platform's Resume, with `--set`
  overrides on the committed params box), `16_watch_run.sh` (status until the run ends; UNKNOWN is a
  grace period, not an outcome) and `17_download_outdir.sh` (outdir download with the pipeline's SP).
  `tower.yml` lists the QC-only MultiQC report on the Outputs tab (`702a4c0`).

- **Coverage of the Nextflow code by the test suite** (dev tooling, 2026-10-02; a measurement, not a
  gate). `tests/nf_coverage.sh` attaches a JaCoCo agent to the Nextflow head JVM and reports, for our
  `.nf` and `.config` files, the lines executed, the data-driven closures entered and the conditions
  seen every way, for all code and for fork lines only. Method, the first measurement, the fork code
  that no test executes and the limits: `docs/dev-practices/nextflow_code_coverage.md`.

- **Commit gate: doc-drift check, snapshot name-delta rule, derived task scripts; `commit-review`
  skill** (dev tooling, 2026-09-28). `bin/check_doc_drift.sh` runs on every commit and blocks when a
  doc that copies the tree disagrees with it: the three ADDED inventories in `SAREK_MODIFICATIONS.md`
  (now one-row-per-path tables; the module list had been stale since the SURVIVOR retirement), the
  gate's unit-test map (every process / workflow test must be mapped — `manta_experiment_grouping`
  was not) and the docs index. The gate also demands a dated `output_comparison.md` §2.10 row (or a
  `Baseline diff:` trailer) when the staged e2e snapshot adds or removes output names, and derives
  "task script" from what `modules/**/main.nf` calls instead of `bin/*.py`, which had let the first
  `.sh` task script through with no trailer. `.claude/skills/commit-review/SKILL.md` is the judgement
  half: the docs a commit must move, derived from what is staged. `testing_best_practices.md` §12.

- **Reference preflight task** (`PREFLIGHT_REFERENCE`; `docs/usage/preflight_checks.md` → *Reference
  files*). The first task of every run — at every `--step`, and in a QC-only run — reads the reference
  files themselves (so cloud paths are staged) and checks that the `--report_gff3` contig names are the
  FASTA's: error when no name is shared (the mutation report's gene track would be empty and nothing
  else would complain; Ensembl `I` against SGD/NCBI `chrI` is the typical case). GFF3 contigs the
  FASTA lacks are noted in the OK row, not warned about — the release test set is a chromosome
  subset of a fully annotated genome (decision 2026-09-28; a partial naming mismatch such as `Mito`
  vs `chrM` is therefore only visible as that note, to be revisited on a real case). An embedded
  `##FASTA` section is ignored; SKIPPED without a GFF3. Verdicts go to a *yAMP preflight: reference*
  table in MultiQC and to `reports/preflight/preflight_reference_mqc.tsv`; only an ERROR reaches the
  console, with the
  `[yAMP preflight]` prefix. An error terminates the run (exit 65, no retry; own config block
  `conf/modules/preflight.config`). Nothing downstream consumes the task, so no other task hash
  changed. One check by decision; the others (FASTA syntax, user-supplied `.fai`/`.dict`, the SnpEff
  cache) are roadmap rows, to be added as real input errors turn up. Checks in
  `bin/preflight_reference.sh` (gawk container); test `tests/preflight_reference.nf.test` (4 cases on
  hand-made fixtures); on the QC-only allow-list.

- **Preflight checks at start-up** (`[yAMP preflight]`, user page `docs/usage/preflight_checks.md`).
  Before any task runs: hard errors for a samplesheet with no experiment id (a `patient` header —
  including the pipeline-written `csv/*.csv` restart sheets — is parsed as empty by the input
  schema, and the run would silently merge every experiment into one cohort) and for the same
  input file listed in two rows; warnings for every parameter that drifts from the validated
  Tier-1 recipe (callers, joint-calling flags, read-preprocessing settings — `tools` compared as a
  set) and for mixed ploidy or clonal/population flags within an experiment. The ottilie profile
  produces zero lines; `tests/preflight.nf.test` (preview mode, 5 cases) pins that and each check.
  Found while writing the test: **any `--tools` set without an annotator (`snpeff`, `vep`,
  `merge`, `bcfann`) aborts at DAG build** since the 2026-09-09 Tier-2 filter removal (a dangling
  `vcf_with_tbi` reference behind the mutation-report input; surfaces as the misdirected
  "sample-sheet only contains tumor-samples" error) — fixed in the next commit (see *Fixed*).

- **Post-trim FastQC.** FastQC now also runs on the fastp output — the reads that are aligned — so
  trimming results are assessed, not only reported by fastp (`FASTQC_TRIMMED_QC`,
  `subworkflows/local/fastqc_trimmed/`). With `split_fastq > 0` the shards are concatenated per mate
  first (nf-core `cat/fastq`), so both modes give one report per mate per lane under
  `reports/fastqc/<id>/trimmed/` (`<id>_trimmed_{1,2}_fastqc.*`). MultiQC shows two FastQC sections
  — *FastQC (raw)*, fastp, *FastQC (after preprocessing)* — whose General Stats columns share the
  sample rows (`_trimmed` stripped by an `extra_fn_clean_exts` rule; behaviour measured on the pinned
  MultiQC 1.25.1). `--skip_tools fastqc` skips both passes. Nothing downstream consumes the new
  outputs, so no existing task hash changes. Unit test `tests/fastqc_trimmed.nf.test` (unsplit, split
  with an empty shard, single-end lone file); the e2e contract test asserts the MultiQC layout. Closes
  finding F of `docs/dev-practices/fastq_preprocessing_audit.md`; user page
  `docs/usage/read_preprocessing.md` → Post-trim QC.

- **Dashboard header names the complete-output folder.** `mutation_reports/index.html` now prints
  "Complete output: `<outdir>`" (the run's resolved `outdir` — a local absolute path or the `az://`
  URL on a cloud run — plus the report bundle's own folder when `report_outdir` moves it). Motivation:
  in Seqera's *Outputs* tab the index is what people open, and the outdir was hard to find in the
  launch view. Resolved as a string (not `file()`) so a cloud outdir needs no credentials at
  DAG-build time. `GENERATE_INDEX` takes two new `val` inputs; `generate_index.py --outdir /
  --report-dir`.

- **ALE-specific `tower.yml`** (Seqera *Outputs* tab): lists the mutation-report entry points
  (index, cohort report, per-sample IGV reports), the three cohort CSVs and one MultiQC — replacing
  sarek's inherited list of per-sample txt tables and never-produced ASCAT/Control-FREEC/VEP entries.
  Verified on Platform 2026-09-11 (run `5s5ufIqc8nWdNn`); the index's relative links resolve inside
  the tab's preview.

- **Read preprocessing organised as four steps** (schema group "Read preprocessing", user page
  `docs/usage/read_preprocessing.md`): step 0 UMI consensus (hidden) → fastp step 1 adapter trimming
  `trim_adapter` (+ `adapter_sequence`, `adapter_sequence_r2` for kits fastp cannot infer;
  `trim_fastq` kept as a deprecated alias) → step 2 fixed-count clipping (upstream `clip_*`) →
  step 3 quality trimming per read end `trim_quality_3prime` (`tail` | `right`) / `trim_quality_5prime` with shared `trim_quality_mean` (20)
  and `trim_quality_window` (4) — a variable number of bases by quality, Trimmomatic
  `TRAILING`/`SLIDINGWINDOW`/`LEADING` analogues → step 4 read filtering `filter_quality` (on, as
  upstream) with visible thresholds `filter_quality_phred` (15) / `filter_quality_percent` (40) and
  `length_required`. Parameter descriptions carry their step; UMI and split-publish params are hidden.
  The FASTP gate also fires on the quality-trimming params. Recommended ALE recipe
  `--trim_adapter --trim_quality_3prime tail` — **the default since 2026-09-04** (reads are no longer
  aligned as sequenced unless `--trim_adapter false` and `trim_quality_3prime` unset; the Azure
  baseline byte-comparison is invalidated until re-cut). Design + measurements:
  `docs/dev-practices/fastq_preprocessing_audit.md` §2. Module test: `tests/fastp_preprocessing.nf.test`.

- **TIDDIT soft filters for the SV pass view** (`TIDDIT_SV_FILTER`): three Manta-inspired named
  vetoes — `LowSupport` (<6 pairs+splits), `LowQual` (TIDDIT QUAL <40), `HighMQ0` (>40% low-MAPQ
  reads at a breakend) — appended softly to the per-sample SV-merge input. The pass matrix/VCF
  excludes them; the union view keeps every record with its reason; published caller VCFs are
  untouched. Calibrated on the no-SV pilot truth set (56/86 TIDDIT-only pass rows removed, 0
  Manta-corroborated rows affected); thresholds are config (`conf/modules/mutation_report.config`).
  The matrix now also folds TIDDIT's `DUP:INV` (like `DUP:TANDEM`) into `DUP`.
- SVDB SV merge chain: Manta `convertInversion` →
  breakend-pair collapse (both callers) → `svdb --merge` across samples (TIDDIT; and Manta when not
  joint) → `svdb --merge --priority manta,tiddit` across callers, in `union` and `union_pass`
  (input-pre-filtered) views. Cohort VCFs publish at the canonical
  `data/sv_cohort_merged_{union,union_pass}.vcf.gz` names; intermediates under
  `data/sv_merge_inputs/`. Recipe validated in `docs/benchmarking/ottilie_xenobiotic_ale/04_validate/sv_merge_bench/`.
  New local modules `COLLAPSE_SV_PAIRS` and `CHECK_SV_SAMPLE_ORDER` (sample-column guard for
  `--same_order`); nf-core `manta/convertinversion` installed; `svdb/merge` updated (2.8.2 → 2.8.4,
  versions now emitted via topic channels only).
- **`--joint_manta`** — Manta germline calling in joint (multi-sample) mode: one run per patient
  (= ALE `experiment`) over all of its samples, so every sample is genotyped at every candidate SV
  instead of an event with weak evidence being absent from that sample's VCF. Default `false`
  (per-sample runs, unchanged output). Output: `variant_calling/manta/{patient}/{patient}.manta.diploid_sv.vcf.gz`.
  Written in the shape of upstream `--joint_mutect2` (grouping inside the subworkflow, `manta.config`
  untouched) so it can be offered to nf-core/sarek.
- **`--manta_high_sensitivity`** (default `false`) — one switch that turns off Manta's two human-WGS
  repeat heuristics: the depth filters (`--exome`, Manta's only handle for them; not a data-type
  change, `--wes` stays false) and the breakend-hub edge cap (`graphNodeMaxEdgeCount = 0` via
  `assets/manta_high_sensitivity.ini`, passed through the module's `config` input). Applies to every
  Manta run, per-sample or joint. Off, Manta behaves exactly as before. On the 4-sample pilot (joint
  mode) it reports 58 records instead of 31: the engineered-cassette junctions, a shared 343-bp
  delta-LTR insertion and 16 former `MaxDepth` records become PASS; no truth-set change either way.
- **Per-sample split of the joint Manta VCF** (ALE-only, on by default in the ottilie profiles):
  `SPLIT_JOINT_VCF` now also handles Manta — each sample gets back
  `variant_calling/manta/{sample}/{sample}.manta.diploid_sv.vcf.gz` so annotation, IGV reports and
  the SV merge are unchanged, with hom-ref/missing rows dropped (`--min-ac 1:nref`, ploidy-agnostic)
  and Manta's per-sample `FORMAT/FT` promoted to `FILTER` (`MinGQ`), so a weak genotype is not read
  as PASS because the cohort-level record is. Split rules for all callers now live in
  `conf/modules/split_joint_vcf.config`, keyed on `meta.variantcaller`.

### Changed

- **The testing documents have one entry point** (docs only, 2026-10-20; issue #14).
  `docs/dev-practices/testing_and_coverage_overview.md` opens with a *Documents* section (the five
  testing documents in reading order, one line each on what the document answers) and a *Results so
  far* table (the three coverage measurements of 2026-10-13, 2026-10-16 and 2026-10-19 by commit, each
  row linked to its section of `nextflow_code_coverage.md`). In `testing_best_practices.md`, §1–§9 are
  marked as the pre-1.0.0 plan kept for the record and §10–§14 as the rules in force; no heading,
  anchor or section moved. The docs index marks the overview as the place to start.
- **The testing overview reads for a team outside this repository** (docs only, 2026-10-20):
  `testing_and_coverage_overview.md` gains a context paragraph (what the fork is, what "fork code" and
  the other terms mean), the sarek 3.5.1 comparison beside the *Results so far* table, a *Running it*
  block that works from a clean clone (environment, test-data download), and a last section on what of
  the method transfers to another Nextflow pipeline and what is specific to this one.
- **Coverage report: branch coverage is the headline measure; *Conditions seen every way* renamed
  *Fully covered decision lines*** (dev tooling, 2026-10-13; `tests/nf_coverage_report.py`,
  `tests/nf_coverage.sh`, `docs/dev-practices/nextflow_code_coverage.md`). A probe of how JaCoCo counts
  Groovy bytecode (`docs/dev-practices/nextflow_branch_counting.md`, sources and per-line data in
  `nextflow_branch_counting/`) showed two branches per conditional jump: `if (a && b)` is six where
  Java gives four, `if (!a)` four, `x?.y` none, and a `branch` operator's `name: true` default adds
  one branch no run can take (4 of the fork's 920). The numbers are unchanged and are not adjusted;
  the table titles, legends and the doc say what is counted, the doc now reports branch coverage
  (162 / 197 / 384 / 514 of 920 for plan-only, `--qc_only`, e2e, merged; the 2026-10-02 data) next to
  the per-line worklist (80 / 254), and `RUN_INFO.txt` records the Groovy and Java versions from the
  next run on, since the branch denominator moves with the compiler. "Condition" in these docs now
  means the `if` itself, not the measure. Same day: the report excludes the side of a jump on a
  compile-time constant that no run can take (the four `branch { name: true }` catch-alls of
  `mutation_report/main.nf`, lines 176, 304, 409, 470, found in the bytecode); on the 2026-10-02 data
  the merged headline reads 514 / 916 instead of 514 / 920 and the fully covered decision lines 83
  instead of 80 of 254. `tables.txt` lists the excluded branches and the raw totals;
  `--no-constant-filter` restores JaCoCo's raw counts. Measured again the same day on `99aef57`
  (11 runs, all exit 0, 1 952 s): branch coverage 514 / 916 (56.1 %) and fully covered decision lines
  83 / 254, identical to the filtered 2026-10-02 data; fork lines 1 012 / 1 117 after the two files
  that changed in between. The doc's numbers are now that run's.

- **Coverage tooling probed on Nextflow 26.10.0 (strict parser); the script now fails a run that recorded
  config classes only** (dev tooling, 2026-10-14; `tests/nf_coverage.sh`,
  `docs/dev-practices/nextflow_branch_counting/nf26/`, `docs/dev-practices/ale_sarek_upgrade_runbook.md`,
  `docs/dev-practices/nextflow_branch_counting.md`). A strict-syntax companion of the branch-counting probe,
  run on 26.10.0 / Groovy 4.0.33 with 25.10.4 as the control, gives identical per-line branch counts (0 of 7
  rows differ) but shows the method's blind spot: the strict parser names the script classes `Main` and
  `_nf_script_<hash>` instead of `Script_<hash>`, so the agent's `includes` filter records config classes
  only and the run still exits 0. `tests/nf_coverage.sh` now checks every run's data with `jacococli
  execinfo` and fails with the cause when no `Script_*` class is in it (tested on the plan-only run with a
  wrong filter, then restored). The four changes the migration needs (filter, class-to-file map, one `Main`
  per merged report, the `Boolean.TRUE; invokedynamic cast; ifeq` catch-all pattern) and the lint estimate
  (432 errors in 94 files of the pipeline tree, 67 in `main.nf`, 19 in `nextflow.config`) are in the
  upgrade runbook; evidence in `nf26/RESULTS.md`. No pipeline code changed.

- **Samplesheet: `status` and `sex` documented as optional, dropped from the examples** (2026-10-06; `docs/usage/input_samplesheet.md`, `README.md`, `docs/README.md`, `CLAUDE.md`). No code change: nf-schema already fills a missing column from `assets/schema_input.json` (`status` 0, `sex` NA), and a Tier-1 run reads neither, so a sheet without them is the recommended form and is easier to inspect. Verified by parsing a two-sample sheet without either column and building its DAG in preview, identical to the test sheet's. Only `--tools ascat` / `controlfreec` (Tier-2) still need `sex`; the `csv/` restart sheets carry the filled-in values.
- **Launch form: the iGenomes paragraph left the *Reference genome options* section** (2026-10-04).
  Upstream's section help text ("The pipeline config files come bundled with paths to the Illumina
  iGenomes reference index files. …") is now the last paragraph of the help text of the hidden
  `genome` parameter, the one field it is about; the section shows its description and the four
  custom-genome fields only. New overlay key `group_removals` (`conf/schema_overlay.yml`,
  `bin/apply_schema_overlay.py`), the group-level twin of `property_removals`, so the move is
  re-applied when the upstream schema is taken at a sarek upgrade. Schema text only; no parameter,
  default or visibility change (32 visible / 120 hidden). The Azure file-browser warning in the
  *Input/output options* and *Reference genome options* descriptions is now a paragraph of its own.
  The same key drops upstream's help text of *Input/output options* ("Specify input samplesheet,
  step and output folder."), which was printed under a description that already says it
  (2026-10-05); no section with a visible field carries a help text now.

- **Launch form: backticks removed from the line under each field** (2026-10-04). The form prints a
  field's description as plain text (Markdown is rendered in section descriptions only), so code
  spans showed their backticks on 18 of the 32 visible fields. New overlay switch
  `strip_description_backticks` (`conf/schema_overlay.yml`, `bin/apply_schema_overlay.py`) removes
  them from the description of every visible parameter; help texts, section descriptions and hidden
  parameters are unchanged. `docs/usage/params_template.yml` regenerated (it carries the same
  descriptions). Text only. On 2026-10-05 the long dash was taken out of the four form texts that
  carried it (the line under `filter_quality`, the help texts of `tools`, `qc_only` and
  `joint_manta`), and out of the README, the docs index and the `docs/usage/` pages, each sentence
  reworded with a full stop, colon, comma or brackets. `qc_only`: "Requires step = mapping; breseq
  is not run." moved from the line under the field to the help text, which is now four paragraphs
  (what it is for, run 1, run 2, conditions) instead of one; the line under the field now reads
  "Stop before alignment and write a MultiQC report of the reads: fastp (trimming and filtering)
  and FastQC before and after read preprocessing." `qc_only` is now the first
  field of *Main options*, above `tools`, and its own section *QC-first run* is gone (the schema
  group `qc_first_run` is removed; a QC-only run's parameter summary lists `qc_only` under *Main
  options*). The
  sections after it follow the run: *Read preprocessing*, *Alignment*, *Variant Calling*
  (`group_order`; until now *Variant Calling* came before the read-level sections).
  `docs/usage/params_template.yml` follows the form's order. *Read preprocessing* reads shorter:
  the section text went from 86 to 44 words and the lines under its 17 fields from 400 to 251, as
  "Step N · what it does. Default or empty meaning."; the fastp option names and the background a
  line carried are in that field's help text (five help texts gained a sentence). The *Alignment*
  section text went from 55 to 24 words; what `save_mapped` and `save_output_as_bam` do is now
  said in the lines under those two fields.

- **The Launchpad entry opens with `qc_only` ticked** (2026-10-05). A launch from the entry is a
  QC-first run 1 unless the box is unticked. The value sits in the entry's saved parameters
  (`qc_only: true` in `deploy/azure/seqera-sp/launchpad_params_ottilie_test_az.yml`, written by
  `14_register_pipeline.sh`, `ENTRY_QC_ONLY`), not in `nextflow.config` or the schema: the pipeline
  default, the command line, nf-test and every profile are unchanged. `15_launch_run.sh` sends the
  same parameters, so a scripted launch now stops after read QC unless `--set qc_only=false`;
  `--resume` sends `qc_only: false` unless told otherwise. New `14_register_pipeline.sh --update`
  puts the committed parameters into an existing entry in place (`PUT /pipelines/{id}`, same
  pipeline id; Platform records a new version of the entry), so a parameter change no longer needs a
  re-registration. Measured on the preview entry; `docs/usage/qc_first_run.md` → *On Seqera Platform*.
  Both scripts now default to the entry name `yAMP` (the entry was renamed from
  `yAMP-ottilie-test-az`).

- **`--report_gff3` must be named `.gff3` or `.gff`** (2026-10-04). The parameter had no file-name
  check, so a gzipped or otherwise unusable file was accepted at start-up and in the launch form. It
  now carries the pattern `^\S+\.gff3?$` (`conf/schema_overlay.yml`): the gene track is read as plain
  text by `PREPARE_GFF3` and by the reference preflight, so a `.gz` cannot work. A run given another
  name stops at parameter validation with "The gene annotation must be an uncompressed GFF3 file
  whose name ends in .gff3 or .gff"; the launch form's file browser offers only matching files
  (expected from how it treats `input`, not yet seen for this field). It also carries `exists: true`:
  a local or https path that is not there stops at validation, where it used to abort the DAG build
  with the unrelated "sample-sheet only contains tumor-samples" message. nf-schema does not check
  cloud paths.

- **An account-prefixed Azure path is named at start-up** (2026-10-04). The five visible path
  parameters carry an `allOf` subschema that fails `az://<account>.<container>/…`, the form the
  launch form's Browse button inserts. An account-prefixed `fasta`, `snpeff_cache` or `report_gff3`
  now stops at parameter validation with the parameter's name and "Azure paths read
  az://<container>/..., without the storage account name"; `input` and `outdir` still stop with the
  bare `Status code 400`, raised before validation reports. The launch form itself cannot flag the
  path: it checks only a field's `pattern`, which is also its file browser's filter
  (`docs/dev-practices/azure_batch_execution.md` §19 and §20).

- **`VARIANTFILTRATION_FALLBACK` runs on the same GATK image as the other GATK steps** (2026-10-01;
  `modules/nf-core/gatk4/variantfiltration`). The module — a later nf-core version than the rest of
  the 3.5.1 tree — pinned the Wave community image `gatk4_gcnvkernel` (GATK 4.6.2.0, a 2 GB layer no
  other step uses); it now uses `biocontainers/gatk4:4.5.0.0--py36hdfd78af_0`. A fresh node no longer
  pulls 2 GB for a 5-second step, and the run no longer depends on that registry: on 2026-10-01 the
  layer was served at 0.36 MB/s and two Seqera Platform runs waited about 90 minutes on it
  (`azure_batch_execution.md` §18). The soft-filtered VCF is record-identical (measured on the test
  set, 100 records, and the 4-sample pilot, 451 records; same `FILTER` tally); its
  `##GATKCommandLine` header line and the `VARIANTFILTRATION_FALLBACK` line of the software-versions
  manifest read 4.5.0.0 instead of 4.6.2.0.
- **The Workflow Summary is collapsed and back at the bottom** of the MultiQC report: its body opens
  on a click, and its ordering rule — keyed on the old `nf-core-sarek-summary` id, which stopped
  matching when `manifest.name` changed on 2026-07-27 and left the summary near the top — is re-keyed
  to the current `Aletechdev-ALE_Yeast-summary`.

- **MultiQC 1.25.1 → 1.35** (2026-09-24; the version sarek ≥ 3.10 ships). Container pin only —
  `modules/nf-core/multiqc/{main.nf,environment.yml}`; the module keeps its sarek-3.5.1 signature
  (`docs/dev-practices/SAREK_MODIFICATIONS.md` → `modules/nf-core/` PATCHED; to be dropped at the next
  rebase). `assets/multiqc_config.yml`: `report_comment` is now a yAMP sentence linking the user docs
  (1.35 validates the config and rejects upstream's `false`). Same sections in the same order, General
  Stats rows identical (+4 columns), the two FastQC passes and the `--title` file naming of the QC-only
  run unchanged, dashboard unchanged (all measured on the e2e task's staged inputs). What moves in
  `multiqc/` — the overrepresented-sequence tables dropped, picard histograms renamed by metric, new
  `llms-full.txt` / `multiqc.parquet` / `samtools_insert_size.txt`, a few plots renamed — is tabled in
  `docs/dev-practices/output_comparison.md` §2.10 (dated row); `multiqc.parquet` (non-deterministic) and
  `llms-full.txt` (embeds the Nextflow run name) join `tests/.nftignore`. e2e snapshot re-recorded: only
  `multiqc/` entries moved;
  no version line moves, because MultiQC's own version is not in the software-versions manifest
  (MultiQC consumes that file) — it is only in the excluded `multiqc_software_versions.txt`.

- **Launch form: sections reordered and the alignment group renamed** (2026-09-09; order refined
  2026-09-10 — Variant calling now directly after Main options, the read-level groups last): Input/output →
  Reference genome → Main options → Variant calling → Read preprocessing → **Alignment** (was sarek's "Preprocessing",
  a near-duplicate of "Read preprocessing"; the group covers bwa-mem alignment, duplicate marking and
  what to publish). `filter_quality`'s description now says the filter counts bases
  against `filter_quality_phred` and never uses the read's mean quality (that is step 3). Schema text
  and order only (`conf/schema_overlay.yml`); no behaviour change.

- **Reference preparation documented as two paths** — new user page `docs/usage/prepare_reference.md`:
  Path A GenBank → FASTA + GFF3 + SnpEff cache (`process_genbank_auto.sh`, verified on the S288C test
  GenBank; its GenBank → GFF3 step is documented as lossy — flat features, no phase, gene symbols dropped),
  Path B FASTA + GFF3 → cache with the new `docs/prepare_input/build_snpeff_cache.sh` (contig-name check,
  Ensembl ID-prefix clean-up, snpEff 5.1 pinned; rebuilds the project's S288C cache byte for byte). README launch
  example now passes `--report_gff3`. **Removed** `docs/prepare_input/process_GeneBank/generate_cache/
  gen_cache.sh` — hard-coded to a dev-VM path and a private genome, sarek-3.4-era layouts; every doc that
  named it as the cache generator now points at the two scripts above.

- **The per-sample HaplotypeCaller hard filter is no longer part of the ALE recipe.**
  `conf/test/ottilie_common.config`, `conf/params_ottilie_test_blob.yml`, the Launchpad box and the
  pilot/tier-2 launchers stop setting `hard_filter_haplotypecaller_joint`, so it follows the pipeline
  default (`false`, unchanged). The step only produced a third `sample_hard` VCF lineage that
  `MUTATION_REPORT` drops and no validation read, at a filter + SnpEff + bcftools/vcftools stats task
  per sample. Outputs: the `hard_filtered.*` family disappears (`variant_calling_filtered/`, its `tabix/`
  indexes and their annotation/report siblings; 16 fewer tasks on the 2-sample test); the joint VCF, the soft
  per-sample splits and all nine cohort deliverables are byte-identical. Opt back in with
  `--hard_filter_haplotypecaller_joint`. Expected difference against pre-2026-09-08 outputs
  (`docs/dev-practices/output_comparison.md` §2.10).

- **`custom_config_base` has no schema default any more** (`nextflow.config` was already `null`; the
  overlay's `property_removals` now drops upstream's `https://raw.githubusercontent.com/nf-core/configs/master`
  from the schema too). The Seqera launch form injected that URL over the config value
  (`azure_batch_execution.md` §13), so a Platform run loaded nf-core's institutional configs from GitHub
  at runtime while a local run did not. Local behaviour unchanged; every schema default now matches
  its `nextflow.config` default. Setting the URL explicitly still works.

- **`snpeff_cache` has no default any more** (`nextflow.config` → `null`; the schema `default` is deleted
  by the overlay's new `property_removals`). Upstream's `s3://annotation-cache/snpeff_cache/` holds no
  custom genome, and the Seqera launch form injected that schema default over profile values, killing
  profile-only launches (`docs/dev-practices/azure_batch_execution.md` §13). A run with `snpeff` in
  `--tools` and neither `--snpeff_cache` nor `--download_cache` now fails at launch with
  `Please specify --snpeff_cache …` (guard in `samplesheet_to_channel`, new `download_cache` input)
  instead of in `SNPEFF_SNPEFF` hours later. Passing the annotation-cache URL explicitly is unchanged.

- **`trim_nextseq` documented correctly.** Its description claimed Trim Galore's `--nextseq=X`
  quality-cutoff semantics; fastp's flag takes no value and only its non-zero-ness is used. At 0
  nothing is passed and fastp's read-name poly-G auto-detection applies, unchanged from upstream.
  `--trim_adapter` (= upstream's `--trim_fastq`) behaves as in upstream sarek 3.5.1 (adapter trimming
  plus fastp's read-level quality filter); the filter is now documented and switchable via
  `filter_quality` (default true), and its thresholds are passed explicitly.

- **`joint_manta` now defaults to `true`** (was `false`): joint multi-sample Manta is the validated
  Tier-1 recipe — the local test/pilot configs already ran it, while a Seqera launch inherited the
  old `false` default (the Launchpad preset never set it), so the two execution paths silently ran
  different Manta modes. Local ottilie runs are unchanged (their profiles pinned `true` already);
  set `--joint_manta false` for per-sample Manta on large cohorts (joint mode is one task per
  experiment whose cost grows with every sample; validated at 4).

- **Seqera launch form trimmed to the Tier-1 surface** (Tier-1 UX review, 2026-09-01): the schema
  now marks all but 26 parameters `hidden` (Seqera's "Show hidden params" toggle and `--help_full`
  still reach them; behavior, defaults and validation are unchanged). Visibility is generated from a
  new allowlist overlay — `conf/schema_overlay.yml` applied by `bin/apply_schema_overlay.py`
  (`--check` guards drift; parameters added by a future sarek upgrade are born hidden). The `tools`
  and `joint_manta` help texts are rewritten for the ALE germline-only reality. The ottilie
  profiles, blob params file and pilot/tier2 launchers stop passing `chr_dir` (Control-FREEC-only)
  and `genbank` (breseq-only) — both staged-but-unused on Tier-1 runs; the params remain available,
  hidden. Resolved-config proof: only those two values change, `-preview` DAG unaffected.

- **SURVIVOR retired**: `SURVIVOR_SV_MERGE`, `SURVIVOR_COHORT_MERGE` and the per-sample
  `data/sv_merged/<sample>/` outputs are gone. `data/sv_cohort_merged_{union,union_pass}.vcf.gz`
  keep their names but are now the SVDB cross-caller merges (provenance in `INFO/set`, `FOUNDBY`,
  `manta_*`/`tiddit_*` keys). The SV cohort matrix is a deterministic parse of those VCFs —
  `proximity_match` and its 1 kb gate are gone; rows carry Manta's split-read coordinates, one row
  per breakend junction, typed `<INV>` rows.
- Matrix/CN cohort CSVs now end lines with LF (were CRLF via the csv module default).
- Shared SV events no longer read as clone-specific in the Manta outputs of a multi-sample
  experiment: with joint calling every sample carries a genotype at every candidate (in the
  2-sample test set, `I:206105 DEL` and `VII:530034 INS` become shared PASS calls; breakpoints are
  estimated once from pooled reads, so coordinates shift slightly vs per-sample runs).

### Removed

- **The launch form's Azure file-browser warnings** (2026-10-28). The *Input/output options* and
  *Reference genome options* section descriptions and the `input` help text no longer warn that the
  Browse button inserts `az://<account>.<container>/…`: Seqera fixed the picker itself (Enterprise
  v26.2 changelog, Cloud v27.1.0_cycle75 of 2026-10-06), which now inserts `az://<container>/…` and,
  on an Azure compute environment, disables data links whose credentials differ from the compute
  environment's. Nextflow is unchanged (nextflow#4683 still open), so the start-up rule of 2026-10-04
  stays for hand-typed or copied account-prefixed paths; its message no longer names the Browse
  button. `conf/schema_overlay.yml` → `nextflow_schema.json`;
  `docs/dev-practices/azure_batch_execution.md` §19.

- **Tier-2 AF post-filters for FreeBayes and Mutect2** (2026-09-09): `subworkflows/local/vcf_filter_freebayes`
  and `vcf_filter_mutect2`, `conf/modules/custom_{freebayes,mutect2}_filter.config`, the never-wired
  `filter_freebayes` / `freebayes_{qual,dp,af}_threshold` / `freebayes_high_impact` params (config + schema),
  and the `TABIX_TABIX` index step in `workflows/sarek/main.nf` that existed only to feed them (its
  `tabix/*.tbi` publishes for HC/Manta/TIDDIT VCFs go with it; the CNVKit `tabix/` files remain). The
  upstream callers are untouched. Also removed: `conf/params_seqera_test.yml`, the CEN.PK Launchpad
  preset superseded by the generated box. Everything is at git tag `tier2-tools-archive`; index and
  retrieval commands in `docs/archive/tier2/README.md`.
- **Control-FREEC germline mode** (2026-09-09): `subworkflows/local/bam_variant_calling_germline_controlfreec`
  and its wiring in `bam_variant_calling_germline_all` (the `controlfreec` branch of the mpileup condition,
  the `chr_files`/`mappability` takes) removed; `conf/modules/controlfreec.config`,
  `modules/nf-core/controlfreec/freec/main.nf` and the somatic/tumor-only Control-FREEC subworkflows
  reverted to pristine sarek 3.5.1 (patched nf-core modules 3 → 2). `--tools controlfreec` behaves as in
  upstream (somatic/tumor-only, `cf_ploidy`); it never runs on an all-germline ALE samplesheet. CNVKit
  remains the CNV deliverable. Same archive tag and index.

### Fixed

- **Mitochondrial variants were annotated with the standard genetic code** (found 2026-10-29 while
  measuring the direct GenBank build, fixed 2026-11-02). snpEff ignores the annotation's `/transl_table`
  and keeps no genetic code in a built database: it reads `<db>.<contig>.codonTable : <Table>` from the
  cache's `snpEff.config` at annotation time, and the project's Ensembl-built `R64-1-1.105` cache had only
  the `.genome` line. Every `TGA` in the 59 mitochondrial CDS therefore read as a stop (it is tryptophan
  in yeast mitochondria), so a synonymous change at such a codon came out as `stop_lost`, the `p.` string
  of any mito coding variant could be wrong and a real nonsense variant there could hide; the 19
  `/transl_table=3` CDS were also the whole `Errors: 19` of the build-time protein check. Fixed by one
  line, `R64-1-1.105.Mito.codonTable : Yeast_Mitochondrial`, appended to both local caches
  (`data/ottilie/S288C_reference/snpeff_cache` and the `_test` copy, which is the same cache, parent and
  per-genome config). The published `ottilie/v1` caches on both storage accounts are unchanged until the
  `ottilie/v2` package of the GenBank-input work (`genbank_reference_input.md` §7), so a cloud run on `v1`
  (`ottilie_pilot_az`, `ottilie_test_az`, the Launchpad entry) still annotates Mito with the standard code.
  `docs/prepare_input/build_snpeff_cache.sh` takes `CODON_TABLES=contig=Table,...`, validated against the
  image's table list before the build and appended after it (a `codonTable` line in the build's `-c`
  config makes snpEff demand the table definitions there); the `.bin` files do not depend on the line,
  verified byte for byte on R64-1-1.105. New test `tests/snpeff_codon_table.nf.test` (3 cases, ~85 s)
  runs the real module on a synthetic COX2 variant (`Mito:73925 A>G`, the third base of the gene's first
  in-frame `TGA`): `synonymous_variant p.Trp56Trp` on the shipped cache and on a 25 KB Mito-only fixture
  cache with the line, `stop_lost p.Ter56Trpext*?` on the same fixture without it. Provenance (testing
  guide §13): every mitochondrial annotation produced before 2026-11-02 used the standard code; nuclear
  annotations are unaffected; no published number changes (the only mitochondrial site in the pilot
  results, `Mito:53278`, is intergenic and undetected); `04_validate/README.md` records it. The e2e
  snapshot is unchanged: the test set has no Mito contig. Measurements:
  `docs/dev-practices/genbank_reference_input.md` §4.
- **The joint-calling subworkflow could not emit the raw joint VCF** (found 2026-10-16 by
  `tests/joint_calling_output_selection.nf.test`, fixed 2026-10-19). The fallback join at
  `subworkflows/local/bam_joint_calling_germline_gatk/main.nf:145` (and `:154` for the index) had no
  `remainder: true`, so without a fallback VCF `genotype_vcf` was empty rather than the third tier of
  `recal_vcf ?: fallback_vcf ?: joint_vcf`. No run was affected (the fallback step is unconditional, so
  the join always matched); the ALE route and the VQSR route are byte-for-byte what they were. Both joins
  now carry `remainder: true`; the test's "neither" case asserts the raw joint VCF. The first version of
  the fix broke the `--qc_only` starvation gate, caught by `tests/qc_gate.sh a` in two minutes: the
  `ifEmpty([[:], []])` placeholder on the VQSR channel exists even when joint calling never ran, and with
  both remainders it left the joins as a `[meta, null]` row that crashed on `vcf.baseName` in
  `workflows/sarek/main.nf`. The missing remainder had been the starvation guard by accident. A
  `filter` on the merged VCF is the guard now, on both the VCF and the index channel, and a fourth test
  case (no input, no task, nothing emitted) pins it; it fails with the filter removed (checked).
- **The chromosome copy-number CSV button in the mutation report index was dead in every bundle**
  (found 2026-09-30, fixed 2026-10-01). `BUILD_CN_MATRIX` writes a `cn_matrices/` directory and was
  published into `data/cn_matrices/`, so its five tables landed under
  `mutation_reports/data/cn_matrices/cn_matrices/` while the index linked
  `data/cn_chr_summary_germline.csv`. The directory is now published into `data/` — the tables are at
  `mutation_reports/data/cn_matrices/<file>` — and the index links the chromosome summary there.
  (It cannot be a Seqera Outputs-tab entry of its own: a file that leaves its task inside a published
  directory raises no publish event, measured on run `4REMpK9OCBKY4z`; the `tower.yml` entry added
  with this fix was removed the same day.) **Five output paths move** (content unchanged): scripts reading
  `data/cn_matrices/cn_matrices/…` from older outputs need the shorter path for new ones
  (`output_comparison.md` §2.10).

- **`--tools` without an annotator aborted at DAG build** (2026-09-09 → 2026-09-23). The
  mutation-report input's no-annotation branch still named `vcf_with_tbi`, the indexed-VCF channel
  removed with the Tier-2 AF filters, so any tools set without `snpeff`/`vep`/`merge`/`bcfann` —
  e.g. a calling-only run before a SnpEff cache exists — died with a `MissingPropertyException`
  behind the misdirected "sample-sheet only contains tumor-samples" message. The branch now indexes
  the raw caller VCFs itself (`TABIX_REPORT_VCFS`, unpublished — the report bundles VCF + index) and
  hands the report the same `[meta, vcf, tbi]` tuples the annotators emit. The first real
  calling-only run then exposed two more defects of the same path, fixed together: the dashboard's
  index generator hard-required MultiQC's SnpEff table (`multiqc_snpeff.txt`) for an impact pivot
  that was never rendered — loader and pivot removed, footer no longer names SnpEff as a data
  source; and `PUBLISH_VCFS` derived sample names by stripping only the
  annotated suffix (`_snpEff.ann.vcf.gz`), so raw inputs were published as
  `<sample>.cnvcall.vcf.gz_cnvkit.vcf.gz` (now both name forms map to the same `<sample>_<caller>`
  names; the `_annotated` in the HaplotypeCaller names is kept so the dashboard's links do not
  change). Annotated runs are untouched (e2e snapshot unchanged). Preview test
  `tests/tools_without_annotation.nf.test`; the whole path verified once end-to-end on the ottilie
  set with `--tools cnvkit,tiddit,manta,haplotypecaller --generate_reports`.

- **Joint Manta output was not deterministic.** The grouped CRAM list came out of `groupTuple()` in
  channel-arrival order, and Manta derives its record IDs (and the joint VCF's sample-column order)
  from `--bam` order, so IDs, `MATEID`s and column order could differ between identical runs — visible
  downstream as changing IGV-report hashes. The CRAMs are now sorted by name before the joint call.

### Known limitations

- **Manta at its default settings (the ALE default) drops high-depth junctions and hub-adjacent
  events.** On the 4-sample pilot the joint run loses the `MaxDepth`-tagged engineered-cassette
  breakends (Manta's pooled-depth discovery skip) and a shared 343-bp delta-LTR insertion (the
  breakend-hub edge cap); per-sample calling has the same blind spot in the parent strain. Decided
  2026-08-28 to keep Manta's defaults — joint calling's noise reduction is wanted, and at the PASS
  level only one shared background insertion, one cassette junction and two 8-pair breakends are
  affected — and to expose the alternative as `--manta_high_sensitivity`. Audit, per-record effect
  and how to re-run it: `docs/benchmarking/ottilie_xenobiotic_ale/04_validate/pilot_results_v2/NOTES.md`,
  `04_validate/run_manta_joint_audit_pilot.sh <MODE>`.

- **Seqera Platform's file browser inserts Azure paths that Nextflow cannot read** (2026-10-01, run
  `5syUy3CSjd3kyO`). The launch form's Browse button writes `az://<account>.<container>/…`; Nextflow
  reads `az://<container>/…` only, and the run stops at start-up with `Status code 400,
  InvalidResourceName`. Delete `<account>.` after picking a path. Upstream:
  [nextflow#4683](https://github.com/nextflow-io/nextflow/issues/4683), open. The launch form now warns
  about it in the *Input/output options* and *Reference genome options* section descriptions and under
  `input` (`conf/schema_overlay.yml`). It cannot flag the path itself (§20); since 2026-10-04
  start-up validation names it for the three reference parameters. Detail:
  `docs/dev-practices/azure_batch_execution.md` §19. **Fixed by Seqera on the Platform side
  (Cloud v27.1.0_cycle75, 2026-10-06): the picker inserts `az://<container>/…`; the warnings were
  removed on 2026-10-28 (see *Removed*).**

## v1.0.0 — first production release (on nf-core/sarek 3.5.1)

Yeast ALE (Adaptive Laboratory Evolution) variant-calling pipeline: HaplotypeCaller joint germline
calling with variable ploidy, structural/copy-number calling, custom SnpEff annotation, and an
integrated multi-caller mutation-report dashboard. Full change inventory vs. upstream sarek:
[`docs/dev-practices/SAREK_MODIFICATIONS.md`](docs/dev-practices/SAREK_MODIFICATIONS.md).

### Tool support tiers

- **Tier 1 (tested — exercised by the ALE contract test):** HaplotypeCaller (joint + split +
  hard-filter), CNVKit, Manta, TIDDIT, SnpEff.
- **Tier 2 (functional, not release-tested):** Control-FREEC, breseq, and the FreeBayes/Mutect2
  AF-filter subworkflows (retained for dev/troubleshooting; not on the Tier-1 path).

### Added

- **MUTATION_REPORT dashboard** — per-sample + cohort igv-reports, CN cohort matrices (CNVKit),
  SV cohort matrices (SURVIVOR merge of Manta+TIDDIT), and an index.html linking MultiQC.
  Opt-in via `--generate_reports`.
- **ALE end-to-end nf-test** (`tests/ottilie_e2e.nf.test`) — pipeline-level contract test on the
  2-sample ottilie dataset; asserts the 4 cohort CSVs byte-for-byte + output structure + versions.
  Determinism proven across runs. Kept separate from the upstream sarek suite.
- **Split + hard-filter of joint HC VCFs** (`--split_haplotypecaller_joint_vcf`,
  `--hard_filter_haplotypecaller_joint`); `VARIANTFILTRATION_FALLBACK` when VQSR can't run.
- Variable-ploidy support threaded to HaplotypeCaller, CNVKit, Control-FREEC, FreeBayes, TIDDIT.
- Portable test-data provenance + samplesheet generation; container images pinned for cloud.

### Changed

- **MUTATION_REPORT is now channel-based and runs inline** in `workflows/sarek/main.nf` — consumes
  live pipeline output channels instead of re-reading `params.outdir`.
- BUILD_SV_COHORT split into single-container processes for cloud portability.
- Dead code / stale artifacts removed for release.

### Fixed

- **`--generate_reports` failed on a clean run** — the report raced `publishDir` reading published
  files from `params.outdir`. Now correct-by-construction on a fresh outdir (cloud/Seqera). (`bb1439f`)
- Per-sample SV/CNV reports were dropped by a one-to-one channel `join`; fixed with `combine(by:0)`.
- FilterMutectCalls now runs without a germline resource / panel-of-normals (placeholder channels).

### Known limitations

- **Nextflow:** run on **25.10.x** (manifest range `!>=24.04.2, <26.0.0`; launch scripts pin
  `NXF_VER=25.10.4`). **26.04+ fails to parse `nextflow.config`** (strict config DSL — starting with
  `def trace_timestamp` mixed with config statements) — a 26.x move is an nf-core template migration
  deferred to a post-1.0 sarek-4.x rebase. Full blocker inventory + Seqera notes in
  `docs/dev-practices/ale_sarek_upgrade_runbook.md`.
- **CNVKit CN scale:** `cn` is always diploid-baseline regardless of `--ploidy`; use `log2`/depth
  ratio (`fold_change`) for true signal on haploid/polyploid strains. See `docs/variant-calling/cnvkit/`.
- **VCFtools** conditionally skipped for ploidy>2, Mutect2 phased GT, and joint-calling VCFs.
- **Custom genomes:** no dbSNP / known-sites → BQSR and VQSR disabled (hard-filter fallback);
  Mutect2 runs without germline-resource / panel-of-normals; Control-FREEC has no BAF.

### Testing

- ALE contract test (nf-test) gates the deliverables; Tier-2 biological validation against the
  ottilie truth set (4 SNVs + chr I duplication, Ottilie et al. 2022) validates call correctness.

## v0.1.0-alpha:

Adapted from nf-core sarek 3-5-1, the main feature is HaplotypeCaller joint variant calling
