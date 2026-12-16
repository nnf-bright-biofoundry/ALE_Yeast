---
paths:
  - "nextflow.config"
  - "conf/**"
---
# Config changes

- **Say who is affected before editing**: local runs, the contract test, CI, cloud. `conf/base.config`
  and the defaults in `nextflow.config` reach every deployment, and the cloud release is sized by
  `base.config`.
- **Prefer an opt-in file over a shared one.** A machine or a deployment gets its own
  `conf/<name>.config` and one profile line (pattern: `conf/azured4as.config`). A refactor of the
  shared base is separate work with its own cloud and VM run.
- **The contract test does not see a resource regression in `base.config`**: it runs on its own
  `resourceLimits` (`tests/ottilie_nftest_resources.config`).
- **A changed default is a provenance event** for every number already published with the old one
  (`testing_best_practices.md` §13).
- **Cache mode stays the default.** `process.cache = 'lenient'` was deferred (2026-08-05) until
  reproducibility is signed off. If adopted it belongs in `conf/azure_batch.config`.
- **A closure in a config file** can fail with `Unknown method invocation … on _parse_closureN`:
  `docs/dev-practices/troubleshooting.md`.
