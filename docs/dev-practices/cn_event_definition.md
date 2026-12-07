# What is a copy-number event? CNVKit segments vs the cohort windows

Research note for the P.3 mutation table (`PLAN_next_checklist.md` §P, *Hand-over for the copy-number event
session*). Question: which rows should the table show for copy number, given that `bin/cn_cohort_matrix.py`
merges 5 kb bins by position only, while CNVKit's own segmentation merges by position and level.
Status: research complete; built 2026-11-18: `bin/cn_changed_regions.py` (benchmarked, §5.2) runs in `BUILD_CN_MATRIX`, and the report's *Changed regions* table and *Regions CSV* replace the windows. **Decided 2026-11-18 (§5): a copy-number event is a
"changed region", option A+, with `.md.cns` alone (A0) as the benchmark.** **Revised 2026-11-23 (§5.10): the
rows are cut at every sample's ends, so they do not overlap, and a row can be `mixed`.** Bin size kept at CNVKit's 5,000 bp
(user, 2026-11-20, §5.9).

Evidence labels as in `testing_best_practices.md` §13: **source** (read in the code, file and line given),
**measured** (a committed script and its output), **inferred**, **assumed**.

## 1. How CNVKit 0.9.10 segments under our call

All line numbers refer to the `cnvlib` package of CNVKit **0.9.10** as installed in the `CNVKIT_BATCH` container
(`biocontainers/mulled-v2-780d630a…:c94363856059151a2974dc501fb07a0360cc60a3-0`, R package DNAcopy 1.74.1).
`CNVKIT_CALL` and `CNVKIT_EXPORT` run `biocontainers/cnvkit:0.9.10--pyhdfd78af_0`. The pilot's
`versions.yml` reports 0.9.10 for all four CNVKit processes.

### 1.1 Our command

`CNVKIT_BATCH` (`modules/nf-core/cnvkit/batch/main.nf`, germline branch: no tumour file, so the sample goes
in as the "tumour" and `--normal` is passed empty):

```
cnvkit.py batch <sample>.bam --normal --fasta <ref>.fa --targets <intervals>.bed \
    --processes N --method wgs --diagram --scatter
```

`conf/modules/cnvkit.config:19` adds only `--method wgs --diagram --scatter`. No `--segment-method`, no
`--drop-low-coverage`, no `--target-avg-size`.

Then `CNVKIT_CALL` runs on the batch's plain `.md.cns` (`cns[2]` in
`subworkflows/local/bam_variant_calling_cnvkit/main.nf`, the third of the alphabetically sorted
`.md.bintest.cns`, `.md.call.cns`, `.md.cns`; the output name `<sample>.md.germline.call.cns` confirms it,
since the prefix is `${cns.baseName}.germline.call`):

```
cnvkit.py call <sample>.md.cns --filter ci -o <sample>.md.germline.call.cns
```

### 1.2 Bins and reference (source)

- **Flat reference.** An empty `--normal` means no normal BAMs, so `batch` builds a flat reference
  (`reference.py:15` `do_reference_flat`: expected log2 0 everywhere, GC and RepeatMasker values from the
  FASTA). Every sample is compared with "flat", not with the parent. A bias shared by all libraries (GC,
  mappability, repeats not caught by the GC mask) is therefore in every sample's log2, the parent's included.
- **Bin size is fixed at 5,000 bp**, not estimated from depth: with no normal BAMs the autobin branch is
  skipped and `target_avg_size = 5000` (`batch.py:115`, comment: "This bin size is OK down to 10x").
- **WGS: no antitargets**, no edge correction (`do_edge` only for hybrid, `batch.py:258`). `fix` applies
  GC and RepeatMasker correction (`batch.py:252-260`); the GC step drops bins outside 0.30 to 0.70 GC,
  which removes Mito (`docs/variant-calling/cnvkit/cnvkit_gc_bin_mask.md`).

### 1.3 Segmentation (source)

`batch_run_sample` (`batch.py:263-271`) calls `segmentation.do_segmentation(cnarr, "cbs", threshold=1e-6)`.
The `1e-6` is set only for `--method wgs` (`batch.py:270`); the stand-alone `segment` command and the other
methods default to `1e-4` (`segmentation/__init__.py:43-47`).

1. **Per chromosome arm, in parallel** (`segmentation/__init__.py:95`, `skgenome/gary.py:230` `by_arm`):
   an arm boundary is the largest gap between consecutive bins, used only when it is at least 100 kb and
   at least 50 bins (or 10 % of the chromosome) from either end. Otherwise the whole chromosome is one
   unit. *Inferred*: S288C chromosomes have no 100 kb hole in the bins, so each chromosome is segmented
   as one unit, and no segment crosses a chromosome.
2. **Outlier bins dropped before segmentation** (`segmentation/__init__.py:146-148`, `drop_outliers`,
   `smoothing.py:333`): a bin is dropped when its distance from a Savitzky-Golay trend over 50 bins
   exceeds 10 times the rolling 95th percentile of those distances. Zero-weight bins are dropped too
   (`:149-160`). Dropped bins do not shape any segment. The first and last segment of a chromosome are
   stretched to its first and last bin (`transfer_fields`, `:313-314`); a dropped bin inside a
   chromosome lies in a segment or in the gap between two.
3. **Circular binary segmentation**, R `DNAcopy::segment` (`segmentation/cbs.py`), with the bin weights,
   `alpha = 1e-6`, `set.seed(0xA5EED)`, and DNAcopy's defaults for everything else (printed from the
   container): `nperm = 10000`, `p.method = "hybrid"`, **`min.width = 2`**, `kmax = 25`, `nmin = 200`,
   `eta = 0.05`, `trim = 0.025`, **`undo.splits = "none"`**. Two consequences:
   - **No segment is shorter than 2 bins (about 10 kb).** A single-bin change can never become its own
     segment; it is averaged into its neighbours.
   - With `alpha = 1e-6` a split must be very significant. A split is kept once made (no undo step).
     Every segment's log2 is then recomputed as the weighted mean of its bins (`cbs.py`, the loop after
     `segment`).
4. **Segment metrics** (`batch.py:274-283`, `segmetrics.py:112`): a confidence interval of the segment
   mean by a **smoothed bootstrap**, 100 replicates, **`alpha = 0.5`**, so `ci_lo` / `ci_hi` are the 25th and
   75th percentiles of the bootstrap means (a 50 % interval, not 95 %), seed `0xA5EED`. Written as
   `<sample>.md.cns` (columns `log2, depth, probes, weight, ci_lo, ci_hi`).

### 1.4 The CI filter: merging by direction, not resetting to neutral (source)

`segfilters.ci` (`segfilters.py:164-177`) gives each segment a level: `+1` if `ci_lo > 0`, `-1` if
`ci_hi < 0`, else `0`. Then `squash_by_groups` (`:42-75`) **merges every run of consecutive segments with
the same level on the same chromosome** into one row: weighted mean log2, summed weight and bins,
`probes` summed. So after `--filter ci`:

- two neighbouring gains (or two neutral segments) become one segment, whatever their log2 difference;
- a segment is **not** reset to log2 0 or to neutral copy number. A neutral-level run keeps its averaged
  log2, and the threshold call that follows can still give it `cn` 1 or 3 when that average lies beyond
  -0.25 or +0.2 (*inferred* from the code order in `call.py:24-58`; whether it happens on our data is a
  step-2 check).

`docs/variant-calling/cnvkit/cnvkit_sarek_dual_call.md` and `cnvkit_cn_calculation.md:64-65` say the
filter "resets ambiguous segments to baseline". The source says it merges them. Both corrected
2026-11-18.

The `ci` filter is CNVKit's own "merge by direction": the cohort analogue of option (c) in §4, at the level
of one sample's segments instead of bins. Because the interval is a 50 % one (§1.3 step 4) and narrows with
the number of bins, a long segment at log2 +0.02 already has `ci_lo > 0` and counts as a "gain"; the filter
then merges it with a true gain next to it. §2.1 shows this on the pilot.

### 1.5 The three `.cns` files we publish (source)

| File | Made by | Steps after `.md.cns` | log2 | `cn` thresholds |
|------|---------|-----------------------|------|-----------------|
| `.md.cns` | `batch` | none | CBS mean, not centred | none |
| `.md.call.cns` | `batch` (`batch.py:285-294`) | `ci` filter, then `p_ttest` per segment (one-sample t-test of its bins against 0), then **centre on the median** of per-chromosome medians (`cnary.py:115`), then threshold call | centred | `-1.1, -0.25, 0.2, 0.7` → cn 0, 1, 2, 3, then `ceil(2 * 2^log2)` above 0.7 |
| `.md.germline.call.cns` | `CNVKIT_CALL --filter ci` | `ci` filter, threshold call (`call` has no `--center` unless asked, `commands.py:1142-1146`) | not centred | same, default `--ploidy 2` (`commands.py:1219-1228`) |
| `.md.bintest.cns` | `batch` (`batch.py:297`, `bintest.py:11`) | per bin: z-score of the bin's log2 against its **ci-filtered segment's** mean, Benjamini-Hochberg corrected, kept when `p < 0.005` | bin residual | none |

So `.md.call.cns` and `.md.germline.call.cns` have the **same segment boundaries** (both are `.md.cns`
after the same `ci` merge); they differ only by the median centring (and `p_ttest`). *Inferred*; the
step-2 script checks it on the pilot.

The `cn` thresholds are CNVKit's tumour defaults (50 % purity assumed). The docstring of
`absolute_threshold` (`call.py:104-128`) suggests **`-0.4` / `+0.3` for germline samples**: that is where
`docs/igvreports/generate_index.py:74` (`CN_THRESHOLDS`, loss < -0.4, gain > 0.3) takes its values from
(*inferred*). Neither call is given `-t`, so the `cn` column of both published segment files uses the tumour
cut-offs, while the index colours and counts use the germline ones.

