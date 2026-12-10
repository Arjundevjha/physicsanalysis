#!/usr/bin/env python3
"""
Persistent diagnostic CLI to surface segmentation fallbacks, swallowed questions,
and misclassifications across all 237 canonical (school, year, paper) exam sets.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402


def explain_classification(q_text: str, paper: str = "P2"):
    """Return detailed per-topic pattern hit breakdown for a question."""
    details = {}
    for tid, pats in ap.COMPILED_TOPIC_PATTERNS.items():
        hits_list = []
        s = 0
        for rx, weight in pats:
            matches = rx.findall(q_text)
            if matches:
                s += weight * min(len(matches), 3)
                hits_list.append((rx.pattern[:50], weight, len(matches), matches[:3]))
        if s > 0:
            details[tid] = (s, hits_list)
    return sorted(details.items(), key=lambda kv: (-kv[1][0], kv[0]))


def main():
    with open(ap.OUT_JSON) as f:
        data = json.load(f)

    # 1. Inspect specific suspicious questions we spotted
    print("=== 1. EXPLAINING SPECIFIC SUSPICIOUS CLASSIFICATIONS ===")
    for sc, p, yr, qnums in [
        ("EJC", "P3", 2022, [5, 8, 9]),
        ("NYJC", "P2", 2026, [3, 5, 8]),
        ("ASRJC", "P1", 2023, [2, 11]),
    ]:
        yd = data["schools"][sc]["papers"][p]["by_year"].get(str(yr))
        rel = yd["rel_path"]
        pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel)
        splits = ap.split_combined_pages(
            pages, "Combined" if "Combined" in rel else ("P1-3" if "P1-3" in rel else p)
        )
        qs = ap.segment_questions(splits.get(p, ""), p)
        by_num = {q["num"]: q for q in qs}
        for qn in qnums:
            q = by_num.get(qn)
            if not q:
                print(f"  {sc} {p} {yr} Q{qn}: NOT FOUND")
                continue
            ranked = explain_classification(q["text"], p)
            snip = re.sub(r"\s+", " ", q["text"])[:160]
            print(f"\n  {sc} {p} {yr} Q{qn} (len={len(q['text'])}): {snip}")
            for tid, (score, hits) in ranked[:4]:
                tname = ap.TOPIC_BY_ID[tid]["name"]
                print(f"    T{tid:02d} {tname:<28s} score={score:2d} | {hits}")

    # 2. Scan ALL 237 canonical papers for:
    #    (a) segmentation fallback (no monotonic anchor >= threshold)
    #    (b) swallowed huge questions (P2/P3 chunk > 6500 chars or P1 chunk > 2000 chars)
    #    (c) low classification rate (< 70% of segmented questions classified)
    print("\n=== 2. FULL 237-PAPER SEGMENTATION & CLASSIFICATION AUDIT ===")
    fallback_papers = []
    huge_chunks = []
    low_recall = []

    for sc, sdata in data["schools"].items():
        for p in ("P1", "P2", "P3"):
            for yr, yd in sorted(sdata["papers"][p]["by_year"].items()):
                rel = yd["rel_path"]
                pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel)
                splits = ap.split_combined_pages(
                    pages, "Combined" if "Combined" in rel else ("P1-3" if "P1-3" in rel else p)
                )
                txt = splits.get(p, "")
                qs = ap.segment_questions(txt, p)
                # Detect fallback: numbers are strictly 1..N with nearly equal chunk sizes
                if len(qs) >= 4:
                    lens = [len(q["text"]) for q in qs[:-1]]
                    if lens and max(lens) - min(lens) <= 25 and [q["num"] for q in qs] == list(range(1, len(qs) + 1)):
                        fallback_papers.append((sc, p, yr, len(qs), yd["question_count"], rel))

                max_ok = 2200 if p == "P1" else 7500
                for q in qs:
                    if len(q["text"]) > max_ok:
                        huge_chunks.append((sc, p, yr, q["num"], len(q["text"]), len(qs), rel))

                if qs:
                    rate = yd["question_count"] / len(qs)
                    if rate < 0.72:
                        low_recall.append((sc, p, yr, yd["question_count"], len(qs), round(rate * 100, 1), rel))

    print(f"\n(a) Fallback character-chunked papers ({len(fallback_papers)}):")
    for row in fallback_papers:
        print(f"  {row[0]:8s} {row[1]} {row[2]} | chunks={row[3]:2d} classified={row[4]:2d} | {row[5]}")

    print(f"\n(b) Huge / potentially swallowed question chunks ({len(huge_chunks)}):")
    for row in sorted(huge_chunks, key=lambda r: -r[4])[:25]:
        print(f"  {row[0]:8s} {row[1]} {row[2]} Q{row[3]:2d} | len={row[4]:5d} (of {row[5]} seg) | {row[6]}")

    print(f"\n(c) Low classification recall <72% ({len(low_recall)}):")
    for row in sorted(low_recall, key=lambda r: r[5]):
        print(f"  {row[0]:8s} {row[1]} {row[2]} | {row[3]:2d}/{row[4]:2d} ({row[5]:5.1f}%) | {row[6]}")


if __name__ == "__main__":
    main()
