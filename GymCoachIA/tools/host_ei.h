#pragma once
// Just enough of the Arduino API, plus the Edge Impulse porting functions, to run the Wio's own
// EIAdapter.h and the exported EI library on the laptop (tools/replay.py --modelo). Never used on
// the board. replay.py makes build/host_include/Arduino.h point here, and compiles one translation
// unit with HOST_EI_IMPLEMENTATION defined to provide the function bodies.
#include <cstdarg>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <chrono>
#include <thread>

// Pin names used by Settings.h. Their values do not matter on the laptop.
enum : uint8_t { D0, D1, D2, D3, D4, D5, D6, D7, D8 };

// The replay feeds recorded device timestamps; millis() only has to be monotonic.
uint32_t millis();

// Serial is silent and reports "not connected", so `if (Serial)` blocks are skipped.
struct HostSerial {
  explicit operator bool() const { return false; }
  template <class... T> void print(T...) {}
  template <class... T> void println(T...) {}
};
extern HostSerial Serial;

#ifdef HOST_EI_IMPLEMENTATION
#include "edge-impulse-sdk/porting/ei_classifier_porting.h"
#include "edge-impulse-sdk/tensorflow/lite/micro/debug_log.h"
HostSerial Serial;
static uint64_t host_us() {
  using namespace std::chrono;
  return duration_cast<microseconds>(steady_clock::now().time_since_epoch()).count();
}
uint32_t millis() { return static_cast<uint32_t>(host_us() / 1000); }
EI_IMPULSE_ERROR ei_run_impulse_check_canceled() { return EI_IMPULSE_OK; }
EI_IMPULSE_ERROR ei_sleep(int32_t ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); return EI_IMPULSE_OK; }
uint64_t ei_read_timer_ms() { return host_us() / 1000; }
uint64_t ei_read_timer_us() { return host_us(); }
void ei_serial_set_baudrate(int) {}
void ei_putchar(char c) { std::fputc(c, stderr); }
char ei_getchar() { return 0; }
void ei_printf(const char* format, ...) {
  va_list args; va_start(args, format); std::vfprintf(stderr, format, args); va_end(args);
}
void ei_printf_float(float f) { std::fprintf(stderr, "%f", f); }
void* ei_malloc(size_t size) { return std::malloc(size); }
void* ei_calloc(size_t n, size_t size) { return std::calloc(n, size); }
void ei_free(void* p) { std::free(p); }
void DebugLog(const char* s) { std::fputs(s, stderr); }
#endif
