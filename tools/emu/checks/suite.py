import json
from emu.checks.bounds import check_bounds
from emu.checks.cpu import check_cpu, check_libraries, check_stack
from emu.checks.events import check_events
from emu.checks.load import check_load, check_teardown
from emu.checks.metadata import check_editor
from emu.checks.modulation import run_modulation
from emu.checks.patches import run_legacy_patches
from emu.checks.render import check_knobs, check_sample, check_voices
from psyn_common import Header


def run_mote(path, report, sample_path, reference_path=None, json_out=None,
             map_path=None, cpu_baseline=None, mod_reference_path=None,
             legacy_dir=None, sample_dir=None):
    results = {}
    h = Header(open(path, "rb").read())

    m = check_load(h, path, report)
    meta = check_editor(h, m, report, results)
    voices = check_voices(h, m, report, results)
    channels, mr, pcm, rate, reference_blocks = check_sample(m, path, reference_path, report, results, sample_path)
    check_knobs(channels, m, meta, path, pcm, rate, report, voices)
    run_modulation(path, report, meta, (pcm, channels, rate), mod_reference_path, results)

    names = check_bounds(channels, m, meta, path, pcm, rate, report, voices)
    check_events(channels, m, meta, pcm, rate, report, voices)
    check_cpu(channels, cpu_baseline, m, names, pcm, rate, report, results, voices)
    check_stack(channels, cpu_baseline, m, names, pcm, rate, report, results, voices)
    check_libraries(channels, m, map_path, meta, pcm, rate, report, voices)
    if legacy_dir and sample_dir:
        run_legacy_patches(path, report, legacy_dir, sample_dir, results)
    else:
        report.fail("no 0.1.0 patches given (--legacy-patch-dir and --sample-dir)")

    check_teardown(channels, h, m, meta, mr, path, pcm, rate, reference_blocks, report, results, voices)
    if json_out:
        with open(json_out, "w") as f:
            json.dump(results, f, indent=1, default=str)
    return results
