#!/usr/bin/env python3
"""Automated verification tests for the H2 Physics Archive data & file layout."""
import json
import math
import unittest
from pathlib import Path

BASE_DIR = Path("/Users/abc/Desktop/Study & School/H2_Physics")
NOTES_DIR = BASE_DIR / "notes"
PAPERS_DIR = BASE_DIR / "papers"
DATA_PATH = BASE_DIR / "web" / "src" / "data" / "analytics.json"

EXPECTED_JCS = {
    "ACJC", "ASRJC", "CJC", "DHS", "EJC", "HCI", "JPJC", "MI", "NJC",
    "NYJC", "RI", "RVHS", "SAJC", "TJC", "TMJC", "VJC", "YIJC",
}


class TestH2PhysicsArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(DATA_PATH) as f:
            cls.data = json.load(f)

    def test_notes_folder_has_all_20_chapters(self):
        pdfs = sorted(NOTES_DIR.glob("RI Chap *.pdf"))
        self.assertEqual(len(pdfs), 20, f"Expected 20 RI notes PDFs, found {len(pdfs)}")
        for p in pdfs:
            self.assertGreater(p.stat().st_size, 1_000_000, f"{p.name} looks truncated")

    def test_papers_folder_structure(self):
        self.assertTrue((PAPERS_DIR / "A-Level").is_dir())
        self.assertTrue((PAPERS_DIR / "JCs").is_dir())
        self.assertTrue((PAPERS_DIR / "manifest.json").is_file())
        jc_dirs = {p.name for p in (PAPERS_DIR / "JCs").iterdir() if p.is_dir()}
        self.assertEqual(jc_dirs, EXPECTED_JCS)
        alevel_years = {p.name for p in (PAPERS_DIR / "A-Level").iterdir() if p.is_dir()}
        self.assertTrue({"2021", "2022", "2023", "2024", "2025"}.issubset(alevel_years))

    def test_all_schools_have_p1_p2_p3_data(self):
        schools = self.data["schools"]
        self.assertEqual(set(schools.keys()), EXPECTED_JCS | {"A-Level"})
        for sc, sobj in schools.items():
            for pcode in ("P1", "P2", "P3"):
                pobj = sobj["papers"][pcode]
                self.assertGreater(
                    pobj["question_count"], 0, f"{sc} {pcode} has 0 classified questions"
                )
                self.assertGreater(
                    len(pobj["by_year"]), 0, f"{sc} {pcode} has no year-by-year breakdown"
                )
                pct_sum = sum(pobj["topic_pcts"].values())
                self.assertAlmostEqual(pct_sum, 100.0, delta=0.5, msg=f"{sc} {pcode} topic_pcts sum={pct_sum}")
                theme_sum = sum(pobj["theme_pcts"].values())
                self.assertAlmostEqual(theme_sum, 100.0, delta=0.5, msg=f"{sc} {pcode} theme_pcts sum={theme_sum}")
                diff = pobj["difficulty"]["mean"]
                self.assertIsNotNone(diff)
                self.assertTrue(18.0 <= diff <= 92.0, f"{sc} {pcode} diff out of range: {diff}")

    def test_alevel_difficulty_anchored_at_50(self):
        alevel = self.data["schools"]["A-Level"]
        for pcode in ("P1", "P2", "P3"):
            self.assertAlmostEqual(alevel["papers"][pcode]["difficulty"]["mean"], 50.0, delta=0.2)

    def test_alevel_has_all_five_years_for_p1_p2_p3(self):
        alevel = self.data["schools"]["A-Level"]
        for pcode in ("P1", "P2", "P3"):
            years = alevel["papers"][pcode]["years_covered"]
            self.assertEqual(
                years,
                [2021, 2022, 2023, 2024, 2025],
                f"A-Level {pcode} should cover all 5 years 2021–2025, got {years}",
            )

    def test_no_boilerplate_data_or_formulae_in_samples(self):
        banned_markers = [
            "speed of light in free space",
            "permittivity of free space",
            "mean translational kinetic energy of an ideal gas molecule",
            "this document consists of",
            "do not write in this",
            "examiners' report:",
            "examiners’ report:",
            "essential question(s):",
            "3.00 x 108 m s-1",
            "3.00 · 108",
        ]
        for sc, sobj in self.data["schools"].items():
            for pcode in ("P1", "P2", "P3"):
                for sample in sobj["papers"][pcode]["samples"]:
                    low = sample["snippet"].lower()
                    for marker in banned_markers:
                        self.assertNotIn(
                            marker,
                            low,
                            f"Boilerplate '{marker}' leaked into {sc} {pcode} {sample['year']} Q{sample['num']}: {sample['snippet']}",
                        )

    def test_separate_closeness_bundles_per_paper(self):
        cbp = self.data["closeness_by_paper"]
        self.assertEqual(set(cbp.keys()), {"P1", "P2", "P3"})
        for pcode in ("P1", "P2", "P3"):
            bundle = cbp[pcode]
            n = len(bundle["schools"])
            self.assertEqual(n, 18, f"{pcode} should cover all 18 institutions")
            mat = bundle["matrix"]
            self.assertEqual(len(mat), n)
            for i in range(n):
                self.assertEqual(len(mat[i]), n)
                self.assertAlmostEqual(mat[i][i], 100.0, places=1)
                for j in range(n):
                    self.assertAlmostEqual(mat[i][j], mat[j][i], places=1)
                    self.assertTrue(0.0 <= mat[i][j] <= 100.0)
            for pt in bundle["mds_points"]:
                self.assertFalse(math.isnan(pt["x"]))
                self.assertFalse(math.isnan(pt["y"]))
                self.assertEqual(len(pt["nearest_peers"]), 3)

    def test_prerendered_nextjs_html_contains_all_sections_and_no_nans(self):
        html_path = BASE_DIR / "web" / ".next" / "server" / "app" / "index.html"
        self.assertTrue(html_path.is_file(), "Missing prerendered Next.js index.html")
        html = html_path.read_text(encoding="utf-8")
        self.assertIn("The H2 Physics Archive", html)
        self.assertIn("Paper 1 Closeness Analytics", html)
        self.assertIn("Paper 2 Closeness Analytics", html)
        self.assertIn("Paper 3 Closeness Analytics", html)
        for sc in sorted(EXPECTED_JCS | {"A-Level"}):
            self.assertIn(f'id="school-{sc}"', html, f"Missing section for {sc}")
        self.assertNotIn("NaN%", html)
        self.assertNotIn("NaN", html)

    def test_official_syllabuses_present_and_parsed(self):
        syl_dir = BASE_DIR / "syllabus"
        self.assertTrue((syl_dir / "9749_y26_sy.pdf").is_file(), "Missing official SEAB 9749 syllabus PDF")
        self.assertTrue((syl_dir / "9478_y26_sy.pdf").is_file(), "Missing official SEAB 9478 syllabus PDF")
        ref_path = syl_dir / "syllabus_reference.json"
        self.assertTrue(ref_path.is_file(), "Missing parsed syllabus_reference.json")
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        self.assertEqual(ref["9749"]["topic_count"], 20)
        self.assertEqual(ref["9478"]["topic_count"], 20)

    def test_no_single_theme_collapse_in_paper_1(self):
        for sc, sobj in self.data["schools"].items():
            for yr, yd in sobj["papers"]["P1"]["by_year"].items():
                nonzero_themes = sum(1 for v in yd["themes"].values() if v > 0)
                self.assertGreaterEqual(
                    nonzero_themes,
                    4,
                    f"{sc} P1 {yr} collapsed to only {nonzero_themes} themes: {yd['themes']}",
                )

    def test_asrjc_regressions_fixed(self):
        asrjc = self.data["schools"]["ASRJC"]
        # 2023 P1 must NOT collapse to 5 mechanics questions
        p1_2023 = asrjc["papers"]["P1"]["by_year"]["2023"]
        self.assertGreaterEqual(p1_2023["question_count"], 20)
        self.assertGreaterEqual(sum(1 for v in p1_2023["themes"].values() if v > 0), 5)
        # 2023 Combined PDF is P1-only; must NOT fabricate fake P2/P3 for 2023
        self.assertNotIn("2023", asrjc["papers"]["P2"]["by_year"])
        self.assertNotIn("2023", asrjc["papers"]["P3"]["by_year"])
        # 2022 P2 must cover >= 4 themes after fixing 1a/2a segmentation
        p2_2022 = asrjc["papers"]["P2"]["by_year"]["2022"]
        self.assertGreaterEqual(sum(1 for v in p2_2022["themes"].values() if v > 0), 4)

    def test_hover_leave_handlers_present_in_closeness_panel(self):
        panel_src = (BASE_DIR / "web" / "src" / "components" / "PaperClosenessPanel.tsx").read_text(encoding="utf-8")
        self.assertIn("hoveredSchool", panel_src)
        self.assertIn("onMouseLeave={() => setHoveredSchool(null)}", panel_src)
        self.assertIn("clipPath", panel_src)
        self.assertIn("overflow-hidden", panel_src)
        card_src = (BASE_DIR / "web" / "src" / "components" / "TopicPaperCard.tsx").read_text(encoding="utf-8")
        self.assertIn("onMouseLeave={() => setHoveredYear(null)}", card_src)

    def test_no_fallback_chunking_or_swallowed_answer_keys(self):
        import sys
        sys.path.insert(0, str(BASE_DIR / "scripts"))
        import analyze_papers as ap  # noqa: E402

        # All 5 A-Level P1 years must segment by question number, not equal-length char chunks
        for yr in ("2021", "2022", "2023", "2024", "2025"):
            rel = self.data["schools"]["A-Level"]["papers"]["P1"]["by_year"][yr]["rel_path"]
            pages = ap.extract_pdf_pages(ap.PAPERS_DIR / rel)
            splits = ap.split_combined_pages(pages, "P1-3" if "P1-3" in rel else "P1")
            qs = ap.segment_questions(splits["P1"], "P1")
            lens = [len(q["text"]) for q in qs[:-1]]
            self.assertGreater(
                max(lens) - min(lens),
                25,
                f"A-Level P1 {yr} fell back to uniform character chunking",
            )

        # YIJC P3 2025 Q9 must NOT swallow Paper 4 / Answer Key (> 15,000 chars)
        rel_y = self.data["schools"]["YIJC"]["papers"]["P3"]["by_year"]["2025"]["rel_path"]
        pages_y = ap.extract_pdf_pages(ap.PAPERS_DIR / rel_y)
        qs_y = ap.segment_questions(ap.split_combined_pages(pages_y, "Combined")["P3"], "P3")
        self.assertLessEqual(max(len(q["text"]) for q in qs_y), 12000)

    def test_targeted_classification_accuracy(self):
        import sys
        sys.path.insert(0, str(BASE_DIR / "scripts"))
        import analyze_papers as ap  # noqa: E402

        # Bare "compression" of a spring must NOT classify as T11 Wave Motion
        tid_spring, _ = ap.classify_question(
            "A block slides down a rough slope with frictional force and compresses a spring. "
            "Calculate the maximum compression of the spring and the compression at maximum speed.",
            paper="P2",
        )
        self.assertNotEqual(tid_spring, 11)

        # Acceleration of free fall at the surface of Neptune must classify as T07 Gravitational Field
        tid_grav, _ = ap.classify_question(
            "The acceleration of free fall at the surface of Neptune is approximately equal to "
            "the acceleration of free fall at the surface of the Earth. The mass of Neptune is 17 times the mass of Earth.",
            paper="P1",
        )
        self.assertEqual(tid_grav, 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
