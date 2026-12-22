#pragma once
// Phone web app over the Wio's own Wi-Fi (RTL8720DN, no ESP32): the Wio is an access point, the phone
// joins it and opens http://<softAPIP>/. The page polls /s (JSON) every 400 ms; it can pick the exercise
// and goal, start, pause and end a set. Built only with tools/build.py wio --wifi (COACH_USE_WIFI=1), so
// the demo firmware is unchanged. Included from WioCoach.ino before handleCommand(): it uses its globals.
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
// The stock server keeps a finished connection up to 2 s waiting for the phone to close it, and an empty
// browser pre-connection up to 5 s, serving nobody else meanwhile: the page then got one update every
// ~2.5 s and showed "Not connected". Close a finished connection at once and drop an idle one after 1 s.
class FastServer : public WebServer {
 public:
  using WebServer::WebServer;
  void handleClient() override {
    WebServer::handleClient();
    const bool idle = _currentStatus == HC_WAIT_READ && millis() - _statusChange > 1000 && !_currentClient.available();
    if (_currentStatus == HC_WAIT_CLOSE || idle) {
      _currentClient.stop(); _currentClient = WiFiClient(); _currentStatus = HC_NONE;
    }
  }
};
FastServer server(80);
bool up = false;
char address[24] = "";

