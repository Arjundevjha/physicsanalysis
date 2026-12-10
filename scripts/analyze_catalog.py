#!/usr/bin/env python3
"""Analyze grail_catalog.json to map all JCs, A-Levels, years 2021-2026, P1/P2/P3, QP vs Ans."""
import json
import re
from collections import defaultdict, Counter

with open("/Users/abc/Desktop/Study & School/H2_Physics/scripts/grail_catalog.json") as f:
    grail = json.load(f)

SCHOOLS = [
    ("ACJC", [r"\bacjc\b", r"\bacs\b", r"anglo[- ]chinese"]),
    ("ASRJC", [r"\basrjc\b", r"\banderson\b"]),
    ("CJC", [r"\bcjc\b", r"\bcatholic\b"]),
    ("DHS", [r"\bdhs\b", r"\bdunman\b"]),
    ("EJC", [r"\bejc\b", r"\beunoia\b"]),
    ("HCI", [r"\bhci\b", r"hwa\s*chong", r"hwa\s*choing"]),
    ("JPJC", [r"\bjpjc\b", r"jurong\s*pioneer"]),
    ("MI", [r"\bmi\b", r"millennia"]),
    ("NJC", [r"\bnjc\b", r"national\s*jc", r"national\s*junior"]),
    ("NYJC", [r"\bnyjc\b", r"\bnanyang\b"]),
    ("RI", [r"\bri\b", r"\brjc\b", r"\braffles\b"]),
    ("RVHS", [r"\brvhs\b", r"\brv\b", r"river\s*valley"]),
    ("SAJC", [r"\bsajc\b", r"st\.?\s*andrew"]),
    ("TJC", [r"\btjc\b", r"\btemasek\b"]),
    ("TMJC", [r"\btmjc\b", r"\btampines\b"]),
    ("VJC", [r"\bvjc\b", r"\bvictoria\b"]),
    ("YIJC", [r"\byijc\b", r"\byishun\b"]),
]

def detect_school(name: str):
    low = name.lower()
    for code, pats in SCHOOLS:
        for p in pats:
            if re.search(p, low):
                return code
    return None

def is_alevel(name: str, doc_type: str):
    low = name.lower()
    if "prelim" in low or "promo" in low or "mye" in low or "bt" in low or "block test" in low:
        return False
    if doc_type == "TYS Answers":
        return True
    if any(k in low for k in ["a level", "a-level", "alevel", "tys", "seab", "cambridge"]):
        return True
    return False

def is_prelim(name: str, doc_type: str):
    low = name.lower()
    if any(k in low for k in ["promo", "jc1", "j1", "mye", "mid-year", "mid year", "ct1", "ct2", "bt1", "bt2", "block test", "wa1", "wa2", "wa3", "timed practice", "revision", "topical", "notes", "summary", "errata", "practical", "p4", "paper 4", "9749/04", "9749/4"]):
        return False
    if "prelim" in low or doc_type == "Exam Papers":
        # Exclude pure notes/promo
        if detect_school(name) and not is_alevel(name, doc_type):
            return True
    return False

# Check all 2026 items first
print("=== SAMPLE 2026 ITEMS ON GRAIL (first 40) ===")
items_2026 = [it for it in grail if it.get("year") == 2026]
print(f"Total 2026 items: {len(items_2026)}")
for it in items_2026[:40]:
    print(f"  [{it['id']}] ({(it.get('doc_type') or {}).get('name')}) {it['document_name']}")

# Check A-Level items 2021-2026
print("\n=== A-LEVEL / TYS ITEMS (2021-2026) ===")
for it in sorted(grail, key=lambda x: (x.get("year") or 0, x.get("document_name") or "")):
    yr = it.get("year") or 0
    dt = (it.get("doc_type") or {}).get("name", "")
    if yr >= 2021 and is_alevel(it["document_name"], dt):
        print(f"  [{it['id']}] ({yr}) [{dt}] {it['document_name']}")

# Matrix of School x Year for prelims 2021-2026
matrix = defaultdict(lambda: defaultdict(list))
for it in grail:
    yr = it.get("year") or 0
    dt = (it.get("doc_type") or {}).get("name", "")
    if 2021 <= yr <= 2026 and is_prelim(it["document_name"], dt):
        sc = detect_school(it["document_name"])
        if sc:
            matrix[sc][yr].append(it)

print("\n=== PRELIM MATRIX ON GRAIL (School x Year, count of PDFs) ===")
years = [2021, 2022, 2023, 2024, 2025, 2026]
print(f"{'School':<8}" + "".join(f"{y:>6}" for y in years) + "  Total")
for sc, _ in SCHOOLS:
    counts = [len(matrix[sc][y]) for y in years]
    print(f"{sc:<8}" + "".join(f"{c:>6}" for c in counts) + f"{sum(counts):>7}")
