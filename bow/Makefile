# Independent build. DEPS may point to a different, read-only Tracker checkout.
HERE := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
ROOT := $(abspath $(HERE)/..)
OUT := $(ROOT)/build/bow
DEPS ?= $(ROOT)
CE := $(DEPS)/third_party/tracker-ce
SDK := $(CE)/synth-plugin-sdk
TOOLCHAIN ?= $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
SDK_FLAGS = $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TOOLCHAIN)
HEADERS := $(HERE)/controls.def $(HERE)/metadata.h $(HERE)/controls.h $(HERE)/modulation.h $(HERE)/string_motion.h $(HERE)/engine.h $(HERE)/effects.h $(HERE)/motion.h $(HERE)/contact.h $(HERE)/pluck.h $(HERE)/instrument.h $(HERE)/wood.h $(ROOT)/src/dsp/util.h $(HERE)/Makefile
PYTHON ?= $(DEPS)/.venv/bin/python
HOST_CXX ?= clang++
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all test demo smoke performance bank
all: $(OUT)/BOW.psyn

$(OUT):
	mkdir -p $@

# Use newlib's word-wide memset for body and voice resets, not nano's byte loop.
$(OUT)/BOW.elf: $(HERE)/bow.cpp $(HEADERS) $(SDK)/Makefile $(SDK)/tools/psyn.ld \
                $(SDK)/include/psyn/psyn_plugin.h | $(OUT)
	$(TOOLCHAIN)g++ $(shell $(SDK_FLAGS) print-CXXFLAGS) $< \
	    $(filter-out --specs=nano.specs,$(shell $(SDK_FLAGS) print-LDFLAGS)) -Wl,-Map=$(OUT)/BOW.map -o $@

$(OUT)/BOW.psyn: $(OUT)/BOW.elf $(SDK)/tools/psyn_builder.py
	$(PYTHON) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	    --code-name BOW --display-name BOW --patch-folder BOW \
	    --type-id-wave 0 --type-id-play-tracker 713 --default-voices 2 --max-voices 4 \
	    --output-channels 2 --renders-aux 0 --has-sample-slots 0 --supports-idle-sleep 1 \
	    --has-voice-tick-idle 0 --has-randomize-patch 0

$(OUT)/test: $(HERE)/test.cpp $(HEADERS) $(ROOT)/host/wav.h | $(OUT)
	$(HOST_CXX) -std=c++20 -Wall -Wextra -O1 -g -fsanitize=address,undefined \
	    -fno-sanitize-recover=undefined -fno-omit-frame-pointer $< -o $@

test: $(OUT)/test
	$(PYTHON) $(HERE)/test_triad.py
	$<

demo: $(OUT)/test
	$< $(OUT)/registers.wav $(OUT)/legato.wav $(OUT)/bow.wav $(OUT)/solo.wav
	$< $(OUT)/velocity.wav

bank: $(OUT)/BOW.psyn
	PYTHONPATH=$(ROOT)/tools $(PYTHON) $(HERE)/bank.py $<

performance: $(OUT)/BOW.psyn
	PYTHONPATH=$(ROOT)/tools $(PYTHON) $(HERE)/performance.py $< $(OUT)/performance.wav

smoke: $(OUT)/BOW.psyn
	PYTHONPATH=$(ROOT)/tools $(PYTHON) $(HERE)/smoke.py $< $(CE)
