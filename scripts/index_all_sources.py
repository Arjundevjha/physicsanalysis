#!/usr/bin/env python3
"""Catalog all H2 Physics exam papers from grail.moe API and testpapersfree.com."""
import urllib.request
import urllib.parse
import ssl
import json
import re
from collections import Counter, defaultdict

ctx = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

def get(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} for {url}: {body[:500]}") from e

# 1. Fetch all H2 Physics from grail.moe
grail_items = []
page = 1
while True:
    url = f"https://api.grail.moe/notes/approved?page={page}&size=50&subject=H2+Physics"
    data = json.loads(get(url))
    items = data.get("items", [])
    grail_items.extend(items)
    pages = data.get("pages", 1)
    if page >= pages or not items:
        break
    page += 1

print(f"=== GRAIL.MOE: Total H2 Physics items = {len(grail_items)} ===")
by_year = Counter(it.get("year") for it in grail_items)
print("By year:", sorted(by_year.items(), key=lambda x: (x[0] is None, x[0])))
by_type = Counter((it.get("doc_type") or {}).get("name") for it in grail_items)
print("By doc_type:", by_type)

# Show all A-Level / TYS / 2021-2026 exam papers on grail.moe
exam_items = [
    it for it in grail_items
    if (it.get("year") or 0) >= 2021
    and any(k in (it.get("document_name") or "").lower() for k in [
        "prelim", "a level", "a-level", "alevel", "tys", "9749", "paper 1", "paper 2", "paper 3", "p1", "p2", "p3", "2021", "2022", "2023", "2024", "2025", "2026"
    ])
]
print(f"\nGrail 2021-2026 relevant exam items: {len(exam_items)}")
alevel_grail = [
    it for it in grail_items
    if any(k in (it.get("document_name") or "").lower() for k in ["a level", "a-level", "alevel", "tys", "seab", "cambridge", "9749"])
    and "prelim" not in (it.get("document_name") or "").lower()
]
print(f"\nGrail A-Level / TYS candidates ({len(alevel_grail)}):")
for it in sorted(alevel_grail, key=lambda x: (x.get("year") or 0, x.get("document_name") or "")):
    print(f"  [{it['id']}] ({it.get('year')}) {it['document_name']} [{it.get('file_name')}]")

# Save full grail catalog
with open("/Users/abc/Desktop/Study & School/H2_Physics/scripts/grail_catalog.json", "w") as f:
    json.dump(grail_items, f, indent=2)

# 2. Fetch all pages of testpapersfree.com/junior-college/physics-h2/
tpf_items = []
seen_ids = set()
for p in range(1, 20):
    url = f"https://www.testpapersfree.com/junior-college/physics-h2/?page={p}" if p > 1 else "https://www.testpapersfree.com/junior-college/physics-h2/"
    html = get(url)
    matches = re.findall(r'<a[^>]+href="([^"]*show\.php\?testpaperid=(\d+)[^"]*)"[^>]*>([^<]+)</a>', html)
    new_on_page = 0
    for href, tid, title in matches:
        title = title.strip()
        if title.startswith("View paper") or tid in seen_ids:
            continue
        seen_ids.add(tid)
        tpf_items.append({"id": tid, "href": href, "title": title})
        new_on_page += 1
    if new_on_page == 0:
        break

print(f"\n=== TESTPAPERSFREE: Total H2 Physics items = {len(tpf_items)} ===")
tpf_by_year = Counter()
for it in tpf_items:
    m = re.search(r'(20\d\d)', it["title"])
    tpf_by_year[m.group(1) if m else "unknown"] += 1
print("By year:", sorted(tpf_by_year.items()))
for it in tpf_items[:40]:
    print(f"  [{it['id']}] {it['title']}")

with open("/Users/abc/Desktop/Study & School/H2_Physics/scripts/tpf_catalog.json", "w") as f:
    json.dump(tpf_items, f, indent=2)