`.md.bintest.cns` is CNVKit's answer to the gap left by `min.width = 2` and smoothing: it lists the single
bins that differ significantly from their segment. It is published but read by nothing downstream.

### 1.6 What the published CSVs hold (source)

`bin/build_cn_matrix.py` (process `BUILD_CN_MATRIX`) reads the files above per sample:

| CSV | From | Note |
|-----|------|------|
| `cn_segments_call.csv` | `.md.call.cns` | one row per sample segment, with `p_ttest` |
| `cn_segments_germline.csv` | `.md.germline.call.cns` | one row per sample segment |
| `cn_chr_summary_{call,germline}.csv` | the same | one row per chromosome, dominant segment |
| `cn_bins_continuous.csv` | `.md.cnr` | every 5 kb bin, `<sample>_log2` and `<sample>_fold_change` |

`bin/cn_cohort_matrix.py` (process `BUILD_CN_COHORT`) turns `cn_bins_continuous.csv` into
`cn_cohort_full.csv` (unchanged bins) and `cn_cohort_collapsed.csv`: drop each bin whose |log2| is below
**0.3 in every sample** (`BASELINE_THRESH`, line 32), join the remaining bins that **touch**
(`start == previous end`, same chromosome, lines 136-149), whatever their direction or sample, and give
each run the **unweighted mean** of its bins' log2 per sample, fold change `2^mean` (`merge_group`,
lines 60-80). Neither the segments nor `.md.bintest.cns` enter it.

### 1.7 What this means for an event (inferred, to be measured in §2 and §3)

- A CNVKit segment is a run of at least 2 bins, cut where CBS finds a very significant change in level,
  within one chromosome; after `ci` it is also a run of one direction. That is a defined event per
  **sample**. A cohort event needs a rule to combine samples (§4).
- A `cn_cohort_collapsed.csv` region is a run of touching bins where **some** sample passes |log2| 0.3.
  It has no level test and no minimum size, mixes directions and samples, and sees single-bin noise that
  CBS would average away. This matches what the report session saw on the pilot (most of the 221 regions
  inside flat segments).
- Signals that CNVKit itself treats as below an event (single bins, flat segments) are therefore the
  likely bulk of the 221. `.md.bintest.cns` is the CNVKit route to keep significant single bins, if they
  are wanted at all.

## 2. Segments vs the cohort windows on the pilot

All numbers in this section are **measured** by
[`cn_event_definition/compare_segments_windows.py`](cn_event_definition/compare_segments_windows.py) on
`output_ottilie_pilot_2026-09-09/` (4 samples, full depth, current recipe), run with
`--parent NODRUG-GM2`, output
[`cn_event_definition/pilot_2026-09-09.txt`](cn_event_definition/pilot_2026-09-09.txt) (commit `efdd887`; the script was extended in later commits, the pilot output re-recorded each time with the earlier sections unchanged).
"Window" = a row of `cn_cohort_collapsed.csv`; "segment" = a row of `.md.germline.call.cns` unless named.

### 2.1 CNVKit's segments: few, and the call files agree (§1.5 confirmed)

| Sample | `.md.cns` | after `ci` (`call` = `germline`) | same boundaries | centring shift of `.call` | `.bintest` bins |
|--------|----------:|--------------------------------:|:---:|------:|------:|
| CBR110-15-R3a | 22 | 20 | yes | -0.030 | 52 |
| Carmaphycin-R9-2 | 20 | 19 | yes | +0.000 | 97 |
| Doxorubicin16-R2b | 18 | 17 | yes | +0.002 | 71 |
| NODRUG-GM2 | 18 | 17 | yes | +0.001 | 171 |

16 nuclear chromosomes, so CBS splits only 1 to 5 chromosomes per sample; Mito has no bins (GC mask).
`.md.call.cns` and `.md.germline.call.cns` have identical boundaries in all four samples; they differ only by
the centring shift, which is large only in CBR110-15-R3a, the sample with the chr I gain (*inferred*: the
gained chromosome's median pulls the centre).

The non-flat germline segments (|log2| >= 0.3, or `cn` != 2) are all there is of CNVKit's events on the pilot:

| Sample | Segment | Bins | log2 | Fold change | `cn` germline / call |
|--------|---------|-----:|-----:|-----:|:---:|
| CBR110-15-R3a | I:0-230,218 (whole chromosome) | 46 | +0.358 | 1.28 | 3 / 3 |
| CBR110-15-R3a | II:0-59,866 (left end) | 12 | +0.293 | 1.23 | 3 / 3 |
| CBR110-15-R3a | II:763,295-813,184 (right end) | 10 | +0.244 | 1.18 | 3 / 3 |
| CBR110-15-R3a | IX:389,900-439,888 (right end) | 10 | +0.353 | 1.28 | 3 / 3 |
| CBR110-15-R3a | VI:0-270,161 (whole chromosome) | 54 | +0.214 | 1.16 | **3 / 2** |
| Carmaphycin-R9-2 | XII:449,240-494,164 | 9 | +2.589 | 6.02 | 13 / 13 |
| Carmaphycin-R9-2 | XII:1,063,202-1,078,177 (right end) | 3 | +0.772 | 1.71 | 4 / 4 |
| NODRUG-GM2 | XII:449,240-1,078,177 (right arm from 449 kb) | 126 | +0.212 | 1.16 | 3 / 3 |

Doxorubicin16-R2b has none in this file.

**The XII rows are made by the `ci` filter, not by CBS.** In all four samples CBS cuts the same 4-bin segment
XII:449,240-469,206 at log2 +4.8 to +5.7 (fold change about 30 to 50; *inferred* to be the rDNA array,
RDN1, which the reference holds in few copies and the genome in many). Its right neighbour, the rest of the
arm (122 bins, log2 +0.02 to +0.03), has a 50 % CI just above 0 (`ci_lo` +0.001 to +0.019), so both get
level +1 and the filter merges them:

| Sample | rDNA segment (`.md.cns`) | right neighbour (`.md.cns`) | merged germline segment |
|--------|------|------|------|
| CBR110-15-R3a | 4 bins, +4.805 | 122 bins, +0.020 (ci +0.001..+0.034) | XII:449,240-1,078,177, +0.172, `cn` 2 |
| Carmaphycin-R9-2 | 4 bins, +5.038 | 5 bins, +0.630 | XII:449,240-494,164, +2.589, `cn` 13 |
| Doxorubicin16-R2b | 4 bins, +4.944 | 122 bins, +0.034 | XII:449,240-1,078,177, +0.189, `cn` 2 |
| NODRUG-GM2 | 4 bins, +5.725 | 122 bins, +0.032 | XII:449,240-1,078,177, +0.212, `cn` 3 |

So the filter both **hides** a 4-bin change of fold 30 (it never reaches either call file) and **makes** a
whole-arm "gain" of fold 1.16 in the parent that no bin supports. The same happens to CBR110's
XIII:0-54,966 (11 bins, +0.348), merged into all of XIII at +0.040. For an event definition this means
`.md.cns` (before the filter) is the better segment source than either call file.
Three of the eight rows (II ×2, VI, NODRUG XII) are `cn` 3 only because of the tumour cut-off +0.2; by the
index's +0.3 they are not changed. VI shows the centring flip of `cnvkit_sarek_dual_call.md` (3 in germline,
2 in call).

### 2.2 The 221 windows

