// Runs the firmware's own RepCounter (CoachCore.h) over a raw recording from grabar.py, so
// thresholds can be tuned on the laptop. Built and driven by tools/replay.py.
//
// Usage: replay <curl|sentadilla|extension> [field=value ...] < raw.csv
//        replay_ei modelo < raw.csv   (built with -DREPLAY_EI=1 and the installed EI library:
//        the Wio's EIAdapter + AUTO mode on the recording; prints WIN, AUTO, REP and SUMMARY lines)
// Fields: startGate goodRest target maxTorso depart reversal minimumTravel
//         minimumCycleMs minimumGoodMs restHoldMs maximumCycleMs
// Output: one "REP ..." line per finished or rejected cycle, then "SUMMARY ...".
#if REPLAY_EI
#define HOST_EI_IMPLEMENTATION  // this translation unit provides the Arduino/EI porting functions
#include "host_ei.h"
#define COACH_USE_EI 1
#include "../firmware/WioCoach/EIAdapter.h"
#endif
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

static void printRep(uint32_t now, const RepEvent& ev) {
  std::printf("REP t_ms=%u counted=%d valid=%d faults=%u duration_ms=%u min=%.1f max=%.1f torso=%.1f\n",
              now, ev.completed ? 1 : 0, ev.valid ? 1 : 0, unsigned(ev.faults), unsigned(ev.durationMs),
              ev.minimum, ev.maximum, ev.maxTorso);
}

// One raw line: timestamp,side,codo,rodilla,cadera,torso. False at a malformed line.
static bool parseRaw(const char* line, unsigned long long& t, Angles& a) {
  int side; char c[4][32];
  if (std::sscanf(line, "%llu,%d,%31[^,],%31[^,],%31[^,],%31[^,\r\n]", &t, &side, c[0], c[1], c[2], c[3]) != 6) return false;
  a = Angles(); a.side = side;
  a.elbow = std::strtof(c[0], nullptr); a.knee = std::strtof(c[1], nullptr);
  a.hip = std::strtof(c[2], nullptr); a.torso = std::strtof(c[3], nullptr);
  return true;
}

#if REPLAY_EI
// The Wio in AUTO (EI) with a set started from the panel: AutoWait until the classifier is sure of an
// exercise, then count it, switching when it confidently sees another one for 1.5 s (never within
// 4 s of a counted rep). Mirrors
// readPose(), startSet() and followClassifier() in WioCoach.ino; keep them in step.
#ifndef LOCK_MS
#define LOCK_MS 4000u
#endif
static int runModel() {
  static const char* const names[] = {"curl", "sentadilla", "extension", "descanso"};
  EIAdapter classifier; RepCounter counter;
  bool running = false, havePerson = false;
  Exercise exercise = Exercise::Curl, pending = Exercise::Rest;
  uint32_t since = 0, lastPerson = 0, seen = 0, identifiedAt = 0, lastRep = 0;
  unsigned switches = 0;
  unsigned long long first = 0; bool haveFirst = false;
  char line[256];
  if (!std::fgets(line, sizeof line, stdin)) { std::fprintf(stderr, "empty input\n"); return 2; }
  while (std::fgets(line, sizeof line, stdin)) {
    unsigned long long t; Angles a;
    if (!parseRaw(line, t, a)) continue;
    if (!haveFirst) { first = t; haveFirst = true; }
    const uint32_t now = uint32_t(t - first);
    if (a.side >= 0) {  // Vision::read() drops the lock after a second without the person
      if (havePerson && now - lastPerson > TRACKING_GAP_MS) { counter.loseTracking(); classifier.reset(); }
      havePerson = true; lastPerson = now;
    }
    classifier.push(now, a);
    if (classifier.inferences != seen) {
      seen = classifier.inferences;
      std::printf("WIN t_ms=%u label=%s conf=%.3f ready=%d detected=%s\n", now, classifier.label,
                  classifier.confidence, classifier.ready ? 1 : 0, names[int(classifier.detected)]);
    }
    if (!running) {
      if (classifier.ready && classifier.detected != Exercise::Rest) {
        exercise = classifier.detected; counter.configure(exercise, profile(exercise)); running = true;
        identifiedAt = now; classifier.reset();  // startSet() resets it too
        std::printf("AUTO t_ms=%u event=identified exercise=%s\n", now, names[int(exercise)]);
      }
      continue;
    }
    const bool counting = lastRep && now - lastRep < LOCK_MS;  // reps still coming: the classifier is the one wrong
    const bool other = classifier.ready && classifier.detected != Exercise::Rest && classifier.detected != exercise;
    if (counting) since = 0;
    else if (!classifier.ready) {}  // unsure window: neutral, as followClassifier() does
    else if (!other) since = 0;
    else if (!since || pending != classifier.detected) { pending = classifier.detected; since = now; }
    else if (now - since >= 1500) {
      since = 0; ++switches;
      std::printf("AUTO t_ms=%u event=switch from=%s to=%s\n", now, names[int(exercise)], names[int(pending)]);
      exercise = pending; counter.configure(exercise, profile(exercise)); lastRep = 0;
    }
    const RepEvent ev = counter.update(a.primary(exercise), a.torso, a.side >= 0 && a.validFor(exercise), now);
    if (ev.completed || ev.rejected) { printRep(now, ev); lastRep = now; }
  }
  std::printf("SUMMARY identified=%d identified_ms=%u exercise=%s switches=%u attempts=%u good=%u bad=%u\n",
              running ? 1 : 0, identifiedAt, running ? names[int(exercise)] : "none", switches,
              unsigned(counter.attempts), unsigned(counter.good), unsigned(counter.bad));
  return 0;
}
#endif

int main(int argc, char** argv) {
#if REPLAY_EI
  if (argc == 2 && !std::strcmp(argv[1], "modelo")) return runModel();
#endif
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
    unsigned long long t; Angles a;
    if (!parseRaw(line, t, a)) continue;
    const int side = a.side;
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
      printRep(now, ev);
    }
  }
  std::printf("SUMMARY frames=%d usable=%d attempts=%u good=%u bad=%u rejected=%d\n",
              frames, valid, unsigned(counter.attempts), unsigned(counter.good), unsigned(counter.bad), rejected);
  return 0;
}
