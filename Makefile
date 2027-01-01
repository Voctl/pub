PUB_DATA  ?= /srv/pub-data
PUB_SITE  ?= /srv/pub
PUB_CTAGS ?= ctags

.PHONY: check index render deploy status

check:
	sh -n scripts/pub
	python3 -m py_compile scripts/pub-config scripts/pub-index scripts/pub-render
	python3 -c "import pygments"

index:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" ./scripts/pub update
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" ./scripts/pub index

render:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" ./scripts/pub render

deploy:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" ./scripts/pub deploy

status:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./scripts/pub status
