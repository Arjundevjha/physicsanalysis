#!/usr/bin/env python3
"""Inspect raw extracted text snippets of fallback & huge-chunk PDFs to diagnose exact formatting."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402


def show_head(rel_path: str, declared_paper: str, target_paper: str, chars: int = 1800):
    pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel_path)
    splits = ap.split_combined_pages(pages, declared_paper)
    txt = splits.get(target_paper, "")
    print(f"\n{'='*72}\nFILE: {rel_path} | target={target_paper} | total_len={len(txt)} | splits={list(splits.keys())}\n{'='*72}")
    print(txt[:chars])


def main():
    pages_y = ap.extract_pdf_pages(ap.PAPERS_DIR / "JCs/YIJC/2025/YIJC_2025_Combined_QP_Ans.pdf")
    splits_y = ap.split_combined_pages(pages_y, "Combined")
    txt = splits_y["P3"]
    qs = ap.segment_questions(txt, "P3")
    print(f"YIJC P3 2025 total={len(txt)}, seg={len(qs)}")
    for q in qs:
        head = re.sub(r"\s+", " ", q["text"][:140])
        print(f"  Q{q['num']:2d} len={len(q['text']):6d} | {head}")


if __name__ == "__main__":
    main()
