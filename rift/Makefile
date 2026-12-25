# Independent Tracker CE plugin; DEPS can point to the shared read-only SDK checkout.
ROOT := $(abspath ..)
DEPS ?= $(ROOT)
OUT := $(ROOT)/build/rift
CE := $(DEPS)/third_party/tracker-ce
SDK := $(CE)/synth-plugin-sdk
TOOLCHAIN ?= $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
FLAGS = $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TOOLCHAIN)
PYTHON ?= $(DEPS)/.venv/bin/python
HOST_CXX ?= clang++
DEFAULT_VOICES ?= 2
MAX_VOICES ?= 4
export PYTHONDONTWRITEBYTECODE := 1
HEADERS := $(wildcard *.h) $(ROOT)/src/dsp/util.h $(OUT)/waves.inc Makefile

.DEFAULT_GOAL := all
.PHONY: all test check bank themes classics dubstep chamber hq mono reference
# Isolated outputs: the Raw image and banks must never be overwritten by an experiment.
hq:
	$(MAKE) OUT=$(ROOT)/build/rift/hq RATE_FLAGS=-DRIFT_OS=2 all test

mono:
	$(MAKE) OUT=$(ROOT)/build/rift/mono RATE_FLAGS=-DRIFT_OS=2 DEFAULT_VOICES=1 MAX_VOICES=1 all
	PYTHONPATH=$(ROOT)/tools $(PYTHON) mono.py $(ROOT)/build/rift/mono/RIFT.psyn $(CE)

reference:
	$(MAKE) OUT=$(ROOT)/build/rift/reference RATE_FLAGS=-DRIFT_OS=4 test
all: $(OUT)/RIFT.psyn

$(OUT):
	mkdir -p $@

$(OUT)/waves.inc: tables.py | $(OUT)
	$(PYTHON) $< $@

$(OUT)/RIFT.elf: plugin.cpp $(HEADERS) $(SDK)/Makefile $(SDK)/tools/psyn.ld $(SDK)/include/psyn/psyn_cpp_bridge.h
	$(TOOLCHAIN)g++ $(shell $(FLAGS) print-CXXFLAGS) $(RATE_FLAGS) -DRIFT_MAX_VOICES=$(MAX_VOICES) -I$(OUT) $< \
	    $(shell $(FLAGS) print-LDFLAGS) -Wl,-Map=$(OUT)/RIFT.map -o $@

$(OUT)/RIFT.psyn: $(OUT)/RIFT.elf $(SDK)/tools/psyn_builder.py
	$(PYTHON) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	    --code-name RIFT --display-name RIFT --patch-folder RIFT \
	    --type-id-wave 0 --type-id-play-tracker 717 --default-voices $(DEFAULT_VOICES) --max-voices $(MAX_VOICES) \
	    --output-channels 2 --renders-aux 0 --has-sample-slots 1 --supports-idle-sleep 1 \
	    --has-voice-tick-idle 0 --has-randomize-patch 0

$(OUT)/test: test.cpp $(HEADERS)
	$(HOST_CXX) $(RATE_FLAGS) -std=c++20 -Wall -Wextra -Werror -O1 -g -fsanitize=address,undefined \
	    -fno-sanitize-recover=undefined -fno-omit-frame-pointer -I$(OUT) $< -o $@

test: $(OUT)/test
	$<

bank: $(OUT)/RIFT.psyn bank.py touch.py
	PYTHONPATH=$(ROOT)/tools $(PYTHON) bank.py $< $(CE)

themes: $(OUT)/RIFT.psyn bank.py touch.py themes.py
	PYTHONPATH=$(ROOT)/tools $(PYTHON) bank.py $< $(CE) --themes

classics: $(OUT)/RIFT.psyn bank.py touch.py themes.py classics.py
	PYTHONPATH=$(ROOT)/tools $(PYTHON) bank.py $< $(CE) --classics

dubstep: $(OUT)/RIFT.psyn bank.py touch.py themes.py dubstep.py
	PYTHONPATH=$(ROOT)/tools $(PYTHON) bank.py $< $(CE) --dubstep

chamber: $(OUT)/RIFT.psyn bank.py touch.py themes.py chamber.py
	PYTHONPATH=$(ROOT)/tools $(PYTHON) bank.py $< $(CE) --chamber

check: test bank themes classics dubstep chamber