const char PAGE[] = R"HTML(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Gym Coach"><meta name="theme-color" content="#0f1115">
<title>Gym Coach IA</title><style>
:root{--bg:#0f1115;--card:#171b22;--line:#262c36;--txt:#e8eaed;--mut:#9aa0a6;--ok:#2ecc71;--bad:#f28b82;--cy:#38bdf8}
*{box-sizing:border-box}body{margin:0;font-family:-apple-system,system-ui,sans-serif;background:var(--bg);color:var(--txt);
-webkit-user-select:none;user-select:none;padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}
header{display:flex;justify-content:space-between;align-items:center;padding:12px 16px;font-weight:800;letter-spacing:.03em}
header b{color:var(--ok)}#net{font-size:13px;font-weight:500;color:var(--mut);display:flex;align-items:center;gap:6px}
#dot{width:8px;height:8px;border-radius:50%;background:var(--bad)}#dot.on{background:var(--ok)}
.card{background:var(--card);border-radius:18px;margin:0 12px 12px;padding:16px}
#top{display:flex;justify-content:space-between;align-items:baseline}#ex{font-size:26px;font-weight:800}
#clock{font-size:18px;color:var(--mut);font-variant-numeric:tabular-nums}#conf{color:var(--mut);font-size:14px;min-height:18px}
#mid{display:flex;align-items:center;gap:14px;margin-top:8px}#count{flex:1;text-align:center}
#reps{font-size:120px;font-weight:800;line-height:1;color:var(--ok);font-variant-numeric:tabular-nums}
#goal{font-size:20px;color:var(--mut)}#bad{font-size:15px;color:var(--bad);min-height:20px;margin-top:4px}
#depth{width:26px;height:170px;border-radius:13px;background:#0b0d11;border:1px solid var(--line);position:relative;overflow:hidden}
#fill{position:absolute;left:0;right:0;bottom:0;height:0;background:var(--cy);transition:height .25s}
#fill.full{background:var(--ok)}#depthl{font-size:10px;color:var(--mut);text-align:center;margin-top:4px;letter-spacing:.1em}
#tip{margin-top:12px;padding:12px;border-radius:12px;background:#0b0d11;font-size:20px;text-align:center;min-height:50px}
#tip.ok{color:var(--ok)}#tip.err{color:var(--bad)}
#log{display:flex;flex-wrap:wrap;gap:6px;margin-top:12px;min-height:14px}
#log i{width:14px;height:14px;border-radius:50%;background:var(--ok)}#log i.b{background:var(--bad)}
.chips{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}
.chip{padding:12px 4px;border-radius:12px;background:#0b0d11;border:1px solid var(--line);text-align:center;font-size:14px;font-weight:700}
.chip.sel{border-color:var(--ok);color:var(--ok)}
.row{display:flex;align-items:center;justify-content:space-between;margin-top:14px;font-size:16px;color:var(--mut)}
.step{display:flex;align-items:center;gap:14px}.step button{width:44px;height:44px;padding:0;font-size:24px;border-radius:12px}
#goalv{font-size:24px;font-weight:800;color:var(--txt);min-width:34px;text-align:center}
button{font:inherit;font-weight:800;border:0;border-radius:14px;background:var(--line);color:var(--txt);padding:16px}
button:active{opacity:.7}.go{background:var(--ok);color:#08130c}.btns{display:flex;gap:10px;margin-top:14px}.btns button{flex:1;font-size:19px}
h3{margin:0 0 10px;font-size:13px;color:var(--mut);font-weight:600;letter-spacing:.1em;text-transform:uppercase}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center}.stats b{display:block;font-size:26px}
.stats span{font-size:12px;color:var(--mut)}#hist div{display:flex;justify-content:space-between;padding:8px 0;border-top:1px solid var(--line);font-size:15px}
#hist div span{color:var(--mut)}#voice{width:100%;margin-top:10px;font-size:15px}
#off{position:fixed;inset:0;background:rgba(15,17,21,.94);display:none;align-items:center;justify-content:center;text-align:center;padding:30px;font-size:19px;line-height:1.5}
#off.show{display:flex}.hide{display:none!important}
</style></head><body>
<header><span>GYM COACH <b>IA</b></span><span id="net"><i id="dot"></i><span id="fps">connecting</span></span></header>
<div class="card">
 <div id="top"><div id="ex">-</div><div id="clock">0:00</div></div><div id="conf"></div>
 <div id="mid"><div id="count"><div id="reps">0</div><div id="goal">/ 10</div><div id="bad"></div></div>
  <div><div id="depth"><div id="fill"></div></div><div id="depthl">DEPTH</div></div></div>
 <div id="tip">Pick an exercise and press Start</div><div id="log"></div>
</div>
<div class="card" id="setup">
 <div class="chips" id="chips"></div>
 <div class="row"><span>Goal (good reps)</span><div class="step"><button id="minus">-</button><span id="goalv">10</span><button id="plus">+</button></div></div>
 <div class="btns"><button class="go" id="start">Start set</button></div>
</div>
<div class="card hide" id="running"><div class="btns" style="margin-top:0"><button id="pause">Pause</button><button id="end">End set</button></div></div>
<div class="card hide" id="sum"><h3>Set summary</h3><div class="stats">
 <div><b id="sg">0</b><span>good reps</span></div><div><b id="sb">0</b><span>with errors</span></div><div><b id="st">0:00</b><span>time</span></div></div></div>
<div class="card"><h3>History</h3><div id="hist"></div></div>
<div id="off"><div><b>Not connected</b><br>Join the Wi-Fi <b>GymCoach-IA</b><br>(password on the Wio screen)<br>and keep this page open.</div></div>
<script>
const $=id=>document.getElementById(id);
const NAMES={auto:'Auto',curl:'Bicep curl',sentadilla:'Squat',extension:'Leg extension',descanso:'Rest'};
const CHIPS=[['auto','Auto'],['curl','Curl'],['sentadilla','Squat'],['extension','Leg ext.']];
let pick=localStorage.pick||'auto',goal=+(localStorage.goal||10),voice=false;
let last=null,reps=[],fails=0,hist=JSON.parse(localStorage.hist||'[]');
function tip(f,ex){if(!f)return'Good rep';if(f&8)return'Chest up';
 if(f&1)return ex=='sentadilla'?'Go lower':ex=='curl'?'Bend more':'Extend fully';
 if(f&2)return ex=='curl'?'Straighten your arm':'Back to the start';if(f&4)return'Slower';return'Check your form'}
const CHEER=['Nice one!','Keep it up!','Great form!','You got this!','Strong!','Looking good!','Push it!'];
let hush=0;
function line(n,g){if(n==g)return'Set complete. Great job!';if(n==g-1)return'Last one!';if(g>=6&&n==Math.ceil(g/2))return'Halfway. '+CHEER[g%CHEER.length];return''}
function say(t){if(!voice||!window.speechSynthesis)return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t);u.lang='en-US';u.rate=1.05;speechSynthesis.speak(u)}
function buzz(p){if(navigator.vibrate)navigator.vibrate(p)}
function mmss(s){return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}
function drawChips(){$('chips').innerHTML=CHIPS.map(([k,l])=>`<div class="chip${k==pick?' sel':''}" data-k="${k}">${l}</div>`).join('');
 document.querySelectorAll('.chip').forEach(c=>c.onclick=()=>{pick=localStorage.pick=c.dataset.k;drawChips()})}
function drawGoal(){$('goalv').textContent=goal;localStorage.goal=goal}
function drawHist(){$('hist').innerHTML=hist.length?hist.slice(0,5).map(h=>`<div>${NAMES[h.ex]||h.ex}<span>${h.g}/${h.goal} good, ${h.b} err, ${mmss(h.t)}</span></div>`).join(''):'<div><span>No sets yet</span></div>'}
$('minus').onclick=()=>{goal=Math.max(1,goal-1);drawGoal()};$('plus').onclick=()=>{goal=Math.min(99,goal+1);drawGoal()};
const post=u=>fetch(u,{method:'POST'}).catch(()=>{});
$('start').onclick=()=>{say(' ');post('/start?ex='+pick+'&goal='+goal)};$('end').onclick=()=>post('/end');$('pause').onclick=()=>post('/pause');
function view(s){const counting=s.mode=='running'||s.mode=='paused';
 $('setup').classList.toggle('hide',counting||s.mode=='auto');$('running').classList.toggle('hide',!counting&&s.mode!='auto');
 $('pause').classList.toggle('hide',s.mode=='auto');$('pause').textContent=s.mode=='paused'?'Resume':'Pause';
 $('end').textContent=s.mode=='auto'?'Cancel':'End set';$('sum').classList.toggle('hide',s.mode!='done');
 $('ex').textContent=s.mode=='auto'?'Identifying...':(counting||s.mode=='done')?NAMES[s.exercise]:(NAMES[s.label]||'Ready');
 $('conf').textContent=s.mode=='paused'?'Paused':(!counting&&s.mode!='done'&&s.label?Math.round(s.conf*100)+'% sure':'');
 $('clock').textContent=mmss(s.sec);$('reps').textContent=s.good;$('goal').textContent='/ '+s.goal;
 $('bad').textContent=s.bad?s.bad+' with errors':'';const p=Math.round(s.prog*100);$('fill').style.height=p+'%';$('fill').classList.toggle('full',p>=99);
 if(!s.vision){$('tip').textContent='Check the camera';$('tip').className='err'}
 $('log').innerHTML=reps.map(r=>`<i class="${r.v?'':'b'}"></i>`).join('');
 $('sg').textContent=s.good;$('sb').textContent=s.bad;$('st').textContent=mmss(s.sec)}
function events(s){const p=last;last=s;if(!p)return;
 if(s.mode=='running'&&p.mode!='running'&&p.mode!='paused'){reps=[];$('tip').textContent='Hold the starting position';$('tip').className='';hush=0;say("Let's go!")}
 if(s.seq!=p.seq&&s.mode=='running'){reps.push({v:s.rv,f:s.rf});const t=tip(s.rf,s.exercise);$('tip').textContent=t;$('tip').className=s.rv?'ok':'err';
  if(s.rv){buzz(60);const l=line(s.good,s.goal);if(l)say(l)}else{buzz([80,60,80]);if(Date.now()-hush>8000){hush=Date.now();say(t)}}}
 if(s.good+s.bad<reps.length)reps=reps.slice(0,s.good+s.bad);
 if(s.mode=='done'&&p.mode!='done'){$('tip').textContent=s.good>=s.goal?'Set complete':'Set saved';$('tip').className='ok';say('Set done. '+s.good+' good reps.');buzz([100,80,100]);
  hist.unshift({ex:s.exercise,g:s.good,b:s.bad,goal:s.goal,t:s.sec});hist=hist.slice(0,20);localStorage.hist=JSON.stringify(hist);drawHist()}
 if(s.mode=='running'&&s.notice!=p.notice&&/Switched|Reacquired/.test(s.notice)){$('tip').textContent=s.notice;$('tip').className=''}}
async function poll(){try{const c=new AbortController();const t=setTimeout(()=>c.abort(),2500);
 const s=await(await fetch('/s',{signal:c.signal,cache:'no-store'})).json();clearTimeout(t);fails=0;
 $('off').classList.remove('show');$('dot').className='on';$('fps').textContent=s.fps.toFixed(1)+' fps';events(s);view(s)}
 catch(e){if(++fails>=5){$('off').classList.add('show');$('dot').className='';$('fps').textContent='offline'}}
 setTimeout(poll,400)}
drawChips();drawGoal();drawHist();poll();
</script></body></html>)HTML";

