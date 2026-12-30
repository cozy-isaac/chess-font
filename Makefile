PY ?= python3
CLANG ?= clang
HARFBUZZ ?= ../harfbuzz
SYSROOT ?= /usr/share/wasi-sysroot

all: font
font:                 ## build the font and copy it into the site
	cd font && $(PY) build.py 33 Chess && cp Chess.woff2 Chess.ttf ../docs/
	$(PY) tools/stamp.py
engine:               ## compile the chess program that goes into the font, then build the font
	$(CLANG) --target=wasm32 -O3 -fno-builtin -nostdlib -Wall -Wno-unused-function -Wl,--no-entry,-z,stack-size=1048576,--strip-all wasm/shape.c -o wasm/chess.wasm
	$(MAKE) font
harfbuzz:             ## compile HarfBuzz for the page; HARFBUZZ is a checkout of its source
	$(CLANG)++ --target=wasm32-wasip1 --sysroot=$(SYSROOT) -std=c++17 -Oz -flto -fno-exceptions -fno-rtti -fno-threadsafe-statics -mexec-model=reactor \
	  -DHB_TINY -DHAVE_WASM -DHB_NO_WASM_BUDGET '-DHB_CONFIG_OVERRIDE_H="config-override.h"' -Iwasm/host -Iwasm/host/include -I$(HARFBUZZ)/src \
	  $(HARFBUZZ)/src/harfbuzz.cc wasm/host/page.cc -Wl,--export=malloc,--export-table,--strip-all,-z,stack-size=262144 -nostdlib++ -o docs/harfbuzz.wasm
	chmod 644 docs/harfbuzz.wasm
	$(PY) tools/stamp.py
test: test-engine test-rules
test-engine: font     ## whole games against the strong engine, compared with python-chess (needs Node)
	$(PY) wasm/check.py 60
test-rules: font      ## 20 whole games against the simple version, compared with python-chess
	cd font && $(PY) check.py Chess.ttf 33 30 50
serve:
	$(PY) -m http.server -d docs 8000
.PHONY: all font engine harfbuzz test test-engine test-rules serve
