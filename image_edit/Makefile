CMAKE ?= cmake
BUILD_DIR ?= build
BUILD_TYPE ?= Release
JOBS ?= $(shell nproc)
PREFIX ?= /usr/local

.PHONY: all configure build test run install clean help

all: build

configure:
	@command -v "$(CMAKE)" >/dev/null 2>&1 || { \
		echo "cmake is required. On Ubuntu, install: cmake g++ qt6-base-dev libqt6svg6-dev libgtest-dev"; \
		exit 1; \
	}
	$(CMAKE) -S . -B "$(BUILD_DIR)" -DCMAKE_BUILD_TYPE="$(BUILD_TYPE)"

build: configure
	$(CMAKE) --build "$(BUILD_DIR)" --parallel "$(JOBS)"

test: build
	ctest --test-dir "$(BUILD_DIR)" --output-on-failure

run: build
	"./$(BUILD_DIR)/svg-playground"

install: build
	$(CMAKE) --install "$(BUILD_DIR)" --prefix "$(PREFIX)"

clean:
	$(CMAKE) -E remove_directory "$(BUILD_DIR)"

help:
	@printf '%s\n' \
		"make              Configure and build the application" \
		"make test         Build and run GoogleTest tests" \
		"make run          Build and launch the application" \
		"make clean        Remove build output" \
		"make install      Install under PREFIX (default: /usr/local)" \
		"BUILD_TYPE=Debug  Select another CMake build type" \
		"BUILD_DIR=out     Select another build directory"