const char* textOr(const char* s) { return s && *s ? s : ""; }

// The RTL8720 link fails on one big send (the whole 11 KB page at once closed the connection on the
// phone), so the page goes out in 1 KB pieces. Each request is logged on USB serial as "# web ...".
void sendPage() {
  const size_t len = sizeof(PAGE) - 1;
  server.setContentLength(len);
  server.send(200, "text/html", "");
  WiFiClient client = server.client();
  size_t sent = 0;
  while (sent < len && client.connected()) {
    const size_t n = min(static_cast<size_t>(1024), len - sent);
    const size_t w = client.write(reinterpret_cast<const uint8_t*>(PAGE) + sent, n);
    if (!w) break;
    sent += w;
  }
  if (Serial) { Serial.print("# web page sent="); Serial.print(sent); Serial.print('/'); Serial.println(len); }
}

uint32_t statusCount = 0;
void sendStatus() {
  const uint32_t t0 = millis();
  static const char* const modes[] = {"idle", "auto", "running", "paused", "done"};
  static const char* const labels[] = {"curl", "sentadilla", "extension", "descanso"};
  const uint32_t now = millis();
  const bool fresh = *classifier.label && now - classifier.at < 1500;
  const float prog = mode == Mode::Running && frameValid ? constrain(counter.progress(), 0.0f, 1.0f) : 0.0f;
  char json[420];
  snprintf(json, sizeof(json),
           "{\"mode\":\"%s\",\"exercise\":\"%s\",\"good\":%u,\"bad\":%u,\"goal\":%u,\"label\":\"%s\","
           "\"conf\":%.2f,\"notice\":\"%s\",\"fps\":%.1f,\"sec\":%lu,\"vision\":%d,\"prog\":%.2f,"
           "\"seq\":%u,\"rv\":%d,\"rf\":%u,\"rms\":%lu}",
           modes[static_cast<int>(mode)], labels[static_cast<int>(exercise)], counter.good, counter.bad, goal,
           fresh ? classifier.label : "", fresh ? classifier.confidence : 0.0f, textOr(notice), fps,
           static_cast<unsigned long>(setMs / 1000), vision.available ? 1 : 0, prog,
           webRep.seq, webRep.valid ? 1 : 0, webRep.faults, static_cast<unsigned long>(webRep.ms));
  server.sendHeader("Cache-Control", "no-store");
  server.send(200, "application/json", json);
  if (Serial && (++statusCount <= 5 || statusCount % 20 == 0)) {
    Serial.print("# web status n="); Serial.print(statusCount); Serial.print(" bytes="); Serial.print(strlen(json));
    Serial.print(" ms="); Serial.println(millis() - t0);
  }
}

