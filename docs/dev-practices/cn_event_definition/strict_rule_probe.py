"""How many "other" regions of the bin-size runs would pass a stricter fold-change rule (cn_event_definition.md, section 5.11).

Research script, nothing here is used by the pipeline. Reads the two score outputs of score_bin_sizes.py
(bin_sizes_<run>.txt and bin_sizes_<run>_cns_only.txt) and counts, per bin size, the regions outside the chr I gain
and the known deletions in which at least one sample that is called reaches the given fold change.

Usage: python strict_rule_probe.py <bin_sizes_run.txt> <bin_sizes_run_cns_only.txt>
"""
import re, sys, collections
for rule, path in (("A+", sys.argv[1]), ("A0", sys.argv[2])):
    size = None; rows = collections.defaultdict(list)
    for l in open(path):
        m = re.match(r"## bin (\d+) bp", l)
        if m: size = int(m.group(1)); continue
        if l.startswith("## Summary"): size = None
        if size and l.startswith("  ") and "\t" in l:
            loc, bp, direction, diff, fc = l.strip().split("\t")
            vals = [(float(v), c) for v, c in re.findall(r" ([\d.]+)/(\w+)", " " + fc)]
            called = [v for v, c in vals if c != "none"]
            rows[size].append((int(bp.split()[0]), direction, diff == "differs", called, loc))
    for size in sorted(rows):
        R = rows[size]; d = [r for r in R if r[2]]
        def strong(r, lo, hi): return any(v <= lo or v >= hi for v in r[3])
        out = [f"{rule} {size:>5} bp: other regions {len(R)}, differ {len(d)}"]
        for lo, hi in ((0.5, 1.5), (0.5, 2.0), (0.25, 2.0)):
            out.append(f"fc<={lo} or >={hi}: all {sum(strong(r, lo, hi) for r in R)}, differ {sum(strong(r, lo, hi) for r in d)}")
        lens = sorted(r[0] for r in d)
        out.append(f"differ length median {lens[len(lens)//2] if lens else 0} bp, gains {sum(r[1]=='gain' for r in d)} losses {sum(r[1]=='loss' for r in d)} mixed {sum(r[1]=='mixed' for r in d)}")
        print(" | ".join(out))
