.PHONY: install test run demo validate

install:
	python -m venv .venv
	. .venv/bin/activate && pip install -r requirements.txt

test:
	pytest

run:
	streamlit run app.py

demo:
	python scripts/make_demo_data.py

validate:
	python scripts/validate_datasets.py