// /start?ex=auto|curl|sentadilla|extension&goal=N: same as choosing on the Wio and pressing the stick.
void start() {
  if (mode == Mode::Idle || mode == Mode::Done) {
    const String ex = server.arg("ex");
    const int g = server.arg("goal").toInt();
    if (g >= 1 && g <= 99) goal = g;
    choice = ex == "curl" ? 0 : ex == "sentadilla" ? 1 : ex == "extension" ? 2 : 3;
    if (choice < 3) exercise = static_cast<Exercise>(choice);
    field = 0; classifier.reset(); vision.unlock();
    toggleStart(); reportMode = true;
  }
  server.send(200, "text/plain", "ok");
}
void end() {
  if (mode == Mode::AutoWait) { mode = Mode::Idle; notice = "Auto cancelled"; } else finishSet();
  reportMode = true; server.send(200, "text/plain", "ok");
}
void pause() {  // same as key B
  if (mode == Mode::Running || mode == Mode::Paused) {
    mode = mode == Mode::Running ? Mode::Paused : Mode::Running;
    counter.loseTracking(); classifier.reset(); vision.unlock();
    notice = mode == Mode::Paused ? "PAUSED" : "Hold the starting position"; reportMode = true;
  }
  server.send(200, "text/plain", "ok");
}

void begin() {
  up = WiFi.softAP(WIFI_SSID, WIFI_PASSWORD);
  if (!up) return;
  const IPAddress ip = WiFi.softAPIP();
  snprintf(address, sizeof(address), "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]);
  server.on("/", HTTP_GET, sendPage);
  server.on("/s", HTTP_GET, sendStatus);
  server.on("/start", HTTP_POST, start);
  server.on("/end", HTTP_POST, end);
  server.on("/pause", HTTP_POST, pause);
  server.onNotFound([] {
    if (Serial) { Serial.print("# web 404 "); Serial.println(server.uri()); }
    server.send(404, "text/plain", "not found");
  });
  server.begin();
}

void tick() { if (up) server.handleClient(); }
}  // namespace webapp
#endif
