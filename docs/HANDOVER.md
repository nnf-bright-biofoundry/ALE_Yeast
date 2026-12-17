# Keeping yAMP working

For somebody who has never worked on this repository and is here because something is broken. Written 2026-12-17, when
the developer left the project: the pipeline is kept working, not developed further.

Accounts, access, costs and backups are not described here. They are in the team's private operations repository, whose
`HANDOVER.md` is the page to start from for anything about Azure or the Seqera workspace.

## Is it working?

| Question | How to see it | Good |
|---|---|---|
| Does the code still run? | GitHub > Actions > **test-data** > Run workflow, on `main` | Green after about 12 minutes. It runs the whole pipeline on the test data and compares the results with stored ones |
| Does it run on Seqera? | Launchpad > `yAMP`, a new `outdir`, the rest as it is | The run succeeds. It stops after read quality control, about 20 tasks: the entry opens with `qc_only` ticked |
| Does it run for somebody outside? | [`usage/seqera_quickstart.md`](usage/seqera_quickstart.md) | 162 tasks, about 25 minutes |

The first one needs write access to this repository, and nothing in Azure or Seqera. Start there: if it is green, the code and the public files are fine, and
the fault is in the platform or in one run's input.

## It is not working

1. Keep the log (`.nextflow.log`, or the run id in Seqera). Cancel and delete nothing yet.
2. Look for the symptom in the [triage table](../.claude/skills/triage/SKILL.md). Most faults have happened before, and
   some print a message that points the wrong way. With Claude Code in a copy of this repository: `/triage`.
3. Not in the table: the first error in the log, not the last, then [`troubleshooting.md`](dev-practices/troubleshooting.md).

Faults that can arrive without anybody changing the code:

| What you see | Likely cause |
|---|---|
| The configuration cannot be read, before any task starts | A newer Nextflow. It has to be **25.10.4**: `export NXF_VER=25.10.4` |
| The test cannot download its data | The public storage with the test data was closed or deleted. It has to stay public |
| A container image is not found | The image was removed from its public registry. The one image of our own is rebuilt from [`containers/generate_index/Dockerfile`](../containers/generate_index/Dockerfile), see [`generate_index_container.md`](generate_mutation_report/generate_index_container.md) |
| A check fails before it reaches our code | GitHub retired a version of one of the actions in `.github/workflows/`. Raise the version number there |
| Every run on Seqera fails at once | An expired secret. See the private operations repository |

## If you have to change something

1. Make a branch and a pull request. Three checks run on it; all three should be green before you merge.
2. If **contract-test** fails because results differ, do not update the stored results to make it green. First explain every
   difference: [`testing_best_practices.md`](dev-practices/testing_best_practices.md), section 12.
3. Users run the released version, not `main`. A repair reaches them with a release:
   [`release_process.md`](dev-practices/release_process.md).

## If something is lost

| Lost | Comes back from |
|---|---|
| The code | Any clone. Releases are git tags |
| The public test data | Made again from the public sequence archive: [`usage/test_data.md`](usage/test_data.md) and the pages it names |
| The entry in the Seqera Launchpad | [`deploy/seqera-public/`](../deploy/seqera-public/), or the script `14_register_pipeline.sh` in [`deploy/azure/seqera-sp/`](../deploy/azure/seqera-sp/) |
| Results of a run | Run it again with the same release, input and parameters. Keep the input: it is the one thing that cannot be made again |

## What is not maintained

- The tools outside the validated set: Mutect2, FreeBayes, Control-FREEC, breseq. They run, nobody has checked their
  results for this use.
- Everything in [`roadmap.md`](dev-practices/roadmap.md). Ideas, not promises.
- The base, nf-core/sarek 3.5.1. Newer versions of it are not followed.
