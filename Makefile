CC ?= cc
CFLAGS ?= -O2
CPPFLAGS ?=
LDFLAGS ?=

WARNFLAGS = -std=c11 -Wall -Wextra -Wpedantic -Werror
BUILD_DIR = .build
PROGRAM = $(BUILD_DIR)/voctl-stat
SOURCE = packages/voctl-stat/voctl-stat.c

.PHONY: all check clean

all: $(PROGRAM)

$(BUILD_DIR):
	mkdir -p "$@"

$(PROGRAM): $(SOURCE) | $(BUILD_DIR)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(WARNFLAGS) -o "$@" "$<" $(LDFLAGS)

check: $(PROGRAM)
	@test "$$($(PROGRAM) --version)" = "voctl-stat 0.1.0"
	@$(PROGRAM) --help >/dev/null
	@$(PROGRAM) >/dev/null
	@echo "checks passed"

clean:
	rm -rf "$(BUILD_DIR)"
