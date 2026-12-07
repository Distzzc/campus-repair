PYTHON ?= python
OPENSPEC ?= openspec
COVERAGE_MIN ?= 100

.PHONY: check check-static check-tests check-security risk-checks benchmark

check:
	$(MAKE) check-static
	$(MAKE) check-tests
	$(MAKE) benchmark
	$(MAKE) check-security

check-static:
	$(PYTHON) scripts/check_standards.py
	node --check campus_repair/static/app.js
	node --check campus_repair/static/logistics.js
	$(OPENSPEC) validate --all --strict --no-interactive

check-tests:
	$(PYTHON) -m coverage run --branch --source=campus_repair -m pytest -q
	$(PYTHON) -m coverage report --skip-covered --fail-under=$(COVERAGE_MIN)

check-security:
	$(PYTHON) scripts/check_secrets.py
	$(PYTHON) -m pip_audit --strict --no-deps -r requirements-check.lock

risk-checks:
	$(PYTHON) -m pytest -q tests/test_acceptance_risks.py tests/test_workflow.py::test_W05_image_validation_and_inherited_permissions

benchmark:
	$(PYTHON) -m scripts.benchmark_acceptance