- 221 windows, **147 of them a single bin**; median 1 bin, longest 13 bins (65 kb).
- 167 pass the index rule (window mean < -0.4 or > 0.3 in some sample); 54 do not (weak losses between
  -0.4 and -0.3, kept by the builder's |log2| >= 0.3).
- 102 have no sample beyond |log2| 0.4; 15 go beyond 1.0.
- **6 windows hold a bin >= +0.3 and a bin <= -0.3 of the same sample** (merged across directions).
- Gaps between consecutive windows on a chromosome: 205 gaps, median 30 kb, quartiles 15 / 65 kb. (The
  hand-over's ad hoc count said 35 kb, 15 / 80 kb; this script's figure replaces it.)

### 2.3 Windows against segments

- **209 of 221 windows lie inside segments with |log2| < 0.3 in every sample.** Only 12 overlap a changed
  segment: 10 in CBR110-15-R3a, 2 in Carmaphycin-R9-2. (The hand-over's ad hoc 205 was counted against
  `.md.cns`, before the `ci` merge; this script counts against `.md.germline.call.cns`.)
- Of the 167 windows that pass the index rule, **157 are inside flat segments in every sample**.
- 81 windows hold a `.md.bintest.cns` bin of some sample (a bin significantly off its own segment); 78 of
  them are inside flat segments. So bintest flags about a third of the windows the segmentation smooths
  away, and not the other two thirds.
- The 2 Carmaphycin windows are XII:449,240-494,164 (9 bins) and XII:1,058,210-1,078,177 (4 bins). The
  9-bin window (the rDNA plus 5 bins) is at log2 +2.5 to +2.8 in all four samples, the parent included;
  only Carmaphycin's germline file keeps a segment there, because of the `ci` merge of §2.1.

### 2.4 The truth CNV: chr I gain in CBR110-15-R3a

| Route | What the user would see |
|-------|-------------------------|
| CNVKit segment | **one row**: I:0-230,218, 46 bins, log2 +0.358, fold change 1.28, `cn` 3; the three other samples' chr I segments at -0.002 to +0.028 |
| Windows | **7 rows** covering 31 of the 46 bins: two 13-bin windows (+0.49, +0.45 in CBR110) and five single bins, two of which are below the index rule in CBR110 (+0.10, -0.01) and are there because another sample passed 0.3 in that bin |

28 of the chromosome's 46 bins pass 0.3 in CBR110 (median bin log2 +0.349): a gain whose level sits at the
builder's threshold is cut into pieces by it. The windows route finds the truth CNV only as fragments; the
segment route finds it whole. The pilot NOTES (`pilot_results_v3/NOTES.md`) scored this CNV from
`.md.call.cns` (log2 0.328 = 0.358 minus the -0.030 centring shift). A fold change of 1.28 is below the
1.5 of a clean 2 → 3 copies; why is not part of this note (*not checked*).

### 2.5 The XV:705,835-715,846 example

| Bin | CBR110-15-R3a | Carmaphycin-R9-2 | Doxorubicin16-R2b | NODRUG-GM2 |
|-----|-----:|-----:|-----:|-----:|
| XV:700,829-705,835 (left neighbour, not in the window) | +0.280 | +0.213 | +0.179 | -0.036 |
| XV:705,835-710,840 | +0.374 | +0.316 | +0.346 | +0.108 |
| XV:710,840-715,846 | -0.266 | -0.301 | -0.223 | -0.033 |
| Window (mean) | +0.054 | +0.008 | +0.062 | +0.037 |

The window joins a gain bin and a loss bin and averages them to fold change 1.01 to 1.04. In all four
samples chromosome XV is one segment of 218 bins (log2 -0.04 to +0.005), and no sample has a bintest bin
here. The up/down shape is shared by the three evolved clones and absent from the parent; whether that
recurs elsewhere is answered by §2.6: it does, systematically.

### 2.6 Who carries the windows: a profile shared by the evolved clones, not by the parent

Each window sorted by which samples pass the index rule on the window mean (parent = NODRUG-GM2):

| Carried by | Windows |
|------------|--------:|
| one evolved sample only | 75 |
| no sample (the 54 weak losses of §2.2) | 54 |
| the parent and every evolved sample, same direction | 36 |
| two or more evolved samples, not all or mixed direction, not the parent | 29 |
| every evolved sample, not the parent | 20 |
| the parent and some evolved samples | 7 |

43 windows (36 + 7) are carried by the parent, so they cannot be changes acquired in evolution. The genes
under them (script option `--gff3`) say what they are: the strain's **engineered deletions** of ABC
transporters (SNQ2, YCF1, PDR15, PDR11, YOR1, VMR1, BPT1, YBT1, PDR18, AUS1, PDR5, PDR10, PDR12; the strain is
the ABC16 "Green Monster", see `docs/benchmarking/ottilie_xenobiotic_ale/`), marker genes (URA3 at fold 4,
LEU2), and loci whose copy number differs from S288C (CUP1, the rDNA, subtelomeric YRF1 / PAU genes).
These are real copy-number differences between this strain and the reference: a correct finding, but strain
background, not an ALE mutation. Another 49 (29 + 20) are shared by two or three of the independently evolved clones and not
by the parent.

Bin-level correlation of log2 over all 2,414 bins:

| Spearman (rank) | CBR110 | Carmaphycin | Doxorubicin | NODRUG (parent) |
|---|---:|---:|---:|---:|
| CBR110-15-R3a | 1 | 0.79 | 0.74 | 0.23 |
| Carmaphycin-R9-2 | | 1 | 0.81 | 0.25 |
| Doxorubicin16-R2b | | | 1 | 0.25 |

(Pearson is 0.81 to 0.94 for every pair, driven by the few extreme bins all samples share, such as the
rDNA.) The three evolved clones share a fine-scale depth profile that the parent does not. Independent ALE
lines are not expected to share hundreds of small copy-number changes, so this is most likely a property
of the libraries, for example a separate preparation or sequencing batch for the evolved clones
(*inferred*; library and run metadata not checked). The XV up/down pair (§2.5) is one instance.

Parent-relative view: 117 windows have an evolved sample whose log2 minus the parent's passes the index
rule; only 7 of them lie in a changed segment.

### 2.7 What the pilot says, in short

- CNVKit's segments are few and readable: 0 to 5 non-flat segments per sample, the truth CNV as **one**
  whole-chromosome row. The weak points are in the call files, not in CBS: the tumour cut-off gives `cn` 3
  at +0.21, and the `ci` merge hides a fold-30 rDNA segment and turns it into an arm-wide +0.2 "gain".
  Plain `.md.cns` has neither problem.
- The 221 windows are mostly bin-level signal: 147 single bins, 209 inside flat segments, 43 carried by the
  parent, 49 shared by evolved clones in a pattern the parent lacks, 6 mixing directions, and the truth
  CNV cut into 7 pieces. As rows of a mutation table they would be mostly noise and library effects.
- A table row per sample segment (or per cohort union of segments) fits the truth; a parent-relative
  rule removes what the parent carries; neither alone removes the evolved clones' shared library profile,
  which CBS already smooths away. §3 checks the same on the test set, §4 counts the options.

## 3. The same on the 2-sample test set

Measured by the same script on the contract test of `main` of 2026-11-16
(`.nf-test/tests/4c5e2458aba5e344c25492a77f1adbf6/output/`, test data `ottilie/v2`: CBR110-15-R3a and its
parent NODRUG-GM2, chromosomes I, IV, VII, XV and Mito, about 0.67 of the reads), output
[`cn_event_definition/test_contract_2026-11-16.txt`](cn_event_definition/test_contract_2026-11-16.txt). The
folder is overwritten by the next contract test in the main folder; the output records an md5 over its
input files (`202859e7…`), and the report folder's run of 2026-11-17 has the same files.

### 3.1 Same picture as the pilot

| | Pilot (4 samples, 16 chromosomes) | Test set (2 samples, 4 chromosomes) |
|---|---:|---:|
| bins | 2,414 | 788 |
| windows | 221 | 58 |
| single-bin windows | 147 | 32 |
| windows inside segments flat in every sample | 209 | 51 |
| windows mixing a gain and a loss bin of one sample | 6 | 2 (one is XV:705,835-715,846 again) |
| windows carried by the parent | 43 | 14 |
| windows carried by the evolved clone(s) only | 124 | 27 |
| windows passing no index rule (weak losses) | 54 | 17 |
| Spearman correlation of bin log2, evolved clone vs parent | 0.23 to 0.25 | 0.25 |
| non-flat germline segments | 8 (in 3 samples) | 1 (chr I in CBR110) |

The 14 parent-carried windows are the same engineered deletions and subtelomeres as on the pilot (SNQ2,
YCF1, PDR15, YOR1, AUS1, PDR5, PDR10, YRF1 ends). The CBR110-only windows are again mostly chromosome-end and
scattered +0.3 to +0.7 bins: the library profile of §2.6 survives the subsampling, as expected since the test
reads are cut from the same SRA runs (*inferred*).

### 3.2 The truth CNV: here the `ci` filter helps

| Route | What the user would see |
|-------|-------------------------|
| CBS (`.md.cns`) | **3 segments** on chr I: 0-45,042 (9 bins, +0.507), 45,042-155,146 (22 bins, +0.204), 155,146-230,218 (15 bins, +0.465) |
| after `ci` (both call files) | **1 segment**: I:0-230,218, 46 bins, +0.348, fold change 1.27, `cn` 3 (all three parts have `ci_lo > 0`) |
| Windows | **7 windows** covering 26 of 46 bins, all passing the index rule in CBR110 |

The chromosome has the same shape in both data sets (median bin log2 per 50 kb, CBR110):

| | 0 kb | 50 kb | 100 kb | 150 kb | 200 kb |
|---|---:|---:|---:|---:|---:|
| Pilot | +0.46 | +0.30 | +0.13 | +0.49 | +0.44 |
| Test set | +0.44 | +0.27 | +0.13 | +0.44 | +0.47 |

So the dip in the middle of chr I (about 100-150 kb, +0.13) is in the data both times, but CBS splits it out
only on the test set (why the two runs differ is *not checked*; the bins and the GC fit differ because the
test genome is four chromosomes). The `ci` filter then turns three gains back into one whole-chromosome
gain, the truth. On the pilot the same filter hid the rDNA (§2.1): it helps when the neighbours are all
truly up, and harms when a long neighbour is "up" only by +0.02.

### 3.3 Single-bin deletions: invisible to segments, caught by bintest

The strain's gene deletions are single 5 kb bins (SNQ2 IV:465,587-470,593 at log2 -3.5 to -4.0, PDR10
XV:931,101-936,107 at -2.7 to -3.1, PDR18 XIV at -2.3 to -2.7 on the pilot; the URA3 gain at +1.9 to +2.1).
With `min.width = 2` none of them can be a CBS segment, and none is. Every one of these windows holds a
`.md.bintest.cns` bin of at least one sample on both data sets (column `has_bintest`; per-sample presence
not counted yet). These are background here, but a
single-gene deletion acquired during evolution would look exactly like them: **an event definition built
on segments alone would miss it; segments plus bintest bins would not.**

### 3.4 What the test set adds

- The pilot's conclusions hold on the release test set at a third of the size: windows are mostly
  single bins, flat in segments, parent background or the evolved library's profile.
- The truth CNV is one row through the call files on both sets, but through `.md.cns` only on the pilot.
  Neither the plain segments nor the `ci`-merged ones are right in every case (§2.1 and §3.2).
- Gene-sized events (one bin) exist in this strain and only bintest sees them among CNVKit's outputs.

## 4. Options for a cohort event

