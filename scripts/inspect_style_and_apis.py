#!/usr/bin/env python3
"""Inspect gparchive.vercel.app styling and probe grail.moe + paper repositories."""
import urllib.request
import ssl
import re

ctx = ssl.create_default_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}

def get(url: str, max_bytes: int = 200000) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="replace")

print("--- GP ARCHIVE HTML SUMMARY ---")
html = get("https://gparchive.vercel.app/")
css_links = re.findall(r'href="(/_next/static/css/[^"]+\.css)"', html)
print("CSS links:", css_links)
title = re.findall(r'<title>([^<]+)</title>', html)
print("Title:", title)
# Extract body snippet
body_idx = html.find("<body")
print("Body snippet:", html[body_idx:body_idx+2500])

if css_links:
    css = get("https://gparchive.vercel.app" + css_links[0])
    # Extract custom properties / root variables / fonts
    vars_found = re.findall(r'--[a-zA-Z0-9_-]+\s*:\s*[^;}]+', css)
    print("\n--- GP ARCHIVE CSS VARS (first 60) ---")
    for v in vars_found[:60]:
        print(" ", v)
    fonts = re.findall(r'font-family:[^;}]+', css)
    print("\n--- GP ARCHIVE FONTS (unique) ---")
    for f in sorted(set(fonts))[:20]:
        print(" ", f)

print("\n--- PROBE GRAIL & TESTPAPERSFREE ---")
for url in [
    "https://api.grail.moe/openapi.json",
    "https://api.grail.moe/notes?page=1&size=5",
    "https://api.grail.moe/v1/notes",
    "https://grail.moe/library",
    "https://www.testpapersfree.com/",
    "https://www.testpapersfree.com/a-level/",
]:
    try:
        r = get(url, 1500)
        print(f"OK {url}: {r[:300]!r}")
    except Exception as e:
        print(f"ERR {url}: {e}")
