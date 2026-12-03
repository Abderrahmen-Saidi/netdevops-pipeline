.PHONY: up down test

up:
	sudo containerlab deploy -t topology/multisite.clab.yml

down:
	sudo containerlab destroy -t topology/multisite.clab.yml --cleanup

test:
	sudo .venv/bin/pytest -v

generate: validate
	.venv/bin/python scripts/generate.py

validate:
	.venv/bin/python scripts/validate.py
