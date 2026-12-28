from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from subprocess import CompletedProcess

from boarddelta import parse, compare
from report import render
from desktop import review
from eda_export import request_for, fetch

HERE = Path(__file__).parent / "examples"


class ReviewTests(unittest.TestCase):
    def read(self, table):
        with TemporaryDirectory() as d:
            p = Path(d) / "review.csv"
            p.write_text(table, encoding="utf-8")
            return parse(p)

    def test_shift_without_purchasing_delta(self):
        r = compare(parse(HERE/"swap-a.csv"), parse(HERE/"swap-b.csv"), 100)
        self.assertEqual(r["purchase_delta"], {})
        self.assertEqual(r["counts"]["changed"], 2)
        self.assertEqual([n["ref"] for n in r["risks"]], ["R1", "R2"])
        self.assertEqual([(e["lost"], e["gained"]) for e in r["trace"]],
                         [(["R1"],["R2"]), (["R2"],["R1"])])
        self.assertEqual(r["batch"]["delta_cny"], "0.00")

    def test_batch_excludes_dnp_and_unknown(self):
        r = compare(parse(HERE/"before.csv"),parse(HERE/"after.csv"),100)
        self.assertEqual(r["batch"]["delta_cny"], "-16.00")
        self.assertEqual(r["batch"]["purchase_delta"]["C-DEMO-003"], -100)
        self.assertEqual(r["missing_codes"]["new"], ["C2"])
        for n in (True, 0, -5, 1.01, 1000001):
            with self.assertRaises(ValueError):
                compare({}, {}, n)

    def test_same_code_multiple_packages(self):
        b = self.read("位号,值,封装,供应商编号\nR1,10k,R0603,AA\nR2,10k,R0402,AA")
        self.assertEqual(len(compare(b,b)["risks"]), 2)
        output = render(compare(b,b), "A", "B")
        self.assertIn('id="r-R1"', output)
        self.assertIn('id="r-R2"', output)

    def test_report_shows_movement_and_batch(self):
        r = compare(parse(HERE/"swap-a.csv"), parse(HERE/"swap-b.csv"), 100)
        page = render(r, "A", "B")
        self.assertIn("总量相同", page)
        self.assertIn("100 块增减", page)
        self.assertIn('href="#r-R1"', page)

    def test_desktop_generates_unique_folders(self):
        with TemporaryDirectory() as directory:
            a, b = HERE/"swap-a.csv", HERE/"swap-b.csv"
            page, n = review(a, b, 100, directory)
            page2, _ = review(a, b, 100, directory)
            self.assertNotEqual(page, page2)
            self.assertTrue(page.is_file() and page.with_suffix(".json").is_file())
            self.assertEqual(n, 2)
            with self.assertRaisesRegex(ValueError, "同一个文件"):
                review(a, a, 100, directory)

    def test_do_not_silently_shift_columns(self):
        for case in ["位号,值,封装\nR1,R2,10k,R0402",
                     "位号,值,DNP,装配\nR1,10k,1,1",
                     "位号,值,DNP,装配\nR1,10k,unknown,0",
                     "位号,值,供应商编号,立创编号\nC1,1n,A,B",
                     "位号,值,单价\nR1,1k,1e-500"]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.read(case)

    def test_eda_page_choice(self):
        self.assertIn("matches.length !== 1", request_for("demo", single_page=True))
        self.assertIn("waitForDocumentReady", request_for("demo", "p1"))
        self.assertIn('const requested = null', request_for("demo"))
        self.assertIn("uuid !== doc.uuid", request_for("demo"))

    @patch("eda_export.subprocess.run")
    def test_cold_start(self, run):
        waiting = CompletedProcess([], 0, '{"ok":true,"value":{"waitingForProject":true}}')
        done = CompletedProcess([], 0, '{"ok":true,"value":"sample"}')
        run.side_effect = [waiting, waiting, done]
        self.assertEqual(fetch("eda", "test", "demo"), "sample")
        self.assertEqual(run.call_count, 3)

    @patch("eda_export.subprocess.run")
    def test_do_not_retry_failed_export(self, run):
        run.return_value = CompletedProcess([], 1, '{"ok":false,"error":{"message":"Wrong project"}}')
        with self.assertRaisesRegex(ValueError, "Wrong project"):
            fetch("eda", "test", "demo")
        run.assert_called_once()

    def test_xlsx_formula_rejected(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("optional XLSX")
        with TemporaryDirectory() as d:
            path = Path(d) / "case.xlsx"
            w = openpyxl.Workbook()
            w.active.append(["位号", "值"])
            w.active.append(["C1", "=1+1"])
            w.save(path)
            w.close()
            with self.assertRaisesRegex(ValueError, "公式"):
                parse(path)
