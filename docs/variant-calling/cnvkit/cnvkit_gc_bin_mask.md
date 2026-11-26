# CNVKit: the hard-coded GC bin mask (why Mito never appears)

**Verified 2026-08-27** by re-running `cnvkit.py fix` in the pipeline's container
(`quay.io/biocontainers/cnvkit:0.9.10--pyhdfd78af_0`) on the pilot's own coverage files.

## Summary

`cnvkit.py fix` silently drops every bin whose **reference GC fraction is outside 0.30–0.70**.
The bounds are constants in `cnvlib/params.py` (`GC_MIN_FRACTION = 0.3`, `GC_MAX_FRACTION = 0.7`,
commented "should not change between runs") and there is **no CLI override** — `--no-gc` skips the
GC *correction*, not this mask. Yeast mtDNA is ~17 % GC (our nuclear bins average 38 %), so **nearly
every Mito bin is dropped in every sample, in every run** (all 17 at 5 kb bins; 169 of 172 at the 500 bp bins the
pipeline uses since 2026-11-26, see below). From `.cnr` onward — segments, changed
regions, chromosome summaries, the CNV VCF, the IGV log2 track — the mitochondrial contig does
not exist for CNVKit. An empty `Mito` row in `cn_chr_summary_*.csv` means "never evaluated", not
"no change".

## The mechanism, traced

`cnvlib/fix.py::load_adjust_coverages` → `mask_bad_bins(ref_matched)` flags bins where

```python
(ref.log2 < -5) | (ref.log2 > 5) | (ref.spread > 1.0)
  | (ref.depth == 0)
  | (ref.gc > 0.7) | (ref.gc < 0.3)      # <-- the one that fires for Mito
```

Evidence from the pilot (4 samples, flat reference):

- `target.bed` / `targetcoverage.cnn`: 2,431 bins **including 17 Mito bins with real depths**
  (30–190×) — coverage *is* measured.
- `reference.cnn` (flat): `log2 = 0`, `depth = 1`, `spread = 0` for **every** bin, nuclear and
  Mito alike — so neither log2, depth, nor spread can discriminate. Mito bins carry
  `gc = 0.152–0.247`; nuclear bins ~0.34–0.38.
- Re-running `fix` verbatim prints `Keeping 2414 of 2431 bins` — exactly the 17 Mito bins gone;
  `--no-gc` / `--no-edge` / `--no-rmask` change nothing.
- Test set: `ottilie/v1` (4 nuclear chromosomes, no Mito) kept 788 of 788 bins, so the mask drops
  nothing nuclear in S288C; `ottilie/v2` (since 2026-11-11, Mito added) keeps 788 of 805, the 17 dropped
  being Mito (`CNVKIT_BATCH` log of the 2026-11-18 contract test).

## Smaller bins let a Mito bin through (measured 2026-11-19)

The mask tests each **bin's** GC, so it depends on the bin size. mtDNA averages ~17 % GC, but not every
stretch of it does. Re-running CNVKit on the pilot with `--target-avg-size` (research runs; the
pipeline moved from 5 kb to 500 bp on 2026-11-26; `docs/dev-practices/cn_event_definition.md` §5.9, outputs
`docs/dev-practices/cn_event_definition/bin_sizes_*.txt`, the "Mito bins kept" line of each bin size):

| Bin size | Mito bins kept |
|---|---|
| 5,000 bp (the pipeline until 2026-11-26) | 0 of 17 |
| 2,500 bp | 0 of 34 |
| 1,000 bp | 1 of 86 (Mito:15,958-16,956, GC 0.318) |
| 500 bp (the pipeline since 2026-11-26; test set 2026-11-19, pilot 2026-11-25) | 3 of 172 (GC 0.303 to 0.381) |
| 100 bp (pilot, 2026-11-25; `cn_event_definition.md` §5.11) | 147 of 858 |

The one bin that passes reads fold change 9 to 20, the mtDNA's copy number against the nuclear genome, and it
becomes a "gain" in every sample. It says nothing about mtDNA as a whole. So at the pipeline's 500 bp bins `.cnr`, `.cns` and the bins CSV hold three Mito bins and a segment over them
(pilot: fold change 7 to 19, where TIDDIT reads 0.3 to 10 for the contig). `bin/cn_changed_regions.py` therefore
leaves out a contig whose bins cover less than half of its length, so the report has no Mito CNV row; the CNVKit
chromosome summary and the CNV VCF are not filtered that way. Read Mito from TIDDIT.

## Consequences

- **CNVKit cannot report mitochondrial copy number in this pipeline** (three isolated bins at 500 bp are not a measure of it, see above). The pilot's one
  unmatched truth event (Doxorubicin16-R2b's petite-type mtDNA loss, TIDDIT contig ploidy
  10.1 → 0.34) was invisible to every CNVKit view for this reason — see
  `docs/benchmarking/ottilie_xenobiotic_ale/04_validate/pilot_results_v2/NOTES.md`.
- The mask is not Mito-specific: any nuclear region below 30 % or above 70 % GC vanishes the same
  silent way. For S288C that is zero nuclear bins; for AT-rich genomes it could be substantial.
- **Where to read Mito instead**: the report's "Contig Copy Number — TIDDIT whole-contig coverage"
  table (`data/contig_copy_number.csv`, from `<sample>.tiddit.ploidies.tab`), added 2026-08-27.

## Relation to the 150 kb small-chromosome exclusion

`cnvkit_small_chr_exclusion.md` describes an antitarget-based exclusion and used Mito as its
example. In our WGS + flat-reference configuration that attribution does not hold: the antitarget
files are **empty for every contig** (WGS mode) and `spread = 0` everywhere, yet only Mito is
dropped — the GC mask is the operative mechanism. The 150 kb telomeric-skip behaviour may still
matter in other CNVKit configurations; that doc now points here for the Mito case.

## Workarounds (not adopted)

Patching `params.py` in a custom container, or post-processing `targetcoverage.cnn` directly.
Rejected: the TIDDIT contig table provides the number without forking CNVKit. Do not expect
`cnvkit.py` output for `Mito` in any configuration of this pipeline.
