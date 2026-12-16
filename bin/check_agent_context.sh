#!/bin/bash
# Checks on the files an agent session loads (CLAUDE.md, .claude/rules/, .claude/skills/).
#
#   bin/check_agent_context.sh      exit 0 = fine; 2 = one "AGENT-CONTEXT: <file>: <fix>" line each
#
# Why: these files are instructions, and nothing else tells you when one stops working. A rule whose
# `paths:` no longer match a file is never loaded again, a skill without a description is never
# picked, and CLAUDE.md is read in full at the start of every session, so each line added to it is
# paid for in every session of every contributor. Checks:
#   1. CLAUDE.md is not larger than CLAUDE_MD_MAX bytes. The number only goes down: after moving
#      detail into docs/ or a rule, lower it to the new size in the same commit.
#   2. The always-loaded rules (no `paths:`) together stay under RULES_ALWAYS_MAX bytes.
#   3. Every `paths:` glob of a rule matches at least one tracked file.
#   4. Every skill has a `name:` and a `description:`.
#   5. Every repo path a rule or a skill names in backticks exists.
set -u
cd "$(git rev-parse --show-toplevel)" || exit 1

CLAUDE_MD_MAX=62151
RULES_ALWAYS_MAX=6000

PY=$(command -v python || command -v python3) || { echo "python not found" >&2; exit 1; }
"$PY" - "$CLAUDE_MD_MAX" "$RULES_ALWAYS_MAX" <<'PYEOF'
import glob, os, re, subprocess, sys

claude_max, rules_max = int(sys.argv[1]), int(sys.argv[2])
bad = []
def flag(path, msg): bad.append(f"AGENT-CONTEXT: {path}: {msg}")

tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         capture_output=True, text=True, check=True).stdout.splitlines()

def glob_re(pattern):
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**/", i): out += "(?:.*/)?"; i += 3
        elif pattern.startswith("**", i): out += ".*"; i += 2
        elif pattern[i] == "*": out += "[^/]*"; i += 1
        elif pattern[i] == "?": out += "[^/]"; i += 1
        else: out += re.escape(pattern[i]); i += 1
    return re.compile(out + r"\Z")

def front_matter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    return m.group(1) if m else ""

size = os.path.getsize("CLAUDE.md")
if size > claude_max:
    flag("CLAUDE.md", f"{size} bytes, the limit is {claude_max}: move detail to docs/ or a path-scoped "
                      "rule and leave a pointer (do not raise the limit)")

always = 0
for rule in sorted(glob.glob(".claude/rules/**/*.md", recursive=True)):
    text = open(rule, encoding="utf-8").read()
    fm = front_matter(text)
    paths = re.findall(r'^\s*-\s*["\']?([^"\'\n]+?)["\']?\s*$', fm, re.M) if "paths:" in fm else []
    if not paths:
        always += len(text.encode())
    for p in paths:
        rx = glob_re(p)
        if not any(rx.match(t) for t in tracked):
            flag(rule, f"paths glob '{p}' matches no file: the rule is never loaded for it")
if always > rules_max:
    flag(".claude/rules", f"rules without `paths:` total {always} bytes, the limit is {rules_max}: "
                          "scope one to the files it is about")

for skill in sorted(glob.glob(".claude/skills/*/SKILL.md")):
    fm = front_matter(open(skill, encoding="utf-8").read())
    for key in ("name", "description"):
        if not re.search(rf"^{key}:\s*\S", fm, re.M):
            flag(skill, f"front matter has no `{key}:`")

ROOTS = ("bin/", "conf/", "docs/", "modules/", "subworkflows/", "workflows/", "tests/", "deploy/",
         "assets/", ".claude/", ".github/")
for doc in sorted(glob.glob(".claude/rules/**/*.md", recursive=True)) + sorted(glob.glob(".claude/skills/triage/SKILL.md")):
    body = open(doc, encoding="utf-8").read()
    body = re.sub(r"\A---\n.*?\n---\n", "", body, flags=re.S)
    for span in re.findall(r"`([^`\n]+)`", body):
        token = span.split()[0].rstrip(",.:;")
        if not token.startswith(ROOTS) or any(c in token for c in "*<>$…{"):
            continue
        if not os.path.exists(token):
            flag(doc, f"names `{token}`, which does not exist")

print("\n".join(bad) if bad else "agent context: in sync")
sys.exit(2 if bad else 0)
PYEOF
