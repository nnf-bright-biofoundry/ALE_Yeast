# Running the pipeline and its tests

- **Every nf-test, module tests included, takes the ottilie config:**
  `NXF_VER=25.10.4 nf-test test -c tests/nf-test-ottilie.config tests/<name>.nf.test`.
  Without `-c` no container engine is set: tasks exit 1 in seconds with an empty `.command.err`.
  Never report a test failure as a regression before it reproduces with the `-c` file.
- **Anything longer than a few minutes runs detached**
  (`setsid nohup script > log 2>&1 < /dev/null & disown`, `-ansi-log false`, an `echo "EXIT $?"` as
  the script's last line), never as an agent background task: that is a child of the session and is
  killed with it. Recipe: `docs/usage/long_runs_detached.md`.
- **Resume with the explicit session id**, never a bare `-resume`: any `-preview` or other run in
  the same directory becomes "the last run".
- **Measure before cancelling a cloud run.** A task that is `running` with no `.command.log` is
  pulling its image. Read the registry's speed first (`azure_batch_execution.md` §18).
- **Keep `.nextflow.log` and the trace before stopping a stalled local run.** A rerun overwrites them.
- **Test and benchmark runs use ottilie data only.** The production datasets are not public. For
  "more realistic" input take the 4-sample full-depth pilot.
- **What GitHub runs** (`.github/workflows/`): `pr-checks.yml` on every pull request (doc drift,
  links, `bin/check_agent_context.sh`, shell and Python syntax, the schema against its overlay,
  `nextflow config` for the test profiles); `test-data.yml`, the contract test, on a push to `main`
  that touches an output-affecting path, or by hand. A red check is reproduced locally with the
  same command before anything is changed.
- A stalled or failed run: use the `triage` skill before forming a theory.
