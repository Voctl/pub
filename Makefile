CC ?= cc
CFLAGS ?= -O2
CPPFLAGS ?=
LDFLAGS ?=

WARNFLAGS = -std=c11 -Wall -Wextra -Wpedantic -Werror
BUILD_DIR = .build
PROGRAM = $(BUILD_DIR)/voctl-stat
SOURCE = main/voctl-stat/voctl-stat.c

.PHONY: all check clean build-package publish deploy-site

all: $(PROGRAM)

$(BUILD_DIR):
	mkdir -p "$@"

$(PROGRAM): $(SOURCE) | $(BUILD_DIR)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(WARNFLAGS) -o "$@" "$<" $(LDFLAGS)

check: $(PROGRAM)
	@test "$$($(PROGRAM) --version)" = "voctl-stat 0.1.0"
	@$(PROGRAM) --help >/dev/null
	@$(PROGRAM) >/dev/null
	@sh -n scripts/build.sh
	@sh -n scripts/publish.sh
	@sh -n scripts/deploy-site.sh
	@sh -n scripts/generate-site.sh
	@test -s www/index.html
	@test -s www/packages/index.html
	@test -s www/packages/voctl-stat/index.html
	@test -s www/logs/index.html
	@test -s www/repository/index.html
	@echo "checks passed"

build-package:
	./scripts/build.sh

publish:
	./scripts/publish.sh

deploy-site:
	./scripts/deploy-site.sh

clean:
	rm -rf "$(BUILD_DIR)"
