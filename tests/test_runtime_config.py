import os
import sys
from pathlib import Path
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from runtime_config import required_env


class RuntimeConfigTests(unittest.TestCase):
    def test_required_env_returns_nonblank_value(self):
        with patch.dict(os.environ, {"TEST_REQUIRED_VALUE": "configured"}, clear=False):
            self.assertEqual(required_env("TEST_REQUIRED_VALUE"), "configured")

    def test_required_env_rejects_missing_value(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "TEST_REQUIRED_VALUE") as error:
                required_env("TEST_REQUIRED_VALUE")
        self.assertNotIn("secret-value", str(error.exception))

    def test_required_env_rejects_blank_value(self):
        with patch.dict(os.environ, {"TEST_REQUIRED_VALUE": "  "}, clear=False):
            with self.assertRaisesRegex(RuntimeError, "TEST_REQUIRED_VALUE"):
                required_env("TEST_REQUIRED_VALUE")


if __name__ == "__main__":
    unittest.main()
