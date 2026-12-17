---
paths:
  - "README.md"
  - "docs/usage/**"
  - "docs/README.md"
  - "conf/schema_overlay.yml"
  - "nextflow_schema.json"
  - "tower.yml"
  - "assets/multiqc_config.yml"
  - "docs/igvreports/templates/**"
---
# Text a user reads (launch form, usage docs, reports)

- **No em dash.** Use a full stop, a colon, a comma or brackets, and reword the sentence by hand so
  that it reads naturally. Keep the dash only where a doc quotes a string the pipeline prints.
  Not swept yet, each waits for the user's word: `tower.yml` labels, the index template and
  `assets/multiqc_config.yml` (they change published files and need the contract test), console
  messages, developer docs.
- **Nothing inert in an example.** A column or parameter with a safe default and no Tier-1 consumer
  (`status`, `sex`) is documented as optional and left out of sample sheets and examples. Show the
  minimal working form first.
- `nextflow_schema.json` is generated: edit `conf/schema_overlay.yml` and run
  `bin/apply_schema_overlay.py`.
- A change to the report page is checked in a browser set up like a user's (`CLAUDE.md`,
  `testing_best_practices.md` §15).