Measured by [`cn_event_definition/compare_event_options.py`](cn_event_definition/compare_event_options.py),
outputs [`options_pilot_2026-09-09.txt`](cn_event_definition/options_pilot_2026-09-09.txt) and
[`options_test_contract_2026-11-16.txt`](cn_event_definition/options_test_contract_2026-11-16.txt). Every
option gives each sample the mean bin log2 over the row (fold change = 2^mean), so the columns are comparable.
"Changed" = the index rule, log2 < -0.4 or > 0.3, on that mean. A row is **evolved** when an evolved sample is
changed and the parent is not changed the same way, **parent** when the parent and an evolved sample are
changed the same way (strain background, §2.6).

### 4.1 The options

| | Row = | Source |
|---|---|---|
| **W** | today's window: bins with \|log2\| >= 0.3 in any sample, touching bins joined | `cn_cohort_collapsed.csv` |
| **B** | W, only windows overlapping a changed germline segment (hand-over option b) | + `.md.germline.call.cns` |
| **C** | W, but a window never joins a bin >= +0.3 and a bin <= -0.3 of one sample (option c) | `cn_cohort_full.csv` |
| **A** | union over samples of changed segments, same direction joined (option a) | `.md.germline.call.cns` |
| **A0** | the same | `.md.cns` (CBS, before the `ci` merge) |
| **A+** | the same, a segment counts when it is changed in **either** file | both |
| **A+cn** | A+, but segments are joined only when their integer copy number is equal (`ceil(2 * 2^log2)` above the gain cut-off, as CNVKit), not merely their direction | both |
| **D** | per evolved sample: changed `.md.cns` segments plus changed `.md.bintest.cns` bins outside them, minus what the parent carries the same way; union over evolved samples | `.md.cns`, `.md.bintest.cns`, bins |
| **D2** | D with the parent test made relative (evolved minus parent must pass the rule) | same |

### 4.2 Counts

| Option | Pilot rows | single-bin | evolved | of which one clone only | parent | Test-set rows | evolved | Truth chr I (pilot / test) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| W | 221 | 147 | 124 | 75 | 43 | 58 | 27 | 5 pieces / 7 pieces |
| B | 12 | 7 | 8 | 7 | 2 | 7 | 7 | 5 / 7 pieces |
| C | 228 | 154 | 131 | 79 | 44 | 60 | 29 | 6 / 7 pieces |
| A | 4 | 0 | 2 | 2 | 2 | 1 | 1 | **1 row / 1 row** |
| A0 | 5 | 0 | 3 | 3 | 2 | 2 | 2 | 1 row / 2 pieces |
| **A+** | **5** | 0 | **3** | 3 | 2 | **1** | **1** | **1 row / 1 row** |
| A+cn | 10 | 0 | 3 | 3 | 7 | 1 | 1 | 1 row / 1 row |
| D | 30 | 22 | 30 | 4 | 0 | 9 | 9 | 1 row / 2 pieces |
| D2 | 46 | 40 | 26 | 3 | 20 | 14 | 9 | 1 row / 2 pieces |

("parent" for W and C includes the 3 windows only the parent carries.)

What a user would see:

- **A+ on the pilot**, all 5 rows: I:0-230,218 whole chromosome (CBR110 1.28, others 1.00 to 1.02);
  IX:389,900-439,888 right end (CBR110 1.28); XIII:0-54,966 left end (CBR110 1.27); and two strain-background
  rows, the rDNA XII:449,240-494,164 (5.5 to 7.2 in all four) and the XII right end (1.5 to 1.8 in all four).
  **On the test set**, one row: I:0-230,218, CBR110 1.27, parent 1.00. Same counts under the symmetric
  ±0.3 rule.
- **A** loses the XIII left end (swallowed by the `ci` merge, §2.1); **A0** cuts the test set's chr I in two
  (the +0.20 middle, §3.2). A+ keeps what each gets right.
- **A+cn** (asked 2026-11-17) gives the same 3 evolved rows on the pilot and the same 1 row on the test set:
  every changed segment of an evolved clone is a single-copy gain (`cn` 3), so equal copy number and equal
  direction coincide. It differs only at the rDNA, which it splits into 7 overlapping rows, one per copy
  number (4, 13, 56, 62, 66, 106): at high copy the integer copy number follows the noise of the fold
  change (28 vs 33 vs 53), so the four samples' rDNA never agree, and rows from different samples cover
  the same bins. Strict copy-number matching therefore costs nothing on single-copy events and breaks
  multi-copy ones; joining by direction and showing each sample's fold change on the row avoids both.
- **D** adds single bins to A+. Of its 30 pilot rows only 4 are changed in one clone (I, IX, XIII and the
  bin XIV:194,834-199,830, CBR110 0.57); the other 26 are bins at fold 1.4 to 1.8 shared by two or three
  clones, 15 of them within 20 kb of a chromosome end: the evolved libraries' profile of §2.6. On the test set
  its 7 extra bins are the same positions (IV:0, VII:0, XV:0, XV:595 kb, ...). D also carries one bin that
  looks real and that no segment can hold: Doxorubicin16-R2b III:306,568-316,620, fold 0.09 in that clone
  only (2 bins, genes PAU3 ADH7 RDS1 AAD3), counted as two clones only because CBR110 is at 1.40 there.
- **D2** is worse than D: at the strain's deletions the parent's depth is near zero too, so the difference
  is noise and the deletions come back (YCF1, AUS1, PDR18 ... as "parent" rows).
- **B** keeps 12 windows but still cuts the truth into 5 to 7 pieces: filtering windows does not repair them.
- **C** answers the direction question of §2.5: it removes the 6 mixed windows (pilot) at the cost of 7 more
  rows, and changes nothing else.

### 4.3 One cut-off rule or two

Builder |log2| >= 0.3 vs index -0.4 / +0.3 vs CNVKit's tumour default -0.25 / +0.2 (section 2 of each output):

| Option | index | symmetric ±0.3 | tumour | 
|---|---:|---:|---:|
| A+ pilot / test | 5 / 1 | 5 / 1 | 7 / 1 |
| D pilot / test | 30 / 9 | 31 / 9 | 27 / 6 |

On segments the index and the symmetric rule give the same rows; the builder's extra loss band (-0.4 to
-0.3) only matters for single bins (the 54 weak-loss windows of W). The tumour rule adds the weak +0.2
segments of §2.1 (VI, the II ends) and the NODRUG XII arm made by the `ci` merge. **One rule is enough**;
the index rule is the one the page already colours with.

## 6. Runs of adjacent bins with the same copy number (asked 2026-11-17)

The user's alternative: join only touching bins that have the same integer copy number. Measured by
[`cn_event_definition/bin_cn_runs.py`](cn_event_definition/bin_cn_runs.py), outputs
[`bin_cn_runs_pilot_2026-09-09.txt`](cn_event_definition/bin_cn_runs_pilot_2026-09-09.txt) and
[`bin_cn_runs_test_contract_2026-11-16.txt`](cn_event_definition/bin_cn_runs_test_contract_2026-11-16.txt).
Each bin gets a copy number from its own log2 (index rule; above the gain cut-off `ceil(2 * 2^log2)`, as
CNVKit does), per sample.

**Bin noise** inside each sample's flat segments: robust SD (1.4826 × MAD) 0.05 to 0.17 on the pilot, 0.06
and 0.15 on the test set; plain SD 0.23 to 0.34 (heavy tails). With no true change, 2 to 9 % of a sample's
bins still read as a gain (> +0.3), 1 to 2 % as a loss: tens to a couple of hundred bins per genome.

**The truth chr I gain** (true level about +0.35, fold 1.27) in CBR110, whose robust SD is 0.17 (pilot):
per-bin copy numbers along the chromosome read `4343333333333222232322222222222343344323333324` on
the pilot. Because the true level lies just above the 0.3 cut-off and within one SD of it, about a third
of the bins fall to 2 and some rise to 4. Same-cn runs on chr I: **13 on the pilot, 14 on the test set**
(longest 10 and 4 bins); with CNVKit's tumour cut-offs 14 and 12.

**Genome-wide**, per sample (pilot, index rule): 68 to 220 runs, 61 to 175 of them a single bin, at most
10 runs of 3 or more bins.

So the rule is too strict for this coverage, in the sense the question suspected: it cuts a real event
into pieces at every noisy bin and still produces many single-bin runs from noise. The reason is that it
decides bin by bin, where one bin's SD (about 0.15) is half the size of a one-copy change of this clone
(0.35). Segmentation decides on the mean of many bins, whose error shrinks with their number (for 46 bins
about 0.17 / √46 ≈ 0.025, *inferred*), which is why CBS returns chr I as one segment. A same-cn rule
would work on the **segments** (option A+ already joins touching changed segments of the same direction),
not on bins.

## 5. Decision (user, 2026-11-18)

Decided in the session of 2026-11-18 after the comparisons of §4 and §6, and built the same day: the builder
`bin/cn_changed_regions.py` (benchmarked, §5.2) runs in `BUILD_CN_MATRIX`, and the report reads its CSV.

### 5.1 A copy-number event is a "changed region" (option A+)

Per sample, take the CNVKit segments that the index rule calls changed (log2 < -0.4 loss, > +0.3 gain) in
**either** `.md.cns` (raw CBS segments) **or** `.md.germline.call.cns` (the same segments after
`call --filter ci`). Over all samples, join segments that overlap or touch **and change in the same
direction**. A region's ends are those of the furthest-reaching segment in it. Each sample's fold change over
the region is `2^(mean log2 of its .md.cnr bins in the region)`, so every sample has a value on every row,
whether or not its own segment was changed there.

Pilot: 5 regions (3 evolved, 2 strain background); test set: 1 region, the truth CNV whole (§4.2).

