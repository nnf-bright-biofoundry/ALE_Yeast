# CNVKit CN Matrices — `fold_change` reference

**Canonical reference** for the multi-sample copy-number matrices built from CNVKit output for ALE
analysis. Describes what the matrix scripts actually emit; grounded in
[`bin/build_cn_matrix.py`](../../../bin/build_cn_matrix.py),
[`bin/cn_cohort_matrix.py`](../../../bin/cn_cohort_matrix.py) and
[`bin/cn_changed_regions.py`](../../../bin/cn_changed_regions.py).

> **History:** earlier revisions of this doc recommended `absolute_cn = ploidy × 2^log2` and an integer
> `cn − 2 + ploidy`. Both are **gone from the code** — the matrices now emit a single ploidy-agnostic
> `fold_change`. Rationale below; the old ploidy-scale investigation is archived at
> [`docs/archive/cnvkit/cnvkit_ploidy_cn_scale.md`](../../archive/cnvkit/cnvkit_ploidy_cn_scale.md).

## The metric: `fold_change = 2^log2`

Every matrix column is derived from CNVKit's `log2` (the GC-corrected, centered
`log2(sample_depth / reference_depth)` — see *Derivation* below):

```python
fold_change = 2 ** log2          # bin- or segment-level, continuous (never rounded)
```

| `fold_change` | Meaning |
|---------------|---------|
| `1.0` | same depth as the reference baseline |
| `> 1` | copy-number **gain** |
| `< 1` | copy-number **loss** |

**Why `fold_change`, not `absolute_cn`:** it is the direct depth ratio — ploidy-agnostic, so it is
comparable across samples of *different* ploidy, and it needs no assumption CNVKit doesn't make.
CNVKit's integer `cn` always uses **`cn = 2` as baseline regardless of `--ploidy`** (its flat reference
and default thresholds are ploidy-agnostic — see
[`cnvkit_ploidy_behavior.md`](cnvkit_ploidy_behavior.md)), so an `absolute_cn = ploidy × 2^log2`
column implied a precision the tool doesn't provide and misled on haploid samples. Keeping the raw
`log2` **and** its `fold_change` means CN can always be re-interpreted downstream without re-running
CNVKit.

Each matrix therefore carries **two paired columns per sample**: `{sample}_log2` (raw signal) and
`{sample}_fold_change` (`2^log2`).

## Source files and the three matrix types

`build_cn_matrix.py` reads three CNVKit outputs per sample and produces:

| Output CSV | Source | Notes |
|------------|--------|-------|
| `cn_segments_call.csv` | `.md.call.cns` | per-segment; re-centered log2; has `p_ttest` (sensitive) |
| `cn_segments_germline.csv` | `.md.germline.call.cns` | per-segment; CI-filtered; no `p_ttest` (stringent) |
| `cn_chr_summary_call.csv` | `.md.call.cns` | one row per chromosome (dominant = largest-span segment) |
| `cn_chr_summary_germline.csv` | `.md.germline.call.cns` | one row per chromosome |
| `cn_call_vs_germline.csv` | both | rows where call vs germline `fold_change` differ by > 0.1 (only written if any) |
| `cn_bins_continuous.csv` | `.md.cnr` | bin-level (500 bp since 2026-11-26, `cnvkit_bin_size`), all samples share identical bin coords → directly stackable |

Segment CSV columns: `sample, chromosome, start, end, log2, fold_change, depth, probes[, p_ttest]`.
Chr-summary / bins CSV columns: coords + `{sample}_log2, {sample}_fold_change` per sample.

### Dual "call" vs "germline" matrices

The two segment sources come from CNVKit being called twice (a sarek design point — full detail in
[`cnvkit_sarek_dual_call.md`](cnvkit_sarek_dual_call.md)):

- **`.md.call.cns`** (sensitive): `cnvkit.py batch`'s internal call — re-centered log2, retains all
  segments, includes `p_ttest` for user-controlled filtering. Best for mixed-population/mosaic ALE
  samples where weak subclonal signals matter.
- **`.md.germline.call.cns`** (stringent): the separate `CNVKIT_CALL --filter ci` step, which merges
  neighbouring segments of the same confidence-interval level (nothing is reset to baseline;
  [`cn_event_definition.md` §1.4](../../dev-practices/cn_event_definition.md)), matches the exported VCF. Best for clonal samples with strong
  signal.

`cn_call_vs_germline.csv` reports where they disagree so you can pick empirically against a truth set.

### Changed regions (`cn_changed_regions.csv`)

