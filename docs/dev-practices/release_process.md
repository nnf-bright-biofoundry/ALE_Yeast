# Release process (SOP)

How to cut a versioned release of this pipeline. Written from the v1.0.0 release
(2026-07-28) — the **Field notes** at the bottom record behaviours that were verified
empirically and are easy to get wrong.

## What a release consists of

| Artifact | Where | How it's produced |
|---|---|---|
| **git tag** `vX.Y.Z` | `nnf-bright-biofoundry/ALE_Yeast` | manual (`git tag -a`) |
| **container image** `ale-reports:X.Y.Z` | Docker Hub (canonical) + ghcr (mirror) | **automatic** — the tag push fires `.github/workflows/build-generate-index-container.yml` |
| **`manifest.version`** | `nextflow.config` | manual, before tagging |
| **CHANGELOG entry** | `CHANGELOG.md` | manual, before tagging |
| **Launchpad version** `yAMP-vX.Y.Z`, made the entry's default | Seqera Platform, entry `yAMP` | manual, after the tag is pushed (§7) |

**Container and pipeline versions are decoupled.** `ale-reports` supplies only
pandas + jinja2 + procps; `generate_index.py` is staged at runtime, **not baked in**. So
ordinary pipeline work (Nextflow modules, the report script, configs) never requires an image
rebuild — the image only changes when `containers/generate_index/Dockerfile` does. The release
tag rebuilds it anyway, which is fine and gives a provenance-linked build.

---

## 1. Pre-release checklist

Everything here must be done **before** tagging — a tag is immutable, and re-pointing it means
`git tag -f` / `git push -f`, which re-triggers CI and breaks anyone who already fetched it.

- [ ] **`CHANGELOG.md`** has the release section (Added / Changed / Fixed / Known limitations).
- [ ] **`nextflow.config` manifest** — `version`, `description`, `name`, `homePage` correct.
- [ ] **Container pin is the image the release ships:**
      ```bash
      grep -n report_container nextflow.config      # -> docker.io/aledbucsd/ale-reports:<image version>
      git log --oneline <last release tag>..HEAD -- containers/generate_index/
      ```
      This is the single source of truth; `modules/local/generate_index/main.nf` just reads it. The
      image version follows the pipeline version only when `containers/generate_index/` changed since
      the last release. With no change the pin stays (v1.1.0 kept `ale-reports:1.0.0`): the image
      `X.Y.Z` does not exist until the tag is pushed, so a pin moved before tagging breaks the
      contract test, and the tag push still publishes an unused `ale-reports:X.Y.Z`.
- [ ] **Docs cross-references resolve:**
      ```bash
      python docs/dev-practices/check_docs.py --mode links     # must be 0; exits non-zero if not
      python docs/dev-practices/check_docs.py --mode paths     # triage: compare to last release
      ```
      The `paths` pass is *not* expected to be zero — historical notes and proposed designs
      legitimately name files that don't exist. Read it as a diff, not a gate.
- [ ] **No plan artifacts in committed files** — work-package numbers and plan-step names
      belong in commit messages and plan files, never in shipped code or docs:
      ```bash
      git grep -nE '\bWP[0-9]' -- '*.md' '*.nf' '*.config' '*.py' '*.sh'
      ```
- [ ] **Tests green:**
      ```bash
      nf-test test -c tests/nf-test-ottilie.config tests/ottilie_e2e.nf.test
      nf-test test -c tests/nf-test-ottilie.config tests/split_joint_vcf.nf.test
      ```

## 2. Pre-flight

```bash
git rev-parse --abbrev-ref HEAD        # must be main
git fetch origin
git status -sb                         # <-- READ THE AHEAD/BEHIND COUNT
```

⚠️ **Check that `main` is actually pushed.** At v1.0.0 the branch was **19 commits ahead of
`origin/main`** — the whole release was local-only. Tagging in that state creates a tag whose
commit isn't reachable from `origin/main`, and CI builds from a ref that isn't on the release
branch.

```bash
git push origin main
```

Pushing `main` does **not** rebuild the image unless the push touches
`containers/generate_index/**` or the workflow file (the `paths:` filter). Verify:

```bash
git diff --stat origin/main..main -- containers/generate_index/ .github/workflows/
```

## 3. Record the baseline

The image tag is being **overwritten**, so capture what it was — this is how you prove CI
actually republished it:

