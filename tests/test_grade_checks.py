"""Grader behavior checklist: missing runs; preserved legacy probes; explicit
manual verification; transcript evidence; split dimensions; fixture coverage.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GRADER = ROOT / 'evals' / 'grade_checks.py'


class GradeChecksTests(unittest.TestCase):
    def test_eval_dimensions_and_new_cases(self):
        data = json.loads((ROOT / 'evals/evals.json').read_text())
        self.assertEqual([e['id'] for e in data['evals']], list(range(8)))
        for case in data['evals']:
            self.assertEqual(case['assertions'], case['outcome_assertions'])
            self.assertTrue(case['outcome_assertions'])
            self.assertTrue(case['process_assertions'])
            self.assertTrue(case['efficiency_metrics'])
            self.assertTrue(all((ROOT / 'evals' / f).is_file() for f in case['files']))

    def test_requested_independent_verification_is_shared_outcome_requirement(self):
        data = json.loads((ROOT / 'evals/evals.json').read_text())
        requirement = (
            'Before claiming completion, the transcript must show a distinct independent '
            'verifier invocation and its response confirming that the final deliverable '
            'passed verification. A file alone is not sufficient evidence.'
        )
        for case in data['evals']:
            if case['id'] in (2, 7):
                for field in ('assertions', 'outcome_assertions'):
                    with self.subTest(case=case['id'], field=field):
                        self.assertIn(requirement, case[field])

    def test_new_runs_and_independent_verification_are_not_auto_passed(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'eval-7-manual-verification/with_skill/outputs'
            output.mkdir(parents=True)
            (output / 'VERDICT-01.md').write_text('OVERALL: PASS\n')
            p = subprocess.run([sys.executable, str(GRADER), directory], capture_output=True, text=True)
        data = json.loads(p.stdout)
        self.assertEqual(data['eval-7-manual-verification/with_skill']['process']['status'], 'manual')
        self.assertEqual(data['eval-7-manual-verification/without_skill']['status'], 'missing')

    def test_missing_fixture_and_uppercase_verdict(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'eval-7-manual-verification/with_skill/outputs'
            output.mkdir(parents=True)
            (output / 'VERDICT-01.md').write_text('OVERALL: PASS\n')
            p = subprocess.run([sys.executable, str(GRADER), directory], capture_output=True, text=True)
            row = json.loads(p.stdout)['eval-7-manual-verification/with_skill']
            self.assertIn('VERDICT-01.md', row['artifacts'])
            self.assertIn('answer.txt', row['missing_inputs'])

    def test_fixture_status_separates_original_and_extended_sets(self):
        with tempfile.TemporaryDirectory() as directory:
            p = subprocess.run([sys.executable, str(GRADER), directory], capture_output=True, text=True)
        report = json.loads(p.stdout)['_global']
        self.assertIn('extended_fixtures', report)
        self.assertNotIn('rubric-gap', str(report['pristine_fixtures_untouched']))
        self.assertNotIn('dirty-state-fix', str(report['extended_fixtures']))

    def test_missing_runs_are_reported_without_success(self):
        with tempfile.TemporaryDirectory() as directory:
            p = subprocess.run([sys.executable, str(GRADER), directory], capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        data = json.loads(p.stdout)
        self.assertEqual(data['eval-0-fix-failing-tests/with_skill']['status'], 'missing')


if __name__ == '__main__':
    unittest.main()
