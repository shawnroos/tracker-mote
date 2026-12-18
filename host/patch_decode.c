/* Decodes a Tracker CE synth .patch with the firmware's own code.
 * Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).
 *
 * This program links nanopb's pb_decode.c and the generated descriptors
 * Patch.pb.c / Sequence.pb.c straight from the pinned tracker-ce checkout:
 * the same decoder and the same message tables PatchImpl::deserialize() runs
 * on the device. If pb_decode() accepts a file here and returns the expected
 * fields, the device's decoder reads the same thing.
 *
 * Usage: patch_decode <file.patch>...
 * Prints one line per field; exits non-zero if any file fails to decode.
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "pb_decode.h"
#include "source/patch/Patch.pb.h"

/* static: the message struct is several kilobytes */
static polysynth_Patch patch;

static int decode_file(const char* path) {
  FILE* f = fopen(path, "rb");
  if (!f) {
    printf("file=%s\nerror=cannot open\n", path);
    return 1;
  }
  static unsigned char buffer[1 << 20];
  size_t size = fread(buffer, 1, sizeof(buffer), f);
  fclose(f);

  memset(&patch, 0, sizeof(patch));
  pb_istream_t stream = pb_istream_from_buffer(buffer, size);
  if (!pb_decode(&stream, polysynth_Patch_fields, &patch)) {
    printf("file=%s\nerror=%s\n", path, PB_GET_ERROR(&stream));
    return 1;
  }
  printf("file=%s\n", path);
  printf("size=%zu\n", size);
  printf("instrumentTypeId=%d\n", (int)patch.instrumentTypeId);
  printf("params_count=%d\n", (int)patch.params_count);
  for (int i = 0; i < (int)patch.params_count; ++i) {
    printf("param.%d=%d,%.9g\n", i, patch.params[i].has_value ? 1 : 0,
           (double)patch.params[i].value);
  }
  for (int i = 0; i < 4; ++i) {
    printf("sample.%d=%s|%d\n", i, patch.samples[i].filePath,
           patch.samples[i].has_embbeddedSample ? 1 : 0);
  }
  for (int i = 0; i < 8; ++i) {
    printf("macro.%d=%s|%d|%d", i, patch.macros[i].name, patch.macros[i].bipolar ? 1 : 0,
           (int)patch.macros[i].modifiersCount);
    for (int k = 0; k < 6; ++k) {
      printf("|%d:%.9g", (int)patch.macros[i].modifiers[k].paramId,
             (double)patch.macros[i].modifiers[k].amount);
    }
    printf("\n");
  }
  printf("sequencer=%d,%d,%d,%d,%d,%d\n", patch.has_sequencer ? 1 : 0,
         (int)patch.sequencer.config.mode, (int)patch.sequencer.config.arp.style,
         (int)patch.sequencer.config.arp.octaveRange,
         patch.sequencer.has_sequence ? 1 : 0, (int)patch.sequencer.sequence.stepCount);
  pb_release(polysynth_Patch_fields, &patch);
  return 0;
}

int main(int argc, char** argv) {
  int failures = 0;
  for (int i = 1; i < argc; ++i) {
    failures += decode_file(argv[i]);
  }
  return failures ? 1 : 0;
}
