# SKAN - granular sample synth engine for Polyend Tracker CE (.psyn)
#
#   ./dependencies.sh    fetch the pinned SDK, DSP sources and toolchain (once)
#   make                 build SKAN.psyn (the only installable engine)
#   make test            host tests under AddressSanitizer + UBSan
#   make render          render demo WAVs to host/out/ and check them
#   make check           test the current instrument and compatible factory bank
#   make skan-presets    audition all 42 CE-sample presets and write WAVs
#                        and index.html to host/out/skan/
#   make release         build dist/SKAN-<version>/ and dist/SKAN-<version>.zip
#   make mutants         break the code on purpose and watch the tests fail
#   make verify          everything above
#   make check-releases  compare the pinned firmware source with release tags

ROOT        := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VERSION     := $(strip $(shell cat $(ROOT)/VERSION))

TRACKER_CE  := $(ROOT)/third_party/tracker-ce
SDK_DIR     := $(TRACKER_CE)/synth-plugin-sdk
BUILD       := $(ROOT)/build
DIST        := $(ROOT)/dist
BUNDLE      := $(DIST)/SKAN-$(VERSION)

# The SDK is written for GNU Arm Embedded 10.3-2021.10 (the toolchain the
# firmware's CI uses). Newer GCCs (13+) reject the SDK headers under
# -ffreestanding, so the pinned 10.3 from ./dependencies.sh is the default.
PINNED_TC   := $(ROOT)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
TOOLCHAIN   ?= $(PINNED_TC)
CXX_ARM     := $(TOOLCHAIN)g++
SIZE_ARM    := $(TOOLCHAIN)size
READELF_ARM := $(TOOLCHAIN)readelf
NM_ARM      := $(TOOLCHAIN)nm
OBJDUMP_ARM := $(TOOLCHAIN)objdump

PYTHON      ?= python3
HOST_CXX    ?= clang++
HOST_CC     ?= clang
VENV        := $(ROOT)/.venv
VENV_PY     := $(VENV)/bin/python

ifeq ($(wildcard $(SDK_DIR)/Makefile),)
  $(error $(SDK_DIR) is missing. Run ./dependencies.sh first)
endif

# Exactly the SDK's flags (see tools/sdk_flags.mk), plus SKAN's include path.
SDK_FLAGS_MAKE := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk \
                  SDK=$(SDK_DIR) TOOLCHAIN=$(TOOLCHAIN)
SDK_CXXFLAGS := $(shell $(SDK_FLAGS_MAKE) print-CXXFLAGS)
SDK_LDFLAGS  := $(shell $(SDK_FLAGS_MAKE) print-LDFLAGS)

