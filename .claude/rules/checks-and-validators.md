---
paths:
  - "bin/preflight_reference.sh"
  - "modules/local/preflight_reference/**"
  - "conf/modules/preflight.config"
  - "subworkflows/local/utils_nfcore_sarek_pipeline/**"
  - "bin/snpeff_build_gates.sh"
---
# Input checks, validators, preflight rows

- **Agree the use case first, then build one case.** List the candidate checks in a short table
  (what each catches today, what it costs), recommend one and wait for the user's pick. The other
  candidates become named roadmap rows.
- **Build it so that it can grow**: one table row per check, one fixture pair per case.
- **Run the new check on the real test data early.** Unit fixtures cannot show that the test set
  itself trips it (the test FASTA is a chromosome subset of a fully annotated genome).
- The profile prints zero `[yAMP preflight]` lines: a tested invariant (`tests/preflight.nf.test`).
- The rows built at DAG build and the reference script share one MultiQC id and header. Keep the
  two identical.