**The join over all samples was replaced on 2026-11-23 by a join per sample and a cut across samples (§5.10):
pilot 6 regions, test set unchanged.** The rest of this section (the two files, the cut-off rule, the
per-sample values) stands.

### 5.2 Benchmark: `.md.cns` alone (A0) is reported next to A+

A0 (the same rule on `.md.cns` only) is kept as the benchmark. The research script prints both
(`compare_event_options.py`), and when the pipeline builds regions, its pilot and test-set rows are compared
with A0 and A+ from that script; every row where they differ is listed and explained. Today they differ in
one place: the test set's chr I, one region under A+, two pieces under A0.

**Builder benchmark (measured 2026-11-18).** [`benchmark_regions.py`](cn_event_definition/benchmark_regions.py)
runs `bin/cn_changed_regions.py` on an outdir and compares its rows with A+ and A0; outputs
`benchmark_pilot_2026-09-09.txt` and `benchmark_test_contract_2026-11-16.txt`. Pilot: 5 rows, all equal to
A+ (chromosome, start, end, direction) and to A0. Test set: 1 row, equal to A+; A0 has the two chr I pieces
instead (0-45,042 and 155,146-230,218), the one known difference. Per-sample log2 differs from the research
script by at most 0.00007, rounding (the builder averages the `.md.cnr` bins, the research script the
4-decimal `cn_cohort_full.csv`). Both outputs were re-run on 2026-11-23 with the rule of §5.10 and now show
the pilot's one difference from A+ and A0 (the XII row cut in two); the figures of this paragraph are those of
2026-11-18.

### 5.3 Why both files (measured, `options_*` §3, `pilot_2026-09-09.txt` §A)

| Event | germline only (A) | `.md.cns` only (A0) | both (A+) |
|---|---|---|---|
| CBR110 chr I gain, test set | 1 row | **2 pieces** (0-45 kb, 155-230 kb; the +0.20 middle is not called) | 1 row |
| CBR110 XIII:0-54,966 gain (fold 1.27) | **missing** | found | found |
| rDNA XII:449,240-494,164 | found, **only through one sample** | found | found |
| Rows, pilot / test set | 4 / 1 | 5 / 2 | 5 / 1 |

- **XIII is lost by the `ci` merge.** In CBR110's `.md.cns` the 11-bin gain at +0.348 (ci +0.323..+0.410)
  sits next to a 174-bin segment at +0.020 whose 50 % interval (+0.007..+0.031) is above 0. Both are level
  +1 to the filter (§1.4), so it merges them into XIII:0-924,431 at +0.040, below the cut-off.
- **The rDNA survives the germline file only by luck.** Three of the four germline files merge it into the
  XII arm (one segment over 449-1,078 kb at +0.17 to +0.21); only Carmaphycin-R9-2's keeps it as its own
  segment (+2.589). Option A finds the rDNA because rows are joined across samples. A cohort in which every
  sample merges it would show no rDNA row.
- **The test set's chr I is split by CBS** around a low-reading middle (§3.2) and joined again by the `ci`
  merge.

Cost of the second file: none in data (the CN-matrix step already receives every `.cns` from the batch step
and the germline file, `subworkflows/local/mutation_report/main.nf`, *source*) and one sentence in the user
docs. *Inferred*, not measured: the A0 split would recur for a partial-chromosome event with a low-reading
stretch inside; neither data set has one.

### 5.4 Why not the CNVKit VCF or an integer copy number

Measured with [`segment_provenance.py`](cn_event_definition/segment_provenance.py), outputs
`provenance_pilot_2026-09-09.txt` and `provenance_test_contract_2026-11-16.txt`:

- **The segments are built from the bins.** On every sample of both sets, every `.md.cns` segment starts and
  ends on a `.md.cnr` bin edge, its `probes` equals the bins in its span, its log2 is the weighted mean of
  those bins (largest difference 0.0000), and every bin lies in a segment. A region's per-sample fold change
  from the bins is therefore the same quantity CNVKit puts on a segment.
- **The VCF is the germline file, one record per segment with cn != 2** (pilot 5 / 2 / 0 / 1 records, test
  set 1 / 0, each matching a segment's end, log2, bins and cn). It is one sample per file, after the `ci`
  merge, with CNVKit's tumour cut-off (cn 3 from +0.2, so CBR110's chr VI at +0.21 is a record), and with
  `GT 0/1` and `CN` on a scale where 2 is normal. That scale assumes a diploid genome; we do not pass
  `--ploidy` and do not always know the strain's ploidy. The report therefore uses log2 and fold change,
  which assume nothing about ploidy.
- **Integer copy number as the join rule** (A+cn, §4.2) gives the same evolved rows and splits the rDNA into
  7 overlapping rows; on bins (§6) it cuts the truth into 13 or 14 pieces.

### 5.5 What the report shows

Since 2026-11-25 the regions are the CNV rows of the *Mutations* table only (`merged_mutation_table.md`); the
separate table described below was taken out of the page. The CSV is unchanged.

- **"Changed regions"** replaces the *Changed windows* table. One row per region: chromosome, start, end,
  length, bins; per sample: fold change, log2, called direction (gain / loss / none), and the 50 % interval
  from `.md.cns` where one segment covers the region; a "carried by" column (parent too / evolved only /
  one clone); the genes for short regions; a source column (which sample and file found it).
- **As built (`bin/cn_changed_regions.py`, 2026-11-18), three details differ from the line above:**
  - The interval is given only when the sample's `.md.cns` segment spans **exactly** the region. A longer
    segment that merely covers it describes other bins too: on the pilot's XII right end CBR110's covering
    segment reads +0.001..+0.034 next to a region mean of +0.83.
  - The pipeline has no notion of a parent (the sample sheet names none), so "carried by" is
    `samples_called` (how many samples the rule calls in the region's direction) plus
    `differs_between_samples` (yes when some are and some are not), the same idea as the SNV table's
    filter. Parent-relative wording waits for a parent column, if the sample sheet ever gets one.
  - Genes are not in the CSV; the report adds them from its GFF3, as for the other tables.
- **Strain background stays in the table**, hidden by a *Differ between samples* style filter, as in the SNV
  table since 2026-11-10.
- **One cut-off rule**, the index rule, for the regions, the colours and the *Whole chromosomes* table.
- **Downloads:** the regions CSV replaces the windows CSV (file name chosen when it is built); the *All bins
  CSV* (`cn_cohort_full.csv`, every `.cnr` bin) stays as it is. The *Whole chromosomes* table (TIDDIT or
  CNVKit) is unchanged.
- With the windows gone from the report, the question of §2.5 (bins of opposite direction joined) no longer
  reaches a user; option C is not needed.
- To update when it is built: the scripts that read `cn_cohort_collapsed.csv`
  (`docs/benchmarking/ottilie_xenobiotic_ale/04_validate/validate_all.py`,
  `cn_sv_gene_annotation/measure_cn_gene_overlap.py`), and `cn_sv_gene_annotation.md`, whose gene counts are
  per window.

### 5.6 Not now

- **Short changes** (`.md.bintest.cns`, the only route to the Doxorubicin16-R2b III:306-316 kb deletion,
  §3.3, §4.2 D): a possible optional second tier, not part of the first version. Not only single bins: the
  strain's 2-3 bin gene deletions are not regions either, and the bintest file holds a bin in every one of them
  (§5.8). Smaller CNVKit bins were measured and rejected (§5.9); a scan for runs of zero read depth, for
  haploid samples, is the roadmap's candidate for short deletions (`roadmap.md` → CNV).
- **Copies = ploidy x fold change**, from the sample sheet's `ploidy`: a roadmap row, built only if bench
  scientists ask for it (`roadmap.md` → CNV).

### 5.7 Open, not measured here

Why the evolved libraries share a depth profile (library and run metadata); why CBS splits the test set's
chr I but not the pilot's; whether the chr I gain's fold change of 1.27 to 1.28 (below the 1.5 of 2 → 3
copies) says something about the clone. None changes the decision. Seen 2026-11-19, not checked: at 1,000 bp
bins (§5.9) a region at VIII:211,865-216,862 (the CUP1 tandem array) reads fold change 5.06 in the parent and
3.44 to 3.84 in the three evolved clones (`bin_sizes_pilot_2026-09-09_cns_only.txt`); a change in array copy
number would be biology, but it is not a region at 5,000 bp.

### 5.8 What became of the old windows, and what the pilot adds (measured 2026-11-18)

Script [`windows_to_regions.py`](cn_event_definition/windows_to_regions.py), outputs
`windows_to_regions_test_contract_2026-11-16.txt` and `windows_to_regions_pilot_2026-09-09.txt` (each names the
md5 of the windows CSV and of the regions CSV it compares). For every changed window of the old table it asks
whether a region now covers it, and if not, why: the window is one bin (CNVKit never makes a one-bin segment), or
no sample has a changed segment there in either file. Classes as in §4 (*parent* = the parent and an evolved
sample changed the same way).

| | Test set: windows | covered by a region | dropped, 1 bin | dropped, no changed segment | dropped, with a bintest bin |
|---|---|---|---|---|---|
| evolved | 27 | 7 (all chr I, the truth) | 9 | 11 | 8 of 20 |
| parent | 14 | **0** | 5 | 9 | **14 of 14** |

| | Pilot: windows | covered by a region | dropped, 1 bin | dropped, no changed segment | dropped, with a bintest bin |
|---|---|---|---|---|---|
| evolved | 124 | 12 | 75 | 37 | 33 of 112 |
| parent | 40 | 2 (the rDNA, the XII right end) | 15 | 23 | 38 of 38 |
| parent only | 3 | 0 | 2 | 1 | 3 of 3 |

**The 14 windows the test set's parent carries are all gone from the table**, and none is a mutation: both
samples have them, at the same fold change. They are:

- **The strain's engineered deletions** (ABC16 "Green Monster": ABC transporter genes replaced by a cassette;
  fold change CBR110 / NODRUG): SNQ2 (IV, 0.06 / 0.08) and PDR10 (XV, 0.14 / 0.14), one bin each; YCF1 (IV), PDR15 (IV), YOR1
  (VII), AUS1 (XV) and PDR5 (XV), 2-3 bins at 0.39 to 0.58. A 2-3 bin window near 0.5 is a deletion shorter than
  the window, averaged with the intact part of its bins (*measured* against the reads since 2026-11-19: read
  depth 0 over each gene, §5.9).
