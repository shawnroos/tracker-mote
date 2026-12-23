# From the repo root: make -C strung DEPS=/path/to/prepared/Tracker check
ROOT := $(abspath ..)
DEPS ?= $(ROOT)
CE := $(DEPS)/third_party/tracker-ce
SDK := $(CE)/synth-plugin-sdk
TC := $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
PY := $(DEPS)/.venv/bin/python
OUT := $(ROOT)/build/strung
FLAGS := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TC)
export PYTHONDONTWRITEBYTECODE := 1

HEADERS := engine.h bed.h waveguide.h room.h chord.h modulation.h controls.h performance.h
.PHONY: all check host smoke bank bank-audio lifecycle verify
all: $(OUT)/STRUNG.psyn
check: host smoke lifecycle verify

$(OUT):
	mkdir -p $@

$(OUT)/STRUNG.elf: plugin.cpp editor.h $(HEADERS) Makefile $(SDK)/include/psyn/psyn_plugin.h $(SDK)/include/psyn/psyn_cpp_bridge.h $(SDK)/tools/psyn.ld | $(OUT)
	$(TC)g++ $(shell $(FLAGS) print-CXXFLAGS) $< $(shell $(FLAGS) print-LDFLAGS) -Wl,-Map=$(OUT)/STRUNG.map -o $@

$(OUT)/STRUNG.psyn: $(OUT)/STRUNG.elf $(SDK)/tools/psyn_builder.py
	$(PY) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	  --code-name STRUNG --display-name STRUNG --patch-folder STRUNG \
	  --type-id-wave 0 --type-id-play-tracker 712 --default-voices 4 --max-voices 4 \
	  --output-channels 2 --renders-aux 0 --has-sample-slots 0 --supports-idle-sleep 1 \
	  --has-voice-tick-idle 0 --has-randomize-patch 0

$(OUT)/test: test.cpp $(HEADERS) ../host/wav.h Makefile | $(OUT)
	clang++ -std=c++20 -O1 -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all $< -o $@

host: $(OUT)/test
	$< $(OUT)/STRUNG.wav

smoke: $(OUT)/STRUNG.psyn smoke.py
	PYTHONPATH=$(ROOT)/tools $(PY) smoke.py $< $(CE)

NANOPB := $(CE)/util/3rdparty/nanopb
$(OUT)/patch_decode: ../host/patch_decode.c $(CE)/synth/source/patch/Patch.pb.c $(CE)/synth/source/sequencer/Sequence.pb.c $(NANOPB)/pb_decode.c $(NANOPB)/pb_common.c | $(OUT)
	$(CC) -std=c11 -DPB_ENABLE_MALLOC=1 -I$(NANOPB) -I$(CE)/synth -o $@ $^

bank: $(OUT)/STRUNG.psyn $(OUT)/patch_decode
	PYTHONPATH=$(ROOT)/tools $(PY) bank.py $^ $(OUT)/unstrung

lifecycle: $(OUT)/STRUNG.psyn lifecycle.py
	PYTHONPATH=$(ROOT)/tools $(PY) lifecycle.py $<

verify: bank measure.py reference.json
	PYTHONPATH=$(ROOT)/tools $(PY) measure.py $(OUT)/STRUNG.psyn $(OUT)/unstrung/Unstrung.zip

bank-audio: bank
	PYTHONPATH=$(ROOT)/tools $(PY) bank_audio.py $(OUT)/STRUNG.psyn $(OUT)/unstrung
