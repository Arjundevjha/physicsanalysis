#!/usr/bin/env python3
"""Diagnostic audit of extracted H2 Physics analytics data."""
import json
from collections import Counter
from pathlib import Path

DATA_PATH = Path("/Users/abc/Desktop/Study & School/H2_Physics/web/src/data/analytics.json")
MANIFEST_PATH = Path("/Users/abc/Desktop/Study & School/H2_Physics/papers/manifest.json")

with open(DATA_PATH) as f:
    data = json.load(f)
with open(MANIFEST_PATH) as f:
    manifest = json.load(f)

print(f"{'School':<9} {'PDFs':>4} {'P1(yr/q/diff)':>18} {'P2(yr/q/diff)':>18} {'P3(yr/q/diff)':>18}")
for sc in data["school_order"]:
    s = data["schools"][sc]
    parts = []
    for p in ("P1", "P2", "P3"):
        po = s["papers"][p]
        d = po["difficulty"]["mean"]
        ds = f"{d:.1f}" if d is not None else "-"
        parts.append(f"{po['paper_count']}y/{po['question_count']}q/{ds}")
    print(f"{sc:<9} {s['pdf_count']:>4} {parts[0]:>18} {parts[1]:>18} {parts[2]:>18}")

print("\nManifest paper/kind distribution:")
c = Counter((m["paper"], m["kind"]) for m in manifest if m.get("status") == "ok")
for k, v in sorted(c.items()):
    print(f"  {k}: {v}")