- **One-bin and short gains and losses shared by both samples**: IV:1.10 and 1.21 Mb (1.3 to 1.6), IV:1.51 Mb
  (4 bins, 1.62 / 1.26), VII:0.54 Mb (MSP1 ERV1), XV:0.12 Mb (ITR2), XV:0.19 Mb (DSC2 THP1), and the XV right
  end at 1.08 Mb (PAU21, YRF1-8: subtelomeric repeats, 1.90 / 1.54).

So the gene deletions the old table showed as "changed in both samples" are not regions: CNVKit's segmentation
(CBS, `alpha 1e-6`) does not cut a 5-15 kb dip out of a 1.5 Mb chromosome. The *Differ between samples* filter
would have hidden them anyway (strain background), but the same blind spot applies to a short deletion that
arose in an evolved clone: **a change shorter than about 3 bins (15 kb) reaches the report only through the
All bins CSV.** Every one of the 14, and every one of the 38 parent-carried windows the pilot drops, holds a
`.md.bintest.cns` bin in at least one sample, so the optional bintest tier of §5.6 is the way to bring them back.

**The pilot has more regions than the test set, as it should:** 5 against 1, from 4 samples on all 17 contigs
(the test set has 2 samples on I, IV, VII, XV and Mito).

| Region | Fold change CBR110 / Carmaphycin / Doxorubicin / NODRUG | Reading |
|---|---|---|
| I:0-230,218 (whole chromosome) | 1.28 / 1.02 / 1.01 / 1.00 | the truth CNV, CBR110's chr I gain, as in the paper |
| IX:389,900-439,888 (right end) | 1.28 / 1.09 / 1.08 / 1.03 | CBR110 only; not in the truth set; **open**: raw depth is raised there too, no SV breakend (§5.9) |
| XIII:0-54,966 (left end) | 1.27 / 1.08 / 1.07 / 1.06 | CBR110 only; not in the truth set; **open**: raw depth is raised there too, no SV breakend (§5.9) |
| XII:449,240-494,164 (rDNA) | 5.53 / 6.02 / 6.02 / 7.17 | every sample: strain background (rDNA copy number against the one-copy reference) |
| XII:1,063,202-1,078,177 (right end) | 1.78 / 1.71 / 1.54 / 1.53 | every sample: strain background (subtelomere) |

The truth set (`pilot_truth_set.csv`, from the paper) lists one copy-number change for these clones, the chr I
gain in CBR110; the IX and XIII ends in CBR110 are calls
of this pipeline that no source confirms (*measured* as CNVKit segments; the read-depth check of §5.9 neither
confirms them nor rules them out). *Differ between samples* leaves the three CBR110 rows.

### 5.9 Read depth, and the bin size (measured 2026-11-19; 5,000 bp kept, user, 2026-11-20)

Two questions, after §5.8: are the strain's deletions, and the IX and XIII ends in CBR110, in the reads; and
would smaller CNVKit bins bring the short changes back into the table.

