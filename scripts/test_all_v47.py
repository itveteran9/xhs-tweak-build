#!/usr/bin/env python3
"""Run the production regression suite and write a machine-readable result."""
from pathlib import Path
import json
import sys
import unittest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tests'))
suite = unittest.TestLoader().discover(str(root / 'tests'), pattern='test_*.py')
result = unittest.TextTestRunner(verbosity=2).run(suite)
summary = {'run': result.testsRun, 'passed': result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
           'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped),
           'successful': result.wasSuccessful(), 'scope': 'V47 production source, read pacing and cooldown, complete per-comment audit, policies and iOS SDK compilation; not on-device execution'}
(root.parent / 'v47_test_summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
print(json.dumps(summary))
sys.exit(0 if result.wasSuccessful() else 1)
