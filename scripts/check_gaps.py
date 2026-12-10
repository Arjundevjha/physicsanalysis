#!/usr/bin/env python3
"""Check unmatched items in grail_catalog.json (e.g. TMJC, A-Level 2026) and testpapersfree coverage."""
import json, re
from collections import defaultdict

with open("/Users/abc/Desktop/Study & School/H2_Physics/scripts/grail_catalog.json") as f:
    grail = json.load(f)
with open("/Users/abc/Desktop/Study & School/H2_Physics/scripts/tpf_catalog.json") as f:
    tpf = json.load(f)

print("=== GRAIL ITEMS WITH 'TM' OR 'TAMPINES' OR 'MERIDIAN' ===")
for it in grail:
    name = it["document_name"]
    if any(k in name.lower() for k in ["tmjc", "tampines", "meridian", "tm "]):
        print(f"  [{it['id']}] ({it.get('year')}) {name}")

print("\n=== GRAIL 2026 ITEMS NOT MATCHING PRELIM ===")
for it in grail:
    if it.get("year") == 2026:
        name = it["document_name"]
        if "prelim" not in name.lower():
            print(f"  [{it['id']}] ({(it.get('doc_type') or {}).get('name')}) {name}")

print("\n=== TESTPAPERSFREE 2021-2026 ITEMS BY SCHOOL & YEAR ===")
for it in tpf:
    if any(y in it["title"] for y in ["2021", "2022", "2023", "2024", "2025", "2026"]):
        if any(k in it["title"].lower() for k in ["tampines", "tmjc", "njc", "national", "river valley", "victoria", "millennia", "jurong", "yishun", "catholic"]):
            print(f"  [{it['id']}] {it['title']}")
