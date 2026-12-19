.PHONY: install test pilot verify dai dashboard reproduce reproduce-verify reproduce-full
install:
	python -m pip install -e .[dev,analysis]
test:
	python -m pytest -q
pilot:
	python -m adr.cli run --config experiments/configs/pilot-a0a1.yaml --out runs
verify:
	python -m adr.cli verify runs
dai:
	python -m adr.cli dai runs
dashboard:
	python dashboard/app.py
reproduce:
	python reproducibility/reproduce.py --mode fast
reproduce-verify:
	python reproducibility/reproduce.py --mode verify-only
reproduce-full:
	python reproducibility/reproduce.py --mode full
