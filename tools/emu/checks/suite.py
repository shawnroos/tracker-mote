import json
from emu.checks.bounds import check_bounds
from emu.checks.cpu import check_cpu, check_libraries, check_stack
from emu.checks.events import check_events
from emu.checks.load import check_load, check_teardown
from emu.checks.metadata import check_editor
from emu.checks.modulation import run_modulation
from emu.checks.patches import run_legacy_patches
from emu.checks.render import check_knobs, check_sample, check_voices


def run_mote(path, report, sample_path, reference_path=None, json_out=None,
             map_path=None, cpu_baseline=None, mod_reference_path=None,
             legacy_dir=None, sample_dir=None):
    results = {}

    m = check_load(path, report)
    meta = check_editor(m, report, results)
    voices = check_voices(m, report, results)
    sample, reference = check_sample(m, report, results, sample_path, reference_path)
    check_knobs(m, report, voices, sample)
    run_modulation(path, report, meta, sample, mod_reference_path, results)

    check_bounds(m, report, voices, sample)
    check_events(m, report, voices, sample)
    check_cpu(m, report, voices, sample, cpu_baseline, results)
    check_stack(m, report, voices, sample, cpu_baseline, results)
    check_libraries(m, report, voices, sample, map_path)
    if legacy_dir and sample_dir:
        run_legacy_patches(path, report, legacy_dir, sample_dir, results)
    else:
        report.fail("no 0.1.0 patches given (--legacy-patch-dir and --sample-dir)")

    check_teardown(m, report, voices, sample, reference, results)
    if json_out:
        with open(json_out, "w") as f:
            json.dump(results, f, indent=1, default=str)
    return results
