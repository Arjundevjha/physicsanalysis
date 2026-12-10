#!/usr/bin/env python3
"""Inspect H2 Physics catalog on testpapersfree.com and grail.moe."""
import urllib.request
import urllib.parse
import ssl
import json
import re

ctx = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

def get(url: str, max_bytes: int = 500000) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="replace")

print("=== 1. TESTPAPERSFREE: /junior-college/physics-h2/ ===")
h2 = get("https://www.testpapersfree.com/junior-college/physics-h2/")
# Find paper links and titles
papers = re.findall(r'<a[^>]+href="([^"]*show\.php\?testpaperid=\d+[^"]*)"[^>]*>([^<]+)</a>', h2)
print(f"Found {len(papers)} paper links on page 1")
for href, text in papers[:25]:
    print(f"  {href} -> {text.strip()}")

# Check pagination / year filters
pages = sorted(set(re.findall(r'href="([^"]*physics-h2[^"]*)"', h2)))
print("Pagination/filter links:", pages[:20])

print("\n=== 2. TESTPAPERSFREE: /junior-college/alevel/ ===")
al = get("https://www.testpapersfree.com/junior-college/alevel/")
al_papers = re.findall(r'<a[^>]+href="([^"]*show\.php\?testpaperid=\d+[^"]*)"[^>]*>([^<]+)</a>', al)
print(f"Found {len(al_papers)} alevel links")
for href, text in al_papers:
    if "phys" in text.lower():
        print(f"  {href} -> {text.strip()}")

print("\n=== 3. GRAIL.MOE: /note/approved API ===")
for api_url in [
    "https://api.grail.moe/note/approved?page=1&size=5&keyword=H2+Physics",
    "https://api.grail.moe/notes/approved?page=1&size=5&keyword=H2+Physics",
    "https://api.grail.moe/category/all",
    "https://api.grail.moe/subject/all",
    "https://api.grail.moe/all_subjects",
]:
    try:
        r = get(api_url, 1500)
        print(f"OK {api_url}: {r[:400]}")
    except Exception as e:
        print(f"ERR {api_url}: {e}")