Written by `bin/cn_changed_regions.py` in the same task (`BUILD_CN_MATRIX`), published as
`mutation_reports/data/cn_changed_regions.csv`. One row per region: the segments of `.md.cns` called changed by the report's rule (log2 < -0.4 loss, > +0.3 gain;
until 2026-11-26 the segments of `.md.germline.call.cns` too, dropped with the move to 500 bp bins, where its
confidence-interval merge joins a short change to its neighbour). A contig whose bins cover less than half of its
length gives no row (the mitochondrial contig). The same task writes `cn_regions_vcf/<sample>.cn_regions.vcf`, the
rows on which that sample is called as `<DUP>` / `<DEL>` records (`FOLD_CHANGE`, `FOLD_CHANGE_LOG`, `PROBES`,
`CALLED_IN`, `GENES`): the row list of the sample's CNVKit page in the report since 2026-11-26. A sample's
changed segments are joined when they overlap or touch and change in the same direction; the rows are then cut
at every sample's ends, so no two rows overlap (since 2026-11-23,
[`cn_event_definition.md` §5.10](../../dev-practices/cn_event_definition.md)). `direction` is `gain`, `loss`, or
`mixed` when one sample gains where another loses. Every sample has a value on every row:
`{sample}_fold_change` = 2^(mean `.md.cnr` bin log2 over the region), `{sample}_log2`, `{sample}_call`
(gain / loss / none by the same rule), and `{sample}_ci_lo`/`_ci_hi`, the 50 % interval of the sample's
`.md.cns` segment when it spans exactly the region. Fixed columns `chromosome, start, end, length,
chr_length, bins, direction` (`chr_length` from the `.fai`); after the samples `samples_called`, `differs_between_samples`
and `source` (`sample:cns` / `sample:germline`). The report's *Changed regions* table shows every row. Why both segment files and not the CNVKit VCF:
[`cn_event_definition.md` §5](../../dev-practices/cn_event_definition.md).

### Bin-level `.cnr` matrix

`.md.cnr` bins are uniform (about 500 bp) and identical across samples, so they stack into a samples × bins
matrix with no breakpoint merging. Continuous `fold_change` preserves fractional (subclonal/mosaic)
signal — best for heatmaps and clustering.

## Cohort collapse (`cn_cohort_matrix.py --collapse`)

**Not run by the pipeline since 2026-11-18**: the report's copy-number rows are the changed regions
(above), and `cn_cohort_collapsed.csv` is no longer published (outputs before that date carry it). The
pipeline runs `cn_cohort_matrix.py` without `--collapse` only, for `cn_cohort_full.csv` (every bin, the
report's *All bins CSV*). The option stays in the script for the benchmark scripts that rebuild the old
windows. What it does:

1. **Drop baseline bins** — a bin is baseline if **all** samples have `|log2| < 0.3` (`fold_change`
   ≈ 0.81–1.23); such bins are removed.
2. **Merge adjacent survivors** — consecutive non-baseline bins on the same chromosome
   (`row.start == prev.end`) merge into one region.

**Jensen's-inequality fix (important):** on merge, `log2` is averaged and `fold_change` is
**re-derived** as `2^avg_log2` — *not* averaged directly, because `mean(2^x) ≠ 2^mean(x)`
([`cn_cohort_matrix.py:74`](../../../bin/cn_cohort_matrix.py)). Averaging `fold_change` would bias the
merged value upward.

With `--fai`, a `chr_length` column is added for genomic context.

## Derivation (why `2^log2` is the depth ratio)

CNVKit's per-sample pipeline:

```
coverage → fix() [log2(sample/reference), GC-correct] → center_all() [median autosome log2 → 0]
         → segment() [CBS] → call() [threshold log2 → integer cn]
```

After centering, `log2 = 0` means "same depth as the median autosome" (the baseline), so
`2^log2 = sample_depth / median_depth` — the copy ratio relative to the reference. That ratio *is*
`fold_change`; multiplying by a ploidy to get "absolute CN" only holds under a clean-diploid assumption
CNVKit's flat reference doesn't encode.

**ALE always runs against a flat reference.** Every sample is germline (`status = 0`), so
`CNVKIT_BATCH` receives the sample as the sole input with an empty `--normal`, and `cnvkit.py batch`
builds its reference from the FASTA + targets alone — no pooled normals. `--cnvkit_reference` (a
pre-built `.cnn`) is left `null` and is hidden in the launch form (2026-09-01): supplying one would
redefine what `log2 = 0` means (depth relative to *that* pool instead of the sample's own median
autosome), so every `fold_change` in the matrices would change meaning relative to all Tier-1
validation, and its format is easily confused with the pipeline's own `*coverage.cnn` outputs. If a
pooled reference is ever wanted, treat it as a new CN scale, re-validated from the truth set.

## Files

- Scripts: [`bin/build_cn_matrix.py`](../../../bin/build_cn_matrix.py),
  [`bin/cn_cohort_matrix.py`](../../../bin/cn_cohort_matrix.py),
  [`bin/cn_changed_regions.py`](../../../bin/cn_changed_regions.py)
- Pipeline config: [`conf/modules/cnvkit.config`](../../../conf/modules/cnvkit.config)
- Dual call design: [`cnvkit_sarek_dual_call.md`](cnvkit_sarek_dual_call.md)
- Ploidy & VCF export: [`cnvkit_ploidy_behavior.md`](cnvkit_ploidy_behavior.md)
- Small-chromosome exclusion: [`cnvkit_small_chr_exclusion.md`](cnvkit_small_chr_exclusion.md)
- Archived ploidy-scale investigation: [`docs/archive/cnvkit/cnvkit_ploidy_cn_scale.md`](../../archive/cnvkit/cnvkit_ploidy_cn_scale.md)
