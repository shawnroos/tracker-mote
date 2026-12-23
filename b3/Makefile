ROOT := $(abspath ..)
DEPS ?= $(if $(wildcard $(ROOT)/third_party/tracker-ce),$(ROOT),$(abspath $(ROOT)/../../..))
CE := $(DEPS)/third_party/tracker-ce
SDK := $(CE)/synth-plugin-sdk
TC := $(DEPS)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
PY := $(DEPS)/.venv/bin/python
OUT := $(ROOT)/build/b3
FLAGS := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk SDK=$(SDK) TOOLCHAIN=$(TC)
HEADERS := $(wildcard *.h)
HOST := clang++ -std=gnu++20 -O1 -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all
export PYTHONDONTWRITEBYTECODE := 1
export PYTHONPATH := $(ROOT)/b3:$(ROOT)/tools

.PHONY: character-demo all test verify-arm verify-packed audition check verify-release bank demo stress tape-demo sweep-demo human-demo mod-demo verify-mod
all: $(OUT)/B3K.psyn
check: test verify-arm verify-release verify-mod stress verify-packed

$(OUT):
	mkdir -p $@

$(OUT)/B3K.elf: plugin.cpp $(HEADERS) Makefile $(SDK)/include/psyn/psyn_cpp_bridge.h $(SDK)/tools/psyn.ld | $(OUT)
	$(TC)g++ $(shell $(FLAGS) print-CXXFLAGS) $< $(shell $(FLAGS) print-LDFLAGS) -Wl,-Map=$(OUT)/B3K.map -o $@

$(OUT)/B3K.psyn: $(OUT)/B3K.elf $(SDK)/tools/psyn_builder.py
	$(PY) $(SDK)/tools/psyn_builder.py --elf $< --out $@ \
	  --code-name B3K --display-name B3K --patch-folder B3K \
	  --type-id-wave 0 --type-id-play-tracker 714 --default-voices 4 --max-voices 4 \
	  --output-channels 2 --renders-aux 0 --has-sample-slots 0 --supports-idle-sleep 1 \
	  --has-voice-tick-idle 0 --has-randomize-patch 0

# Clang-tidy stubs bypass CE's allocator and parameter dispatch. Compile the
# firmware branches without changing the compiler identity seen by Boost.
$(OUT)/InstrumentImpl.cpp: $(CE)/synth/source/instrument/InstrumentImpl.cpp Makefile | $(OUT)
	$(PY) -c 'import pathlib,sys; s=pathlib.Path(sys.argv[1]).read_text(); assert s.count("#ifdef __clang__")==2; pathlib.Path(sys.argv[2]).write_text(s.replace("#ifdef __clang__", "#if 0"))' $< $@

$(OUT)/part $(OUT)/routing: $(OUT)/%: tests/%.cpp tests/fixture.h plugin.cpp $(HEADERS) $(OUT)/InstrumentImpl.cpp Makefile
	$(HOST) -DPRODUCT=WAVE -DPRODUCT_WAVE -DTINY_OPTIONAL_x64 '-D_GLIBCXX_THROW_OR_ABORT(x)=abort()' \
	  $(addprefix -isystem ,$(addprefix $(CE)/,synth/include synth/config synth/source synth/source/instrument util/include util/3rdparty util/3rdparty/boost synth-plugin-sdk/include)) \
	  $< $(OUT)/InstrumentImpl.cpp -o $@

$(OUT)/manual: tests/manual.cpp $(HEADERS) Makefile | $(OUT)
	$(HOST) $< -o $@

$(OUT)/motion: tests/motion.cpp $(HEADERS) Makefile | $(OUT)
	$(HOST) $< -o $@

$(OUT)/tape-test: tests/tape.cpp $(HEADERS) Makefile | $(OUT)
	$(HOST) $< -o $@

$(OUT)/character: tests/character.cpp $(HEADERS) Makefile | $(OUT)
	$(HOST) $< -o $@

test: $(OUT)/part $(OUT)/routing $(OUT)/manual $(OUT)/motion $(OUT)/tape-test $(OUT)/character
	$(OUT)/part
	$(OUT)/routing
	$(OUT)/manual tests/wiring.csv
	$(OUT)/motion
	$(OUT)/tape-test
	$(OUT)/character

verify-arm: $(OUT)/B3K.psyn
	$(PY) tests/arm.py $< $(CE)

audition: $(OUT)/B3K.psyn
	$(PY) audition.py $< $(OUT)

NANOPB := $(CE)/util/3rdparty/nanopb
$(OUT)/decoder: $(ROOT)/host/patch_decode.c Makefile | $(OUT)
	clang -std=c11 -DPB_ENABLE_MALLOC=1 -I$(NANOPB) -I$(CE)/synth -o $@ $< \
	  $(CE)/synth/source/patch/Patch.pb.c $(CE)/synth/source/sequencer/Sequence.pb.c \
	  $(NANOPB)/pb_decode.c $(NANOPB)/pb_common.c

$(OUT)/B3K.zip: $(OUT)/B3K.psyn presets.py release.py device.py $(ROOT)/tools/patch_codec.py
	$(PY) release.py $< $@

bank: $(OUT)/B3K.zip

verify-packed: $(OUT)/B3K.zip
	$(PY) tests/packed.py $<

verify-mod: $(OUT)/B3K.zip $(OUT)/decoder
	$(PY) tests/mod.py $< $(OUT)/decoder

mod-demo: $(OUT)/B3K.zip
	$(PY) mod_demo.py $< $(OUT)

verify-release: $(OUT)/B3K.zip $(OUT)/decoder
	$(PY) tests/release.py $< $(OUT)/decoder

stress: $(OUT)/B3K.zip
	$(PY) tests/stress.py $<

demo: $(OUT)/B3K.zip
	$(PY) demo.py $< $(OUT)

tape-demo: $(OUT)/B3K.zip
	$(PY) tape_demo.py $< $(OUT)

sweep-demo: $(OUT)/B3K.zip
	$(PY) sweep_demo.py $< $(OUT)

character-demo: $(OUT)/B3K.zip
	$(PY) character_demo.py $< $(OUT)

human-demo: $(OUT)/B3K.zip
	$(PY) human_demo.py $< $(OUT)
