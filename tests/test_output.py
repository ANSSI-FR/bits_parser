import csv
import io
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from unittest.mock import patch

from bits.writer import write_csv


SCRIPT = str(Path(__file__).resolve().parents[1] / 'scripts' / 'bits_parser')
RECORDS = [{'name': 'job, "quoted"', 'files': [{'src_fn': 'https://example.com/a'}]}]


class OutputTests(unittest.TestCase):
    def assert_csv(self, text):
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['name'], 'job, "quoted"')
        self.assertEqual(rows[0]['src_fn'], 'https://example.com/a')

    def run_cli(self, arguments):
        with patch.object(sys, 'argv', ['bits_parser'] + arguments + ['qmgr.dat']):
            with patch('bits.Bits.load_file', return_value=iter(RECORDS)):
                with self.assertRaises(SystemExit) as raised:
                    runpy.run_path(SCRIPT, run_name='__main__')
        self.assertIn(raised.exception.code, (None, 0))

    def test_default_stdout_does_not_open_device_path(self):
        output = io.StringIO()
        with patch.object(sys, 'stdout', output):
            with patch.object(Path, 'open', side_effect=AssertionError('No device file should be opened')):
                self.run_cli([])
        self.assertFalse(output.closed)
        self.assert_csv(output.getvalue())

    def test_explicit_stdout(self):
        output = io.StringIO()
        with patch.object(sys, 'stdout', output):
            self.run_cli(['--out', 'stdout'])
        self.assertFalse(output.closed)
        self.assert_csv(output.getvalue())

    def test_file_output(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'jobs.csv'
            output = io.StringIO()
            with patch.object(sys, 'stdout', output):
                self.run_cli(['-o', str(destination)])
            self.assertEqual(output.getvalue(), '')
            self.assert_csv(destination.read_text())
            self.assertNotIn(b'\r\r\n', destination.read_bytes())

    def test_windows_style_stdout_translation(self):
        raw = io.BytesIO()
        output = io.TextIOWrapper(raw, encoding='utf-8', newline='\r\n')
        with patch.object(sys, 'stdout', output):
            self.run_cli([])
        self.assertFalse(output.closed)
        output.flush()
        self.assertNotIn(b'\r\r\n', raw.getvalue())
        self.assert_csv(raw.getvalue().decode('utf-8'))

    def test_stdout_redirected_to_file(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'redirected.csv'
            with destination.open('w', newline='') as output:
                with patch.object(sys, 'stdout', output):
                    self.run_cli([])
                self.assertFalse(output.closed)
            self.assert_csv(destination.read_text())

    def test_path_writer_remains_supported(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory) / 'jobs.csv'
            write_csv(destination, iter(RECORDS))
            self.assert_csv(destination.read_text())


if __name__ == '__main__':
    unittest.main()
