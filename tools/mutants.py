#!/usr/bin/env python3
"""Breaks the code on purpose and checks that the tests notice.

Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

A test that passes is only evidence if it can fail. Each mutant below is one
exact-string replacement in one source file, chosen to break one behaviour a
test claims to pin. For every mutant this script

  1. applies the replacement in a scratch copy of the repository (the string
     must occur exactly once, so a mutant can never silently do nothing);
  2. runs the test that should catch it;
  3. requires that test to fail with a line that starts with FAIL and
     contains the expected text. A mutant that merely stops the code from
     compiling, or trips something unrelated, does not count. Two kinds of
     mutant are caught earlier than a test and say so in their expected
     text: "sanitizer:" (UBSan stops the run) and "compile:" (a
     static_assert refuses to build);
  4. puts the original file back in the scratch copy.

The working tree is never modified. Before any mutant runs, every test is run
once on the unmodified scratch copy and must pass, so a failure afterwards is
caused by the mutation.

Usage: mutants.py --root <repo> --python <venv python> [--only <substring>]
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time

HOST_FLAGS = ["-std=c++20", "-Wall", "-Wextra", "-O1", "-g",
              "-fsanitize=address,undefined", "-fno-sanitize-recover=undefined",
              "-fno-omit-frame-pointer"]

# The engine 0.2.2 must ship (Makefile: ENGINE_SHA256).
ENGINE_SHA256 = "bba9641537f58fc7ab0038c31741029726b4287482fc28cbe88fdafe86deba50"

ENGINE = "src/skan_engine.h"
MOD = "src/skan_mod.h"
PLUGIN = "src/skan.cpp"
SPEC = "src/skan_params.h"

# (what is broken, file, old, new, runner, text expected in the failure)
MUTANTS = [
    # ---- LFO shapes and rates -------------------------------------------
    ("LFO sine: second half not inverted", MOD,
     "return second_half ? -y : y;", "return y;",
     "mod", "Sine is off its waveform"),
    ("LFO triangle: wrong slope", MOD,
     "return phase_ < 0.25f ? 4.0f * phase_", "return phase_ < 0.25f ? 2.0f * phase_",
     "mod", "Triangle is off its waveform"),
    ("LFO saw: unipolar", MOD,
     "return 2.0f * phase_ - 1.0f;", "return phase_;",
     "mod", "Saw is off its waveform"),
    ("LFO square: 25 % duty", MOD,
     "return phase_ < 0.5f ? 1.0f : -1.0f;", "return phase_ < 0.25f ? 1.0f : -1.0f;",
     "mod", "Square must be exactly"),
    ("LFO S&H: glides instead of holding", MOD,
     "        return held_;\n", "        return held_ + (next_ - held_) * phase_;\n",
     "mod", "S&H changed"),
    ("LFO smooth random: jumps", MOD,
     "return held_ + (next_ - held_) * SmoothStep(phase_);", "return next_;",
     "mod", "Smooth Random must not jump"),
    ("LFO free rate: half speed", MOD,
     "  if (!p.sync) {\n    return rate;\n  }", "  if (!p.sync) {\n    return rate * 0.5f;\n  }",
     "mod", "Hz gave"),
    ("LFO tempo sync: ignores the tempo", MOD,
     "return bpm * (1.0f / 60.0f) / kLfoDivisionBeats[LfoDivisionIndex(rate)];",
     "return 120.0f * (1.0f / 60.0f) / kLfoDivisionBeats[LfoDivisionIndex(rate)];",
     "mod", "at 90 BPM gave"),
    ("LFO tempo sync: Sync switch ignored", MOD,
     "  if (!p.sync) {\n    return rate;", "  if (true) {\n    return rate;",
     "mod", "BPM gave"),
    # ---- retrigger and free-running ---------------------------------------
    ("Retrigger = On note does not restart the LFO", ENGINE,
     "        if (params.lfo[i].retrigger) {\n          lfo_[i].Retrigger();",
     "        if (false) {\n          lfo_[i].Retrigger();",
     "mod", "Retrigger on: a new note starts at phase 0"),
    ("Retrigger = Free run restarts the LFO anyway", ENGINE,
     "        if (params.lfo[i].retrigger) {\n          lfo_[i].Retrigger();",
     "        if (true) {\n          lfo_[i].Retrigger();",
     "mod", "Free run: a new note must not restart the LFO"),
    ("free-running LFO stands still while the voice is idle", ENGINE,
     "      if (!params.lfo[i].retrigger) {\n        lfo_[i].Advance(",
     "      if (false) {\n        lfo_[i].Advance(",
     "mod", "TickIdle must advance a free-running LFO"),
    # ---- routing, depth, clamping ------------------------------------------
    ("LFO destination ignored (always Position)", ENGINE,
     "mod_[p.destination - 1] += lfo_value_[i] * depth;", "mod_[0] += lfo_value_[i] * depth;",
     "mod", "another target moved"),
    ("LFO depth sign flipped", ENGINE,
     "mod_[p.destination - 1] += lfo_value_[i] * depth;",
     "mod_[p.destination - 1] -= lfo_value_[i] * depth;",
     "mod", "moved the wrong way"),
    ("envelope uses its Position depth for every target", ENGINE,
     "          mod_[t] += value * depth;", "          mod_[t] += value * p.depth[0];",
     "mod", "is off its expected value"),
    ("envelope depth sign flipped", ENGINE,
     "          mod_[t] += value * depth;", "          mod_[t] -= value * depth;",
     "mod", "pitch envelope depth"),
    ("Position sum not clamped", ENGINE,
     "value = Clamp(value + m, row.lo, row.hi);",
     "value = t == MOD_TARGET_POSITION ? value + m : Clamp(value + m, row.lo, row.hi);",
     "mod", "Position with a sum of"),
    ("Pitch sum not clamped", ENGINE,
     "value = Clamp(value + m * kModPitchSemitones, row.lo, row.hi);",
     "value += m * kModPitchSemitones;",
     "mod", "Pitch with a sum of"),
    ("each source clamped separately instead of the sum", ENGINE,
     "mod_[p.destination - 1] += lfo_value_[i] * depth;",
     "mod_[p.destination - 1] = Clamp(mod_[p.destination - 1] + lfo_value_[i] * depth, "
     "-0.2f, 0.2f);",
     "mod", "sum"),
    ("Pitch depth is 12 semitones, not 24", MOD,
     "constexpr float kModPitchSemitones = 24.0f;", "constexpr float kModPitchSemitones = 12.0f;",
     "mod", "Pitch depth"),
    ("Size / Density modulation runs the wrong way", MOD,
     "travel = Clamp(travel + modulation, 0.0f, 1.0f);",
     "travel = Clamp(travel - modulation, 0.0f, 1.0f);",
     "mod", "Size depth"),
    ("modulated Size is computed but not used", ENGINE,
     "gp.size = modulated_[MOD_TARGET_SIZE];", "gp.size = params.size;",
     "mod", "Size: the audio did not change"),
    ("modulated Density is computed but not used", ENGINE,
     "trigger_.Configure(modulated_[MOD_TARGET_DENSITY], params.jitter);",
     "trigger_.Configure(params.density, params.jitter);",
     "mod", "Density: the audio did not change"),
    # ---- unrouted = unchanged, non-finite values -----------------------------
    ("an unmodulated Size goes through the knob-curve round trip", ENGINE,
     "if (m != 0.0f) {", "if (m != 0.0f || t == MOD_TARGET_SIZE) {",
     "mod", "another target moved"),
    ("the LFOs draw from the grain engine's random generator", ENGINE,
     "      lfo_[i].Advance(LfoFrequency(p, tempo_bpm), size, kSampleRate);\n      const float depth",
     "      lfo_[i].Advance(LfoFrequency(p, tempo_bpm), size, kSampleRate);\n"
     "      if (lfo_[i].phase() < 0.01f) rng_.GetWord();\n      const float depth",
     "mod", "the render differs from the unmodulated one"),
    ("a NaN LFO depth is not replaced", ENGINE,
     "Fix(&row.field(params), row.initial);",
     "if (row.format != Format::Depth) Fix(&row.field(params), row.initial);",
     "mod", "sanitizer:nan is outside the range of representable values"),
    ("a NaN envelope depth is not replaced", ENGINE,
     "Fix(&row.field(params), row.initial);",
     "if (row.format != Format::EnvDepth && row.format != Format::EnvPitch) Fix(&row.field(params), row.initial);",
     "mod", "sanitizer:nan is outside the range of representable values"),
    ("a NaN LFO rate is not replaced", ENGINE,
     "Fix(&row.field(params), row.initial);",
     "if (row.format != Format::Rate) Fix(&row.field(params), row.initial);",
     "engine", "modulation parameters must be restored to their defaults"),
    # ---- modulation envelopes ----------------------------------------------
    ("mod envelope ignores note-off", MOD,
     "    if (stage_ != STAGE_IDLE) {\n      stage_ = STAGE_RELEASE;\n    }", "",
     "mod", "release"),
    ("mod envelope is not retriggered by a note", ENGINE,
     "        env_[i].Trigger();\n", "        if (was_idle) env_[i].Trigger();\n",
     "mod", "a new note must retrigger the envelope"),
    ("mod envelope ignores its Sustain knob", MOD,
     "value_ += (Clamp(p.sustain, 0.0f, 1.0f) - value_) *", "value_ += (0.0f - value_) *",
     "mod", "sustain"),
    ("mod envelope follows the amp attack", MOD,
     "value_ += (1.02f - value_) * Coefficient(p.attack, samples, sample_rate);",
     "value_ += (1.02f - value_) * Coefficient(p.attack * 4.0f, samples, sample_rate);",
     "mod", "the attack took"),
    # ---- playing response (review: testing gaps) ---------------------------
    ("velocity does not scale the level", ENGINE,
     "const float gain = (0.3f + 0.7f * velocity_) *\n", "const float gain = 1.0f *\n",
     "engine", "velocity 0.5 should give"),
    ("Volume does not scale the level", ENGINE,
     "Clamp(params.volume, 0.0f, 2.0f) * kOutputGain;", "kOutputGain;",
     "engine", "half the Volume"),
    ("pitch bend is ignored", ENGINE,
     "Clamp(params.fine, -100.0f, 100.0f) * 0.01f + pitch_bend_;",
     "Clamp(params.fine, -100.0f, 100.0f) * 0.01f;",
     "engine", "bend"),
    ("a legato note restarts the envelope", ENGINE,
     "if (!legato || was_idle || stage_ == STAGE_RELEASE) {", "if (true) {",
     "engine", "a legato note must not"),
    ("Stereo Spread does not pan", "src/dsp/granular_player.h",
     "BoundedRandomFloat(rng, 4.0f * Clamp(p.spread, 0.0f, 1.0f));",
     "BoundedRandomFloat(rng, 0.0f * Clamp(p.spread, 0.0f, 1.0f));",
     "engine", "must pan grains apart"),
    ("Direction = Reverse plays forward", "src/dsp/granular_player.h",
     "bool reverse = p.direction == GRAIN_DIRECTION_REVERSE;", "bool reverse = false;",
     "engine", "a reverse grain must read the ramp downwards"),
    ("Scan runs backwards", ENGINE,
     "scan_offset_ += frames_per_block / static_cast<float>(view.frames);",
     "scan_offset_ -= frames_per_block / static_cast<float>(view.frames);",
     "engine", "Scan +1 must move forward"),
    ("Scan stands still", ENGINE,
     "scan_offset_ += frames_per_block / static_cast<float>(view.frames);", "",
     "engine", "Scan +1 must move forward"),
    ("Cutoff knob does not move the filter", ENGINE,
     "const float g = TanPi(cutoff_smoothed_ / kSampleRate);", "const float g = TanPi(0.05f);",
     "engine", "a lower Cutoff must be darker"),
    ("Key Track runs the wrong way", ENGINE,
     "Clamp(params.key_track, 0.0f, 1.0f) * (note_ - 60.0f) * (1.0f / 12.0f);",
     "Clamp(params.key_track, 0.0f, 1.0f) * (60.0f - note_) * (1.0f / 12.0f);",
     "engine", "Key Track must open the filter above C-4"),
    ("Resonance does nothing", ENGINE,
     "const float k = 2.0f - 1.92f * Clamp(params.resonance, 0.0f, 1.0f);",
     "const float k = 2.0f;",
     "engine", "Resonance must add a peak"),
    # ---- the ARM binary, in the emulator ------------------------------------
    ("two new parameter ids swapped (envelope Position and Size depths)", SPEC,
     'r[4] = EnvDepth<I, MOD_TARGET_POSITION>("Position");\n'
     '  r[5] = EnvDepth<I, MOD_TARGET_SIZE>("Size");',
     'r[5] = EnvDepth<I, MOD_TARGET_POSITION>("Position");\n'
     '  r[4] = EnvDepth<I, MOD_TARGET_SIZE>("Size");',
     "emu", "parameter contract"),
    ("two 0.1.0 parameter ids swapped (Direction and Volume)", SPEC,
     "    kTrigger,\n    kDirection,\n    kVolume,\n\n",
     "    kTrigger,\n    kVolume,\n    kDirection,\n\n",
     "emu", "compile:ids 0-21 are frozen"),
    ("two 0.1.0 parameter ids swapped (Size and Density)", SPEC,
     "    kPosition = 0,\n    kSize,\n    kDensity,",
     "    kPosition = 0,\n    kDensity,\n    kSize,",
     "emu", "parameter contract"),
    ("a parameter inserted in the middle of the 0.2 block", SPEC,
     "    kLfo2Rate,\n    kLfo2Shape,", "    kLfo2Rate,\n    kInserted,\n    kLfo2Shape,",
     "emu", "compile:"),
    ("LFO 1 Rate default changed (breaks the 0.1.0 Voice Sleep argument)", SPEC,
     "kLfoMaxHz, LfoParams{}.rate, cc", "kLfoMaxHz, 2.0f, cc",
     "emu", "parameter contract"),
    ("LFO 1 Rate range now includes 0", MOD,
     "constexpr float kLfoMinHz = 0.02f;", "constexpr float kLfoMinHz = 0.0f;",
     "emu", "Voice Sleep 0 at id 22"),
    ("a parameter renamed", SPEC,
     '"Pos Random",', '"Position Rnd",',
     "emu", "parameter contract"),
    ("tickIdle() does nothing", PLUGIN,
     "        engine.TickIdle(static_cast<int>(kAudioBufferSize), ctx.tempo);\n    }",
     "        (void)ctx;\n    }",
     "emu", "voice_tick_idle calls"),
    ("the host tempo is not passed to the engine", PLUGIN,
     "                      static_cast<int>(outLeft.size()),\n                      ctx.tempo);",
     "                      static_cast<int>(outLeft.size()),\n                      120.0f);",
     "emu", "LFO Sync = Tempo"),
    ("an LFO tile renamed so the firmware no longer recognises it", PLUGIN,
     "{ .name = \"LFO 2\", .shortName = \"LFO 2\", .elements = lfo2Elements },",
     "{ .name = \"Wobble 2\", .shortName = \"Wobble\", .elements = lfo2Elements },",
     "emu", "section tiles"),
    ("a mod envelope tile named so it hits the Modulation branch", PLUGIN,
     "{ .name = \"Mod Envelope 1\", .shortName = \"Env 1\", .elements = env1Elements },",
     "{ .name = \"Modulation 1\", .shortName = \"Env 1\", .elements = env1Elements },",
     "emu", "section tiles"),
    ("a parameter missing from the tiles", PLUGIN,
     "            param(SkanParamId::kTrigger),\n            param(SkanParamId::kSpread),",
     "            param(SkanParamId::kTrigger),",
     "emu", "appears exactly once"),
    ("the Depth value string ignores the destination", PLUGIN,
     "return formatDepth(value, destination == skan::MOD_TARGET_PITCH + 1);",
     "return formatDepth(value, false);",
     "emu", "value strings"),
    ("modulated Pitch is not used on the device build", ENGINE,
     "        modulated_[MOD_TARGET_PITCH] +", "        Clamp(params.pitch, -48.0f, 48.0f) +",
     "emu", "Env 1 -> Pitch on the built-in C-4 tone"),
    ("space: octave feedback muted", "src/dsp/skan_reverb.h",
     "0.48f * shimmer_", "0.0f * shimmer_", "space", "shimmer.Octave()"),
    ("space: hold attenuates every loop", "src/dsp/skan_reverb.h",
     "hold_ * left_.Read(0)", ".8f * hold_ * left_.Read(0)", "space", "late.Rms()"),
    ("space: freeze still admits notes", "src/dsp/skan_reverb.h",
     "space.freeze == 0 && space.mix > 0", "space.mix > 0", "space", "std::abs(a[i]-l[i])"),
    ("space: second send ignored", "src/skan_routes.h",
     "for (const Route& route : routing.sends[i]) {",
     "{ const Route& route = routing.sends[i][0];", "space", "sources[group] < 0"),
    # ---- static check ---------------------------------------------------------
    ("uniqueness check, given a count a factory engine has (OXIDE's 30)", "tools/psyn_check.py",
     "mine = {count + 1, count}",
     "mine = {30, 29}",
     "static", "no factory patch stores"),
    # ---- release and setup scripts ---------------------------------------------
    ("make_release.py keeps its partial output on failure", "tools/make_release.py",
     "            discard(bundle)\n            discard(zip_path)\n", "            pass\n",
     "release", "dist/ is empty afterwards"),
    ("make_release.py keeps an older zip when the new build fails", "tools/make_release.py",
     "    for path in (final_bundle, final_zip, bundle, zip_path):\n        discard(path)\n",
     "",
     "release", "the earlier build are gone too"),
    ("make_release.py reports success although a check failed", "tools/make_release.py",
     "    if problems:\n        for p in problems:\n            print(\"  FAIL  \" + p)\n        return False\n",
     "    if problems:\n        for p in problems:\n            print(\"  FAIL  \" + p)\n",
     "release", "the check fails"),
    ("INSTALL.md update command overwrites the Patches folder", "docs/legacy/INSTALL.md",
     "unzip -n Mote-0.2.2.zip 'System/Synths/Samples/*' 'System/Synths/Patches/*' -d /Volumes/TRACKER",
     "unzip -o Mote-0.2.2.zip 'System/Synths/Samples/*' 'System/Synths/Patches/*' -d /Volumes/TRACKER",
     "release", "every other file that was on the card is byte-identical"),
    ("INSTALL.md .system update copies with overwrite", "docs/legacy/INSTALL.md",
     "cp -Rn /tmp/mote/System/Synths/Samples /tmp/mote/System/Synths/Patches",
     "cp -R /tmp/mote/System/Synths/Samples /tmp/mote/System/Synths/Patches",
     "release", "every other file that was on the card is byte-identical"),
    # ---- presets (0.2.1) -------------------------------------------------------
    ("presets with a free-running LFO are written with Voice Sleep On", "tools/make_patches.py",
     'sleep["value"] = 1.0 if voice_sleep else 0.0', 'sleep["value"] = 1.0',
     "presets", "runs free but Voice Sleep is On"),
    ("presets store the sample's file name without its folder", "tools/make_patches.py",
     'patch["samples"][0]["filePath"] = sample\n',
     'patch["samples"][0]["filePath"] = sample.split("/")[-1] if macros else sample\n',
     "presets", "finds the sample of all"),
    ("the path-resolution replica looks in the engine's own folder only", "tools/check_patches.py",
     "    found = opens(stored_path)\n", '    found = opens(engine_name + "/" + stored_path)\n',
     "presets", "finds the sample of all"),
    ("INSTALL.md names a preset that does not exist", "docs/legacy/INSTALL.md",
     "| `Glass Rain` | Tex_GlassShimmer |", "| `Glass Rein` | Tex_GlassShimmer |",
     "presets", "INSTALL.md lists all 20 presets"),
    ("a preset whose modulation is too shallow to hear", "tools/presets.py",
     'lfo(1, SQUARE, PITCH, -0.25, sync="1/4"),\n           lfo(2, SAMPLE_HOLD, POSITION, 0.3, sync="1/4")),',
     'lfo(1, SQUARE, PITCH, -0.0005, sync="1/4"),\n           lfo(2, SAMPLE_HOLD, POSITION, 0.0005, sync="1/4")),',
     "presets:Octave Stepper", "modulation changes the sound by"),
    ("a preset three times too loud", "tools/presets.py",
     '"Amp Attack": 0.15, "Amp Release": 1.0, "Volume": 0.6,',
     '"Amp Attack": 0.15, "Amp Release": 1.0, "Volume": 1.8,',
     "presets:Dust Swarm", "Dust Swarm      Tex_TapeDustBed"),
    ("a macro on an envelope that is routed nowhere", "tools/presets.py",
     '("Stops", False, {"LFO 1 Rate": 0.6}),', '("Stops", False, {"Env 2 Decay": 2.0}),',
     "presets:Sub Cathedral", "no effect: Stops"),
    ("make_release.py accepts a preset whose sample Tracker CE does not ship",
     "tools/make_release.py",
     "                        or not os.path.isfile(os.path.join(args.ce_samples, path)):",
     "                        or False:",
     "release", "a preset naming a sample that the Tracker CE SD-card content does not have"),
    ("make_release.py ignores the engine pin", "tools/make_release.py",
     "    if args.engine_sha256 and sha256(args.psyn) != args.engine_sha256:",
     "    if False:",
     "release", "an engine whose SHA-256 is not the pinned one"),
    ("dependencies.sh keeps an archive that failed its checksum", "dependencies.sh",
     "        rm -f \"$archive\"\n        echo \"Checksum mismatch", "        echo \"Checksum mismatch",
     "deps", "an archive that fails its checksum stops the script and is deleted"),
    ("dependencies.sh trusts a toolchain directory without the marker", "dependencies.sh",
     "if [ -f \"$tc_dir/.complete\" ] && [ -x \"$tc_dir/bin/arm-none-eabi-g++\" ]; then",
     "if [ -x \"$tc_dir/bin/arm-none-eabi-g++\" ]; then",
     "deps", "without the .complete marker is unpacked again"),
    ("dependencies.sh clones straight into the final directory", "dependencies.sh",
     "        git init -q \"$dir.tmp\"\n", "        git init -q \"$dir\"; ln -s \"${dir##*/}\" \"$dir.tmp\"\n",
     "deps", "a fetch that fails leaves no third_party/repo"),
    ("dependencies.sh does not redo a commit-less checkout", "dependencies.sh",
     "            echo \"Removing incomplete checkout $dir (no commit checked out).\"\n            rm -rf \"$dir\"\n",
     "            echo \"Removing incomplete checkout $dir (no commit checked out).\"\n",
     "deps", "a half-initialised checkout"),
]


class Scratch:
    def __init__(self, root, python):
        self.root = root
        self.python = python
        self.dir = tempfile.mkdtemp(prefix="skan-mutants-")
        listed = subprocess.run(["git", "-C", root, "ls-files", "-co", "--exclude-standard"],
                                capture_output=True, text=True, check=True).stdout.splitlines()
        for rel in listed:
            source = os.path.join(root, rel)
            if not os.path.isfile(source):
                continue
            target = os.path.join(self.dir, rel)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(source, target)
        # Read-only inputs are shared, not copied.
        for shared in ("third_party", ".venv"):
            os.symlink(os.path.join(root, shared), os.path.join(self.dir, shared))
        os.makedirs(os.path.join(self.dir, "build", "host"))
        # The scratch copy is not a git checkout: `make emu` there must not
        # try to reach the 0.1.0 commit. It does not (only `make test` does).

    def path(self, rel):
        return os.path.join(self.dir, rel)

    def run(self, command, timeout=900):
        try:
            result = subprocess.run(command, cwd=self.dir, capture_output=True, text=True,
                                    timeout=timeout)
            return result.returncode, result.stdout + result.stderr
        except subprocess.TimeoutExpired as e:
            return 124, "TIMEOUT\n" + str(e.stdout or "")

    def host_test(self, name):
        binary = self.path("build/host/" + name)
        code, out = self.run(["clang++"] + HOST_FLAGS + ["-o", binary, self.path("host/%s.cpp" % name)])
        if code != 0:
            return code, "COMPILE ERROR\n" + out
        return self.run([binary], timeout=300)

    def runner(self, kind):
        if kind == "space":
            # Rebuild even if two header mutations share a filesystem timestamp.
            return self.run(["make", "-B", "-C", self.dir, "test-space"])
        if kind == "mod":
            return self.host_test("test_mod")
        if kind == "engine":
            return self.host_test("test_engine")
        if kind == "emu":
            return self.run(["make", "-C", self.dir, "emu"])
        if kind == "static":
            code, out = self.run(["make", "-C", self.dir, "emu"])
            return code, out
        if kind == "release":
            build = os.path.join(self.root, "build")
            return self.run([self.python, self.path("tools/test_release.py"),
                             "--python", self.python,
                             "--psyn", os.path.join(build, "MOTE.psyn"),
                             "--samples", os.path.join(build, "samples"),
                             "--patches", os.path.join(build, "patches"),
                             "--install", self.path("docs/legacy/INSTALL.md"),
                             "--license", self.path("LICENSE"),
                             "--emulator", self.path("tools/psyn_emu.py"),
                             "--ce-samples", os.path.join(
                                 self.root, "third_party/tracker-ce/sd-card/System/Synths/Samples"),
                             "--engine-sha256", ENGINE_SHA256,
                             "--expect-version", "0.2.2"])
        if kind.startswith("presets"):
            # Write the patches with the scratch copy's tools, check them,
            # then play the presets (all of them, or the one named after
            # "presets:"). Stops at the first stage that fails.
            build = os.path.join(self.root, "build")
            ce = os.path.join(self.root, "third_party/tracker-ce")
            ce_samples = os.path.join(ce, "sd-card/System/Synths/Samples")
            patches = self.path("build/patches")
            shutil.rmtree(patches, ignore_errors=True)
            code, out = self.run([
                sys.executable, self.path("tools/make_patches.py"),
                "--meta", os.path.join(build, "emu.json"),
                "--samples", os.path.join(build, "samples"),
                "--legacy", self.path("patches/0.1.0"), "--ce-samples", ce_samples,
                "--out", patches])
            if code != 0:
                return code, out
            code, more = self.run([
                sys.executable, self.path("tools/check_patches.py"),
                "--decoder", os.path.join(build, "host/patch_decode"),
                "--meta", os.path.join(build, "emu.json"), "--patches", patches,
                "--samples", os.path.join(build, "samples"),
                "--factory", os.path.join(ce, "sd-card/System/Synths/Patches"),
                "--tmp", self.path("build/tmp"), "--legacy", self.path("patches/0.1.0"),
                "--ce-samples", ce_samples, "--tracker-ce", ce,
                "--install", self.path("docs/legacy/INSTALL.md")])
            out += more
            if code != 0:
                return code, out
            only = ["--only", kind.split(":", 1)[1]] if ":" in kind else []
            code, more = self.run([
                self.python, self.path("tools/preset_audition.py"),
                "--psyn", os.path.join(build, "MOTE.psyn"), "--patches", patches,
                "--samples", os.path.join(build, "samples"), "--ce-samples", ce_samples,
                "--out", self.path("build/presets-out"),
                "--json", self.path("build/presets.json")] + only)
            return code, out + more
        if kind == "deps":
            return self.run(["sh", self.path("tools/test_dependencies.sh")])
        raise ValueError(kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", required=True)
    parser.add_argument("--python", required=True)
    parser.add_argument("--only", help="run only mutants whose description contains this")
    parser.add_argument("--keep", action="store_true", help="keep the scratch directory")
    args = parser.parse_args()

    mutants = [m for m in MUTANTS if not args.only or args.only.lower() in m[0].lower()]
    scratch = Scratch(os.path.abspath(args.root), os.path.abspath(args.python))
    print("scratch copy: %s" % scratch.dir)
    failures = 0
    try:
        print("\n[control] every test passes on the unmodified scratch copy")
        for kind in sorted({m[4] for m in mutants}):
            started = time.time()
            code, out = scratch.runner(kind)
            if code != 0:
                failures += 1
                print("  FAIL  %-8s does not pass unmodified:\n%s" % (kind, out[-1500:]))
            else:
                print("  ok    %-8s passes unmodified (%.0f s)" % (kind, time.time() - started))
        if failures:
            return 1

        print("\n[mutants] %d deliberate defects, each must be caught" % len(mutants))
        for description, rel, old, new, kind, expect in mutants:
            path = scratch.path(rel)
            original = open(path, encoding="utf-8").read()
            if original.count(old) != 1:
                failures += 1
                print("  FAIL  %s: the text to replace occurs %d times in %s (must be 1)"
                      % (description, original.count(old), rel))
                continue
            with open(path, "w", encoding="utf-8") as f:
                f.write(original.replace(old, new))
            try:
                code, out = scratch.runner(kind)
            finally:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(original)
            if expect.startswith("sanitizer:"):
                marker, text = "runtime error:", expect[len("sanitizer:"):]
            elif expect.startswith("compile:"):
                marker, text = "error:", expect[len("compile:"):]
            else:
                marker, text = "FAIL", expect
            out = out.replace("/private" + scratch.dir + "/", "").replace(scratch.dir + "/", "")
            evidence = [line.strip() for line in out.splitlines()
                        if text in line and (line.lstrip().startswith(marker)
                                             if marker == "FAIL" else marker in line)]
            if code != 0 and evidence:
                print("  ok    caught: %-62s [%s] %s" % (description, kind, evidence[0][:110]))
            elif code != 0:
                failures += 1
                tail = [line.strip() for line in out.splitlines() if "FAIL" in line][:3]
                print("  FAIL  %s: the test failed, but not with %r. It said: %s"
                      % (description, expect, tail or out[-300:]))
            else:
                failures += 1
                print("  FAIL  SURVIVED: %s (%s still passes)" % (description, kind))
    finally:
        if args.keep:
            print("scratch kept: %s" % scratch.dir)
        else:
            shutil.rmtree(scratch.dir, ignore_errors=True)

    print("\n%s: %d of %d mutants caught (%d problem%s)"
          % ("MUTATION CHECK FAILED" if failures else "MUTATION CHECK PASSED",
             len(mutants) - failures if failures <= len(mutants) else 0, len(mutants),
             failures, "" if failures == 1 else "s"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
