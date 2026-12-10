#!/usr/bin/env python3
"""
Parse both official SEAB H2 Physics syllabus PDFs:
  - syllabus/9749_y26_sy.pdf (Previous syllabus 9749)
  - syllabus/9478_y26_sy.pdf (Current syllabus 9478, 2026+)
Extracts all 20 topics, sections, content bullets, and learning outcomes from each PDF,
and saves syllabus/syllabus_reference.json.
"""
import json
import re
from pathlib import Path

import fitz

BASE_DIR = Path("/Users/abc/Desktop/Study & School/H2_Physics")
SYLLABUS_DIR = BASE_DIR / "syllabus"


def extract_clean_subject_content(pdf_name: str) -> str:
    doc = fitz.open(str(SYLLABUS_DIR / pdf_name))
    pages = [p.get_text("text") or "" for p in doc]
    doc.close()

    start_idx = 0
    end_idx = len(pages)
    for i, txt in enumerate(pages):
        if i >= 5 and re.search(r"SECTION\s+I\b", txt):
            start_idx = i
            break
    for i in range(start_idx + 1, len(pages)):
        if re.search(r"^\s*PRACTICAL\s+ASSESSMENT\b", pages[i], re.MULTILINE):
            end_idx = i
            break

    text = "\n".join(pages[start_idx:end_idx])
    text = re.sub(
        r"\b(?:9749|9478)\s+PHYSICS\s+GCE\s+ADVANCED\s+LEVEL\s+H2\s+SYLLABUS\s*\n\s*\d+\s*\n",
        "\n",
        text,
    )
    return text


def parse_topics(text: str, code: str):
    # Find all occurrences of "Content" preceded by a topic number (1..20) and title
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    topics = []
    cur_section = ""

    # Track section positions
    sec_at = {}
    for idx, ln in enumerate(lines):
        if re.fullmatch(r"SECTION\s+[IVX]+", ln):
            title = lines[idx + 1] if idx + 1 < len(lines) else ""
            cur_section = f"{ln}: {title}"
        elif re.match(r"SECTION\s+[IVX]+\s*[:\-]?\s+\S+", ln):
            cur_section = ln
        sec_at[idx] = cur_section

    # Find each "Content" marker
    content_indices = [idx for idx, ln in enumerate(lines) if ln == "Content"]
    for ci_pos, c_idx in enumerate(content_indices):
        # Walk backwards up to 5 lines to find the topic number (1..20)
        tnum = None
        title = ""
        start_line = c_idx
        for back in range(1, min(6, c_idx + 1)):
            cand = lines[c_idx - back]
            m1 = re.fullmatch(r"(\d{1,2})\.?", cand)
            m2 = re.match(r"^(\d{1,2})\.?\s+([A-Z].+)$", cand)
            if m2 and 1 <= int(m2.group(1)) <= 20:
                tnum = int(m2.group(1))
                rest = [m2.group(2)] + lines[c_idx - back + 1 : c_idx]
                title = " ".join(rest)
                start_line = c_idx - back
                break
            elif m1 and 1 <= int(m1.group(1)) <= 20:
                tnum = int(m1.group(1))
                title = " ".join(lines[c_idx - back + 1 : c_idx])
                start_line = c_idx - back
                break

        if tnum is None:
            continue

        next_limit = content_indices[ci_pos + 1] - 3 if ci_pos + 1 < len(content_indices) else len(lines)
        # Collect content bullets until "Learning Outcomes"
        bullets = []
        lo_lines = []
        mode = "content"
        for j in range(c_idx + 1, min(next_limit + 3, len(lines))):
            ln = lines[j]
            if re.fullmatch(r"SECTION\s+[IVX]+", ln):
                break
            # Stop if we hit the next topic header right before the next Content
            if ci_pos + 1 < len(content_indices) and j >= content_indices[ci_pos + 1] - 4:
                if re.fullmatch(r"\d{1,2}\.?", ln) or re.match(r"^\d{1,2}\.\s+[A-Z]", ln):
                    break
            if ln == "Learning Outcomes":
                mode = "lo"
                continue
            if mode == "content":
                b = ln.lstrip("•●-– ").strip()
                if b:
                    bullets.append(b)
            else:
                lo_lines.append(ln)

        topics.append({
            "number": tnum,
            "title": title,
            "section": sec_at.get(start_line, ""),
            "content": bullets,
            "learning_outcomes_text": re.sub(r"\s+", " ", " ".join(lo_lines)).strip(),
        })

    return {"code": code, "topic_count": len(topics), "topics": topics}


def main():
    t9749 = extract_clean_subject_content("9749_y26_sy.pdf")
    t9478 = extract_clean_subject_content("9478_y26_sy.pdf")
    s9749 = parse_topics(t9749, "9749")
    s9478 = parse_topics(t9478, "9478")

    out_path = SYLLABUS_DIR / "syllabus_reference.json"
    out_path.write_text(json.dumps({"9749": s9749, "9478": s9478}, indent=2), encoding="utf-8")

    for label, s in [("9749 (Previous)", s9749), ("9478 (Current 2026+)", s9478)]:
        print(f"\n{'=' * 72}\nSYLLABUS {label}: {s['topic_count']} topics\n{'=' * 72}")
        for t in s["topics"]:
            print(f"  {t['number']:2d}. [{t['section']}] {t['title']}")
            print(f"      Content: {', '.join(t['content'])}")


if __name__ == "__main__":
    main()