```bash
curl -s "https://hub.docker.com/v2/repositories/aledbucsd/ale-reports/tags?page_size=25" \
  | python -c "import json,sys;[print(f\"{t['name']:<16}{t.get('tag_last_pushed')} {t.get('digest','')[:26]}\") for t in json.load(sys.stdin)['results']]"
```

## 4. Tag and push

```bash
git tag -a vX.Y.Z -m "vX.Y.Z — <one-line summary>"
git push origin vX.Y.Z
```

## 5. What CI produces

`docker/metadata-action` emits these for a **tag** push, to **both** registries in a single
build-push step:

| Rule | Produces on `vX.Y.Z` |
|---|---|
| `type=semver,pattern={{version}}` | **`X.Y.Z`** ← the release image (note: **no `v`**) |
| `type=sha,format=short` | `sha-<short>` — immutable provenance for the tagged commit |
| `type=raw,value=latest,enable={{is_default_branch}}` | `latest` — **does** move on a semver tag (see field notes) |
| `type=ref,event=branch` | nothing (no branch on a tag ref) |

## 6. Verify

```bash
# a) CI ran — GitHub -> Actions -> build-generate-index-container.
#    The run summary lists six refs, three per registry. ghcr is PRIVATE, so this summary
#    (or `gh`) is the only way to confirm the mirror; it can't be checked anonymously.

# b) the image tag was rewritten — digest must differ from the baseline in step 3
curl -s "https://hub.docker.com/v2/repositories/aledbucsd/ale-reports/tags?page_size=25" \
  | python -c "import json,sys;[print(f\"{t['name']:<16}{t.get('tag_last_pushed')} {t.get('digest','')[:26]}\") for t in json.load(sys.stdin)['results']]"

# c) pull it — your local cache still holds the PRE-release build under the same tag
docker pull docker.io/aledbucsd/ale-reports:X.Y.Z
docker run --rm --entrypoint python docker.io/aledbucsd/ale-reports:X.Y.Z \
    -c "import pandas,jinja2,sys;print(sys.version.split()[0],pandas.__version__,jinja2.__version__)"

# d) release gate — re-run the contract test against the image the release actually ships
nf-test test -c tests/nf-test-ottilie.config tests/ottilie_e2e.nf.test
```

Step (d) is the one that matters: the snapshot must be **unchanged**. Since the image only
supplies pandas + jinja2 + procps and the report script is staged at runtime, any delta here is
a real regression, not noise.

---

## 7. Seqera Launchpad: the release's version becomes the default

Since `v1.3.0` (2026-12-08, user decision) the default version of the Launchpad entry `yAMP` is the
latest release, and `main` is the version named `yAMP-main`. So the default moves at every release,
and **everything in this list changes each time it moves**. Naming rule and the reasons:
[`azure_batch_execution.md` §14.1](azure_batch_execution.md#141-naming-rule-for-the-entrys-versions-2026-12-08).

In the release commit, with the version bump: `deploy/seqera-public/entry.sh --write` and stage
`yAMP-test-data.entry.json`. The public entry names the release tag, so the pull-request check
(`entry.sh --check`) is red from the bump until the file is regenerated.

On Platform, in this order:

- [ ] **Add the version**, after a dry run:
      `TAG=vX.Y.Z VERSION_NAME=yAMP-vX.Y.Z ./18_add_tag_version.sh` (in `deploy/azure/seqera-sp/`).
      It leaves the previous release as the default.
- [ ] **Launch a QC-only run from the new version** and check that the run records the tag and its
      commit (*Info* → Revision, Commit ID). A version nobody has launched is not offered as the default.
- [ ] **Make it the default**, both flags (one alone blanks the name or is refused):
      `tw pipelines versions manage -i <pipeline id> -w <workspace> --version-id <new id> --new-name yAMP-vX.Y.Z --set-default`
- [ ] **Entry description**: name the new default and move the previous release to the "older releases"
      sentence. Edit it in the Platform UI: a description-only edit there makes no new version and leaves
      the default where it is (*measured* 2026-12-08: 48 versions before and after, same default). Through
      the API (`PUT /pipelines/<id>`) a change to the entry is stored as a new default version.
- [ ] **Read back**: `GET /pipelines/<id>/versions` shows the new version as the only default, and
      `GET /pipelines/<id>/launch` (no version id) returns revision `vX.Y.Z`.

In the repository, same commit:

- [ ] `PIPELINE_DESCRIPTION` in `deploy/azure/seqera-sp/14_register_pipeline.sh`: equal to the entry's
      description but for the paragraph breaks, which the one-line copy does not carry (a re-registration uses it).
- [ ] The Seqera log in the team's private operations repository (`RUNBOOK.md` here is an archive since
      2026-12-17): a dated entry with the versions table (name, id, revision,
      which is the default) and the QC-only run's id.
