import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

from abiextract import main

ABI = [
    {
        'type': 'function',
        'name': 'balanceOf',
        'inputs': [{'name': 'owner', 'type': 'address'}],
        'outputs': [{'name': '', 'type': 'uint256'}],
    }
]


class CliTests(unittest.TestCase):
    def _write_abi(self, directory: str) -> Path:
        path = Path(directory) / 'token.abi.json'
        path.write_text(json.dumps(ABI), encoding='utf-8')
        return path

    def test_selectors_text_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([str(path), '--selectors'])
        self.assertEqual(code, 0)
        self.assertIn('balanceOf(address) 0x', out.getvalue())

    def test_json_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = main([str(path), '--json'])
        self.assertEqual(code, 0)
        rows = json.loads(out.getvalue())
        self.assertEqual(rows[0]['kind'], 'function')

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'missing.abi.json'
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = main([str(path), '--selectors'])
        self.assertEqual(code, 1)
        self.assertIn('abiextract:', err.getvalue())

    def test_flag_conflict(self):
        with tempfile.TemporaryDirectory() as directory:
            path = self._write_abi(directory)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                with self.assertRaises(SystemExit) as caught:
                    main([str(path), '--selectors', '--events'])
        self.assertEqual(caught.exception.code, 2)


if __name__ == '__main__':
    unittest.main()
