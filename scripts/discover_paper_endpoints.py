#!/usr/bin/env python3
"""Discover exact API endpoints on grail.moe and scrape URLs on testpapersfree.com / sgtestpaper.com."""
import urllib.request
import ssl
import re

ctx = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

def get(url: str, max_bytes: int = 300000) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="replace")

print("=== 1. TESTPAPERSFREE HOMEPAGE LINKS ===")
tpf = get("https://www.testpapersfree.com/")
links = sorted(set(re.findall(r'href="([^"]*(?:jc|physics|level|paper)[^"]*)"', tpf, re.I)))
for l in links[:40]:
    print(" ", l)

print("\n=== 2. GRAIL.MOE LIBRARY SCRIPTS & API REFS ===")
grail = get("https://grail.moe/library")
api_refs = sorted(set(re.findall(r'https?://[a-zA-Z0-9._-]*grail\.moe[^\s"\'<>]*', grail)))
print("Direct grail URLs:", api_refs[:30])
scripts = re.findall(r'src="(/_next/static/chunks/[^"]+\.js)"', grail)
print("Scripts count:", len(scripts))
# Check a few chunks for api.grail.moe or /notes
for s in scripts[:15]:
    try:
        js = get("https://grail.moe" + s, 150000)
        hits = re.findall(r'["\']([^"\']*(?:api\.grail|document\.grail|/notes|/note/|all-subjects|approved)[^"\']*)["\']', js)
        if hits:
            print(f"  {s}: {sorted(set(hits))[:15]}")
    except Exception:
        pass

print("\n=== 3. SGTESTPAPER ===")
try:
    sg = get("https://sgtestpaper.com/jc/", 100000)
    sg_links = sorted(set(re.findall(r'href="([^"]*phys[^"]*)"', sg, re.I)))
    print("sgtestpaper physics links:", sg_links[:20])
except Exception as e:
    print("sgtestpaper err:", e)
