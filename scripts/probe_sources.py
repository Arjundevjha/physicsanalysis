#!/usr/bin/env python3
"""Diagnostic script to probe Holy Grail API, gparchive.vercel.app, and other H2 Physics paper sources."""
import urllib.request
import json
import ssl
import sys

ctx = ssl.create_default_context()

def fetch(url: str, max_bytes: int = 3000) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"}
    )
    try:
        with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
            data = resp.read(max_bytes)
            return f"HTTP {resp.status} ({len(data)} bytes): {data.decode('utf-8', errors='replace')[:1200]}"
    except Exception as e:
        return f"ERROR: {type(e).__name__}: {e}"

URLS = [
    ("gparchive", "https://gparchive.vercel.app/"),
    ("grail_api_root", "https://api.grail.moe/"),
    ("grail_api_notes", "https://api.grail.moe/notes?page=1&size=5&keyword=H2+Physics"),
    ("grail_api_subjects", "https://api.grail.moe/all-subjects"),
    ("testpapersfree", "https://www.testpapersfree.com/jc/"),
]

if __name__ == "__main__":
    for name, url in URLS:
        print(f"=== {name} ({url}) ===")
        print(fetch(url))
        print()
