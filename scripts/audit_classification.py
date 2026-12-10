#!/usr/bin/env python3
"""
Comprehensive diagnostic audit of:
1. Official SEAB 9749 (previous) and 9478 (current) syllabus structures.
2. ASRJC Paper 2 (2022-2026) question-by-question segmentation & classification.
3. All 18 schools x P1/P2/P3 anomalies: low question counts, fallback chunking,
   dropped/unclassified questions, low theme diversity, and EM/AC recall.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

import fitz

sys.path.insert(0, str(Path(__file__).parent))
import analyze_papers as ap  # noqa: E402

SYLLABUS_DIR = ap.BASE_DIR / "syllabus"


def dump_syllabus_outline(pdf_name: str):
    pdf_path = SYLLABUS_DIR / pdf_name
    doc = fitz.open(str(pdf_path))
    print(f"\n{'=' * 70}\nSYLLABUS: {pdf_name} ({len(doc)} pages)\n{'=' * 70}")
    for i, page in enumerate(doc, 1):
        txt = page.get_text("text") or ""
        if any(k in txt.lower() for k in ["section i", "section ii", "content overview", "syllabus content", "scheme of assessment"]):
            if i <= 15:
                print(f"\n--- Page {i} ---")
                print(txt[:2500])
    doc.close()


def inspect_school_paper(school: str, paper: str):
    with open(ap.MANIFEST_PATH) as f:
        manifest = json.load(f)
    print(f"\n{'=' * 70}\nDEEP AUDIT: {school} {paper}\n{'=' * 70}")
    items = [
        m for m in manifest
        if m.get("status") == "ok" and m["school"] == school and (m["paper"] == paper or paper in m["paper"] or "P1-3" in m["paper"] or "Combined" in m["paper"])
    ]
    for it in sorted(items, key=lambda x: (x["year"], x["kind"], x["rel_path"])):
        pdf_path = ap.PAPERS_DIR / it["rel_path"]
        pages = ap.extract_pdf_pages(pdf_path)
        splits = ap.split_combined_pages(pages, it["paper"])
        if paper not in splits:
            continue
        txt = splits[paper]
        qs = ap.segment_questions(txt, paper)
        print(f"\n>>> {it['year']} {it['paper']} {it['kind']} | pages={len(pages)} chars={len(txt)} seg_qns={len(qs)} | {it['rel_path']}")
        for q in qs:
            prim, secs = ap.classify_question(q["text"])
            # Also show raw scores for top 4 topics
            scores = {}
            for tid, pats in ap.COMPILED_TOPIC_PATTERNS.items():
                s = 0
                for rx, w in pats:
                    hits = len(rx.findall(q["text"]))
                    if hits:
                        s += w * min(hits, 3)
                if s > 0:
                    scores[tid] = s
            top4 = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:4]
            top4_str = ", ".join(f"T{tid:02d}({ap.TOPIC_BY_ID[tid]['name'][:14]}):{sc}" for tid, sc in top4)
            snip = re.sub(r"\s+", " ", q["text"])[:140]
            prim_str = f"T{prim:02d} {ap.TOPIC_BY_ID[prim]['name']}" if prim else "UNCLASSIFIED"
            print(f"  Q{q['num']:2d} (len={len(q['text']):4d}) -> {prim_str:<28s} | top=[{top4_str}]")
            print(f"      {snip}")


def audit_all_schools_anomalies():
    with open(ap.OUT_JSON) as f:
        data = json.load(f)
    print(f"\n{'=' * 70}\nANOMALY SCAN ACROSS ALL 18 SCHOOLS x P1/P2/P3\n{'=' * 70}")

    low_q_slots = []
    low_theme_slots = []
    zero_em_p23 = []

    for sc in data["school_order"]:
        sobj = data["schools"][sc]
        for pcode in ("P1", "P2", "P3"):
            po = sobj["papers"][pcode]
            for yr, yd in sorted(po["by_year"].items()):
                qcnt = yd["question_count"]
                themes_nonzero = sum(1 for v in yd["themes"].values() if v > 0)
                if (pcode == "P1" and qcnt < 24) or (pcode == "P2" and qcnt < 6) or (pcode == "P3" and qcnt < 7):
                    low_q_slots.append((sc, pcode, yr, qcnt, themes_nonzero, yd["rel_path"]))
                if pcode in ("P2", "P3") and themes_nonzero <= 3:
                    low_theme_slots.append((sc, pcode, yr, qcnt, themes_nonzero, yd["themes"], yd["rel_path"]))
                if pcode in ("P2", "P3") and yd["themes"].get("electromagnetism", 0) == 0:
                    zero_em_p23.append((sc, pcode, yr, qcnt, yd["rel_path"]))

    print(f"\n1. Low question-count slots (P1<24, P2<6, P3<7): {len(low_q_slots)}")
    for row in low_q_slots:
        print(f"   {row[0]:<8} {row[1]} {row[2]}: q={row[3]:2d}, themes={row[4]} | {row[5]}")

    print(f"\n2. Low theme-diversity P2/P3 slots (<=3 themes): {len(low_theme_slots)}")
    for row in low_theme_slots:
        print(f"   {row[0]:<8} {row[1]} {row[2]}: q={row[3]:2d}, themes={row[4]} {row[5]} | {row[6]}")

    print(f"\n3. P2/P3 slots with ZERO Electromagnetism & AC: {len(zero_em_p23)}")
    by_sc = Counter((r[0], r[1]) for r in zero_em_p23)
    for (sc, pcode), cnt in sorted(by_sc.items(), key=lambda x: (-x[1], x[0])):
        tot_yrs = len(data["schools"][sc]["papers"][pcode]["by_year"])
        if cnt >= 2:
            print(f"   {sc:<8} {pcode}: {cnt}/{tot_yrs} years have 0 EM&AC")

    # Overall EM&AC share across schools for P1, P2, P3
    print("\n4. Electromagnetism & AC % by school (P1 / P2 / P3):")
    for sc in data["school_order"]:
        em_p1 = data["schools"][sc]["papers"]["P1"]["theme_pcts"]["electromagnetism"]
        em_p2 = data["schools"][sc]["papers"]["P2"]["theme_pcts"]["electromagnetism"]
        em_p3 = data["schools"][sc]["papers"]["P3"]["theme_pcts"]["electromagnetism"]
        print(f"   {sc:<8}: P1={em_p1:5.1f}%  P2={em_p2:5.1f}%  P3={em_p3:5.1f}%")


if __name__ == "__main__":
    if "--syllabus" in sys.argv:
        dump_syllabus_outline("9749_y26_sy.pdf")
        dump_syllabus_outline("9478_y26_sy.pdf")
    elif "--asrjc" in sys.argv:
        inspect_school_paper("ASRJC", "P2")
    else:
        audit_all_schools_anomalies()
