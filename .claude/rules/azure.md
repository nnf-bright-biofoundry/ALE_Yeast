---
paths:
  - "deploy/**"
  - "conf/azure_batch.config"
  - "conf/seqera_azure.config"
  - "conf/test/*_az.config"
  - "conf/params_ottilie_test_blob.yml"
  - "bin/test_ottilie_azure_batch.sh"
---
# Azure and Seqera deployment files

- **A role grant names one resource.** Never the resource group (it holds several unrelated Batch
  and storage accounts), never the subscription. Take the narrowest data-plane role. Derive the
  scope with `az <type> show --query id` and check that it contains `/providers/`. Widen only after
  a real `AuthorizationFailed`, by one step, and record why.
- **No Azure GUIDs in the repo** (subscription, tenant, client, object, full scope ids). Commit
  resource names and resolve ids at run time with `az`; stop when a name matches zero or several
  principals. Command transcripts print GUIDs: `logs/` stays gitignored.
- **Two storage accounts, never mixed up.** `aledata` (containers such as `aletest`) is private:
  run inputs, `workDir`, `outdir`. `aletestdatapublic` is public without SAS and holds only the
  released test data. Nothing is uploaded there as part of run preparation.
- **Paths read `az://<container>/…`**, never `az://<account>.<container>/…`.
- **With the service-principal credential, `workDir` is in the same container as the inputs.**
- **The Launchpad params box moves with the profile**: a push that changes `ottilie_test_az` is
  followed by `14_register_pipeline.sh --generate`, a commit, and `--update` in the same step.
- **The entry anyone can import** is `deploy/seqera-public/yAMP-test-data.entry.json`, written by
  `deploy/seqera-public/entry.sh --write` from the `ottilie_test_ci` profile, the manifest version
  and the engine pin. Never edit it by hand, never put a value of our workspace in it. After a
  change of that profile or of `manifest.version`, regenerate and commit.
- Before changing a setting read the orientation section of
  `docs/dev-practices/azure_batch_execution.md`. After rotating a credential update
  `bin/check_credential_expiry.sh` and the private operations repository. `RUNBOOK.md` is an archive
  since 2026-12-17: never add an entry to it.
