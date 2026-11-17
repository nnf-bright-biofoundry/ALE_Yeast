#!/usr/bin/env bash
# Measurement, not pipeline code: build the GenBank route's reference from one GenBank file OUTSIDE a run,
# with the same scripts, images and commands as GENBANK_REFERENCE + SNPEFF_BUILD
# (modules/local/genbank_reference/, modules/local/snpeff_build/), so a finished run's VCFs can be annotated
# against the database the GenBank route would have built. Then compares the derived FASTA with a given one,
# contig by contig (name, length, md5 of the upper-cased sequence), to show the coordinates carry over.
#
# Usage: build_genbank_route_db.sh <genbank> <fasta to compare with> <result dir>
# Example (full-genome S288C GenBank vs the pilot's pre-built FASTA):
#   build_genbank_route_db.sh /…/data/ottilie/S288C_reference/S288C_R64_ensembl_chrnames.gb \
#       /…/data/ottilie/S288C_reference/S288C_R64.fa /…/results_genbank_route
# The database name is the GenBank's basename without extension, as the pipeline's genbankDbName().
set -euo pipefail
GB=$(realpath "$1"); FA=$(realpath "$2"); RES=$3
REPO=$(cd "$(dirname "$0")/../../.." && pwd)
PY_IMG=quay.io/biocontainers/biopython:1.81
SE_IMG=quay.io/biocontainers/snpeff:5.1--hdfd78af_2
DB=$(basename "$GB"); DB=${DB%.gz}; DB=${DB%.*}
mkdir -p "$RES"; RES=$(realpath "$RES")
U="$(id -u):$(id -g)"

# step 1: GENBANK_REFERENCE
mkdir -p "$RES/extract"
start=$(date +%s)
docker run --rm -u "$U" -v "$REPO/bin":/bin_repo:ro -v "$(dirname "$GB")":/gb:ro -v "$RES/extract":/w -w /w \
    "$PY_IMG" python /bin_repo/genbank_to_reference.py --genbank "/gb/$(basename "$GB")" --db "$DB" \
    --source-name "$(basename "$GB")" > "$RES/extract/extract.log" 2>&1 \
    || echo "extract exit $?" | tee -a "$RES/extract/extract.log"
echo "extract: $(( $(date +%s) - start )) s" | tee "$RES/timing.txt"

# step 2: SNPEFF_BUILD (same build config assembly, protein check and gates as the module)
start=$(date +%s)
rm -rf "$RES/build"; mkdir -p "$RES/build/snpeff_cache"
cp -rL "$RES/extract/$DB" "$RES/build/snpeff_cache/$DB"
cp "$RES/extract/expected_cache_contigs.txt" "$RES/build/"
docker run --rm -u "$U" -v "$REPO/bin":/bin_repo:ro -v "$RES/build":/w -w /w "$SE_IMG" bash -c "
    set -uo pipefail
    bundled=\$(find / -name snpEff.config -path '*share/snpeff*' -print -quit 2>/dev/null)
    cat \"\$bundled\" snpeff_cache/$DB/snpEff.config > snpEff.build.config
    check=''
    n=\$(cat snpeff_cache/$DB/genes.gbk | { grep -c '/translation=' || true; })
    [ \"\$n\" -eq 0 ] && check='-noCheckProtein'
    snpEff -Xmx6g build -genbank -v -noLog -nodownload \$check -c snpEff.build.config \
        -dataDir /w/snpeff_cache $DB > $DB.snpeff_build.log 2>&1 || true
    bash /bin_repo/snpeff_build_gates.sh --db $DB --cache snpeff_cache --log $DB.snpeff_build.log \
        \${check:+--no-protein-check} --expected expected_cache_contigs.txt --out snpeff_build_mqc.tsv
    echo \"gates exit \$?\"
    rm -f snpeff_cache/$DB/genes.gbk
" > "$RES/build/build_run.log" 2>&1 || true
echo "build: $(( $(date +%s) - start )) s" | tee -a "$RES/timing.txt"

# verdict rows of both steps (the "yAMP input checks" rows)
{ echo "== extract rows"; cat "$RES/extract/preflight_genbank_mqc.tsv" 2>/dev/null | grep -v '^#';
  echo "== build rows"; cat "$RES/build/snpeff_build_mqc.tsv" 2>/dev/null | grep -v '^#';
  echo "== build_run.log"; cat "$RES/build/build_run.log"; } > "$RES/verdicts.txt"

# derived FASTA vs the given one, per contig
python - "$RES/extract/$DB.fa" "$FA" > "$RES/fasta_compare.txt" <<'EOF'
import hashlib, sys
def read(p):
    seqs, name, buf = {}, None, []
    for line in open(p):
        if line.startswith('>'):
            if name: seqs[name] = ''.join(buf).upper()
            name, buf = line[1:].split()[0], []
        else: buf.append(line.strip())
    if name: seqs[name] = ''.join(buf).upper()
    return seqs
a, b = read(sys.argv[1]), read(sys.argv[2])
print(f"derived {len(a)} contigs, given {len(b)} contigs; order equal: {list(a) == list(b)}")
same = 0
for n in list(dict.fromkeys(list(a) + list(b))):
    la, lb = len(a.get(n, '')), len(b.get(n, ''))
    eq = n in a and n in b and hashlib.md5(a[n].encode()).hexdigest() == hashlib.md5(b[n].encode()).hexdigest()
    same += eq
    print(f"{n}\t{la}\t{lb}\t{'identical' if eq else 'DIFFERENT'}")
print(f"identical: {same} of {len(set(a) | set(b))}")
EOF
cat "$RES/timing.txt" "$RES/verdicts.txt" "$RES/fasta_compare.txt"
