#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p evidence
.venv/bin/python -m pytest --cov=src --cov-report=term-missing --cov-report=json:evidence/coverage.json --junitxml=evidence/pytest.xml | tee evidence/test_results.txt
.venv/bin/python -m src.evaluate --repeats 20 | tee evidence/evaluation_console.txt
.venv/bin/python -m pip check | tee evidence/dependency_check.txt
