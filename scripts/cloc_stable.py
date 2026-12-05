#!/usr/bin/env python3
"""Drop run-time-dependent header fields from `cloc --json` output (stdin to
stdout) so the stored LOC record is byte-stable across runs. Counts untouched."""
import json
import sys

d = json.load(sys.stdin)
for k in ("elapsed_seconds", "files_per_second", "lines_per_second"):
    d.get("header", {}).pop(k, None)
json.dump(d, sys.stdout, indent=1)
sys.stdout.write("\n")
