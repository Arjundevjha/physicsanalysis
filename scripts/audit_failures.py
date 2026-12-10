#!/usr/bin/env python3
"""
Audit all Combined/P1-3 PDFs, fallback-chunked papers, and low-question-count papers
across the entire H2 Physics archive to enumerate every single extraction failure mode.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402


def inspect_combined_pdfs():
    with open(ap.MANIFEST_PATH) as f:
        manifest = json.load(f)
    print("=== ALL NON-SINGLE-PAPER PDFs IN MANIFEST ===")
    for it in manifest:
        if it.get("status") != "ok":
            continue
        if it["paper"] in ("P1", "P2", "P3"):
            continue
        pdf_path = ap.PAPERS_DIR / it["rel_path"]
        pages = ap.extract_pdf_pages(pdf_path)
        full = "\n".join(pages)
        p1_hits = len(re.findall(r"\b(?:paper\s*1|9749/0?1|9478/0?1)\b", full, re.I))
        p2_hits = len(re.findall(r"\b(?:paper\s*2|9749/0?2|9478/0?2)\b", full, re.I))
        p3_hits = len(re.findall(r"\b(?:paper\s*3|9749/0?3|9478/0?3)\b", full, re.I))
        first_line = ""
        for p in pages[:3]:
            for ln in p.splitlines():
                if ln.strip():
                    first_line = ln.strip()[:90]
                    break
            if first_line:
                break
        print(
            f"  {it['school']:<8} {it['year']} {it['paper']:<10} {it['kind']:<10} "
            f"pg={len(pages):2d} P1={p1_hits:2d} P2={p2_hits:2d} P3={p3_hits:2d} | {it['rel_path']}"
        )


def inspect_fallback_and_low_q():
    with open(ap.OUT_JSON) as f:
        data = json.load(f)
    print("\n=== INSPECTING LOW-Q / SUSPICIOUS CANONICAL PAPERS ===")
    suspects = [
        ("VJC", "P2", "2022"),
        ("EJC", "P2", "2022"),
        ("EJC", "P3", "2022"),
        ("NJC", "P1", "2022"),
        ("DHS", "P1", "2022"),
        ("ACJC", "P1", "2025"),
        ("ACJC", "P3", "2025"),
        ("SAJC", "P1", "2026"),
        ("TJC", "P2", "2022"),
        ("ASRJC", "P2", "2022"),
        ("ASRJC", "P2", "2023"),
        ("ASRJC", "P2", "2024"),
        ("ASRJC", "P2", "2025"),
        ("ASRJC", "P2", "2026"),
    ]
    for sc, pcode, yr in suspects:
        yd = data["schools"][sc]["papers"][pcode]["by_year"].get(yr)
        if not yd:
            continue
        rel = yd["rel_path"]
        pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel)
        cleaned = "\n".join(ap.strip_page_noise(p) for idx, p in enumerate(pages) if not ap.is_boilerplate_page(p, idx))
        # Check first 600 chars and how questions are numbered
        q_starts = re.findall(r"(?:^|\n)\s*(?:Q(?:uestion)?\s*)?\d{1,2}[^\n]{0,40}", cleaned)[:15]
        print(f"\n--- {sc} {pcode} {yr} (q={yd['question_count']}, pg={len(pages)}, chars={len(cleaned)}) [{rel}] ---")
        for qs in q_starts:
            print("   ", qs.strip()[:80])


if __name__ == "__main__":
    inspect_combined_pdfs()
    inspect_fallback_and_low_q()
