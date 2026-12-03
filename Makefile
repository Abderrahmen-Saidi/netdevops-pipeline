.PHONY: up down generate validate test test-unit test-lab

up: generate
	sudo containerlab deploy -t topology/multisite.clab.yml

down:
	sudo containerlab destroy -t topology/multisite.clab.yml --cleanup

generate: validate
	.venv/bin/python scripts/generate.py

validate:
	.venv/bin/python scripts/validate.py

test-unit:
	.venv/bin/pytest -v tests/unit

test-lab:
	sudo env PYTHONDONTWRITEBYTECODE=1 .venv/bin/pytest -v tests/lab

test: test-unit test-lab
