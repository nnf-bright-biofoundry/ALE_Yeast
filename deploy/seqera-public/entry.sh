#!/bin/bash
# The Launchpad entry anyone can import: yAMP on its public test data, on any Seqera workspace.
#
#   deploy/seqera-public/entry.sh --write           regenerate yAMP-test-data.entry.json
#   deploy/seqera-public/entry.sh --check           exit 0 = ready to import; 2 = one "NOT READY: ..." line each
#   deploy/seqera-public/entry.sh --check --offline the same without the URL requests
#
# Why a file and not "register the GitHub link": a Launchpad entry made from the bare link has no
# engine pin (Platform's default engine cannot parse nextflow.config), no profile and an empty
# launch form, because values a profile sets are not shown there. The JSON carries those three
# things and nothing of one workspace: no compute environment, no work directory, no `outdir`
# (a required field, so the launch form asks for it). User page: docs/usage/seqera_quickstart.md.
#
# What --check decides (pull-request check, no secret):
#   1. the committed JSON equals what the profile gives today (same generator as our own entry's
#      params box, deploy/azure/seqera-sp/14_register_pipeline.sh --generate);
#   2. it names nothing private: no az:// path, no workspace or organisation of ours;
#   3. the repository is manifest.homePage, the revision is the tag of manifest.version, the engine
#      is the version of environment.yml;
#   4. every input is an https URL that answers without credentials, the files the samplesheet
#      lists included.
# What it cannot decide: that a run from the imported entry completes on a compute environment
# that is not ours. That is one run by hand per release (docs/dev-practices/release_process.md).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENTRY="$ROOT/deploy/seqera-public/yAMP-test-data.entry.json"
PROFILES="docker,ottilie_test_ci"
DESCRIPTION="yAMP, the yeast Automated Mutation Pipeline, on its public 2-sample test data: from FASTQ files and one GenBank reference to a mutation report with short variants, structural variants and copy-number changes. Set outdir and launch. For your own data replace input and genbank (docs/usage in the repository)."

MODE="${1:-}"; OFFLINE="${2:-}"
case "$MODE" in --write|--check) ;; *) sed -n 2,6p "$0"; exit 2 ;; esac
PY=$(command -v python || command -v python3)

BOX=$(mktemp); NEW=$(mktemp); trap 'rm -f "$BOX" "$NEW"' EXIT
# --generate reads no Platform state; the script only insists that the variable is set.
TOWER_ACCESS_TOKEN="${TOWER_ACCESS_TOKEN:-not-used-by-generate}" SEQERA_PROFILES="$PROFILES" \
    PARAMS_FILE="$BOX" ENTRY_QC_ONLY=false DEFAULT_OUTDIR=unused \
    bash "$ROOT/deploy/azure/seqera-sp/14_register_pipeline.sh" --generate > /dev/null

"$PY" - "$ROOT" "$BOX" "$NEW" "$PROFILES" "$DESCRIPTION" <<'PYEOF'
import json, re, sys
root, box_file, dst, profiles, desc = sys.argv[1:6]
cfg = open(f"{root}/nextflow.config").read()
manifest = cfg[cfg.index("manifest {"):]
home = re.search(r"homePage\s*=\s*'([^']+)'", manifest).group(1)
version = re.search(r"^\s*version\s*=\s*'([^']+)'", manifest, re.M).group(1)
engine = re.search(r"^\s*-\s*nextflow=([\d.]+)", open(f"{root}/environment.yml").read(), re.M).group(1)
lines = [l for l in open(box_file).read().splitlines()
         if l.strip() and not l.startswith("#") and not l.startswith("outdir:")]
if not any(l.startswith("input:") for l in lines):
    sys.exit("FATAL: the generated box has no `input`")
launch = {"pipeline": home, "revision": f"v{version}", "configProfiles": profiles.split(","),
          "nextflowVersion": engine, "paramsText": "\n".join(lines) + "\n",
          "pullLatest": False, "stubRun": False, "resume": False}
json.dump({"description": desc, "launch": launch}, open(dst, "w"), indent=2)
open(dst, "a").write("\n")
PYEOF

if [[ "$MODE" == "--write" ]]; then
    cp "$NEW" "$ENTRY"; echo "wrote ${ENTRY#"$ROOT"/}"; exit 0
fi

bad=0; note() { echo "NOT READY: $*"; bad=1; }
[[ -r "$ENTRY" ]] || { note "${ENTRY#"$ROOT"/} is missing: run entry.sh --write"; exit 2; }
diff -q "$ENTRY" "$NEW" > /dev/null || {
    note "the committed entry differs from the profile, the manifest or environment.yml: run entry.sh --write and commit"
    diff "$ENTRY" "$NEW" | head -20; }
grep -n -E 'az://|DTU-Biosustain|RECON-ALE|seqera_workspace_url|computeEnvId|workDir' "$ENTRY" \
    && note "the entry names something of one workspace (lines above)"
git -C "$ROOT" rev-parse -q --verify "refs/tags/$("$PY" -c "import json,sys;print(json.load(open(sys.argv[1]))['launch']['revision'])" "$ENTRY")" > /dev/null 2>&1 \
    || echo "note: the entry's revision is not a tag of this clone (expected before the release is tagged, and in a shallow clone)"

if [[ "$OFFLINE" != "--offline" ]]; then
    urls=$("$PY" -c "
import json,re,sys
print('\n'.join(re.findall(r'https://[^\"\s]+', json.load(open(sys.argv[1]))['launch']['paramsText'])))" "$ENTRY")
    sheet=$(grep -m1 -E '\.csv$' <<<"$urls" || true)
    [[ -n "$sheet" ]] && urls+=$'\n'$(curl -sfL --max-time 60 "$sheet" | tr ',\r' '\n\n' | grep -E '^https://' || true)
    n=0
    while read -r u; do
        [[ -z "$u" ]] && continue; n=$((n+1))
        code=$(curl -s -o /dev/null -I -L --max-time 60 -w '%{http_code}' "$u" || true)
        [[ "$code" == 200 ]] || note "HTTP $code without credentials: $u"
    done <<<"$urls"
    [[ $n -ge 3 ]] || note "only $n input URLs found: the box or the samplesheet is not what this check expects"
    echo "inputs: $n URLs asked without credentials"
fi
[[ $bad -eq 0 ]] && echo "public entry: ready to import" || exit 2
