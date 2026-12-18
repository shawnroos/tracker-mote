// Minimal 16-bit PCM WAV reader/writer for the host harness.
// Copyright (c) 2026 Mote contributors. MIT License (see LICENSE).

#ifndef MOTE_HOST_WAV_H_
#define MOTE_HOST_WAV_H_

#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

namespace host {

struct Wav {
  std::vector<int16_t> data;  // interleaved
  int channels = 1;
  int sample_rate = 44100;
  size_t frames() const { return channels ? data.size() / channels : 0; }
};

inline bool ReadWav(const std::string& path, Wav* wav) {
  FILE* f = std::fopen(path.c_str(), "rb");
  if (!f) {
    return false;
  }
  std::vector<uint8_t> bytes;
  uint8_t buffer[4096];
  size_t n;
  while ((n = std::fread(buffer, 1, sizeof(buffer), f)) > 0) {
    bytes.insert(bytes.end(), buffer, buffer + n);
  }
  std::fclose(f);
  if (bytes.size() < 12 || std::memcmp(&bytes[0], "RIFF", 4) != 0 ||
      std::memcmp(&bytes[8], "WAVE", 4) != 0) {
    return false;
  }
  size_t pos = 12;
  uint16_t format = 0, channels = 0, bits = 0;
  uint32_t rate = 0;
  bool have_fmt = false;
  while (pos + 8 <= bytes.size()) {
    uint32_t size;
    std::memcpy(&size, &bytes[pos + 4], 4);
    const size_t body = pos + 8;
    if (std::memcmp(&bytes[pos], "fmt ", 4) == 0 && body + 16 <= bytes.size()) {
      std::memcpy(&format, &bytes[body], 2);
      std::memcpy(&channels, &bytes[body + 2], 2);
      std::memcpy(&rate, &bytes[body + 4], 4);
      std::memcpy(&bits, &bytes[body + 14], 2);
      have_fmt = true;
    } else if (std::memcmp(&bytes[pos], "data", 4) == 0) {
      if (!have_fmt || format != 1 || bits != 16 || channels < 1) {
        return false;
      }
      size_t available = bytes.size() - body;
      if (size < available) {
        available = size;
      }
      wav->channels = channels;
      wav->sample_rate = static_cast<int>(rate);
      wav->data.resize(available / 2);
      std::memcpy(wav->data.data(), &bytes[body], wav->data.size() * 2);
      return true;
    }
    pos = body + size + (size & 1);
  }
  return false;
}

inline bool WriteWav(const std::string& path, const Wav& wav) {
  FILE* f = std::fopen(path.c_str(), "wb");
  if (!f) {
    return false;
  }
  const uint32_t data_bytes = static_cast<uint32_t>(wav.data.size() * 2);
  const uint32_t riff_size = 36 + data_bytes;
  const uint16_t format = 1, channels = static_cast<uint16_t>(wav.channels);
  const uint16_t bits = 16, block_align = static_cast<uint16_t>(channels * 2);
  const uint32_t rate = static_cast<uint32_t>(wav.sample_rate);
  const uint32_t byte_rate = rate * block_align, fmt_size = 16;
  std::fwrite("RIFF", 1, 4, f);
  std::fwrite(&riff_size, 4, 1, f);
  std::fwrite("WAVEfmt ", 1, 8, f);
  std::fwrite(&fmt_size, 4, 1, f);
  std::fwrite(&format, 2, 1, f);
  std::fwrite(&channels, 2, 1, f);
  std::fwrite(&rate, 4, 1, f);
  std::fwrite(&byte_rate, 4, 1, f);
  std::fwrite(&block_align, 2, 1, f);
  std::fwrite(&bits, 2, 1, f);
  std::fwrite("data", 1, 4, f);
  std::fwrite(&data_bytes, 4, 1, f);
  std::fwrite(wav.data.data(), 2, wav.data.size(), f);
  std::fclose(f);
  return true;
}

}  // namespace host

#endif  // MOTE_HOST_WAV_H_
