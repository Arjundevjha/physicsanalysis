#!/usr/bin/env python3
"""Inspect remaining low-q P1 papers and low-theme P2/P3 papers after first fix pass."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402


def inspect_slot(school: str, paper: str, year: int):
    with open(ap.OUT_JSON) as f:
        data = json.load(f)
    yd = data["schools"][school]["papers"][paper]["by_year"].get(str(year))
    if not yd:
        print(f"No record for {school} {paper} {year}")
        return
    rel = yd["rel_path"]
    pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel)
    splits = ap.split_combined_pages(pages, "Combined" if "Combined" in rel else ("P1-3" if "P1-3" in rel else paper))
    txt = splits.get(paper, "")
    qs = ap.segment_questions(txt, paper)
    uncl = []
    for q in qs:
        p, _ = ap.classify_question(q["text"])
        if p is None:
            uncl.append(q)
    print(f"\n=== {school} {paper} {year} | seg={len(qs)} classified={yd['question_count']} uncl={len(uncl)} themes={yd['themes']} | {rel} ===")
    for q in qs[:12]:
        p, _ = ap.classify_question(q["text"])
        pname = f"T{p:02d} {ap.TOPIC_BY_ID[p]['name']}" if p else "UNCLASSIFIED"
        snip = re.sub(r"\s+", " ", q["text"])[:115]
        print(f"  Q{q['num']:2d} (len={len(q['text']):4d}) -> {pname:<28s} | {snip}")


if __name__ == "__main__":
    for sc, p, yr in [
        ("ASRJC", "P1", 2023),
        ("NJC", "P1", 2022),
        ("ACJC", "P1", 2025),
        ("ACJC", "P2", 2026),
        ("NYJC", "P2", 2026),
        ("EJC", "P3", 2022),
    ]:
        inspect_slot(sc, p, yr)
