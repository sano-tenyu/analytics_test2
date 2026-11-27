"""Regression test for protecting previously verified outputs."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

class OutputProtectionTests(unittest.TestCase):
    def test_rejects_existing_stage_and_data_root(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as folder:
            data = Path(folder) / "data"
            for output in [data, data / "research_pa_2026_build", data / "research_pa_2026_build" / "state_build_20261127"]:
                with self.subTest(output=output):
                    config = Path(folder) / "paths.json"
                    config.write_text(json.dumps({"data_root": str(data), "output": str(output)}))
                    result = subprocess.run([sys.executable, str(root / "scripts/run_supplement.py"), "--config", str(config), "--stage", "validate"], capture_output=True, text=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("dedicated supplementation output", result.stderr)
                    self.assertFalse(output.exists())

if __name__ == "__main__":
    unittest.main()
