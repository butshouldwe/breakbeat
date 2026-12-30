"""Run with the same Playwright installation as pages.py."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class PageDiscovery(unittest.TestCase):
    def test_index_alone_is_not_a_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checks = root / "checks"
            checks.mkdir()
            for name in ("pages.py", "screen.py"):
                shutil.copy(Path(__file__).with_name(name), checks)
            docs = root / "docs"
            docs.mkdir()
            (docs / "index.html").touch()
            result = subprocess.run([sys.executable, checks / "pages.py"], cwd=checks,
                                    text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(docs), result.stderr)
            self.assertNotIn("0 problems", result.stdout)


if __name__ == "__main__":
    unittest.main()
