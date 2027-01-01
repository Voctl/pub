# pub -- source code cross-reference browser
# Makefile

SHELL = /bin/sh

PUB_DATA  ?= /srv/pub-data
PUB_SITE  ?= /srv/pub
PUB_CTAGS ?= ctags

# Scripts
PUB        = scripts/pub
PUB_INDEX  = scripts/pub-index
PUB_RENDER = scripts/pub-render

# Test runner
TESTS      = tests/run-tests

.PHONY: all check deps index render deploy clean status bench

# Default: syntax-check scripts
all: check-syntax

# Run all tests
check: check-syntax check-deps
	@sh $(TESTS) 2>&1
	@echo "all checks passed"

# Check script syntax only (no dependencies required)
check-syntax:
	@sh -n scripts/pub
	@python3 -m py_compile scripts/pub-index
	@python3 -m py_compile scripts/pub-render
	@sh -n tests/run-tests
	@echo "syntax ok"

# Check required runtime dependencies
check-deps:
	@python3 -c "import sys; assert sys.version_info >= (3,6), 'python3.6+ required'" \
		|| { echo "pub: python3.6+ is required"; exit 1; }
	@python3 -c "import pygments" 2>/dev/null \
		|| { echo "pub: pygments is required: pip3 install pygments"; exit 1; }
	@command -v git >/dev/null 2>&1 \
		|| { echo "pub: git is required"; exit 1; }
	@command -v grep >/dev/null 2>&1 \
		|| { echo "pub: grep is required"; exit 1; }
	@if [ "$(PUB_CTAGS)" != "ctags" ]; then \
		command -v "$(PUB_CTAGS)" >/dev/null 2>&1 \
			|| { echo "pub: ctags not found at $(PUB_CTAGS); symbol index will be empty"; }; \
	else \
		command -v ctags >/dev/null 2>&1 \
			|| echo "pub: warning: ctags not in PATH; symbol index will be empty"; \
	fi
	@echo "deps ok"

# Update all repos, rebuild indexes, render site
index:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" \
		./$(PUB) update
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" \
		./$(PUB) index

render:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" \
		./$(PUB) render

# Full deploy: update + index + render
deploy:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" PUB_CTAGS="$(PUB_CTAGS)" \
		./$(PUB) deploy

# Install Alpine dependencies (requires root / doas)
apk-deps:
	apk add --no-cache python3 py3-pygments git grep ctags
	@echo "Alpine deps installed"

clean:
	rm -rf tests/_tmp

# Deterministic performance benchmark (no network / large repos)
bench:
	PUB_CTAGS="$(PUB_CTAGS)" python3 tests/bench_xref.py

# Show status
status:
	PUB_DATA="$(PUB_DATA)" PUB_SITE="$(PUB_SITE)" ./$(PUB) status