- [ ] `CLAUDE.md` → Cloud execution: the line that names the default version.
- [ ] `docs/dev-practices/azure_batch_execution.md` §14 and §14.1: the examples that name the latest release.
- [ ] `CHANGELOG.md` and a field note below.

What does **not** change at a release: `yAMP-main` (name, id, box), and the older `yAMP-v*` versions.
What a release default means for the scripts: `15_launch_run.sh` without `--version` launches the
release (pass `--version yAMP-main` for `main`); `14_register_pipeline.sh --update` starts from
`yAMP-main` and needs the renames of §14.1 afterwards.

---

## Field notes (verified during the v1.0.0 release, 2026-07-28)

Behaviours that are counter-intuitive or that the documentation doesn't settle:

- **The `paths:` filter does *not* block the `v*` tag trigger.** The workflow declares
  `branches`, `paths` and `tags` in one `push:` block, and GitHub's docs do not say whether
  `paths` is evaluated for tag pushes. **Empirically it is not** — the `v1.0.0` push fired the
  workflow with no manual dispatch. Treat this as observed-once, not guaranteed: if a future tag
  doesn't fire, use **Run workflow** and select the tag ref (`workflow_dispatch` is declared, and
  `type=semver` reads `github.ref`, so it still emits the right image tag).
- **`latest` moves on a semver tag push**, despite `enable={{is_default_branch}}` — the tag ref
  is not the default branch, yet `metadata-action` set it anyway. Harmless (conventional, even),
  but don't assume `latest` tracks `main`.
- **The image tag has no `v`.** `pattern={{version}}` strips it: git `v1.0.0` → image `1.0.0`.
- **The image tag already exists and gets overwritten.** Success is *not* a new tag appearing —
  it's the existing row's digest and `tag_last_pushed` changing. At v1.0.0 the digest went from
  `a98647da…` (manual bootstrap) to `876246216…` (CI).
- **Your local Docker cache is stale after a release.** It holds the pre-release build under the
  same tag until you `docker pull`. Re-running tests without pulling silently validates the old
  image.
- **A rebuilt image legitimately has a different digest even from an unchanged Dockerfile.**
  Comparing the manual and CI builds: the four `python:3.12-slim` base layers were byte-identical;
  only the `apt` and `pip` layers differed. That's ordinary apt/pip non-reproducibility. Compare
  installed **versions**, not digests, to judge equivalence.
- **Stale `main` / `sha-*` tags on the registry are expected.** `main` is only rewritten when a
  push to `main` touches the Dockerfile, so it lags. Nothing in the pipeline resolves `main`,
  `latest`, or `sha-*` — `params.report_container` pins the exact release tag.

## Field notes from v1.1.0 (2026-11-09)

A release with no container change: `containers/generate_index/` had no commit since v1.0.0.

- **The pin stayed `ale-reports:1.0.0`** and the release commit (`62472dc`) moved one output line, the
  pipeline line of `versions.yml` (`v1.0.0` → `v1.1.0`); the contract-test snapshot was re-recorded in
  that commit.
- **The tag push fired CI again despite the `paths:` filter** (run `42681552697`, 2026-11-09): second
  observation of the v1.0.0 field note, still not a documented guarantee.
- **CI published an image nothing uses:** `1.1.0`, `sha-62472dc` and `latest`, all one digest
  (`sha256:82a0d4620ae1…`). `latest` moved again.
- **The pinned image was not rewritten:** `1.0.0` kept its digest (`sha256:0e52d5aec52f…`) and its push
  date (2026-08-31), compared against the step 3 baseline. So step 6(d), the contract test against the
  shipped image, was already satisfied by the pre-tag run and was not repeated. It is needed only when
  the pin moves or the pinned tag's digest changes.
