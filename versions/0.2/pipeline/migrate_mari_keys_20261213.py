"""One-off: our incident key changes its prefix from MIG to MARI (2026-12-13).

The report is now the Multi-Agent Risk Index, so its key is MARI-nnnn. Every number stays:
MIG-0040 is MARI-0040. The column `mig_key` is `mari_key`, and the registry is
registry/mari_keys.csv.

What it does, over the files git tracks:
  1. Renames the dossiers and the key registry.
  2. Puts the new prefix and column name in the live tree and the project-level docs. The
     logs, the ledger, both sheets and their snapshots are among them: the pipeline joins
     them on the key. Nothing but the key changes, and each file is checked for that.

Left as they were: the frozen trees, raw/, records/ and context/ (they hold no key), run
logs, the gold archive, the earlier one-off migrations, the dated code review and the
changelog's older entries. A MIG-nnnn met there is the MARI key of the same number.

Run once, from the repository's root:
    python versions/0.2/pipeline/migrate_mari_keys_20261213.py
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TREE = "versions/0.2/"
SKIP = ("versions/poc/", "versions/mvp/", "resources/", "index.html", "CHANGELOG.md",
        TREE + "raw/", TREE + "records/", TREE + "context/", TREE + "state/runs/",
        TREE + "gold/archive/", TREE + "pipeline/migrate_",
        TREE + "docs/code_review_2026-11-25.md")
SWAPS = [
    (rb"MIG(?=-)", b"MARI"),          # MIG-0040, MIG-nnnn, the patterns
    (rb"\bMIG(?=_)", b"MARI"),                          # MIG_KEYS
    (rb"\bMIG\b(?!-)", b"MARI"),                        # "MIG key"
    (rb"(?<![A-Za-z])mig(?=_)", b"mari"),               # mig_key; _mig_ in a name too
    (rb"(?<=_)mig\b", b"mari"),                         # by_mig
]
# the name of the script that gave the first keys is a file's name, not a key
KEEP = b"migrate_mig_keys_20261123"


def swap(data):
    parts = data.split(KEEP)
    for old, new in SWAPS:
        parts = [re.sub(old, new, p) for p in parts]
    return KEEP.join(parts)


def main():
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True,
                           check=True).stdout.decode().split("\0")
    files = [f for f in files if f and not f.startswith(SKIP)]
    if not any("/registry/mig_keys.csv" in f for f in files):
        sys.exit("error: no registry/mig_keys.csv; the keys are MARI already")
    changed = 0
    for rel in files:
        path = ROOT / rel
        if path.is_symlink() or not path.is_file():
            continue
        old = path.read_bytes()
        new = swap(old)
        if new == old:
            continue
        if re.search(rb"MARI[-_]|(?<![A-Za-z])mari_", old):
            sys.exit(f"error: {rel} holds a MARI key already")
        back = re.sub(rb"MARI", b"MIG", new)
        back = re.sub(rb"(?<![A-Za-z])mari(?=_)|(?<=_)mari\b", b"mig", back)
        if back != old:
            sys.exit(f"error: {rel}: more than the key would change")
        path.write_bytes(new)
        changed += 1
    renamed = 0
    for rel in files:
        name = Path(rel).name
        to = re.sub(r"^MIG-", "MARI-", name).replace("mig_keys.csv", "mari_keys.csv")
        if to != name:
            subprocess.run(["git", "mv", rel, str(Path(rel).with_name(to))], cwd=ROOT, check=True)
            renamed += 1
    print(f"  ok    {changed} files rewritten, {renamed} renamed")


if __name__ == "__main__":
    main()
