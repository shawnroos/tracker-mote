# From the repo root: make -C tines DEPS=/path/to/prepared/Tracker check
ROOT := $(abspath ..)
DEPS ?= $(ROOT)
CE := $(DEPS)/third_party/tracker-ce
SDK := $(CE)/synth-plugin-sdk
TC := $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
PY := $(DEPS)/.venv/bin/python
OUT := $(ROOT)/build/tines
FLAGS := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TC)
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all check host smoke audition piece human human-arm bank
all: $(OUT)/TINES.psyn
check: host smoke

$(OUT):
	mkdir -p $@

$(OUT)/TINES.elf: plugin.cpp human.h effects.h engine.h mechanics.h modulation.h voicing.h Makefile $(SDK)/include/psyn/psyn_cpp_bridge.h $(SDK)/tools/psyn.ld | $(OUT)
	$(TC)g++ $(shell $(FLAGS) print-CXXFLAGS) $(TINES_FLAGS) $< $(shell $(FLAGS) print-LDFLAGS) -Wl,-Map=$(OUT)/TINES.map -o $@

$(OUT)/TINES.psyn: $(OUT)/TINES.elf $(SDK)/tools/psyn_builder.py
	$(PY) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	  --code-name TINES --display-name TINES --patch-folder TINES \
	  --type-id-wave 0 --type-id-play-tracker 711 --default-voices 4 --max-voices 4 \
	  --output-channels 2 --renders-aux 0 --has-sample-slots 0 --supports-idle-sleep 1 \
	  --has-voice-tick-idle 0 --has-randomize-patch 0

$(OUT)/test: test.cpp human.h effects.h engine.h mechanics.h modulation.h voicing.h ../host/wav.h Makefile | $(OUT)
	clang++ -std=c++20 -O1 -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all $< -o $@

host: $(OUT)/test
	$< $(OUT)/TINES.wav

smoke: $(OUT)/TINES.psyn smoke.py
	PYTHONPATH=$(ROOT)/tools $(PY) smoke.py $< $(CE) $(M1)

human: human_demo.cpp human.h engine.h mechanics.h modulation.h effects.h voicing.h ../host/wav.h | $(OUT)
	mkdir -p $(OUT)/human
	clang++ -std=c++20 -O2 -Wall -Wextra human_demo.cpp -o $(OUT)/human/render
	$(OUT)/human/render $(OUT)/human

human-arm:
	$(MAKE) OUT=$(OUT)/human-arm TINES_FLAGS=-DTINES_HUMAN_M1 M1=Human smoke

$(OUT)/bank-render: bank_render.cpp human.h engine.h mechanics.h modulation.h effects.h voicing.h ../host/wav.h | $(OUT)
	clang++ -std=c++20 -Wall -Wextra -O2 $< -o $@

# The parent target links the firmware's own nanopb and patch descriptors.
bank: host human-arm $(OUT)/bank-render bank.py sounds.py INSTALL.txt
	$(MAKE) -C $(ROOT) TRACKER_CE=$(CE) $(ROOT)/build/host/patch_decode
	PYTHONPATH=$(ROOT)/tools $(PY) -u bank.py $(OUT) $(CE) $(ROOT)/build/host/patch_decode $(ROOT)/dist

MINIATURE_BANKS := backline low-end plucked machines organisms broken-physics
ADDONS := bent-metal found-objects timber $(MINIATURE_BANKS)
.PHONY: $(ADDONS) miniatures
miniatures: $(MINIATURE_BANKS) miniatures.py
	PYTHONPATH=$(ROOT)/tools $(PY) miniatures.py $(OUT)

$(ADDONS): human-arm $(OUT)/bank-render bank.py
	$(MAKE) -C $(ROOT) TRACKER_CE=$(CE) $(ROOT)/build/host/patch_decode
	PYTHONPATH=$(ROOT)/tools $(PY) -u bank.py --$@ $(OUT) $(CE) $(ROOT)/build/host/patch_decode $(ROOT)/dist

# Local development only: the frozen baseline is not a build dependency.
V2 ?= $(ROOT)/build/tines-v2/tines
AUDIO_PY ?= $(ROOT)/build/calibration/.venv/bin/python
piece: piece.cpp effects.h engine.h mechanics.h modulation.h voicing.h night_ferry.py | $(OUT)
	clang++ -std=c++20 -Wall -Wextra -O2 -I. piece.cpp -o $(OUT)/night-ferry
	$(AUDIO_PY) night_ferry.py $(OUT)/night-ferry $(OUT)/night

audition: performance.cpp effects.h engine.h mechanics.h modulation.h voicing.h audition.py | $(OUT)
	clang++ -std=c++20 -O2 -DTINES_V2 -I$(V2) performance.cpp -o $(OUT)/previous
	clang++ -std=c++20 -O2 -I. performance.cpp -o $(OUT)/current
	$(AUDIO_PY) audition.py $(OUT)/previous $(OUT)/current $(OUT)/audition
