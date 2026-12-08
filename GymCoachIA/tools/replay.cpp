// Runs the firmware's own RepCounter (CoachCore.h) over a raw recording from grabar.py, so
// thresholds can be tuned on the laptop. Built and driven by tools/replay.py.
//
// Usage: replay <curl|sentadilla|extension> [field=value ...] < raw.csv
// Fields: startGate goodRest target maxTorso depart reversal minimumTravel
//         minimumCycleMs minimumGoodMs restHoldMs maximumCycleMs
// Output: one "REP ..." line per finished or rejected cycle, then "SUMMARY ...".
#include "../firmware/WioCoach/CoachCore.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

using namespace coach;

static bool setField(Profile& p, const char* arg) {
  const char* eq = std::strchr(arg, '=');
  if (!eq) return false;
  const std::string key(arg, eq - arg);
  char* end = nullptr;
  const double v = std::strtod(eq + 1, &end);
  if (end == eq + 1 || *end) return false;
  if (key == "startGate") p.startGate = float(v);
  else if (key == "goodRest") p.goodRest = float(v);
  else if (key == "target") p.target = float(v);
  else if (key == "maxTorso") p.maxTorso = float(v);
  else if (key == "depart") p.depart = float(v);
  else if (key == "reversal") p.reversal = float(v);
  else if (key == "minimumTravel") p.minimumTravel = float(v);
  else if (key == "minimumCycleMs") p.minimumCycleMs = uint32_t(v);
  else if (key == "minimumGoodMs") p.minimumGoodMs = uint32_t(v);
  else if (key == "restHoldMs") p.restHoldMs = uint32_t(v);
  else if (key == "maximumCycleMs") p.maximumCycleMs = uint32_t(v);
  else return false;
  return true;
}

int main(int argc, char** argv) {
  if (argc < 2) { std::fprintf(stderr, "usage: replay <curl|sentadilla|extension> [field=value ...] < raw.csv\n"); return 2; }
  Exercise e;
  if (!std::strcmp(argv[1], "curl")) e = Exercise::Curl;
  else if (!std::strcmp(argv[1], "sentadilla")) e = Exercise::Squat;
  else if (!std::strcmp(argv[1], "extension")) e = Exercise::Extension;
  else { std::fprintf(stderr, "unknown exercise %s\n", argv[1]); return 2; }
  Profile p = profile(e);
  for (int i = 2; i < argc; ++i)
    if (!setField(p, argv[i])) { std::fprintf(stderr, "bad override %s\n", argv[i]); return 2; }

  RepCounter counter;
  counter.configure(e, p);
  char line[256];
  if (!std::fgets(line, sizeof line, stdin)) { std::fprintf(stderr, "empty input\n"); return 2; }  // header
  unsigned long long first = 0;
  bool haveFirst = false;
  int lastSide = -2, rejected = 0, frames = 0, valid = 0;
  while (std::fgets(line, sizeof line, stdin)) {
    unsigned long long t; int side; char c[4][32];
    if (std::sscanf(line, "%llu,%d,%31[^,],%31[^,],%31[^,],%31[^,\r\n]", &t, &side, c[0], c[1], c[2], c[3]) != 6) continue;
    Angles a; a.side = side;
    a.elbow = std::strtof(c[0], nullptr); a.knee = std::strtof(c[1], nullptr);
    a.hip = std::strtof(c[2], nullptr); a.torso = std::strtof(c[3], nullptr);
    if (!haveFirst) { first = t; haveFirst = true; }
    const uint32_t now = uint32_t(t - first);
    // The firmware drops the cycle when it locks onto another side or person.
    if (side >= 0 && lastSide >= 0 && side != lastSide) counter.loseTracking();
    if (side >= 0) lastSide = side;
    const bool ok = side >= 0 && a.validFor(e);
    ++frames; valid += ok;
    const RepEvent ev = counter.update(a.primary(e), a.torso, ok, now);
    if (ev.completed || ev.rejected) {
      rejected += ev.rejected;
      std::printf("REP t_ms=%u counted=%d valid=%d faults=%u duration_ms=%u min=%.1f max=%.1f torso=%.1f\n",
                  now, ev.completed ? 1 : 0, ev.valid ? 1 : 0, unsigned(ev.faults), unsigned(ev.durationMs),
                  ev.minimum, ev.maximum, ev.maxTorso);
    }
  }
  std::printf("SUMMARY frames=%d usable=%d attempts=%u good=%u bad=%u rejected=%d\n",
              frames, valid, unsigned(counter.attempts), unsigned(counter.good), unsigned(counter.bad), rejected);
  return 0;
}
