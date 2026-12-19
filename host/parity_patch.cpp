// Compiled twice with different -I paths by tools/same_behaviour.py.
#include <cmath>
#include <cstdio>
#if __has_include("skan_engine.h")
#include "skan_engine.h"
#else
#include "mote_engine.h"
namespace skan = mote;
#endif
#include "parity_controls.h"
#include "wav.h"

int main(int argc, char** argv) {
  host::Wav wav;
  if (argc != 2 || !host::ReadWav(argv[1], &wav)) return 2;
  const auto view = skan::SampleView::Make(wav.data.data(), wav.data.size(), wav.channels,
                                           wav.sample_rate, 60, skan::kSampleRate);
  skan::Params p;
  bool ok = true;
  host::VisitControls(p, [&](auto& control) {
    float value;
    if (std::fread(&value, sizeof(value), 1, stdin) != 1 || !std::isfinite(value)) ok = false;
    else control = value;
  });
  if (!ok || std::getchar() != EOF) return 3;
  p.pitch = std::round(p.pitch);
  if (std::abs(p.scan) < 0.005f) p.scan = 0;
  constexpr int notes[] = {48, 55, 60, 64};
  for (int i = 0; i < 4; ++i) {
    skan::Engine engine(i);
    engine.params = p;
    engine.NoteOn(notes[i], 100.0f / 127.0f, false);
    for (int b = 0; b < 400; ++b) {
      float l[128], r[128];
      engine.Render(view, l, r, 128);
      if (std::fwrite(l, sizeof(float), 128, stdout) != 128 ||
          std::fwrite(r, sizeof(float), 128, stdout) != 128) return 4;
    }
  }
  return std::fflush(stdout) == 0 ? 0 : 5;
}
