HOME = $(shell echo $$HOME)

.PHONY: configure
configure:
	@echo "Configuring project"
	meson setup build --buildtype=release

.PHONY: build
build: configure
	@echo "Building project"
	meson compile -C build

.PHONY: install
install: build
	@echo "Installing project"
	install -Dm755 build/src/llvm-jaccard $(HOME)/.local/bin/llvm-jaccard
	install -Dm755 build/src/llvm-similarity $(HOME)/.local/bin/llvm-similarity
