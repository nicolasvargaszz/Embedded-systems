#pragma once
// Phone web app over the Wio's own Wi-Fi (RTL8720DN, no ESP32): the Wio is an access point, the phone
// joins it and opens http://<softAPIP>/. The page polls /s (JSON) twice a second and can start or end a
// set. Built only with tools/build.py wio --wifi (COACH_USE_WIFI=1), so the demo firmware is unchanged.
// Included from WioCoach.ino after handleCommand(): it reads the sketch's globals.
#if COACH_USE_WIFI
#include <rpcWiFi.h>
#include <WebServer.h>
// Network name and password live in secrets.h, which git ignores: tools/build.py --wifi creates it with a
// random password the first time. They are never written in a tracked file.
#if __has_include("secrets.h")
#include "secrets.h"
#else
#error "Missing firmware/WioCoach/secrets.h: build with tools/build.py wio --wifi, which creates it"
#endif

namespace webapp {
WebServer server(80);
bool up = false;
char address[24] = "";

const char PAGE[] = R"HTML(<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Gym Coach IA</title><style>
body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:#0f1115;color:#e8eaed;text-align:center}
header{display:flex;justify-content:space-between;align-items:center;padding:14px 18px;font-weight:700}
header b{color:#2ecc71}#net{font-size:13px;font-weight:400;color:#9aa0a6}
#ex{font-size:30px;font-weight:700;margin-top:10px}#conf{color:#9aa0a6;font-size:14px;height:18px}
#reps{font-size:150px;font-weight:800;line-height:1;margin:18px 0 0;color:#2ecc71}
#goal{font-size:22px;color:#9aa0a6}#bad{font-size:16px;color:#f28b82;margin-top:6px}
#msg{margin:22px 16px;padding:14px;border-radius:12px;background:#1b1f27;font-size:20px;min-height:26px}
.ok{color:#2ecc71}.err{color:#f28b82}
.row{display:flex;gap:12px;padding:0 16px}
button{flex:1;font-size:20px;font-weight:700;padding:18px;border:0;border-radius:14px;background:#2ecc71;color:#08130c}
button.sec{background:#2a2f3a;color:#e8eaed}#voice{margin:14px 16px;width:calc(100% - 32px)}
</style></head><body>
<header><span>GYM COACH <b>IA</b></span><span id="net">connecting</span></header>
<div id="ex">-</div><div id="conf"></div>
<div id="reps">0</div><div id="goal">/ 10</div><div id="bad"></div>
<div id="msg">Press Start set, then hold the start position</div>
<div class="row"><button id="start">Start set</button><button class="sec" id="end">End set</button></div>
<button class="sec" id="voice">Voice: off</button>
<script>
const $=id=>document.getElementById(id);let voice=false,last=-1,lastBad=-1,lastMode='';
function say(t){if(!voice)return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang='en-US';speechSynthesis.speak(u)}
$('voice').onclick=()=>{voice=!voice;$('voice').textContent='Voice: '+(voice?'on':'off');say(voice?'Voice on':'')};
$('start').onclick=()=>fetch('/start',{method:'POST'});$('end').onclick=()=>fetch('/end',{method:'POST'});
const names={curl:'Bicep curl',sentadilla:'Squat',extension:'Leg extension',descanso:'Rest'};
const tips={'BIEN HECHO':'Good rep','BAJA MAS':'Go lower','FLEXIONA MAS':'Bend more','EXTENDE COMPLETO':'Extend fully',
'ESTIRA EL BRAZO':'Straighten your arm','VOLVE AL INICIO':'Back to the start','MAS LENTO':'Slower','PECHO ARRIBA':'Chest up'};
async function poll(){try{const c=new AbortController();setTimeout(()=>c.abort(),1500);
const s=await(await fetch('/s',{signal:c.signal})).json();$('net').textContent=s.fps.toFixed(1)+' fps';
const counting=s.mode=='running'||s.mode=='paused'||s.mode=='done';
$('ex').textContent=s.mode=='auto'?'Identifying...':counting?names[s.exercise]:(names[s.label]||'-');
$('conf').textContent=!counting&&s.label?Math.round(s.conf*100)+'% sure':s.mode=='paused'?'Paused':'';
$('reps').textContent=s.good;$('goal').textContent='/ '+s.goal;$('bad').textContent=s.bad?s.bad+' with errors':'';
const tip=tips[s.notice]||s.notice;$('msg').textContent=s.vision?tip:'Check the camera';$('msg').className=s.rep==1?'ok':s.rep==2?'err':'';
if(last>=0&&s.good>last)say(String(s.good));
if(lastBad>=0&&s.bad>lastBad)say(tip);
if(s.mode=='done'&&lastMode!='done'&&last>=0)say('Set finished. '+s.good+' good reps');
if(s.mode=='running'&&lastMode=='auto')say(names[s.exercise]);
last=s.good;lastBad=s.bad;lastMode=s.mode}catch(e){$('net').textContent='no connection'}setTimeout(poll,500)}
poll();
</script></body></html>)HTML";

const char* fallback(const char* s) { return s && *s ? s : ""; }

void sendStatus() {
  static const char* const modes[] = {"idle", "auto", "running", "paused", "done"};
  static const char* const labels[] = {"curl", "sentadilla", "extension", "descanso"};
  const bool fresh = *classifier.label && millis() - classifier.at < 1500;
  const bool flashing = flashUntil && static_cast<int32_t>(flashUntil - millis()) > 0;
  char json[360];
  snprintf(json, sizeof(json),
           "{\"mode\":\"%s\",\"exercise\":\"%s\",\"good\":%u,\"bad\":%u,\"goal\":%u,\"label\":\"%s\","
           "\"conf\":%.2f,\"notice\":\"%s\",\"fps\":%.1f,\"sec\":%lu,\"vision\":%d,\"rep\":%d}",
           modes[static_cast<int>(mode)], labels[static_cast<int>(exercise)], counter.good, counter.bad, goal,
           fresh ? classifier.label : "", fresh ? classifier.confidence : 0.0f, fallback(notice), fps,
           static_cast<unsigned long>(setMs / 1000), vision.available ? 1 : 0,
           flashing ? (feedbackFaults ? 2 : 1) : 0);
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", json);
}

void run(const char* text) {
  strncpy(command, text, sizeof(command) - 1);
  command[sizeof(command) - 1] = 0;
  handleCommand();
  server.send(200, "text/plain", "ok");
}

void begin() {
  up = WiFi.softAP(WIFI_SSID, WIFI_PASSWORD);
  if (!up) return;
  const IPAddress ip = WiFi.softAPIP();
  snprintf(address, sizeof(address), "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]);
  server.on("/", HTTP_GET, [] { server.send(200, "text/html", PAGE); });
  server.on("/s", HTTP_GET, sendStatus);
  server.on("/start", HTTP_POST, [] { run("START"); });
  server.on("/end", HTTP_POST, [] { run("END"); });
  server.onNotFound([] { server.send(404, "text/plain", "not found"); });
  server.begin();
}

void tick() { if (up) server.handleClient(); }
}  // namespace webapp
#endif
