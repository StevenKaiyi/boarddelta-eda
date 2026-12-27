from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from importlib.util import find_spec

from boarddelta import compare, parse, positions
from eda_export import save
from report import render

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "examples/before.csv"
NEXT = ROOT / "examples/after.csv"


class TestBoardDelta(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)

    def read(self, text, enc="utf-8"):
        path = self.tmp / "data.csv"
        path.write_bytes(text.encode(enc))
        return parse(path)

    def run_cli(self, *options):
        return subprocess.run([sys.executable, str(ROOT / "boarddelta.py"), BASE, NEXT, *options],
                              capture_output=True, cwd=self.tmp).returncode

    def test_real_header_and_grouping(self):
        data = self.read("No.\tQuantity\tComment\tDesignator\tFootprint\tValue\tManufacturer Part\tManufacturer\tSupplier Part\tSupplier\n"
                         "1\t2\t10kΩ\tR1,R2\tR0603\t10kΩ\tA\tB\tC1\tLCSC\n"
                         "2\t1\tTimer\tU1\tSOP-8\t\tT\tB\tC2\tLCSC\n")
        self.assertEqual(len(data), 3)
        self.assertEqual(data["R2"].part, "C1")
        self.assertEqual(data["U1"].value, "Timer")

    def test_merge_no_changes(self):
        r = compare(parse(BASE), parse(BASE.with_name("merged.csv")))
        self.assertEqual(r["counts"]["same"], 6)
        self.assertEqual((r["changes"], r["purchase_delta"]), ([], {}))

    def test_risks_quantity_and_price(self):
        r = compare(parse(BASE), parse(NEXT))
        self.assertEqual(r["counts"], dict(added=1, removed=1, changed=2, same=3))
        self.assertEqual([i["ref"] for i in r["risks"]], ["C2", "R2"])
        self.assertEqual(r["cost_cny"]["delta"], "-0.16")
        self.assertEqual(r["purchase_delta"]["C-DEMO-003"], -1)
        self.assertEqual(next(c for c in r["changes"] if c["ref"] == "D1")["fields"], ["fit"])

    def test_duplicate(self):
        with self.assertRaisesRegex(ValueError, "第 3 行.*R1.*第 2 行"):
            parse(BASE.with_name("invalid.csv"))

    def test_bad_data(self):
        for row in ("R1,2,1k,1,yes", "R1,1,1k,NaN,yes", "R1,1,1k,-1,no",
                    "R1,1,1k,2,unknown", "R3-R1,3,1k,1,no", "R1-C2,2,1k,1,no"):
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.read("位号,数量,参数,单价,DNP\n"+row)

    def test_zero_pad(self):
        self.assertEqual(list(positions("R01~03、R10")), ["R01","R02","R03","R10"])

    def test_encoding(self):
        for enc in ("utf-16", "gb18030", "utf-8-sig"):
            with self.subTest(enc=enc):
                self.assertEqual(self.read("标题\n位号;值\nR1;10k", enc)["R1"].value, "10k")

    def test_cost_unknown_and_escaping(self):
        a = self.read("位号,值\nU1,<script>alert(1)</script>")
        r = compare({}, a)
        self.assertIsNone(r["cost_cny"]["delta"])
        page = render(r, "<x>", "b")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<x>", page)

    def test_export_safety(self):
        p = self.tmp / "m.tsv"
        with self.assertRaises(ValueError):
            save("位号\t参数\n", p)
        self.assertFalse(p.exists())
        self.assertEqual(save("位号\t参数\nR1\t10k", p), 1)
        with self.assertRaises(FileExistsError):
            save("位号\t参数\nR2\t4k", p)
        self.assertIn("R1", parse(p))

    def test_cli_reports_and_exit(self):
        self.assertEqual(self.run_cli("--json", "out/a.json", "--html", "out/b.html", "--check"), 1)
        self.assertIn("R2", (self.tmp / "out/b.html").read_text(encoding="utf-8"))
        self.assertEqual(self.run_cli("--json", "one", "--html", "one"), 2)
        self.assertFalse((self.tmp / "one").exists())
        self.assertEqual(self.run_cli(), 0)

    @unittest.skipUnless(find_spec("openpyxl"), "optional XLSX support")
    def test_excel(self):
        import openpyxl
        p = self.tmp / "case.xlsx"
        w = openpyxl.Workbook()
        w.active.append(["位号", "值", "单价"])
        w.active.append(["C1", "10u", 0.1])
        w.save(p)
        w.close()
        self.assertEqual(parse(p)["C1"].price, "0.1")


if __name__ == "__main__":
    unittest.main()