**Read depth** ([`depth_check.py`](cn_event_definition/depth_check.py), outputs `depth_check_pilot_2026-09-09.txt`
and `depth_check_test_contract_2026-11-18.txt`): mosdepth's mean depth per 500 bp window
(`reports/mosdepth/<sample>/<sample>.md.regions.bed.gz`, the QC table's input), divided by the sample's median
window depth over the nuclear contigs. It is a second measurement next to CNVKit: no GC correction, no reference,
no segments.

- **The 16 ABC16 deletions are real in every sample.** Each of the 16 genes (ADP1, AUS1, BPT1, NFT1, PDR5, PDR10,
  PDR11, PDR12, PDR15, PDR18, SNQ2, VMR1, YBT1, YCF1, YOL075C, YOR1; list *assumed* from Suzuki et al. 2011, the
  depth is what confirms it) reads 0.00 inside and 0.78 to 1.18 within 10 kb on either side, in all 4 pilot
  samples; the 8 on the test set's contigs read 0.00 inside and 0.77 to 1.09 beside. They are 3 to 5 kb losses with a known answer, and the
  report's table shows none of them.
- **Chr I in CBR110 is in the reads:** 1.31 over the chromosome, against 0.99 to 1.03 in the other samples.
- **The IX and XIII ends in CBR110 stay open: raw depth neither confirms them nor rules them out.** Depth
  inside / outside the region: IX 1.25 in CBR110 against 1.06 to 1.11 in the others; XIII 1.38 in CBR110, 1.28
  in Doxorubicin16-R2b (where CNVKit calls nothing), 1.13 and 1.07 in the other two. For scale, chr I, the known
  gain, reads 1.31. The yardstick (part 4 of the pilot output: the last 50 kb of each of the 32 nuclear chromosome
  ends against the next 50 kb, and 200 inner 50 kb tiles against their neighbours): in CBR110 the XIII left end
  (1.39) is the highest of its 32 ends and the IX right end (1.25) is the third, 3 of 32 ends reach 1.25,
  and the 99th percentile of its tiles is 1.24. So at 50 kb the two ends are not within CBR110's usual swing; the
  0.6 to 1.8 swing of the evolved libraries from one 5 kb step to the next (the shared profile of §2.6) is the
  wrong scale to judge them by. Against a real gain: the same two ends are also raised, less, in the other
  evolved libraries (XIII left is the highest end of Doxorubicin16-R2b at 1.22 and the third of
  Carmaphycin-R9-2 at 1.12; none in the parent above 1.11), which is what the shared profile, strongest in the
  noisiest library, would give (*inferred*); and no SV call in CBR110 has a breakend within 10 kb of either inner
  edge (the one call near IX:389,900 is a TIDDIT breakend in Carmaphycin-R9-2). The IX edge falls inside YIR019C
  (IX:389,572-393,675; FLO11 by its SGD name, the GFF3 gives none; a repeat-rich gene), where the 5 kb step reads
  2.42. Raw depth is not GC-corrected. What would settle it is not done: a GC-corrected depth, or the paper's
  supplement.

**Where the bin size comes from (source):** `cnvlib/batch.py:85-115` in the pipeline's CNVKit 0.9.10 container
(§1.2). With normal BAMs, `autobin` picks the size from depth at 50,000 bp of reads per bin (`bp_per_bin`);
with none, as here (`--normal` with no files: a flat reference), it is fixed at 5,000 (comment: "OK down to
10x"). Sarek passes no size. `--target-avg-size N` in `CNVKIT_BATCH`'s `ext.args` would change it; CNVKit
divides each contig into the whole number of equal bins nearest N, hence bins of 4,979 to 5,026 bp on the pilot's nuclear contigs (`targets.target.bed` of the 5,000 bp re-run below).

**Bin-size test** ([`bin_size_test.sh`](cn_event_definition/bin_size_test.sh) re-runs the pipeline's two CNVKit
commands in its container with `--target-avg-size`; [`score_bin_sizes.py`](cn_event_definition/score_bin_sizes.py)
builds the regions with `bin/cn_changed_regions.py` and scores them; outputs `bin_sizes_{test_contract_2026-11-18,pilot_2026-09-09}[_cns_only].txt`).
The 5,000 bp re-run is byte-identical to the pipeline's `.cnr`, `.cns`, `.bintest.cns` and `.germline.call.cns`
for every sample of both outdirs (the `outdir:` line of each output: 8 of 8 and 16 of 16 files), and its regions
CSV has the md5 on record (test `be23fee0`, the snapshot;
pilot `d08a51ef`, §5.2). "Clean" = a loss region at most twice the gene's length; noise = robust SD of bin
log2 from neighbouring-bin differences.

| Pilot, 4 samples | known deletions clean, A+ / A0 (of 16) | chr I in CBR110, A+ / A0 | other regions shared / differ (A0) | bin noise, evolved / parent |
|---|---|---|---|---|
| 5,000 bp (now) | 0 / 0 | whole, 1 region / the same | 2 / 2 | 0.115 to 0.146 / 0.051 |
| 2,500 bp | 0 / 0 | whole, 1 region / 2 regions, 123 of 230 kb | 1 / 2 | 0.142 to 0.182 / 0.071 |
| 1,000 bp | 8 / 11 | whole, 1 region / 2 regions, 130 of 230 kb | 11 / **13** | 0.184 to 0.249 / 0.097 |

"Other regions" leaves out chr I and every region that overlaps a known deletion, clean or not. On the test set
the same: 0 at 5,000 and 2,500; at 1,000 bp 4 / 7 of 8 clean and 3 other regions differing (A0), all
gains in CBR110 only, none with an SV call. One of them, VII:813-823 kb, reads 1.43 inside / outside in raw depth,
above every 5 kb step around it (0.67 to 1.31, `depth_check_test_contract_2026-11-18.txt`); on the pilot the
same region is a gain in all three evolved libraries and not in the parent, so it is the shared profile, not a
change in CBR110 (*inferred*).

- **Smaller bins do find the deletions**, at 1,000 bp and with `.md.cns` alone: 3 to 4 kb regions at fold change
  0.00 in every sample.
- **2,500 bp finds none** (*measured*). Why (*inferred*): a cassette leaves 3 to 4 kb of zero depth, one whole
  bin at 2,500 bp, and CNVKit never makes a one-bin segment (`min.width = 2`, §1.2).
- **A+ breaks at small bins.** `call --filter ci` merges a deletion, the intact DNA beyond it and the next
  deletion into one segment (test chr IV: SNQ2 + 254 kb + YCF1 = 261 kb at log2 -0.70, cn 1), so A+ reports
  losses that do not exist: 108 to 317 kb at 1,000 bp (four on the pilot, two on the test set) and up to 895 kb
  at 500 bp (test set). A0 is not free of them either (pilot, 1,000 bp: a 317 kb loss on chr III in two samples,
  and chr I's gain in two pieces). Small bins would need a new rule, not a config line.
- **The noise is the library's, not the depth's.** Bin noise rises 1.6 to 2.0 times from 5,000 to 1,000 bp (about
  2.2 if it were read counts alone), and the evolved libraries are 1.9 to 2.9 times noisier than the parent at
  every size despite more depth, so sizing bins from depth (CNVKit's own rule) would not help. Of the 13 pilot
  regions that differ at 1,000 bp (counted from the A0 output's rows), 10 are gains in two or three evolved
  libraries and not in the parent, 2 are gains in CBR110 alone (VIII:513-563 kb, X:0-21 kb) and 1 is a gain in
  every sample but Doxorubicin16-R2b; 6 of the 13 sit at a chromosome end. That is the shared profile
  (*inferred*), not 13 mutations. *Differ between samples* would go from 3 rows to 16 (the outputs' "rows that
  differ" line; under A+ the 13, chr I and two of the false long losses), with one known-real change among them.
- **Mito**: at 1,000 bp one Mito bin of 86 (GC 0.318) passes CNVKit's GC mask and becomes a shared "gain" of fold
  change 9 to 20 (the outputs' "Mito bins kept" line; `cnvkit_gc_bin_mask.md`).

**Decision (user, 2026-11-20): bins stay at CNVKit's 5,000 bp.** Smaller bins trade the blind spot for
evolved-only gains (12 on the pilot, read as the libraries' shared profile, *inferred*), the rows a user acts on. What a row can and cannot show, at 5,000 bp:

- **Edge precision: about one bin (5 kb).** A region's start and end are bin boundaries.
- **Detection limit: about 10 to 20 kb** (*inferred*; the shortest region in either outdir is 3 bins, 14,975
  bp). A row needs a segment of at least 2 bins (10 kb), and CBS
  (`alpha 1e-6`) seldom cuts one that short out of a long chromosome; whether it does depends on the change's
  height as well as its length (a shared 4-bin gain at IV:1.51 Mb has no segment, §5.8). Shorter changes reach
  only the *All bins CSV*.

For short deletions, the roadmap holds a scan for runs of zero read depth (`roadmap.md` → CNV): in a haploid
sample a deletion leaves no reads at all, whatever its length. The SV table does not stand in for it
([`sv_at_known_deletions.py`](cn_event_definition/sv_at_known_deletions.py), output
`sv_at_known_deletions_pilot_2026-09-09.txt`, *measured* 2026-11-20): the callers have a row at all 16 genes
(15 in the PASS matrix), none of them a deletion of the gene but junctions into the cassette, and the PASS
matrix calls them in 15, 13, 6 and 0 of the 16 genes depending on the sample, although every sample carries
all 16.

### 5.10 Rows that do not overlap: a join per sample, then a cut across samples (user, 2026-11-23)

**Why.** Under §5.1 the segments of all samples were joined by direction. Two things followed:

- A gain in one sample and a loss in another over the same place gave two rows whose coordinates overlap, and
  a sample's value on the other sample's row was its own event averaged over a span that is not its own
  (*ad hoc*, the builder of 2026-11-18 on a hand-made case like `tests/fixtures/cn_regions/`, not in a
  committed output: a loss of fold change 0.50 over 30 to 50 kb read 0.71 on the row of the other sample's
  gain over 20 to 60 kb).
- A row took the ends of the furthest-reaching segment of any sample. On the pilot the rDNA (XII:449,240 to
  469,206, a segment of every sample) was joined with the 25 kb to its right, where only Carmaphycin-R9-2 has
  a changed segment, and the row read fold change 5.5 to 7.2 (*measured*, the 2026-11-18 version of
  `benchmark_pilot_2026-09-09.txt`).

The user asked for rows whose coordinates do not overlap, so that a row is one place on the genome with one
level per sample.

**The rule, as built in `bin/cn_changed_regions.py`:**

1. Changed segments per sample and file, as in §5.1 (unchanged).
2. Per sample, join its changed segments of both files that overlap or touch and change in the same
   direction: the sample's own changed stretches. This is what keeps the test set's chr I gain whole (CBS
   cuts it in three, the germline file has one segment, §3.2).
3. Over all samples, cut at every end of every stretch. A row is an interval between two consecutive cuts
   that lies inside at least one stretch.
4. `direction` is `gain` or `loss` from the stretches the row lies in, `mixed` when one sample's stretch is a
   gain and another's a loss. `samples_called` counts the samples called in the row's direction (gain or
   loss on a `mixed` row); a `mixed` row always differs between samples.
5. Per-sample fold change, log2, call and interval as before (§5.5).

**Measured** (`benchmark_regions.py`, outputs `benchmark_pilot_2026-09-09.txt` and
`benchmark_test_contract_2026-11-16.txt`, re-run 2026-11-23):

| | Rows before | Rows now | Difference |
|---|---|---|---|
| Pilot | 5 | 6 | the XII row is cut at 469,206: the rDNA (4 bins, fold change 27.95 / 32.86 / 30.78 / 52.90 for CBR110, Carmaphycin, Doxorubicin, NODRUG) and the 25 kb to its right (5 bins, 1.51 / 1.55 / 1.63 / 1.45). The two rows cover the old one end to end; the other four rows are unchanged |
| Test set | 1 | 1 | none: the regions CSV has the md5 of 2026-11-18 (`be23fee0`) |

Both XII rows are called a gain in all four samples, so neither differs between samples. The rDNA row now
carries a 50 % interval for every sample, because each sample's `.md.cns` segment spans exactly the row.

**Cut without the per-sample join (ad hoc, not in a committed output):** cutting the raw segments of both
files breaks the test set's chr I gain into three rows (fold change 1.42 / 1.15 / 1.38), from the two files
of the same sample disagreeing. Step 2 is there for that.

**Tested** by `tests/build_cn_matrix.nf.test` on the hand-made files of `tests/fixtures/cn_regions/`: three
rows that do not overlap with a `mixed` one in the middle, a sample's own segments joined, the interval only
on an exact span, `.fai` order. Neither the test set nor the pilot has a `mixed` row or a loss row.

**Open, not measured:**

- **Slivers.** CNVKit's segment ends are good to about one bin (§5.9). When two samples carry the same event
  with ends one bin apart, the cut gives a one-bin row at each end. The pilot has one place where several
  samples have a segment (the rDNA), and there all four share both ends, so it says nothing about how often
  this happens in a larger cohort. If it does, the options are a minimum row width or snapping ends that lie
  within a bin of each other; neither is built.
- **One event, several rows.** A sample's long event comes out as several rows wherever another sample's
  event starts or ends inside it. Each row still carries that sample's level, and the rows touch.

**Not changed:** the two segment files, the cut-off rule, the CSV's columns and name, the *All bins CSV*, the
*Whole chromosomes* table. The per-sample stretches of step 2 are not published; whether they are the unit
to register in a database is left to the registration work (user, 2026-11-23).

### 5.11 Bins of 500 and 100 bp (measured 2026-11-25; decided 2026-11-26, see §5.12)

**Why.** ALEdb's copy-number view is said to use 100 bp bins (the user, 2026-11-25; which caller ALEdb runs
today was not checked, *assumed* to differ from CNVKit, the older ALE pipeline used CNVnator). The question:
what do CNVKit and the report's region rule give at that size, and is there one fixed bin size that serves
every experiment. The user prefers one fixed size over a size picked from depth.

**Runs.** [`bin_size_test.sh`](cn_event_definition/bin_size_test.sh) on the 4-sample pilot outdir
(`output_ottilie_pilot_2026-09-09`, CRAMs of trimmed reads, median coverage 43 to 163x) at 5,000, 1,000, 500 and
100 bp, 27 min on the 4-vCPU dev VM; scored by [`score_bin_sizes.py`](cn_event_definition/score_bin_sizes.py).
Outputs: `bin_sizes_pilot_2026-09-09_run_2026-11-25.txt` (rule A+, as the pipeline) and
`..._run_2026-11-25_cns_only.txt` (rule A0). The 5,000 bp run is again byte-identical to the pipeline's 16
CNVKit files. No pipeline run, no test-set run.

**These numbers do not continue the table of §5.9.** The CNVKit files of the 1,000 and 5,000 bp runs are the
same as on 2026-11-19 (same noise, same bins), but the regions are built by the builder of 2026-11-23, which cuts
rows at every sample's ends (§5.10): 1,000 bp gave 38 regions and 16 differing rows then, 61 and 25 now. Compare
sizes within one table only.

| Pilot, 4 samples | 5,000 bp (now) | 1,000 bp | 500 bp | 100 bp |
|---|---|---|---|---|
| nuclear bins per sample | 2,414 | 12,039 | 23,800 | 111,020 |
| regions, A+ | 6 | 61 | 118 | 774 |
| known deletions found / clean, A+ (of 16, every sample) | 0 / 0 | 14 / 10 | 16 / 8 | 16 / 9 |
| the same, A0 | 0 / 0 | 14 / 12 | 16 / 16 | 16 / 16 |
| chr I gain in CBR110, A+ | 1 region, whole | 1 region, whole | 1 region, whole | 20 regions, 122 of 230 kb |
| the same, A0 | 1 region, whole | 2 regions, 130 kb | 2 regions, 139 kb | 20 regions, 123 kb |
| other regions shared / differ, A+ | 3 / 2 | 23 / 23 | 48 / 56 | 221 / 518 |
| rows that differ between samples, A+ | 3 | 25 | 57 | 536 |
| bin noise, evolved / parent | 0.115 to 0.146 / 0.051 | 0.184 to 0.249 / 0.097 | 0.199 to 0.284 / 0.117 | 0.176 to 0.297 / 0.151 |
| Mito bins that pass the GC mask | 0 of 17 | 1 of 86 | 3 of 172 | 147 of 858 |
| size of one sample's `.cnr` | 0.1 MB | | | 4.9 MB |

("Clean", "other" and noise as in §5.9. One known real change differs between samples: the chr I gain.)

- **100 bp does not work with CNVKit's segmentation and this rule** (*measured*): 774 regions, 536 of them
  differing between four samples, and the one known gain broken into 20 pieces that cover half of the
  chromosome. Two thirds of the differing regions are losses or mixed (339 of 518; 11 of 56 at 500 bp, none at 1,000). A caller built for
  100 bp bins may do better; that says nothing about CNVKit at 100 bp.
- **500 bp finds all 16 deletions**, cleanly in every sample under A0 (3.0 to 4.9 kb at fold change 0.00).
  Under A+ 8 of them are swallowed by a long merged loss, the fault of `call --filter ci` described in §5.9.
- **1,000 bp misses 2 of the 16** (NFT1, YOL075C: no loss region in any sample) and merges 2 to 4 more.
- **The price is rows that differ between samples**: 3, 25, 57, 536. At 1,000 bp all 23 "other" differing
  regions are gains; at 500 bp 45 of 56. That is the pattern §5.9 read as the evolved libraries' shared profile
  (*inferred*, still not confirmed with a GC-corrected depth).
- **A fold-change rule for short regions would remove most of them**
  ([`strict_rule_probe.py`](cn_event_definition/strict_rule_probe.py), output
  `strict_rule_probe_pilot_2026-09-09_run_2026-11-25.txt`; a count on the scored regions, not a rule that was
  built or run): keeping an "other" region only when a called sample reaches fold change 0.5 or less, or 2.0 or
  more, leaves 1 differing region of 23 at 1,000 bp (XII:11,001-13,002, a gain of 2.02 in CBR110) and 6 of 56 at
  500 bp, while every known deletion reads 0.00 and stays. Applied to every region it would also drop the chr I
  gain (1.27), so such a rule has to depend on the region's length: the present thresholds for long regions, a
  strict one for short ones. Where "long" starts, and what it does on the test set, is not measured.
- **Noise** grows little below 1,000 bp in the evolved libraries (0.18 to 0.25, then 0.20 to 0.28, then 0.18 to
  0.30) and keeps growing in the parent (0.10, 0.12, 0.15).
- **Mito**: 147 of 858 bins pass the GC mask at 100 bp; `cnvkit_gc_bin_mask.md` has the row.
- **The report**: the bins CSV and the bin plot of a CNV row scale with the number of bins (5 times at 1,000 bp,
  10 at 500, 46 at 100).

**Limits.** One strain, four libraries, one sequencing run, 43 to 163x. A size chosen here is evidence for clonal
samples at this depth, not for a population sample or a low-coverage one. The scorer needed one fix for the 100 bp
run (a region in which a sample has no bin left printed an empty fold change).

**Decision: open.** To be reviewed with the user; §5.9's decision (5,000 bp) stands until then. *(Decided on
2026-11-26: §5.12.)*

### 5.12 Decision: 500 bp bins, regions from `.md.cns`, a strong filter in the page (user, 2026-11-26)

Reviewed with the user on the pilot rendered at 500 and at 100 bp. Decided:

1. **One bin size for every experiment: 500 bp** (`cnvkit_bin_size`, hidden; no size picked from depth). Since
   2026-12-02 the coverage plot of the report, built that day, is one more dependant of this value
   ([`coverage_view_design.md` §6](coverage_view_design.md)). 100 bp was
   the alternative asked about (ALEdb's view): it finds the same 16 deletions and nothing known beyond them, and
   gives 774 regions, the chr I gain in 20 pieces, 147 Mito bins through the GC mask, and a page of 4.5 MB for
   1.6 MB (§5.11; page sizes from the two preview renders, *ad hoc*).
2. **Regions from `.md.cns` only** (rule A0 of §5.9). At 500 bp the `--filter ci` file swallows 8 of the 16
   deletions into long losses (§5.11); with `.md.cns` alone all 16 are clean in every sample, and the regions cover
   6 % of the genome where both files gave 31 % (pilot, the builder run on the 500 bp CNVKit files of §5.11 with one
   and with two files; *ad hoc*, no committed script). At 5,000 bp the two rules give the same 6 rows on the pilot.
3. **Whole chromosomes are read from TIDDIT's table**, not from the regions. With `.md.cns` alone the chr I gain of
   CBR110-15-R3a is two regions (63 and 76 kb of 230; CBS cuts the weak gain around a low-reading middle), where the
   two-file rule gave one row for the contig. TIDDIT's number is a ratio of medians over 50 bp bins (contig over
   genome, times the sample's ploidy; `tiddit_coverage_analysis.determine_ploidy`, read in 3.6.1): 1.28 for chr I
   there, no correction and no test behind it, and because it is a median it does not move for a change over less
   than half of a contig.
4. **The cut-off rule stays** (-0.4 / +0.3 log2, fold change 0.76 / 1.23) for the regions and the CSVs. Looser
   cut-offs were counted on the same files: 0.81 / 1.15 gives 133 regions over 44 % of the genome, 0.93 / 1.07 gives
   141 over 73 % (two-file rule; *ad hoc*). Bins and segments are published without any rule for whoever needs
   weaker signals.
5. **The page opens on the strong changes**: a CNV row is listed when a sample called on it reaches fold change 0.5
   or less, or 2.0 or more; a filter of the page, switched off by one click, with both values editable (never looser
   than the cut-off rule). Nothing is filtered in the files. Pilot: 35 of the 110 regions, 7 of the 57 that differ
   between samples.
6. **A contig with bins over less than half of its length gives no region**: at 500 bp three Mito bins pass CNVKit's
   GC mask and would be a "gain" of 7 to 19 in every sample (`cnvkit_gc_bin_mask.md`).

**What the strong rows of the pilot are** (the 35, read from the region list; *inferred* from the loci, no
read-level check): the 16 deletions plus two more losses at 0.00 in every sample, the rDNA array (XII:451-469 kb,
32 to 61), CUP1 (VIII:212-216 kb, 4.5 to 7.2), subtelomeric and Ty stretches near 2, and among the 7 that differ
one loss at 0.00 in Doxorubicin16-R2b only (III:308-317 kb, 8 kb at the right end of the chromosome).

**Ploidy.** Fold change is depth against the sample's own baseline, so one copy more or less reads 0 / 2.0 in a
haploid, 0.5 / 1.5 in a diploid, 0.67 / 1.33 in a triploid and 0.75 / 1.25 in a tetraploid: the cut-off rule keeps
a one-copy change up to triploid and sits on it at tetraploid, and the page's default strong values are a
haploid's. The pilot and the test set are haploid; nothing here was measured on another ploidy. For a diploid the
reader sets the two values (about 0.6 and 1.4); from tetraploid up, and for a population sample, the bins and
segments files are the place to look for now. Strains up to tetraploid are fairly common; a pentaploid is rare and
usually unstable (the user, 2026-11-26).

**The SV callers do not cover what smaller bins would** (asked on 2026-11-26): none of the 16 deletions is a PASS
`DEL` of its gene in the pilot's SV table (§5.9 and `sv_at_known_deletions.py`; recounted on the current table:
10 have a breakend at one edge only, 1 lies in a 33 kb `DEL` of one sample, 5 have no row). Deletions of up to about
300 bp are the SV callers' range (26 of the 32 PASS `DEL` rows are 75 to 309 bp).

**The per-sample CNVKit page follows the same rule** (same day, after the user asked whether the bin size touches
it). Its rows came from CNVKit's VCF export, that is from `.md.germline.call.cns` and CNVKit's integer copy number
(cut-offs near fold change 0.84 and 1.15): at 500 bp 48, 43, 27 and 30 non-neutral calls in the four pilot samples
over 35, 30, 33 and 22 % of the genome, 7 to 9 of them longer than 100 kb, for 5, 2, 0 and 1 at 5,000 bp (counted
on the CNVKit files of §5.11, *ad hoc*). `.md.call.cns` is no better (up to 55 % of the genome). The page now lists
the regions the sample is called on (`cn_regions_vcf/<sample>.cn_regions.vcf` from the region builder: 102, 88, 73
and 51 rows), and the Samples table counts the same. CNVKit's VCF is published as before and is not the report's
call set.

**Limits.** One strain, four haploid clonal libraries, 43 to 163x. The test set (about 30x and 60x, five contigs)
gives 29 regions for 1; it says the code runs, not how 500 bp behaves at low depth, and no low-coverage library was
tried. Not built: a rule that depends on the length of a region, strong values derived from the samplesheet's
ploidy.