- **Step 6(c) note:** with an unchanged pin there is nothing stale to pull.
- **CI warnings to act on before they bite:** the workflow's actions (`actions/checkout@v4`,
  `docker/build-push-action@v6`, `docker/login-action@v3`, `docker/metadata-action@v5`) target
  Node.js 20 and are forced onto Node.js 24; `ubuntu-latest` is moving to Ubuntu 26.
- **The annotated tag was created on the named commit** (`git tag -a v1.1.0 62472dc -m …`), after
  `main` was on origin: naming the commit keeps the tag off anything committed in between.

## Field notes from v1.2.0 (2026-11-16)

Again a release with no container change, so the v1.1.0 notes held without exception.

- **The pin stayed `ale-reports:1.0.0`** and the release commit (`9cf86d5`) moved one output line, the
  pipeline line of `versions.yml` (`v1.1.0` → `v1.2.0`), re-recorded in that commit by one contract-test
  run with `--update-snapshot` (the snapshot diff, that line plus the timestamp, is the evidence that
  nothing else moved).
- **The tag push fired CI despite the `paths:` filter, a third time** (run `43840090578`): still
  observed, not documented.
- **CI published an image nothing uses:** `1.2.0`, `sha-9cf86d5` and `latest`, one digest
  (`sha256:be6f3cd7871a…`). **The pinned `1.0.0` was not rewritten** (`sha256:0e52d5aec52f…`, pushed
  2026-08-31, equal to the step 3 baseline), so step 6(d) was not repeated.
- **Check where the changelog entries of the cycle landed before cutting the section.** One entry of
  2026-11-12 had been written under a heading of the already released `v1.1.0` section (the Unreleased
  section had no heading of that name, and the next one down belonged to the old release). It was moved
  in the release commit. `grep -n '^## \|^### ' CHANGELOG.md` shows which release a heading belongs to.

## Field notes from v1.3.0 (2026-12-07)

A third release with no container change; the notes of v1.1.0 and v1.2.0 held.

- **The pin stayed `ale-reports:1.0.0`**; the release commit (`aef46d7`) moved the pipeline line of
  `versions.yml` (`v1.2.0` → `v1.3.0`), re-recorded in that commit (snapshot diff: that line plus the timestamp).
- **The tag is one commit after the release commit.** A docs commit (`8268772`: the pilot launcher made
  independent of the dev VM, the test-data pages) was added before the push, so `v1.3.0` is on `8268772`, and the
  message of `aef46d7` ("to be tagged on this commit") is one off. Nothing a run reads differs between the two.
- **A Platform run of `main` was compared before tagging** (`NuGtNQnJXQ5bt`, commit `068ac67`, identical to the
  local contract test of the release commit but for the version line; `RUNBOOK.md` 2026-12-07). It is cheap
  (26 min, $0.26) and worth repeating for a release that changes calls.
- **The tag push fired CI despite the `paths:` filter, a fourth time** (run `47835689130`). It published `1.3.0`,
  `sha-8268772` and `latest`, one digest (`sha256:5eafb63b4c74…`), an image nothing uses. **The pinned `1.0.0`
  was not rewritten** (`sha256:0e52d5aec52f…`, pushed 2026-08-31, equal to the step 3 baseline), so step 6(d)
  was not repeated.
- **The default of the Launchpad entry moved to the release the day after (2026-12-08, by the user in the UI),**
  which is where §7 comes from. Docs written an hour before said the default follows `main`; three scripts
  assumed it (`15_launch_run.sh` launched the default as "main", `14_register_pipeline.sh --update` copied
  the default's revision, the readback of `18_add_tag_version.sh` expected `main`). All were changed the same
  day. The QC-only run from `yAMP-v1.3.0` (`5ODyAqPKM5Tt6a`, 20 tasks, commit of the tag; `RUNBOOK.md`
  2026-12-08) ended after the version had been made the default: §7 asks for it before.

## If something goes wrong

- **CI didn't fire** → Actions → Run workflow → select the tag ref. No re-tagging needed.
- **CI failed at Docker Hub login** → repo secrets `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN`
  (Read & Write). The login step precedes the build, so ghcr won't publish either.
- **Tagged the wrong commit** → if nothing has consumed the tag yet:
  `git tag -d vX.Y.Z && git push origin :refs/tags/vX.Y.Z`, fix, re-tag. Avoid once published.
- **The e2e snapshot changed after the image rebuild** → do not ship. Diff the report
  `tableJson` (see the igv-reports determinism note in `testing_best_practices.md`) and check
  whether a dependency actually moved.
