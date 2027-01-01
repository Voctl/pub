SHELL   ?= /bin/sh
PUB_DATA ?= $(HOME)/.local/share/pub-data
PUB_SITE ?= $(HOME)/.local/share/pub-site

.PHONY: check test build deploy status man-pages

check:
	sh -n scripts/pub pub tests/run-tests
	python3 -m py_compile scripts/pub.py scripts/fetch-man-pages
	python3 scripts/pub.py --help >/dev/null
	sh tests/run-tests

test:
	sh tests/run-tests

build:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./scripts/pub build

deploy:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./scripts/pub deploy

status:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./scripts/pub status

man-pages:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./scripts/fetch-man-pages
