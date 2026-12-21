import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from power import cases, measure


class Regression(unittest.TestCase):
    def test_extrema(self):
        rule = dict(window_s=[0.5, 1.5])
        result = measure(np.arange(3), np.array([3., 2., 6.]), rule)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual((result["low"], result["high"], result["t_low"]), (2, 4, 1))

    def test_invalid(self):
        for t, y in [([0, 1], [2, 3]), ([0, 1, 2], [1, np.nan, 2])]:
            with self.assertRaises(ValueError):
                measure(np.array(t), np.array(y), dict(window_s=[0, 2]))
        with self.assertRaises(ValueError):
            list(cases(dict(params={}, sweep={"unused": [1]})))

    def test_ngspice(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cfg = json.loads((ROOT/"examples/step.json").read_text())
            (root/"step.cir").write_bytes((ROOT/"examples/step.cir").read_bytes())

            def execute(target, code):
                (root/"test.json").write_text(json.dumps(cfg))
                proc = subprocess.run([sys.executable, str(ROOT/"scripts/power.py"),
                                       "test.json", target], cwd=d, capture_output=True)
                self.assertEqual(proc.returncode, code, proc.stdout + proc.stderr)
                return json.loads((root/target/"summary.json").read_text())["results"]

            results = execute("run", 1)
            self.assertEqual([r["status"] for r in results], ["PASS"]*2 + ["FAIL"]*2)
            self.assertAlmostEqual(results[0]["checks"][0]["low"], 3.2, places=4)
            self.assertAlmostEqual(results[2]["checks"][0]["low"], 2.8, places=3)
            self.assertEqual(execute("run", 3), results)  # no overwrite
            cfg.pop("sweep")
            cfg.pop("cases")
            execute("clean", 0)
            cfg["checks"][0].pop("min")
            cfg["checks"][0].pop("max")
            execute("unknown", 2)
            cfg["stop_s"] = 0.01
            self.assertEqual(execute("incomplete", 3)[0]["status"], "ERROR")
            cfg["stop_s"] = 0.001
            cfg["checks"][0]["signal"] = "v(missing)"
            self.assertEqual(execute("missing", 3)[0]["status"], "ERROR")


if __name__ == "__main__":
    unittest.main()
