.PHONY: install test pilot verify dai
install:
	python -m pip install -e .[dev]
test:
	python -m pytest -q
pilot:
	python -m adr.cli run --config experiments/configs/pilot-a0a1.yaml --out runs
verify:
	python -m adr.cli verify runs
dai:
	python -m adr.cli dai runs
