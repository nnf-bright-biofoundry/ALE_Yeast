# Commits

Rules for every commit in this repo. The validation and review rules themselves are in `CLAUDE.md`
(*What counts as validated*, *What counts as reviewed*); these are the habits around them.

- **Commit only validated work.** A draft or an unverified change stays uncommitted, with no WIP marker.
  Check an assumption on the real thing before editing files to fit it.
- **One feature per commit.** Several sessions edit this tree in parallel. Before staging, read
  `git status --short`; when a file also holds another session's work, stage only your own hunks and
  say in the reply what was left unstaged. `git add -p` is not available here: build the index entry
  from `git show HEAD:<file>` plus your replacements (`git hash-object -w`, then
  `git update-index --cacheinfo 100644,<sha>,<path>`) and prove the split with
  `git diff --cached --stat` against `git diff --stat`.
- **No planning labels in anything committed.** Work-package numbers, plan-file names and section
  letters stay in the plan files. Code comments and commit messages say what the change does and why.
- **Write the message to a file and pass its literal absolute path**: `git commit -F /abs/path/msg.txt`.
  The commit gate reads the path from the command text, so `-F $VAR/msg.txt` reaches it unexpanded
  and every trailer is reported missing.
- **Before `--amend` or a squash**, run `git fetch` and `git log origin/<branch>..<branch>`. Amend only
  what is still unpushed at that moment.
- **Push only on the user's word.** When SSH fails with "Could not read from remote repository" (no
  forwarded agent in this shell), push over HTTPS with the `gh` login:
  `git -c credential.helper='!gh auth git-credential' push https://github.com/nnf-bright-biofoundry/ALE_Yeast.git <branch>`.
