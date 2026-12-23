setup:
	python3 -m venv .venv
	.venv/bin/pip install --only-binary=:all: -r requirements.txt

setup-dev:
	python3 -m venv .venv
	.venv/bin/pip install --only-binary=:all: -r requirements-dev.txt

setup-google:
	python3.12 -m venv .venv-google
	.venv-google/bin/pip install --only-binary=:all: -r requirements.txt -r requirements-google.txt

doctor:
	python3 main.py doctor

serve:
	python3 main.py serve

chat:
	python3 main.py chat

test:
	python3 -m pytest -q

lint:
	python3 -m ruff check main.py app tests