SKAN_SOURCES := $(ROOT)/src/skan.cpp
SKAN_HEADERS := $(ROOT)/src/skan_params.h $(ROOT)/src/skan_engine.h $(ROOT)/src/skan_mod.h $(wildcard $(ROOT)/src/dsp/*.h) \
                $(ROOT)/src/dsp/fallback_tone_data.inc
SDK_DEPS     := $(SDK_DIR)/include/psyn/psyn_plugin.h \
                $(SDK_DIR)/include/psyn/psyn_cpp_bridge.h \
                $(SDK_DIR)/tools/psyn.ld $(SDK_DIR)/tools/psyn_builder.py

# .psyn header fields. See REFERENCE.md "Header fields" for why the Tracker type id
# is fixed instead of 0.
CODE_NAME        := SKAN
DISPLAY_NAME     := SKAN
PATCH_FOLDER     := SKAN
TYPE_ID_WAVE     := 0
TYPE_ID_TRACKER  := 78
DEFAULT_VOICES   := 2
MAX_VOICES       := 4

.PHONY: all size sdk-reference host test render check check-releases emu \
        emu-deps patches presets samples release test-release mutants verify clean distclean

all: skan size
.PHONY: skan
skan: $(BUILD)/SKAN.psyn
.PHONY: legacy-space
legacy-space: $(BUILD)/MOTE3.psyn

$(BUILD)/host/test_space: $(ROOT)/host/test_space.cpp $(SKAN_HEADERS) $(ROOT)/src/skan_routes.h
	@mkdir -p $(@D)
	$(HOST_CXX) $(HOST_CXXFLAGS) $(HOST_SAN) -DSKAN_ROUTED -I$(ROOT)/src $< -o $@

.PHONY: test-space
test-space: $(BUILD)/host/test_space
	$<

# ---------------------------------------------------------------------------
# Plugin
# ---------------------------------------------------------------------------
$(BUILD)/MOTE3.elf: $(ROOT)/src/legacy_controls.h $(ROOT)/src/skan_routes.h
$(BUILD)/MOTE3.elf: EDITION_FLAGS := -DSKAN_ROUTED
$(BUILD)/SKAN.elf: $(ROOT)/src/legacy_controls.h $(ROOT)/src/skan_editor.h $(ROOT)/src/skan_controls.h $(ROOT)/src/skan_routes.h $(ROOT)/src/direct_controls.h
$(BUILD)/SKAN.elf: EDITION_FLAGS := -DSKAN_ROUTED -DSKAN_DIRECT
$(BUILD)/SKAN.elf $(BUILD)/MOTE.elf $(BUILD)/MOTE3.elf: $(SKAN_SOURCES) $(SKAN_HEADERS) $(SDK_DEPS)
	@mkdir -p $(BUILD)
	@test -x $(CXX_ARM) || command -v $(CXX_ARM) >/dev/null || \
	  { echo "error: $(CXX_ARM) not found. Run ./dependencies.sh or pass TOOLCHAIN=<prefix>"; exit 1; }
	$(CXX_ARM) $(SDK_CXXFLAGS) $(EDITION_FLAGS) -I$(ROOT)/src $(SKAN_SOURCES) $(SDK_LDFLAGS) \
	  -Wl,-Map=$(@:.elf=.map) -o $@

# The header fields below come from variables in this file, so the Makefile
# itself is a prerequisite: change one and SKAN.psyn is packed again.
# Historical names reproduce old images for compatibility checks only.
$(BUILD)/MOTE.psyn: CODE_NAME := MOTE
$(BUILD)/MOTE.psyn: DISPLAY_NAME := Mote
$(BUILD)/MOTE.psyn: PATCH_FOLDER := MOTE
$(BUILD)/MOTE.psyn: TYPE_ID_TRACKER := 77
$(BUILD)/MOTE3.psyn: CODE_NAME := MOTE3
$(BUILD)/MOTE3.psyn: DISPLAY_NAME := Mote 3
$(BUILD)/MOTE3.psyn: PATCH_FOLDER := MOTE3
$(BUILD)/MOTE3.psyn: TYPE_ID_TRACKER := 78
$(BUILD)/SKAN.psyn $(BUILD)/MOTE3.psyn $(BUILD)/MOTE.psyn: $(BUILD)/%.psyn: $(BUILD)/%.elf $(ROOT)/Makefile $(ROOT)/VERSION
	$(PYTHON) $(SDK_DIR)/tools/psyn_builder.py \
		--elf $< \
		--out $@ \
		--code-name "$(CODE_NAME)" \
		--display-name "$(DISPLAY_NAME)" \
		--patch-folder "$(PATCH_FOLDER)" \
		--type-id-wave $(TYPE_ID_WAVE) \
		--type-id-play-tracker $(TYPE_ID_TRACKER) \
		--default-voices $(DEFAULT_VOICES) \
		--max-voices $(MAX_VOICES) \
		--output-channels 2 \
		--renders-aux 0 \
		--has-sample-slots 1 \
		--supports-idle-sleep 1 \
		--has-voice-tick-idle 1 \
		--has-randomize-patch 1

size: $(BUILD)/SKAN.elf
	$(SIZE_ARM) -A $< | grep -E "section|\.text|\.rodata|\.init_array|\.data|\.bss|Total"
	$(SIZE_ARM) $<

# The SDK's own reference engines, built with the same toolchain. Used as the
# known-good baseline by `make check`.
sdk-reference: $(BUILD)/sdk/OXIDE.psyn

$(BUILD)/sdk/OXIDE.psyn: $(SDK_DIR)/engines/oxide.cpp $(SDK_DIR)/engines/chip.cpp $(SDK_DEPS)
	$(MAKE) -C $(SDK_DIR) BUILD_DIR=$(BUILD)/sdk TOOLCHAIN=$(TOOLCHAIN)

$(BUILD)/sdk/CHIP.psyn: $(BUILD)/sdk/OXIDE.psyn

# ---------------------------------------------------------------------------
# Host harness (native): the same engine code, no SDK, no emulator
# ---------------------------------------------------------------------------
HOST_CXXFLAGS := -std=c++20 -Wall -Wextra
HOST_SAN      := -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined \
                 -fno-omit-frame-pointer
HOST_DEPS     := $(SKAN_HEADERS) $(ROOT)/host/wav.h $(ROOT)/host/test_util.h

$(BUILD)/host/test_engine: $(ROOT)/host/test_engine.cpp $(HOST_DEPS)
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) $(HOST_SAN) -o $@ $<

$(BUILD)/host/test_mod: $(ROOT)/host/test_mod.cpp $(HOST_DEPS) $(wildcard $(ROOT)/host/mod/*.h)
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) $(HOST_SAN) -o $@ $<

# The same performance rendered by this engine and by the 0.1.0 engine taken
# from git. They must agree byte for byte (modulation off changes nothing).
# Both binaries come from one source file and one set of flags; only the
# include path differs.
V010_COMMIT := e116b7389e162633ec9dc1cd1a5da67d7409c1b2
$(BUILD)/v010/.ready:
	@rm -rf $(BUILD)/v010 && mkdir -p $(BUILD)/v010
	@git -C $(ROOT) cat-file -e $(V010_COMMIT)^{commit} 2>/dev/null || \
	  { echo "error: commit $(V010_COMMIT) (Mote 0.1.0) is not in this clone; the 0.1.0"; \
	    echo "       regression check needs the full history (git fetch --unshallow)"; exit 1; }
	git -C $(ROOT) archive $(V010_COMMIT) src | tar -x -C $(BUILD)/v010
	@touch $@

$(BUILD)/host/regress_new: $(ROOT)/host/regress_render.cpp $(SKAN_HEADERS)
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) -O2 -I$(ROOT)/src -o $@ $<

$(BUILD)/host/regress_v010: $(ROOT)/host/regress_render.cpp $(BUILD)/v010/.ready
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) -O2 -I$(BUILD)/v010/src -o $@ $<

$(BUILD)/host/render: $(ROOT)/host/render.cpp $(ROOT)/host/parity_controls.h $(HOST_DEPS)
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) -O2 -o $@ $<

$(BUILD)/host/ref_render: $(ROOT)/host/ref_render.cpp $(HOST_DEPS)
	@mkdir -p $(BUILD)/host
	$(HOST_CXX) $(HOST_CXXFLAGS) -O2 -o $@ $<

# The firmware's own patch decoder: nanopb + the generated descriptors,
# compiled natively from the pinned tracker-ce checkout.
NANOPB := $(TRACKER_CE)/util/3rdparty/nanopb
$(BUILD)/host/patch_decode: $(ROOT)/host/patch_decode.c
	@mkdir -p $(BUILD)/host
	$(HOST_CC) -std=c11 $(HOST_SAN) -DPB_ENABLE_MALLOC=1 \
	  -I$(NANOPB) -I$(TRACKER_CE)/synth -o $@ $< \
	  $(TRACKER_CE)/synth/source/patch/Patch.pb.c \
	  $(TRACKER_CE)/synth/source/sequencer/Sequence.pb.c \
	  $(NANOPB)/pb_decode.c $(NANOPB)/pb_common.c

host: $(BUILD)/host/test_engine $(BUILD)/host/test_mod $(BUILD)/host/render \
      $(BUILD)/host/ref_render $(BUILD)/host/patch_decode $(BUILD)/host/regress_new \
      $(BUILD)/host/regress_v010

# One recipe writes all three files (a stamp instead of grouped targets, so
# this also works with the GNU Make 3.81 that macOS ships).
$(BUILD)/samples/.ready: $(ROOT)/tools/make_samples.py
	$(PYTHON) $(ROOT)/tools/make_samples.py --out $(BUILD)/samples
	@touch $@

samples: $(BUILD)/samples/.ready

test: $(BUILD)/host/test_engine $(BUILD)/host/test_mod $(BUILD)/host/regress_new \
      $(BUILD)/host/regress_v010
	$(BUILD)/host/test_engine
	$(BUILD)/host/test_mod
	$(BUILD)/host/regress_new $(BUILD)/host/regress_new.f32
	$(BUILD)/host/regress_v010 $(BUILD)/host/regress_v010.f32
	@cmp $(BUILD)/host/regress_new.f32 $(BUILD)/host/regress_v010.f32 && \
	  echo "  ok    with no modulation routed, this engine renders byte for byte what Mote 0.1.0 ($(V010_COMMIT)) rendered" || \
	  { echo "  FAIL  this engine no longer renders what Mote 0.1.0 rendered"; exit 1; }
	sh $(ROOT)/tools/test_dependencies.sh

render: $(BUILD)/host/render $(BUILD)/samples/.ready
	@mkdir -p $(ROOT)/host/out
	$(BUILD)/host/render $(BUILD)/samples/Mote_Chord.wav $(ROOT)/host/out

# ---------------------------------------------------------------------------
# Verification against the firmware's loader
# ---------------------------------------------------------------------------
$(VENV)/.ready:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet --disable-pip-version-check unicorn==2.1.4
	@touch $@

emu-deps: $(VENV)/.ready

BASELINES := $(sort $(wildcard $(TRACKER_CE)/synth/prebuilt/*.psyn)) \
             $(BUILD)/sdk/CHIP.psyn $(BUILD)/sdk/OXIDE.psyn
FACTORY_PATCHES := $(TRACKER_CE)/sd-card/System/Synths/Patches
# The samples Tracker CE ships on its SD card. SKAN's presets name the ones
# in OXIDE/ in place; they are played from here and never copied.
CE_SAMPLES := $(TRACKER_CE)/sd-card/System/Synths/Samples

# Pin the engine whose behaviour was compared against the previous release.
ENGINE_SHA256 := bba9641537f58fc7ab0038c31741029726b4287482fc28cbe88fdafe86deba50

$(BUILD)/host/ref_scene.f32: $(BUILD)/host/ref_render $(BUILD)/samples/.ready
	$(BUILD)/host/ref_render $(BUILD)/samples/Mote_Chord.wav $@

$(BUILD)/host/ref_scene_mod.f32: $(BUILD)/host/ref_render $(BUILD)/samples/.ready
	$(BUILD)/host/ref_render $(BUILD)/samples/Mote_Chord.wav $@ mod

# Patches saved by Mote 0.1.0, taken from the 0.1.0 release zip. They are the
# backward-compatibility fixtures and they ship unchanged.
LEGACY_PATCHES := $(ROOT)/patches/0.1.0

# 1. static checks  2. run the binary like the device would  3. patches
EMU_MODULES := $(wildcard $(ROOT)/tools/emu/*.py $(ROOT)/tools/emu/checks/*.py) $(ROOT)/tools/psyn_common.py
$(BUILD)/emu.json: $(EMU_MODULES) $(BUILD)/MOTE.psyn $(BUILD)/sdk/OXIDE.psyn $(VENV)/.ready \
                   $(BUILD)/host/ref_scene.f32 $(BUILD)/host/ref_scene_mod.f32 \
                   $(ROOT)/tools/psyn_check.py $(ROOT)/tools/psyn_emu.py \
                   $(ROOT)/tools/skan_params.py $(ROOT)/tools/patch_codec.py \
                   $(LEGACY_PATCHES)
	$(PYTHON) $(ROOT)/tools/psyn_check.py --psyn $(BUILD)/MOTE.psyn \
	  --elf $(BUILD)/MOTE.elf --map $(BUILD)/MOTE.map --tracker-ce $(TRACKER_CE) \
	  --toolchain $(TOOLCHAIN) --reference-elf $(BUILD)/sdk/OXIDE.elf \
	  --reference-psyn $(BUILD)/sdk/OXIDE.psyn --factory-patches $(FACTORY_PATCHES)
	$(VENV_PY) $(ROOT)/tools/psyn_emu.py $(BUILD)/MOTE.psyn \
	  --sample $(BUILD)/samples/Mote_Chord.wav \
	  --reference $(BUILD)/host/ref_scene.f32 \
	  --mod-reference $(BUILD)/host/ref_scene_mod.f32 \
	  --legacy-patch-dir $(LEGACY_PATCHES) --sample-dir $(BUILD)/samples \
	  --map $(BUILD)/MOTE.map \
	  --cpu-baseline $(BUILD)/sdk/OXIDE.psyn \
	  $(addprefix --baseline ,$(BASELINES)) --json $(BUILD)/emu.json.tmp
	@mv $(BUILD)/emu.json.tmp $@

$(BUILD)/patches/.ready: $(BUILD)/emu.json $(BUILD)/samples/.ready $(ROOT)/tools/make_patches.py \
                         $(ROOT)/tools/patch_codec.py $(ROOT)/tools/presets.py $(LEGACY_PATCHES)
	@rm -rf $(BUILD)/patches
	$(PYTHON) $(ROOT)/tools/make_patches.py --meta $(BUILD)/emu.json \
	  --samples $(BUILD)/samples --legacy $(LEGACY_PATCHES) --ce-samples $(CE_SAMPLES) \
	  --out $(BUILD)/patches
	@touch $@

patches: $(BUILD)/patches/.ready

$(BUILD)/patches/.checked: $(BUILD)/patches/.ready $(BUILD)/host/patch_decode \
                           $(ROOT)/tools/check_patches.py $(ROOT)/docs/legacy/INSTALL.md
	$(PYTHON) $(ROOT)/tools/check_patches.py --decoder $(BUILD)/host/patch_decode \
	  --meta $(BUILD)/emu.json --patches $(BUILD)/patches --samples $(BUILD)/samples \
	  --factory $(FACTORY_PATCHES) --tmp $(BUILD)/tmp --legacy $(LEGACY_PATCHES) \
	  --ce-samples $(CE_SAMPLES) --tracker-ce $(TRACKER_CE) --install $(ROOT)/docs/legacy/INSTALL.md
	$(VENV_PY) $(ROOT)/tools/psyn_emu.py $(BUILD)/MOTE.psyn --patches-only \
	  --patch-dir $(BUILD)/patches --sample-dir $(BUILD)/samples --ce-samples $(CE_SAMPLES)
	@touch $@

# The 20 presets, each played through the ARM binary with the Tracker CE
# sample it names: level, what the modulation does, the macros, and that no
# two patches are near-duplicates. Writes one audition WAV per preset (and
# one without modulation) and index.html to host/out/presets/. The stamp
# lives next to them, so deleting the folder renders them again.
PRESET_OUT := $(ROOT)/host/out/presets
$(PRESET_OUT)/.checked: $(BUILD)/patches/.checked $(ROOT)/tools/preset_audition.py \
                        $(ROOT)/tools/presets.py $(ROOT)/tools/psyn_emu.py
	@rm -rf $(PRESET_OUT)
	$(VENV_PY) $(ROOT)/tools/preset_audition.py --psyn $(BUILD)/MOTE.psyn \
	  --patches $(BUILD)/patches --samples $(BUILD)/samples --ce-samples $(CE_SAMPLES) \
	  --out $(PRESET_OUT) --json $(BUILD)/presets.json
	@touch $@

presets: $(PRESET_OUT)/.checked

emu: $(BUILD)/emu.json

check-legacy: $(BUILD)/emu.json $(BUILD)/patches/.checked $(PRESET_OUT)/.checked

# ---------------------------------------------------------------------------
# Release bundle (laid out as the SD card root)
# ---------------------------------------------------------------------------
RELEASE_INPUTS := --psyn $(BUILD)/MOTE.psyn --samples $(BUILD)/samples \
                  --patches $(BUILD)/patches --install $(ROOT)/docs/legacy/INSTALL.md \
                  --license $(ROOT)/LICENSE --emulator $(ROOT)/tools/psyn_emu.py \
                  --ce-samples $(CE_SAMPLES) --engine-sha256 $(ENGINE_SHA256)

# make_release.py must not leave an unverified zip behind when it fails.
test-release: check-legacy
	$(VENV_PY) $(ROOT)/tools/test_release.py --python $(VENV_PY) $(RELEASE_INPUTS) \
	  --expect-version 0.2.2

# Mote 3 uses a new Tracker ID and patch folder. The classic bank and
# compatibility checks remain inputs, never an upgrade over the old engine.
SPACE_SHA256 := e52034b349b4e0277c41a678e086179fc3c903f1263ec577658948536985622b
SPACE_OUT := $(ROOT)/host/out/space
.PHONY: space-bank check-space space-presets
space-bank: legacy-space $(BUILD)/patches/.ready $(BUILD)/host/patch_decode
	$(VENV_PY) $(ROOT)/tools/space_presets.py $(BUILD)
	$(BUILD)/host/patch_decode $(BUILD)/space-patches/*.patch >$(BUILD)/space-decode.log

check-space: test-space legacy-space $(BUILD)/sdk/OXIDE.psyn $(VENV)/.ready samples
	$(PYTHON) $(ROOT)/tools/psyn_check.py --psyn $(BUILD)/MOTE3.psyn \
	  --elf $(BUILD)/MOTE3.elf --map $(BUILD)/MOTE3.map --tracker-ce $(TRACKER_CE) \
	  --toolchain $(TOOLCHAIN) --reference-elf $(BUILD)/sdk/OXIDE.elf \
	  --reference-psyn $(BUILD)/sdk/OXIDE.psyn --factory-patches $(FACTORY_PATCHES) \
	  --expect-param-count 56
	$(VENV_PY) $(ROOT)/tools/check_space.py $(BUILD)

space-presets: space-bank
	$(VENV_PY) $(ROOT)/tools/preset_audition.py --psyn $(BUILD)/MOTE3.psyn \
	  --patches $(BUILD)/space-patches --samples $(BUILD)/samples --ce-samples $(CE_SAMPLES) \
	  --out $(SPACE_OUT) --json $(BUILD)/space-presets.json
	$(VENV_PY) $(ROOT)/tools/space_preview.py $(SPACE_OUT)

legacy-release: test render check-legacy test-release check-space space-presets
	$(VENV_PY) $(ROOT)/tools/make_release.py --version 0.3.1 \
	  --psyn $(BUILD)/MOTE3.psyn --samples $(BUILD)/samples --patches $(BUILD)/space-patches \
	  --install $(ROOT)/docs/legacy/INSTALL-0.3.md --license $(ROOT)/LICENSE --emulator $(ROOT)/tools/psyn_emu.py \
	  --ce-samples $(CE_SAMPLES) --engine-sha256 $(SPACE_SHA256) --dist $(DIST)
	$(VENV_PY) $(ROOT)/tools/space_update.py $(DIST)/Mote-0.3.1.zip

# Needs network: compares the firmware files the checks rely on with the
# released firmware tags.
check-releases:
	$(ROOT)/tools/compare_releases.sh

# Not part of `make verify` (it takes a few minutes): applies each deliberate
# defect listed in tools/mutants.py to a scratch copy and requires the tests
# to fail. Needs a finished `make check` (it reuses build/ for the release
# script tests).
mutants: check-legacy
	$(VENV_PY) $(ROOT)/tools/mutants.py --root $(ROOT) --python $(VENV_PY)

# The compatibility bank is built first. SKAN ships only its own identity.
SKAN_SHA256 := 3943daad533e08e4f5cea5e3e987993e3583b53a89ef129497242194e444647e
.PHONY: skan-bank skan-presets check-legacy legacy-release
skan-bank: space-bank skan
	$(VENV_PY) $(ROOT)/tools/skan_bank.py $(BUILD)
	$(BUILD)/host/patch_decode $(BUILD)/skan-patches/*.patch >$(BUILD)/skan-decode.log

$(BUILD)/host/test_notifications: $(ROOT)/host/test_notifications.cpp $(SKAN_HEADERS) $(ROOT)/src/skan_routes.h $(ROOT)/src/direct_controls.h
	@mkdir -p $(@D)
	$(HOST_CXX) $(HOST_CXXFLAGS) $(HOST_SAN) -DSKAN_ROUTED -DSKAN_DIRECT -I$(ROOT)/src $< -o $@

check: skan-bank $(BUILD)/host/test_notifications test-space
	$(BUILD)/host/test_notifications
	$(PYTHON) $(ROOT)/tools/psyn_check.py --psyn $(BUILD)/SKAN.psyn \
	  --elf $(BUILD)/SKAN.elf --map $(BUILD)/SKAN.map --tracker-ce $(TRACKER_CE) \
	  --toolchain $(TOOLCHAIN) --reference-elf $(BUILD)/sdk/OXIDE.elf \
	  --reference-psyn $(BUILD)/sdk/OXIDE.psyn --factory-patches $(FACTORY_PATCHES) \
	  --expect-param-count 117
	$(VENV_PY) $(ROOT)/tools/psyn_emu.py $(BUILD)/SKAN.psyn \
	  --sample $(BUILD)/skan-samples/SKAN_Chord.wav --map $(BUILD)/SKAN.map \
	  --cpu-baseline $(BUILD)/sdk/OXIDE.psyn --json $(BUILD)/skan-emu.json
	cd $(ROOT) && $(VENV_PY) tools/test_modes.py layout pulses edges switching_cost parity
	cd $(ROOT) && $(VENV_PY) tools/test_direct.py

skan-presets: skan-bank
	$(VENV_PY) $(ROOT)/tools/preset_audition.py --psyn $(BUILD)/SKAN.psyn \
	  --patches $(BUILD)/skan-patches --samples $(BUILD)/skan-samples --ce-samples $(CE_SAMPLES) \
	  --out $(ROOT)/host/out/skan --json $(BUILD)/skan-presets.json
	$(VENV_PY) $(ROOT)/tools/space_preview.py $(ROOT)/host/out/skan

release: check
	$(VENV_PY) $(ROOT)/tools/make_release.py --version $(VERSION) \
	  --psyn $(BUILD)/SKAN.psyn --samples $(BUILD)/skan-samples --patches $(BUILD)/skan-patches \
	  --install $(ROOT)/INSTALL.md --license $(ROOT)/LICENSE --emulator $(ROOT)/tools/psyn_emu.py \
	  --ce-samples $(CE_SAMPLES) --engine-sha256 $(SKAN_SHA256) --dist $(DIST)

verify: test render test-release check-space skan-presets release
	@echo "All builds, tests and checks passed. Bundle: $(BUNDLE).zip"

.PHONY: same-behaviour
same-behaviour: test render patches
	@test -n "$(BASE)" || { echo 'Specify BASE=<trusted commit>'; exit 1; }
	$(VENV_PY) $(ROOT)/tools/same_behaviour.py "$(BASE)"

clean:
	rm -rf $(BUILD) $(ROOT)/host/out

distclean: clean
	rm -rf $(DIST) $(VENV)
