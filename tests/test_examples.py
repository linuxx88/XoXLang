"""Unit test suite verifying execution of all scripts in examples/."""
import unittest
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestExamplesExecution(unittest.TestCase):
    """Ensure all standalone examples run to completion with zero errors."""

    def _run_script(self, rel_path: str):
        script_path = REPO_ROOT / rel_path
        self.assertTrue(script_path.exists(), f"Example script does not exist: {rel_path}")
        result = subprocess.run(
            [sys.executable, str(script_path)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"Execution failed for {rel_path}:\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}",
        )

    def test_example_iam_access_control(self):
        self._run_script("examples/iam_access_control.py")

    def test_example_circuit_breaker(self):
        self._run_script("examples/circuit_breaker.py")

    def test_example_financial_risk_gate(self):
        self._run_script("examples/financial_risk_gate.py")


if __name__ == "__main__":
    unittest.main()
