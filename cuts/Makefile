ROOT := $(abspath ..)
DEPS ?= $(if $(wildcard $(ROOT)/third_party/tracker-ce),$(ROOT),$(abspath $(ROOT)/../../..))
SDK := $(DEPS)/third_party/tracker-ce/synth-plugin-sdk
TC := $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
PY := $(DEPS)/.venv/bin/python
OUT := $(ROOT)/build/cuts
FLAGS := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TC)
export PYTHONPATH := $(ROOT)/tools
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all check demo orbit perform bank bank-check
all: $(OUT)/CUTS.psyn

$(OUT)/vowel.h: vowel.py
	mkdir -p $(OUT)
	$(PY) $< $@

$(OUT)/CUTS.elf: plugin.cpp deck.h controls.h transport.h gesture.h score.h middle.h marked.h performance.h wear.h $(OUT)/vowel.h Makefile ../src/dsp/sample_view.h ../src/dsp/util.h $(SDK)/include/psyn/psyn_cpp_bridge.h
	$(TC)g++ $(shell $(FLAGS) print-CXXFLAGS) -I$(OUT) $< $(shell $(FLAGS) print-LDFLAGS) -o $@

$(OUT)/CUTS.psyn: $(OUT)/CUTS.elf $(SDK)/tools/psyn_builder.py
	$(PY) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	  --code-name CUTS --display-name CUTS --patch-folder CUTS \
	  --type-id-wave 0 --type-id-play-tracker 716 --default-voices 1 --max-voices 1 \
	  --output-channels 2 --renders-aux 0 --has-sample-slots 1 --supports-idle-sleep 1 \
	  --has-voice-tick-idle 0 --has-randomize-patch 0

check: $(OUT)/CUTS.psyn
	$(PY) verify.py $<
	$(PY) perform.py $<
	$(PY) transport_test.py $<
	$(PY) mark_test.py $<
	$(PY) repeat_test.py $<
	$(PY) feel_test.py $<
	$(PY) wear_test.py $<

perform: $(OUT)/CUTS.psyn
	$(PY) perform.py $<

demo: $(OUT)/CUTS.psyn
	$(PY) audition.py $<

orbit: $(OUT)/CUTS.psyn
	$(PY) orbit.py $<

CRATE := $(OUT)/crate
PRESS ?= $(CRATE)/press
bank: $(OUT)/CUTS.psyn
	$(PY) crate.py $(CRATE)/raw $(PRESS)
	$(PY) bank.py $< $(PRESS)

bank-check:
	$(PY) bank_test.py $(PRESS)/CUTS-32.zip
