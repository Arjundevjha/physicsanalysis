#!/usr/bin/env python3
"""
Persistent diagnostic CLI for inspecting PDF extraction, combined-paper splitting,
question segmentation, and difficulty outliers in the H2 Physics Archive pipeline.
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402


def inspect_pdf_headers(rel_path: str):
    pdf_path = ap.PAPERS_DIR / rel_path
    pages = ap.extract_pdf_pages(pdf_path)
    print(f"\n=== PAGE HEADERS: {rel_path} ({len(pages)} pages) ===")
    for idx, p in enumerate(pages, 1):
        first_lines = " | ".join(ln.strip() for ln in p.splitlines()[:4] if ln.strip())
        print(f"  p.{idx:02d} (len={len(p):4d}): {first_lines[:130]}")


def main():
    if "--inspect-alevel" in sys.argv:
        inspect_pdf_headers("A-Level/2025/ALevel_2025_P1-3_Ans_CJC.pdf")
        inspect_pdf_headers("A-Level/2024/ALevel_2024_P1-3_Ans_CJC.pdf")
        inspect_pdf_headers("JCs/TJC/2023/TJC_2023_P2_QP.pdf")
        inspect_pdf_headers("JCs/TJC/2025/TJC_2025_P3_QP.pdf")
        return

    with open(ap.MANIFEST_PATH) as f:
        manifest = json.load(f)

    ok_items = [m for m in manifest if m.get("status") == "ok"]
    print(f"Total ok_items in manifest: {len(ok_items)}")

    # 1. Inspect A-Level PDFs and how split_combined_pages splits each one
    print("\n=== 1. A-LEVEL PDF SPLITTING AUDIT ===")
    for item in [m for m in ok_items if m["school"] == "A-Level"]:
        pdf_path = ap.PAPERS_DIR / item["rel_path"]
        pages = ap.extract_pdf_pages(pdf_path)
        chars = sum(len(p.strip()) for p in pages)
        splits = ap.split_combined_pages(pages, item["paper"]) if chars >= 250 else {}
        split_summary = {
            k: (len(v), len(ap.segment_questions(v, k))) for k, v in splits.items()
        }
        print(
            f"  {item['year']} {item['paper']:5s} {item['kind']:10s} "
            f"pages={len(pages):2d} chars={chars:6d} splits={split_summary}  [{item['rel_path']}]"
        )

    # 2. Check all unreadable PDFs (< 250 chars)
    print("\n=== 2. UNREADABLE / LOW-TEXT PDFs ===")
    unreadable = []
    for item in ok_items:
        pdf_path = ap.PAPERS_DIR / item["rel_path"]
        pages = ap.extract_pdf_pages(pdf_path)
        chars = sum(len(p.strip()) for p in pages)
        if chars < 250:
            unreadable.append((item["school"], item["year"], item["paper"], item["kind"], len(pages), chars, item["rel_path"]))
    print(f"  Found {len(unreadable)} unreadable PDFs:")
    for u in unreadable:
        print("   ", u)

    # 3. Inspect TJC P2 and other extreme difficulty / low question-count slots
    print("\n=== 3. ANALYTICS OUTLIER & SAMPLE AUDIT ===")
    with open(ap.OUT_JSON) as f:
        data = json.load(f)

    for sc_code in ["A-Level", "TJC", "RI", "HCI", "NJC", "SAJC", "MI"]:
        sc = data["schools"][sc_code]
        print(f"\n--- {sc_code} ({sc['name']}) ---")
        for pcode in ("P1", "P2", "P3"):
            po = sc["papers"][pcode]
            yr_info = ", ".join(
                f"{yr}:q={yd['question_count']}/d={yd['difficulty']}({Path(yd['rel_path']).name})"
                for yr, yd in sorted(po["by_year"].items())
            )
            print(f"  {pcode}: total={po['question_count']} diff={po['difficulty']['mean']} feats={po['difficulty']['features']}")
            print(f"       years: {yr_info}")
            for s in po["samples"][:2]:
                print(f"       sample [{s['year']} Q{s['num']} -> {s['topic_name']}]: {s['snippet'][:110]}")


if __name__ == "__main__":
    main()
