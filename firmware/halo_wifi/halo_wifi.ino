/*
  Neurobooster Halo - student focus app: 1-minute focus test, 2 games, report card (single file)
  Board: ESP32S3 Dev Module (esp32 core 3.x). No extra libraries.
  Wiring: Pill VCC -> 3V3, GND -> GND, OUT -> GPIO4
  Use: join Wi-Fi "Neurobooster-Halo-XXXX" (password halo1234), open http://192.168.4.1
       XXXX = last 4 hex digits of the board MAC, printed on the Serial Monitor at start-up
*/
#include <WiFi.h>
#include <WebServer.h>
#include "esp_wifi.h"
#include "mbedtls/sha1.h"
#include "mbedtls/base64.h"

const char* AP_SSID = "Neurobooster-Halo";
const char* AP_PASS = "halo1234";          // at least 8 characters
const bool UNIQUE_SSID = true;             // add a MAC suffix so several headsets can share a classroom
const int EEG_PIN = 4;                     // BioAmp EXG Pill OUT
const int FS = 250;                        // samples per second

const char PAGE[] = R"HTML(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0a0e1a">
<title>Neurobooster</title>
<style>
/* Mobile-first: one column of cards. Top = simple (focus dial, start test, game). Scroll = detailed data. Single dark look by choice. */
:root{
  --bg:#0a0e1a; --card:#121a2e; --card2:#18223b; --line:#263252; --fg:#eef2ff; --dim:#8f9bbd;
  --cyan:#39d0ff; --violet:#a78bfa; --good:#3ddc97; --warn:#ffc857; --bad:#ff5d73; --pink:#ff7ad9;
  --r:18px; color-scheme:dark;
  --font:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  --mono:ui-monospace,"Cascadia Mono",Menlo,Consolas,monospace;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
[hidden]{display:none!important}
html,body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 var(--font)}
body{padding:env(safe-area-inset-top,0) 0 calc(24px + env(safe-area-inset-bottom,0))}
.wrap{max-width:560px;margin:0 auto;padding:0 max(14px,env(safe-area-inset-right,0px)) 0 max(14px,env(safe-area-inset-left,0px));display:grid;gap:14px}
header{position:sticky;top:0;z-index:5;background:rgba(10,14,26,.92);backdrop-filter:blur(8px);border-bottom:1px solid var(--line)}
header .wrap{display:flex;align-items:center;justify-content:space-between;gap:8px;padding-block:10px}
.brand{font-weight:800;letter-spacing:.06em;font-size:17px}.brand b{color:var(--cyan)}
.pill{display:inline-flex;align-items:center;gap:6px;font-size:12px;padding:4px 10px;border-radius:999px;background:var(--card);border:1px solid var(--line);color:var(--dim);white-space:nowrap}
.pill i{width:8px;height:8px;border-radius:50%;background:var(--dim)}
.pill.ok i{background:var(--good)}.pill.warn i{background:var(--warn)}.pill.bad i{background:var(--bad)}.pill.demo i{background:var(--violet)}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:16px}
h2{font-size:16px;margin:0 0 10px;letter-spacing:.02em}
h3{font-size:14px;margin:0 0 8px;color:var(--dim);font-weight:600;letter-spacing:.06em;text-transform:uppercase}
small,.dim{color:var(--dim)}
button{font:inherit;color:var(--fg);background:var(--card2);border:1px solid var(--line);border-radius:14px;padding:12px 14px;cursor:pointer;touch-action:manipulation}
button:focus-visible,input:focus-visible,select:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
button.primary{background:linear-gradient(135deg,#1fb6ff,#7c5cff);border:0;font-weight:800;font-size:17px;padding:16px;width:100%;box-shadow:0 8px 24px rgba(57,208,255,.25)}
button.ghost{background:transparent}
button[aria-pressed="true"]{border-color:var(--cyan);color:var(--cyan);background:rgba(57,208,255,.08)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.seg{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:6px}
.seg button{padding:10px 6px;font-size:13px}
/* hero */
.hero{display:grid;grid-template-columns:150px 1fr;gap:14px;align-items:center}
.gauge{position:relative;width:150px;height:150px}
.gauge canvas{width:150px;height:150px;display:block}
.gauge .val{position:absolute;inset:0;display:grid;place-items:center;text-align:center}
.gauge .val b{font-size:40px;line-height:1;font-weight:800}
.gauge .val small{display:block;font-size:11px;letter-spacing:.1em;text-transform:uppercase}
.state{font-size:22px;font-weight:800;line-height:1.15}
.state + p{margin:4px 0 10px;color:var(--dim);font-size:13px}
.mini{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.mini div{background:var(--card2);border-radius:12px;padding:8px;text-align:center}
.mini b{display:block;font-size:18px}.mini span{font-size:11px;color:var(--dim)}
@media (max-width:380px){.hero{grid-template-columns:1fr;justify-items:center;text-align:center}}
input[type=text]{width:100%;font:inherit;color:var(--fg);background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:12px}
/* game */
.game{position:relative;border-radius:16px;overflow:hidden;background:#070b16;touch-action:none}
.game canvas{display:block;width:100%;height:auto;aspect-ratio:4/3}
.gtop{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px}
details{background:var(--card2);border-radius:14px;padding:4px 12px}
summary{cursor:pointer;padding:10px 0;font-weight:700;list-style:none}
summary::-webkit-details-marker{display:none}
summary::after{content:"+";float:right;color:var(--dim)}details[open] summary::after{content:"–"}
.set{display:grid;gap:12px;padding:4px 0 12px}
.set label{display:grid;gap:6px;font-size:13px;color:var(--dim)}
input[type=range]{width:100%;accent-color:var(--cyan)}
/* data */
canvas.chart{width:100%;display:block;background:#0a1020;border-radius:12px}
.bar{display:grid;grid-template-columns:72px 1fr 40px;align-items:center;gap:8px;margin:7px 0}
.bar .t b{display:block;font-size:13px}.bar .t span{font-size:11px;color:var(--dim)}
.bar .tr{height:12px;background:#0a1020;border-radius:6px;overflow:hidden}.bar .tr i{display:block;height:100%;width:0;border-radius:6px;transition:width .3s}
.bar .v{text-align:right;font:12px var(--mono);color:var(--dim)}
.light{display:flex;gap:10px;align-items:center;margin:6px 0;font-size:14px}.dot{width:12px;height:12px;border-radius:50%;background:var(--dim);flex:none}
.dot.ok{background:var(--good)}.dot.warn{background:var(--warn)}.dot.bad{background:var(--bad)}
.stats{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.stats div{background:var(--card2);border-radius:12px;padding:10px}.stats b{display:block;font:600 16px var(--mono)}.stats span{font-size:12px;color:var(--dim)}
.hist{display:grid;gap:8px}
.hist button{display:grid;grid-template-columns:52px 1fr auto;gap:10px;align-items:center;text-align:left;padding:10px}
.hist .sc{font-size:22px;font-weight:800;text-align:center}
.banner{border-color:rgba(167,139,250,.5);background:linear-gradient(135deg,rgba(124,92,255,.14),rgba(57,208,255,.08))}
/* overlays */
.overlay{position:fixed;inset:0;z-index:20;background:rgba(5,8,16,.82);backdrop-filter:blur(6px);display:grid;place-items:center;padding:16px}
.sheet{width:min(520px,100%);max-height:calc(100vh - 32px);overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:22px;padding:16px;display:grid;gap:12px}
.sheet img{width:100%;border-radius:14px;display:block}
.sheet .row button{flex:1 1 30%}
.toast{position:fixed;left:50%;bottom:calc(18px + env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:30;background:var(--card2);border:1px solid var(--line);padding:10px 16px;border-radius:999px;font-size:14px}
footer{text-align:center;font-size:12px;color:var(--dim);padding:8px 0 4px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
@media print{body *{visibility:hidden}#printArea,#printArea *{visibility:visible}#printArea{position:fixed;inset:0;display:block!important}#printArea img{width:100%}}
</style></head><body>

<header><div class="wrap">
  <div class="brand">NEURO<b>BOOSTER</b></div>
  <div class="row"><span class="pill" id="linkPill"><i></i><span id="linkTxt">Connecting…</span></span></div>
</div></header>

<main class="wrap" style="padding-top:14px">

  <section class="card banner" id="demoBanner" hidden>
    <h2>No headset signal yet</h2>
    <p class="dim" style="margin:0 0 10px">Check that this phone is on the headset's <b>Neurobooster-Halo-XXXX</b> Wi-Fi and the headset is switched on. You can also try the app with a simulated brain signal.</p>
    <button id="demoBtn">Try demo mode</button>
  </section>

  <!-- 1. simple home -->
  <section class="card">
    <div class="hero">
      <div class="gauge"><canvas id="gauge" width="300" height="300"></canvas>
        <div class="val"><div><b id="focusNum">--</b><small>Focus</small></div></div></div>
      <div>
        <div class="state" id="stateTxt">Getting ready</div>
        <p id="stateSub">Put the headset on and sit still for 20 seconds.</p>
        <div class="mini">
          <div><b id="calmNum">--</b><span>Calm</span></div>
          <div><b id="blinkNum">0</b><span>Blinks</span></div>
          <div><b id="sigNum">--</b><span>Signal</span></div>
        </div>
      </div>
    </div>
  </section>

  <section class="card" style="display:grid;gap:10px">
    <label for="name" class="dim" style="font-size:13px">Student name (shown on the report)</label>
    <input type="text" id="name" placeholder="e.g. Aarav, Class 7B" maxlength="40" autocomplete="off">
    <div class="seg" role="group" aria-label="Test length">
      <button data-len="60" aria-pressed="true">1-minute test</button>
      <button data-len="120" aria-pressed="false">2-minute test</button>
    </div>
    <button class="primary" id="startTest">Start focus test</button>
    <small>10 seconds to settle, then the game. Your report pops up at the end.</small>
  </section>

  <!-- 2. game -->
  <section class="card">
    <div class="gtop">
      <h2 style="margin:0">Game</h2>
      <div class="seg" role="group" aria-label="Game mode" style="min-width:230px">
        <button data-mode="glider" aria-pressed="true">Blink Glider</button>
        <button data-mode="flight" aria-pressed="false">Focus Flight</button>
      </div>
    </div>
    <div class="game"><canvas id="game" width="800" height="600"></canvas></div>
    <p class="dim" id="modeHelp" style="margin:10px 0">Blink Glider: blink hard (or clench your jaw) to flap through the gates.</p>
    <div class="row">
      <button id="freePlay" style="flex:1">Free play</button>
      <button id="calib" style="flex:1">Calibrate blink</button>
    </div>
    <details style="margin-top:10px">
      <summary>Game &amp; sensitivity settings</summary>
      <div class="set">
        <label>Blink sensitivity
          <div class="seg" role="group" aria-label="Sensitivity preset">
            <button data-sens="7">Gentle</button><button data-sens="4.5">Normal</button><button data-sens="3">Sensitive</button>
          </div>
          <input type="range" id="sens" min="2" max="12" step="0.5" value="4.5" style="direction:rtl" aria-label="Fine sensitivity">
          <small><span id="sensTxt">4.5</span>× above your normal signal. Left = more sensitive. False flaps? Move right.</small>
        </label>
        <label>Flap with
          <div class="seg" role="group" aria-label="Trigger">
            <button data-trig="blink" aria-pressed="true">Blink</button><button data-trig="jaw">Jaw clench</button><button data-trig="any">Either</button>
          </div>
        </label>
        <label>Time between flaps: <span id="cdTxt">0.40 s</span>
          <input type="range" id="cooldown" min="0.2" max="0.9" step="0.05" value="0.4">
        </label>
        <label>Difficulty
          <div class="seg" role="group" aria-label="Difficulty">
            <button data-diff="0">Easy</button><button data-diff="1" aria-pressed="true">Normal</button><button data-diff="2">Hard</button>
          </div>
        </label>
        <label>Sound
          <div class="seg" role="group" aria-label="Sound"><button data-snd="1" aria-pressed="true">On</button><button data-snd="0">Off</button></div>
        </label>
        <label>Tap the game to flap (free play only)
          <div class="seg" role="group" aria-label="Tap to flap"><button data-tap="1" aria-pressed="true">On</button><button data-tap="0">Off</button></div>
        </label>
      </div>
    </details>
  </section>

  <!-- 3. reports -->
  <section class="card">
    <h2>Past reports on this phone</h2>
    <div class="hist" id="hist"><small>No reports yet. Take a test to make your first one.</small></div>
  </section>

  <!-- 4. detailed data -->
  <section class="card">
    <h3>For the curious · live data</h3>
    <h2>Your brain waves right now</h2>
    <canvas class="chart" id="trace" height="140"></canvas>
    <small>The raw EEG from the forehead pad, cleaned up. Big spikes are blinks.</small>
  </section>

  <section class="card">
    <h2>Focus over the last 2 minutes</h2>
    <canvas class="chart" id="trend" height="140"></canvas>
    <small>Above the dashed line = in the zone.</small>
  </section>

  <section class="card">
    <h2>Brain-wave mix</h2>
    <div id="bars"></div>
  </section>

  <section class="card">
    <h2>Signal check</h2>
    <div id="lights"></div>
    <p id="msg" style="font-weight:600;margin:8px 0 0">Waiting for data…</p>
  </section>

  <section class="card">
    <h2>Connection</h2>
    <div class="stats">
      <div><b id="sps">-</b><span>samples / second (want 250)</span></div>
      <div><b id="lost">-</b><span>lost packets / second</span></div>
      <div><b id="rssi">-</b><span>Wi-Fi signal</span></div>
      <div><b id="fidx">-</b><span>focus index β/(θ+α)</span></div>
    </div>
  </section>

  <footer>Neurobooster Halo · a learning game, not a medical test.</footer>
</main>

<div class="overlay" id="reportOv" hidden>
  <div class="sheet" role="dialog" aria-modal="true" aria-label="Focus report">
    <img id="reportImg" alt="Focus report card">
    <small style="text-align:center">On a phone you can also long-press the picture to save it.</small>
    <div class="row">
      <button id="dlBtn">Save image</button>
      <button id="printBtn">Print</button>
      <button id="retryBtn">Try again</button>
    </div>
    <button class="ghost" id="closeBtn">Close</button>
  </div>
</div>
<div class="overlay" id="countOv" hidden><div style="text-align:center"><div id="countBig" style="font-size:72px;font-weight:800">10</div><div id="countTxt" class="dim" style="font-size:18px">Relax. Look at the screen. Don't blink much.</div></div></div>
<div id="printArea" hidden><img id="printImg" alt=""></div>
<div class="toast" id="toast" hidden></div>

<script>
'use strict';
const FS=250,N=256,$=id=>document.getElementById(id);
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x)), avg=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:0;
const store={get(k,d){try{const v=localStorage.getItem(k);return v==null?d:JSON.parse(v)}catch(e){return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
function toast(t){const e=$('toast');e.textContent=t;e.hidden=false;clearTimeout(toast.t);toast.t=setTimeout(()=>e.hidden=true,2200)}

// ---------------- settings ----------------
const S=Object.assign({k:4.5,trig:'blink',cd:0.4,diff:1,snd:1,tap:1,len:60,mode:'glider',name:''},store.get('nb_settings',{}));
function saveS(){store.set('nb_settings',S)}
function bindSeg(attr,key,conv,after){document.querySelectorAll('['+attr+']').forEach(b=>{
  const v=conv(b.getAttribute(attr)); b.setAttribute('aria-pressed',String(v===S[key]));
  b.addEventListener('click',()=>{S[key]=v;saveS();document.querySelectorAll('['+attr+']').forEach(x=>x.setAttribute('aria-pressed',String(conv(x.getAttribute(attr))===S[key])));after&&after()})})}
bindSeg('data-trig','trig',String); bindSeg('data-diff','diff',Number); bindSeg('data-snd','snd',Number); bindSeg('data-tap','tap',Number);
bindSeg('data-len','len',Number,()=>{$('startTest').textContent='Start focus test'});
bindSeg('data-mode','mode',String,()=>{setModeHelp();G.state='idle'});
function syncSens(){$('sens').value=S.k;$('sensTxt').textContent=(+S.k).toFixed(1);document.querySelectorAll('[data-sens]').forEach(b=>b.setAttribute('aria-pressed',String(Math.abs(+b.dataset.sens-S.k)<.01)))}
document.querySelectorAll('[data-sens]').forEach(b=>b.addEventListener('click',()=>{S.k=+b.dataset.sens;saveS();syncSens()}));
$('sens').addEventListener('input',e=>{S.k=+e.target.value;saveS();syncSens()}); syncSens();
$('cooldown').value=S.cd;$('cdTxt').textContent=(+S.cd).toFixed(2)+' s';
$('cooldown').addEventListener('input',e=>{S.cd=+e.target.value;$('cdTxt').textContent=S.cd.toFixed(2)+' s';saveS()});
$('name').value=S.name||'';$('name').addEventListener('input',e=>{S.name=e.target.value;saveS()});
function setModeHelp(){$('modeHelp').textContent=S.mode==='glider'?'Blink Glider: blink hard (or clench your jaw) to flap through the gates. Collect the sparks for bonus points.':'Focus Flight: no blinking needed. Concentrate (try counting back from 100 in 7s) and the glider climbs. Stay high to catch the stars.'}
setModeHelp();

// ---------------- audio ----------------
let AC=null;function beep(f,len,vol){if(!S.snd)return;try{AC=AC||new (window.AudioContext||window.webkitAudioContext)();const o=AC.createOscillator(),g=AC.createGain();o.frequency.value=f;o.type='sine';g.gain.setValueAtTime(vol||.12,AC.currentTime);g.gain.exponentialRampToValueAtTime(.001,AC.currentTime+(len||.18));o.connect(g).connect(AC.destination);o.start();o.stop(AC.currentTime+(len||.18))}catch(e){}}

// ---------------- signal processing ----------------
function Bq(t,f,q){const w=2*Math.PI*f/FS,c=Math.cos(w),s=Math.sin(w),a=s/(2*q);let b0,b1,b2;
 if(t=='hp'){b0=(1+c)/2;b1=-(1+c);b2=b0}else if(t=='lp'){b0=(1-c)/2;b1=1-c;b2=b0}else{b0=1;b1=-2*c;b2=1}
 const a0=1+a;Object.assign(this,{b0:b0/a0,b1:b1/a0,b2:b2/a0,a1:-2*c/a0,a2:(1-a)/a0,x1:0,x2:0,y1:0,y2:0})}
Bq.prototype.p=function(x){const y=this.b0*x+this.b1*this.x1+this.b2*this.x2-this.a1*this.y1-this.a2*this.y2;this.x2=this.x1;this.x1=x;this.y2=this.y1;this.y1=y;return y};
let hp,n50,n100,lp,lpB,hpJ,primed;
function resetFilters(){hp=new Bq('hp',1,.707);n50=new Bq('n',50,20);n100=new Bq('n',100,20);lp=new Bq('lp',45,.707);lpB=new Bq('lp',8,.707);hpJ=new Bq('hp',25,.707);primed=false}
resetFilters();
const hpBuf=new Float32Array(1024),disp=new Float32Array(1000),raw=new Uint16Array(FS);
let hpI=0,dI=0,rI=0,total=0,secS=0;
const T={eb:0,bb:.02,ej:0,bj:.01,last:0,blinks:0,flash:0,lastArt:0};   // envelopes + baselines for blink and jaw
function addSample(v){
 raw[rI]=v;rI=(rI+1)%FS;const mv=v*3300/4095;
 if(!primed){for(let i=0;i<3000;i++)hp.p(mv);primed=true}
 const h=hp.p(mv);hpBuf[hpI]=h;hpI=(hpI+1)%1024;
 const f=lp.p(n100.p(n50.p(h)));disp[dI]=f;dI=(dI+1)%1000;total++;secS++;
 // blink: low band; jaw: 25+ Hz band
 T.eb=Math.max(Math.abs(lpB.p(h)),T.eb*.97); T.ej=Math.max(Math.abs(hpJ.p(n100.y1)),T.ej*.95);
 if(total<FS*3){T.bb+=.01*(T.eb-T.bb);T.bj+=.01*(T.ej-T.bj);return}
 const now=performance.now();
 if(C.on){C.max=Math.max(C.max,T.eb/T.bb);if(now-C.t0>6000)finishCalib();return}
 const hitB=T.eb>S.k*T.bb, hitJ=T.ej>S.k*T.bj;
 if(hitB)T.bb+=.0005*(T.eb-T.bb);else T.bb+=.002*(T.eb-T.bb);
 if(hitJ)T.bj+=.0005*(T.ej-T.bj);else T.bj+=.002*(T.ej-T.bj);
 if(hitB||hitJ)T.lastArt=now;
 const hit=S.trig==='blink'?hitB:S.trig==='jaw'?hitJ:(hitB||hitJ);
 if(hit&&now-T.last>S.cd*1000){T.last=now;T.blinks++;T.flash=now;onTrigger()}
}
// calibration: 6 s, blink hard 3 times; threshold = 45% of the average blink size
const C={on:false,t0:0,max:0};
$('calib').addEventListener('click',()=>{if(total<FS*3){toast('Wait until the signal is running');return}Object.assign(C,{on:true,t0:performance.now(),max:0});G.state='calib';beep(880)});
function finishCalib(){C.on=false;S.k=clamp(Math.round(.45*C.max*2)/2,2,12);saveS();syncSens();G.state='idle';beep(990);setTimeout(()=>beep(990),220);toast('Calibrated: sensitivity '+S.k.toFixed(1))}

// spectrum
const win=new Float32Array(N).map((_,i)=>.5-.5*Math.cos(2*Math.PI*i/(N-1)));
function spectrum(){const re=new Float32Array(N),im=new Float32Array(N);
 for(let i=0;i<N;i++)re[i]=hpBuf[(hpI-N+i+1024)%1024]*win[i];
 for(let i=1,j=0;i<N;i++){let b=N>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){const t=re[i];re[i]=re[j];re[j]=t}}
 for(let len=2;len<=N;len<<=1){const ang=-2*Math.PI/len,hl=len>>1;for(let i=0;i<N;i+=len)for(let k=0;k<hl;k++){
  const c=Math.cos(ang*k),s=Math.sin(ang*k),p=i+k,q=p+hl,tr=re[q]*c-im[q]*s,ti=re[q]*s+im[q]*c;re[q]=re[p]-tr;im[q]=im[p]-ti;re[p]+=tr;im[p]+=ti}}
 const P=new Float32Array(N/2);for(let i=0;i<N/2;i++)P[i]=re[i]*re[i]+im[i]*im[i];return P}
const band=(P,a,b)=>{let s=0;for(let i=Math.ceil(a*N/FS);i<=Math.floor(b*N/FS);i++)s+=P[i];return s};
const BANDS=[['Delta',1,4,'deep rest, blinks','#5b6cff'],['Theta',4,8,'dreamy, drowsy','#8b7bff'],['Alpha',8,13,'calm, relaxed','#3ddc97'],['Beta',13,30,'thinking, focused','#39d0ff'],['Gamma',30,45,'muscle, very busy','#ff9f5a']];
$('bars').innerHTML=BANDS.map(b=>`<div class="bar"><div class="t"><b>${b[0]}</b><span>${b[3]}</span></div><div class="tr"><i id="b${b[0]}" style="background:${b[4]}"></i></div><div class="v" id="v${b[0]}">-</div></div>`).join('');

// focus model: compared with the student's own baseline
const F={focus:null,calm:null,base:{f:[],a:[]},clean:0,dirty:0,trend:[],quality:'',hist:[]};
function zscore(x,arr){const m=avg(arr),sd=Math.max(.15,Math.sqrt(avg(arr.map(v=>(v-m)**2))));return (x-m)/sd}
let B=null;
setInterval(()=>{
 if(total<FS*2)return;
 const P=spectrum(),tot=band(P,1,45)||1e-12;B={};
 BANDS.forEach(([n,a,b])=>{B[n]=band(P,a,b)/tot;$('b'+n).style.width=(100*B[n]).toFixed(1)+'%';$('v'+n).textContent=(100*B[n]).toFixed(0)+'%'});
 const mains=band(P,48,52)/tot;
 let mn=4095,mx=0,s=0,s2=0;for(const v of raw){if(v<mn)mn=v;if(v>mx)mx=v;s+=v;s2+=v*v}const mean=s/FS,sd=Math.sqrt(Math.max(0,s2/FS-mean*mean));
 const L=[['Headset sending signal',sd<1.5?'bad':'ok','No signal: check the Pill wiring (VCC→3V3, GND, OUT→GPIO4).'],
  ['Pads stuck on well',(mn<=15||mx>=4080)?'bad':(mean<400||mean>3700)?'warn':'ok','A pad is loose: press all 3 pads, check the left-ear pad.'],
  ['No electrical hum',mains>1?'bad':mains>.3?'warn':'ok','Hum: clean the skin, use fresh gel pads, keep away from chargers.'],
  ['Face relaxed',B.Gamma>.35?'bad':B.Gamma>.2?'warn':'ok','Relax your jaw and forehead, stop talking.']];
 $('lights').innerHTML=L.map(l=>`<div class="light"><span class="dot ${l[1]}"></span>${l[0]}</div>`).join('');
 const bad=L.find(l=>l[1]=='bad')||L.find(l=>l[1]=='warn');$('msg').textContent=bad?bad[2]:'All good. The headset is reading clearly.';$('msg').style.color=bad?(bad[1]=='bad'?'var(--bad)':'var(--warn)'):'var(--good)';
 const q=L.filter(l=>l[1]=='ok').length;F.quality=q>=4?'Good':q>=3?'OK':'Poor';$('sigNum').textContent=F.quality;
 $('sigNum').style.color=q>=4?'var(--good)':q>=3?'var(--warn)':'var(--bad)';
 const now=performance.now();
 const artifact=(now-T.lastArt<600)||B.Gamma>.35||L[0][1]=='bad'||L[1][1]=='bad';
 const fi=Math.log(B.Beta/(B.Theta+B.Alpha+1e-12)),ai=Math.log(B.Alpha+1e-12);
 $('fidx').textContent=Math.exp(fi).toFixed(2);
 if(artifact){F.dirty++}else{
  F.clean++;
  if(G.state==='ready'||F.base.f.length<80){F.base.f.push(fi);F.base.a.push(ai);if(F.base.f.length>240){F.base.f.shift();F.base.a.shift()}}
  if(F.base.f.length>=12){
   const tf=clamp(50+20*zscore(fi,F.base.f),0,100),ta=clamp(50+20*zscore(ai,F.base.a),0,100);
   F.focus=F.focus==null?tf:F.focus+.25*(tf-F.focus);F.calm=F.calm==null?ta:F.calm+.25*(ta-F.calm);
  }
 }
 if(F.focus!=null){F.trend.push(F.focus);if(F.trend.length>480)F.trend.shift()}
 if(G.state==='play'&&G.test){G.rec.push({f:F.focus,c:F.calm,art:artifact})}
 updateHero(artifact);
},250);
function levelOf(f){return f>=75?['Laser focus','#ff7ad9']:f>=60?['Sharp focus','#39d0ff']:f>=40?['Steady mind','#3ddc97']:['Warming up','#ffc857']}
function updateHero(art){
 if(F.focus==null){$('focusNum').textContent='--';$('stateTxt').textContent=total?'Learning your brain':'Getting ready';$('stateSub').textContent=total?'Sit still and relax for a few seconds…':'Put the headset on and sit still for 20 seconds.';drawGauge(0,'#39d0ff');return}
 const f=Math.round(F.focus),[lv,colr]=levelOf(f);
 $('focusNum').textContent=f;$('calmNum').textContent=Math.round(F.calm);$('blinkNum').textContent=T.blinks;
 const state=art&&B&&B.Gamma>.35?'Restless':F.calm>65&&f<45?'Relaxed':f>=60?'Focused':B&&B.Theta>.32?'Drowsy':'Steady';
 const sub={Restless:'Lots of muscle movement. Relax your face.',Relaxed:'Calm and easy. Great for resting.',Focused:'Your brain is working hard. Nice!',Drowsy:'A bit sleepy. Sit up and take a deep breath.',Steady:'Calm and alert. Ready to play.'}[state];
 $('stateTxt').textContent=state+' · '+lv;$('stateTxt').style.color=colr;$('stateSub').textContent=sub;drawGauge(f,colr);
}
function drawGauge(v,colr){const c=$('gauge'),x=c.getContext('2d'),W=c.width,cx=W/2,r=W*.4;x.clearRect(0,0,W,W);x.lineCap='round';
 x.lineWidth=W*.08;x.strokeStyle='#1c2744';x.beginPath();x.arc(cx,cx,r,Math.PI*.75,Math.PI*2.25);x.stroke();
 const g=x.createLinearGradient(0,0,W,W);g.addColorStop(0,'#39d0ff');g.addColorStop(1,colr);x.strokeStyle=g;
 x.beginPath();x.arc(cx,cx,r,Math.PI*.75,Math.PI*.75+Math.PI*1.5*clamp(v,0,100)/100);x.stroke()}

// ---------------- link (Wi-Fi WebSocket) + demo ----------------
let ws=null,lastSeq=-1,lost=0,demo=false,gotData=false;
function setLink(cls,txt){$('linkPill').className='pill '+cls;$('linkTxt').textContent=txt}
function connect(){if(demo)return;try{ws=new WebSocket(`ws://${location.hostname||'192.168.4.1'}:81/`)}catch(e){return setTimeout(connect,1500)}
 ws.binaryType='arraybuffer';
 ws.onopen=()=>{setLink('warn','Headset found');lastSeq=-1};
 ws.onclose=()=>{if(!demo){setLink('bad','Reconnecting…');setTimeout(connect,1200)}};
 ws.onerror=()=>ws.close();
 ws.onmessage=e=>{if(demo)return;const u=new Uint16Array(e.data),s=new Int16Array(e.data);
  if(lastSeq>=0)lost+=((u[0]-lastSeq-1+65536)%65536)%1000;lastSeq=u[0];gotData=true;
  $('rssi').textContent=s[3]?s[3]+' dBm':'-';const n=u[4];for(let i=0;i<n;i++)addSample(u[5+i])}}
connect();
setTimeout(()=>{if(!gotData)$('demoBanner').hidden=false},4000);
setInterval(()=>{$('sps').textContent=secS;$('lost').textContent=lost;
 if(!demo&&gotData)setLink(secS>=235&&lost<3?'ok':'warn',secS>=235?'Headset connected':'Weak link');secS=0;lost=0},1000);
// demo: synthetic EEG (noise + alpha + beta that rises when you "focus") with random blinks
let dPh=0,dBlink=0,dNext=3,dT=0,dN=0;
$('demoBtn').addEventListener('click',()=>{demo=true;if(ws)ws.close();$('demoBanner').hidden=true;setLink('demo','Demo mode');resetFilters();
 setInterval(()=>{for(let i=0;i<10;i++){dT+=1/FS;const foc=.5+.5*Math.sin(dT/9);dN=.96*dN+(Math.random()-.5)*6;
  let v=2048+dN+ (6*(1-foc)+2)*Math.sin(2*Math.PI*10*dT)+(1.5+5*foc)*Math.sin(2*Math.PI*21*dT+dPh)+ (Math.random()-.5)*2;
  if(dT>dNext){dBlink=1;dNext=dT+1.2+Math.random()*2.2}if(dBlink>0){v+=180*Math.sin(Math.PI*dBlink);dBlink-=1/(FS*.28);}
  addSample(Math.round(clamp(v,0,4095)))}},40)});

// ---------------- game ----------------
const cv=$('game'),cx=cv.getContext('2d');
const DIFF=[{gap:.42,spd:.12,grav:.8},{gap:.36,spd:.15,grav:.9},{gap:.30,spd:.19,grav:1.0}];
const G={state:'idle',test:false,t0:0,len:60,y:.5,vy:0,pipes:[],items:[],parts:[],pops:[],next:0,score:0,best:store.get('nb_best',0),crash:0,shield:0,last:performance.now(),rec:[],stars:[],fy:.5};
function resetRun(){Object.assign(G,{y:.5,vy:0,pipes:[],items:[],parts:[],pops:[],next:.6,score:0,crash:0,shield:0,fy:.5})}
function startFree(){resetRun();G.test=false;G.state='play';G.t0=performance.now();beep(660)}
$('freePlay').addEventListener('click',()=>{if(!total){toast('Connect the headset or start demo mode first');return}startFree()});
function onTrigger(){if(G.state==='play'&&S.mode==='glider')flap();else if(G.state==='over'&&!G.test&&performance.now()-G.overAt>1200)startFree()}
function flap(){G.vy=-.42;beep(880,.07,.08);for(let i=0;i<8;i++)G.parts.push({x:.25,y:G.y,vx:-.1-Math.random()*.15,vy:(Math.random()-.5)*.2,l:1})}
cv.addEventListener('pointerdown',e=>{e.preventDefault();if(G.state==='play'&&!G.test&&S.tap&&S.mode==='glider'){flap();T.flash=performance.now()}else if(G.state==='idle'||G.state==='over'){if(total)startFree()}});
addEventListener('keydown',e=>{if(e.code==='Space'&&e.target===document.body){e.preventDefault();if(G.state==='play'&&!G.test)flap();else if(G.state!=='play'&&total)startFree()}});

// test flow: 10 s settle (baseline) -> game -> report
$('startTest').addEventListener('click',()=>{
 if(!total){toast('Connect the headset or start demo mode first');return}
 try{AC=AC||new (window.AudioContext||window.webkitAudioContext)()}catch(e){}
 G.state='ready';G.test=true;G.len=S.len;G.rec=[];F.base={f:[],a:[]};T.blinks0=T.blinks;resetRun();
 const ov=$('countOv');ov.hidden=false;let n=10;$('countBig').textContent=n;
 $('countTxt').textContent='Relax. Look at the screen. Try not to blink.';beep(520);
 const iv=setInterval(()=>{n--;$('countBig').textContent=n;if(n<=3&&n>0)beep(660,.1);
  if(n<=0){clearInterval(iv);ov.hidden=true;G.state='play';G.t0=performance.now();beep(990,.25);
   $('game').scrollIntoView({behavior:'smooth',block:'center'})}},1000);
});
function end(){if(G.test)return;G.state='over';G.overAt=performance.now();if(G.score>G.best){G.best=G.score;store.set('nb_best',G.best)}beep(200,.35)}
function crash(){if(G.shield>0)return;G.crash++;G.shield=1.2;beep(180,.25);for(let i=0;i<20;i++)G.parts.push({x:.25,y:G.y,vx:(Math.random()-.5)*.5,vy:(Math.random()-.5)*.5,l:1,red:1});
 if(!G.test)end();else{G.y=clamp(G.y,.15,.85);G.vy=-.2}}

function step(dt,now){
 const D=DIFF[S.diff];
 if(G.state==='play'){
  if(S.mode==='glider'){
   G.vy+=D.grav*dt;G.y+=G.vy*dt;G.next-=dt;
   if(G.next<=0){const c=.25+Math.random()*.5;G.pipes.push({x:1.05,c,done:false});G.items.push({x:1.05+.09,y:c,got:false});G.next=(3.0-S.diff*.4)}
   for(const p of G.pipes){p.x-=D.spd*dt;
    if(!p.done&&p.x+.08<.25){p.done=true;G.score++;beep(1300,.06,.07)}
    if(G.state==='play'&&.25+.03>p.x&&.25-.03<p.x+.08&&(G.y-.03<p.c-D.gap/2||G.y+.03>p.c+D.gap/2))crash()}
   if(G.y>1.02||G.y<-.02){crash();G.y=clamp(G.y,.1,.9);G.vy=0}
  }else{ // focus flight: altitude follows focus
   const f=F.focus==null?30:F.focus;G.fy+=(1-(.12+.76*f/100)-G.fy)*Math.min(1,dt*1.6);G.y=G.fy;
   G.next-=dt;if(G.next<=0){G.items.push({x:1.05,y:.12+Math.random()*.38,got:false});G.next=1.3-S.diff*.25}
  }
  for(const it of G.items){it.x-=D.spd*dt*(S.mode==='flight'?1.25:1);
   if(!it.got&&Math.abs(it.x-.25)<.045&&Math.abs(it.y-G.y)<(S.mode==='flight'?.09:.06)){it.got=true;G.score+=S.mode==='flight'?1:2;beep(1500,.08,.08);G.pops.push({x:.25,y:G.y-.06,t:1,txt:S.mode==='flight'?'+1':'+2'})}}
  G.items=G.items.filter(i=>i.x>-.1&&!i.gone);G.pipes=G.pipes.filter(p=>p.x>-.15);
  G.shield=Math.max(0,G.shield-dt);
  if(G.test&&(now-G.t0)/1000>=G.len){G.state='done';finishTest()}
 }
 for(const p of G.parts){p.x+=p.vx*dt;p.y+=p.vy*dt;p.l-=dt*1.6}G.parts=G.parts.filter(p=>p.l>0);
 for(const p of G.pops){p.y-=dt*.08;p.t-=dt}G.pops=G.pops.filter(p=>p.t>0);
}
const starsBg=Array.from({length:70},()=>({x:Math.random(),y:Math.random(),s:Math.random()*1.6+.4,z:Math.random()*.6+.2}));
function draw(now){
 const W=cv.width,H=cv.height,x=cx,D=DIFF[S.diff];
 const sky=x.createLinearGradient(0,0,0,H);sky.addColorStop(0,'#0d1736');sky.addColorStop(1,'#070b16');x.fillStyle=sky;x.fillRect(0,0,W,H);
 for(const s of starsBg){const sx=((s.x-now*.00002*s.z*(G.state==='play'?3:1))%1+1)%1;x.fillStyle=`rgba(200,220,255,${.3+s.z*.6})`;x.fillRect(sx*W,s.y*H,s.s*1.5,s.s*1.5)}
 // focus zone band (flight)
 if(S.mode==='flight'){x.fillStyle='rgba(57,208,255,.06)';x.fillRect(0,0,W,H*.5);x.setLineDash([10,8]);x.strokeStyle='rgba(57,208,255,.45)';x.beginPath();x.moveTo(0,H*.5);x.lineTo(W,H*.5);x.stroke();x.setLineDash([]);
  x.fillStyle='rgba(57,208,255,.7)';x.font='600 20px system-ui';x.fillText('FOCUS ZONE',14,H*.5-10)}
 for(const p of G.pipes){const top=(p.c-D.gap/2)*H,bot=(p.c+D.gap/2)*H,px=p.x*W,pw=.08*W;
  const gr=x.createLinearGradient(px,0,px+pw,0);gr.addColorStop(0,'#7c5cff');gr.addColorStop(1,'#c77dff');x.fillStyle=gr;x.shadowColor='#a78bfa';x.shadowBlur=18;
  x.fillRect(px,0,pw,top);x.fillRect(px,bot,pw,H-bot);x.shadowBlur=0;x.fillStyle='rgba(255,255,255,.25)';x.fillRect(px,top-6,pw,6);x.fillRect(px,bot,pw,6)}
 for(const it of G.items){if(it.got)continue;const ix=it.x*W,iy=it.y*H,r=S.mode==='flight'?14:10;x.save();x.translate(ix,iy);x.rotate(now/400);x.fillStyle=S.mode==='flight'?'#ffd34d':'#3ddc97';x.shadowColor=x.fillStyle;x.shadowBlur=16;
  x.beginPath();for(let k=0;k<10;k++){const a=k*Math.PI/5,rr=k%2?r*.45:r;x.lineTo(Math.cos(a)*rr,Math.sin(a)*rr)}x.closePath();x.fill();x.restore()}
 for(const p of G.parts){x.fillStyle=p.red?`rgba(255,93,115,${p.l})`:`rgba(57,208,255,${p.l})`;x.fillRect(p.x*W,p.y*H,4,4)}
 // glider
 const gx=.25*W,gy=G.y*H,fl=now-T.flash<220,tilt=S.mode==='glider'?clamp(G.vy*1.4,-.5,.8):0,blinkOn=G.shield>0&&Math.floor(now/100)%2;
 if(!blinkOn){x.save();x.translate(gx,gy);x.rotate(tilt);const glow=x.createRadialGradient(0,0,2,0,0,40);glow.addColorStop(0,'rgba(255,255,255,.9)');glow.addColorStop(.35,fl?'rgba(61,220,151,.7)':'rgba(57,208,255,.6)');glow.addColorStop(1,'rgba(0,0,0,0)');
  x.fillStyle=glow;x.beginPath();x.arc(0,0,40,0,7);x.fill();x.fillStyle=fl?'#3ddc97':'#e8f6ff';x.beginPath();x.moveTo(22,0);x.lineTo(-14,-12);x.lineTo(-6,0);x.lineTo(-14,12);x.closePath();x.fill();
  x.fillStyle=fl?'#3ddc97':'#39d0ff';x.beginPath();x.moveTo(-2,0);x.lineTo(-18,fl?-22:-8);x.lineTo(-10,2);x.fill();x.restore()}
 for(const p of G.pops){x.fillStyle=`rgba(255,211,77,${p.t})`;x.font='800 26px system-ui';x.fillText(p.txt,p.x*W+20,p.y*H)}
 // HUD
 x.fillStyle='#fff';x.font='800 36px system-ui';x.textAlign='center';
 if(G.state==='play'||G.state==='done')x.fillText(G.score,W/2,50);
 x.textAlign='left';
 const f=F.focus==null?0:F.focus;x.fillStyle='rgba(255,255,255,.12)';x.fillRect(W-30,70,14,H-140);const fh=(H-140)*f/100;const fg=x.createLinearGradient(0,H-70,0,70);fg.addColorStop(0,'#39d0ff');fg.addColorStop(1,'#ff7ad9');x.fillStyle=fg;x.fillRect(W-30,H-70-fh,14,fh);
 x.fillStyle='#8f9bbd';x.font='600 14px system-ui';x.fillText('FOCUS',W-62,62);
 if(G.test&&G.state==='play'){const left=Math.max(0,G.len-(now-G.t0)/1000),a=left/G.len;x.strokeStyle='rgba(255,255,255,.15)';x.lineWidth=7;x.beginPath();x.arc(42,42,24,0,7);x.stroke();x.strokeStyle='#39d0ff';x.beginPath();x.arc(42,42,24,-Math.PI/2,-Math.PI/2+Math.PI*2*a);x.stroke();x.fillStyle='#fff';x.font='800 18px system-ui';x.textAlign='center';x.fillText(Math.ceil(left),42,48);x.textAlign='left'}
 x.font='600 24px system-ui';x.fillStyle='#eef2ff';
 const msg=G.state==='calib'?`Calibrating: BLINK HARD 3 times… ${Math.max(0,6-(now-C.t0)/1000).toFixed(0)}`:
  G.state==='idle'?(total?(S.mode==='glider'?'Tap Free play, or blink to test the flap':'Tap Free play, then concentrate to climb'):'Waiting for the headset…'):
  G.state==='over'?`Crashed! Score ${G.score} · Best ${G.best}. Blink or tap to fly again`:G.state==='ready'?'Get ready…':'';
 if(msg){x.fillStyle='rgba(7,11,22,.6)';x.fillRect(0,H/2-34,W,58);x.fillStyle=G.state==='calib'?'#ffc857':'#eef2ff';x.textAlign='center';x.fillText(msg,W/2,H/2+4);x.textAlign='left'}
 if(fl&&G.state!=='calib'){x.fillStyle='#3ddc97';x.font='800 22px system-ui';x.fillText(S.mode==='glider'?'BLINK!':'',gx-30,gy-46)}
}
function frame(now){const dt=Math.min(.05,(now-G.last)/1000);G.last=now;step(dt,now);draw(now);drawTrace();if(Math.floor(now/500)!==frame.k){frame.k=Math.floor(now/500);drawTrend()}requestAnimationFrame(frame)}
requestAnimationFrame(frame);

// ---------------- charts ----------------
function fitCanvas(c,h){const d=Math.min(devicePixelRatio||1,2),w=c.clientWidth;if(c.width!==Math.round(w*d)){c.width=Math.round(w*d);c.height=Math.round(h*d)}return d}
function drawTrace(){const c=$('trace');const d=fitCanvas(c,140),x=c.getContext('2d'),W=c.width,H=c.height;x.clearRect(0,0,W,H);
 let m=.05;for(let i=0;i<1000;i++)m=Math.max(m,Math.abs(disp[i]));x.strokeStyle='#1c2744';x.beginPath();x.moveTo(0,H/2);x.lineTo(W,H/2);x.stroke();
 x.strokeStyle='#39d0ff';x.lineWidth=1.4*d;x.beginPath();for(let i=0;i<1000;i++){const v=disp[(dI+i)%1000],px=i*W/999,py=H/2-v/m*H*.44;i?x.lineTo(px,py):x.moveTo(px,py)}x.stroke()}
function drawTrend(){const c=$('trend');const d=fitCanvas(c,140),x=c.getContext('2d'),W=c.width,H=c.height;x.clearRect(0,0,W,H);
 const y=v=>H-8-(H-16)*v/100;x.setLineDash([6*d,5*d]);x.strokeStyle='rgba(57,208,255,.5)';x.beginPath();x.moveTo(0,y(60));x.lineTo(W,y(60));x.stroke();x.setLineDash([]);
 const a=F.trend;if(a.length<2)return;x.beginPath();a.forEach((v,i)=>{const px=W-(a.length-1-i)*W/479;i?x.lineTo(px,y(v)):x.moveTo(px,y(v))});
 const g=x.createLinearGradient(0,0,0,H);g.addColorStop(0,'rgba(167,139,250,.45)');g.addColorStop(1,'rgba(167,139,250,0)');
 x.strokeStyle='#a78bfa';x.lineWidth=2*d;x.stroke();x.lineTo(W,H);x.lineTo(W-(a.length-1)*W/479,H);x.fillStyle=g;x.fill();
 x.fillStyle='#8f9bbd';x.font=`${11*d}px system-ui`;x.fillText('zone 60',6*d,y(60)-4*d)}

// ---------------- report ----------------
function finishTest(){
 const rec=G.rec.filter(r=>r.f!=null),fs=rec.map(r=>r.f),cs=rec.map(r=>r.c).filter(v=>v!=null);
 const clean=G.rec.length?G.rec.filter(r=>!r.art).length/G.rec.length:0;
 let streak=0,best=0;for(const r of rec){if(r.f>=60){streak++;best=Math.max(best,streak)}else streak=0}
 const sorted=fs.slice().sort((a,b)=>a-b);
 const R={name:(S.name||'').trim()||'Student',date:new Date().toISOString(),mode:S.mode,len:G.len,
  focus:Math.round(avg(fs)),peak:Math.round(sorted[Math.floor(sorted.length*.9)]||0),zone:Math.round(100*fs.filter(v=>v>=60).length/Math.max(1,fs.length)),
  streak:Math.round(best/4),calm:Math.round(avg(cs)),score:G.score,crash:G.crash,blinks:T.blinks-(T.blinks0||0),quality:Math.round(clean*100),
  line:downsample(fs,60)};
 const h=store.get('nb_reports',[]);h.unshift(R);store.set('nb_reports',h.slice(0,30));renderHist();
 beep(660,.15);setTimeout(()=>beep(880,.15),160);setTimeout(()=>beep(1175,.3),320);
 showReport(R);G.state='idle';
}
function downsample(a,n){if(!a.length)return[];const o=[];for(let i=0;i<n;i++){const s=a.slice(Math.floor(i*a.length/n),Math.floor((i+1)*a.length/n)||undefined);o.push(Math.round(avg(s.length?s:[a[Math.min(a.length-1,Math.floor(i*a.length/n))]])))}return o}
function tipsFor(R){const t=[];
 if(R.focus>=75)t.push('Amazing focus! Try the 2-minute test or Hard mode next.');else if(R.focus>=60)t.push('Great focus. Keep your eyes on the glider and breathe slowly.');else if(R.focus>=40)t.push('Good start. Before you begin, take 3 slow breaths.');else t.push('Your brain was warming up. Sit up, relax your shoulders and try again.');
 if(R.calm>=60)t.push('You stayed calm, which helps you learn.');else t.push('Try relaxing your face and jaw for a calmer mind.');
 if(R.quality<70)t.push('The signal was noisy: press the pads on firmly and sit still.');
 return t}
function makeCard(R){
 const c=document.createElement('canvas');c.width=1080;c.height=1580;const x=c.getContext('2d'),[lv,colr]=levelOf(R.focus);
 const bg=x.createLinearGradient(0,0,1080,1580);bg.addColorStop(0,'#101a3a');bg.addColorStop(1,'#070b16');x.fillStyle=bg;x.fillRect(0,0,1080,1580);
 x.fillStyle='rgba(57,208,255,.08)';x.beginPath();x.arc(900,120,260,0,7);x.fill();x.fillStyle='rgba(167,139,250,.08)';x.beginPath();x.arc(120,1350,300,0,7);x.fill();
 x.fillStyle='#eef2ff';x.font='800 44px system-ui';x.fillText('NEURO',70,110);x.fillStyle='#39d0ff';x.fillText('BOOSTER',70+x.measureText('NEURO').width,110);
 x.fillStyle='#8f9bbd';x.font='600 26px system-ui';x.fillText('FOCUS REPORT',70,152);
 const d=new Date(R.date);x.textAlign='right';x.fillText(d.toLocaleDateString()+'  '+d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}),1010,110);x.fillText((R.len/60)+'-min test · '+(R.mode==='glider'?'Blink Glider':'Focus Flight'),1010,152);x.textAlign='left';
 x.fillStyle='#eef2ff';x.font='800 64px system-ui';x.fillText(R.name.slice(0,22),70,260);
 // big dial
 const cx0=300,cy0=520,r=170;x.lineCap='round';x.lineWidth=34;x.strokeStyle='#1c2744';x.beginPath();x.arc(cx0,cy0,r,Math.PI*.75,Math.PI*2.25);x.stroke();
 const g=x.createLinearGradient(130,350,470,690);g.addColorStop(0,'#39d0ff');g.addColorStop(1,colr);x.strokeStyle=g;x.beginPath();x.arc(cx0,cy0,r,Math.PI*.75,Math.PI*.75+Math.PI*1.5*R.focus/100);x.stroke();
 x.textAlign='center';x.fillStyle='#eef2ff';x.font='800 120px system-ui';x.fillText(R.focus,cx0,cy0+30);x.fillStyle='#8f9bbd';x.font='700 26px system-ui';x.fillText('FOCUS SCORE',cx0,cy0+80);x.textAlign='left';
 x.fillStyle=colr;x.font='800 54px system-ui';x.fillText(lv,540,470);x.fillStyle='#c7d0ea';x.font='500 30px system-ui';
 wrap(x,tipsFor(R)[0],540,520,470,40);
 // stats grid
 const st=[['Peak focus',R.peak],['Time in the zone',R.zone+'%'],['Longest focus streak',R.streak+' s'],['Calm score',R.calm],['Game score',R.score],['Blinks',R.blinks],['Signal quality',R.quality+'%'],['Crashes',R.crash]];
 st.forEach((s,i)=>{const gx=70+(i%2)*480,gy=760+Math.floor(i/2)*110;x.fillStyle='rgba(255,255,255,.05)';rr(x,gx,gy,460,92,18);x.fill();x.fillStyle='#8f9bbd';x.font='600 24px system-ui';x.fillText(s[0],gx+24,gy+36);x.fillStyle='#eef2ff';x.font='800 36px system-ui';x.fillText(String(s[1]),gx+24,gy+76)});
 // timeline
 const tx=70,ty=1262,tw=940,th=150;x.fillStyle='#8f9bbd';x.font='600 24px system-ui';x.fillText('Focus during the test',tx,ty-16);x.fillStyle='rgba(255,255,255,.05)';rr(x,tx,ty,tw,th,16);x.fill();
 const yy=v=>ty+th-10-(th-20)*v/100;x.setLineDash([10,8]);x.strokeStyle='rgba(57,208,255,.5)';x.lineWidth=2;x.beginPath();x.moveTo(tx,yy(60));x.lineTo(tx+tw,yy(60));x.stroke();x.setLineDash([]);
 if(R.line.length>1){x.beginPath();R.line.forEach((v,i)=>{const px=tx+10+i*(tw-20)/(R.line.length-1);i?x.lineTo(px,yy(v)):x.moveTo(px,yy(v))});x.strokeStyle='#a78bfa';x.lineWidth=5;x.stroke()}
 x.fillStyle='#c7d0ea';x.font='500 24px system-ui';tipsFor(R).slice(1).forEach((t,i)=>wrap(x,'• '+t,70,1466+i*36,940,32));
 x.fillStyle='#5f6b8f';x.font='500 20px system-ui';x.fillText('Neurobooster Halo · a learning game, not a medical test.',70,1550);
 return c}
function rr(x,X,Y,w,h,r){x.beginPath();x.moveTo(X+r,Y);x.arcTo(X+w,Y,X+w,Y+h,r);x.arcTo(X+w,Y+h,X,Y+h,r);x.arcTo(X,Y+h,X,Y,r);x.arcTo(X,Y,X+w,Y,r);x.closePath()}
function wrap(x,t,X,Y,maxW,lh){const w=t.split(' ');let line='',y=Y;for(const s of w){const tt=line?line+' '+s:s;if(x.measureText(tt).width>maxW&&line){x.fillText(line,X,y);line=s;y+=lh}else line=tt}x.fillText(line,X,y)}
let curReport=null;
function showReport(R){curReport=R;const url=makeCard(R).toDataURL('image/png');$('reportImg').src=url;$('printImg').src=url;$('reportOv').hidden=false}
$('closeBtn').addEventListener('click',()=>$('reportOv').hidden=true);
$('retryBtn').addEventListener('click',()=>{$('reportOv').hidden=true;$('startTest').click()});
$('printBtn').addEventListener('click',()=>{$('printArea').hidden=false;setTimeout(()=>{window.print();$('printArea').hidden=true},100)});
$('dlBtn').addEventListener('click',()=>{const a=document.createElement('a');a.href=$('reportImg').src;
 a.download='Neurobooster-'+(curReport.name||'report').replace(/[^a-z0-9]+/gi,'-')+'-'+curReport.date.slice(0,10)+'.png';document.body.appendChild(a);a.click();a.remove();toast('Saved to your downloads')});
function renderHist(){const h=store.get('nb_reports',[]);const el=$('hist');if(!h.length){el.innerHTML='<small>No reports yet. Take a test to make your first one.</small>';return}
 el.innerHTML='';h.forEach((R,i)=>{const b=document.createElement('button');const [lv,colr]=levelOf(R.focus);
  b.innerHTML=`<div class="sc" style="color:${colr}">${R.focus}</div><div><b>${esc(R.name)}</b><br><small>${new Date(R.date).toLocaleString([], {day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})} · ${lv}</small></div><small>View</small>`;
  b.addEventListener('click',()=>showReport(R));el.appendChild(b)})}
function esc(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
renderHist();
</script></body></html>)HTML";

// ---------------- sampling task (250 Hz)
const uint32_t RING = 1024;
volatile uint16_t ring[RING];
volatile uint32_t head = 0;
uint32_t tail = 0;

void samplerTask(void*) {
  TickType_t last = xTaskGetTickCount();
  for (;;) {
    vTaskDelayUntil(&last, pdMS_TO_TICKS(1000 / FS));
    uint32_t s = 0;
    for (int i = 0; i < 4; i++) s += analogRead(EEG_PIN);
    ring[head % RING] = s >> 2;
    head = head + 1;
  }
}

// ---------------- web page (port 80) + tiny WebSocket (port 81)
WebServer http(80);
WiFiServer wsServer(81);
WiFiClient wsClient;
bool wsOpen = false;

bool wsHandshake(WiFiClient& c) {
  c.setTimeout(1000);
  String key;
  for (int i = 0; i < 40; i++) {
    String line = c.readStringUntil('\n'); line.trim();
    if (line.length() == 0) break;
    if (line.startsWith("Sec-WebSocket-Key:")) { key = line.substring(18); key.trim(); }
  }
  if (key.length() == 0) return false;
  String src = key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
  uint8_t sha[20];
  mbedtls_sha1((const unsigned char*)src.c_str(), src.length(), sha);
  unsigned char b64[40]; size_t olen = 0;
  mbedtls_base64_encode(b64, sizeof(b64), &olen, sha, 20); b64[olen] = 0;
  c.print("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ");
  c.print((char*)b64); c.print("\r\n\r\n");
  return true;
}

void wsService() {
  WiFiClient n = wsServer.accept();
  if (n) {
    if (wsHandshake(n)) { if (wsClient) wsClient.stop(); wsClient = n; wsClient.setNoDelay(true); wsOpen = true; tail = head; Serial.println("Viewer connected"); }
    else n.stop();
  }
  if (wsOpen) {
    if (!wsClient.connected()) { wsOpen = false; wsClient.stop(); return; }
    while (wsClient.available()) { if (wsClient.read() == 0x88) { wsOpen = false; wsClient.stop(); return; } }
  }
}

void wsSendBinary(const uint8_t* data, size_t len) {
  uint8_t buf[4 + 160]; size_t h;
  buf[0] = 0x82;
  if (len < 126) { buf[1] = len; h = 2; } else { buf[1] = 126; buf[2] = len >> 8; buf[3] = len & 0xFF; h = 4; }
  memcpy(buf + h, data, len);
  if (wsClient.write(buf, h + len) != h + len) { wsOpen = false; wsClient.stop(); }
}

uint16_t seq = 0; int16_t rssi = 0;
int16_t readRssi() {
  wifi_sta_list_t l;
  if (esp_wifi_ap_get_sta_list(&l) == ESP_OK && l.num > 0) return l.sta[0].rssi;
  return 0;
}

void sendSamples() {
  uint32_t h = head;
  if (!wsOpen) { tail = h; return; }
  if (h - tail > RING) tail = h - RING;
  static uint16_t pkt[5 + 64];            // [seq, 0, 0, rssi, n, samples...]
  while (wsOpen && h != tail) {
    uint16_t n = (h - tail) > 64 ? 64 : (h - tail);
    pkt[0] = seq++; pkt[1] = 0; pkt[2] = 0; pkt[3] = (uint16_t)rssi; pkt[4] = n;
    for (uint16_t i = 0; i < n; i++) pkt[5 + i] = ring[(tail + i) % RING];
    tail += n;
    wsSendBinary((uint8_t*)pkt, (5 + n) * 2);
  }
}

void led(uint8_t r, uint8_t g, uint8_t b) {
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, r, g, b);
#endif
}

void setup() {
  Serial.begin(115200);
  delay(300);
  analogReadResolution(12);
  analogSetPinAttenuation(EEG_PIN, ADC_11db);
  WiFi.mode(WIFI_AP);
  String ssid = AP_SSID;
  if (UNIQUE_SSID) {
    uint8_t mac[6];
    WiFi.softAPmacAddress(mac);
    char suffix[6];
    snprintf(suffix, sizeof(suffix), "-%02X%02X", mac[4], mac[5]);
    ssid += suffix;
  }
  WiFi.softAP(ssid.c_str(), AP_PASS);
  Serial.printf("\nJoin Wi-Fi \"%s\" (password %s), then open http://", ssid.c_str(), AP_PASS);
  Serial.println(WiFi.softAPIP());
  http.on("/", []() { http.sendHeader("Cache-Control", "no-store"); http.send(200, "text/html", PAGE); });
  http.begin();
  wsServer.begin();
  xTaskCreatePinnedToCore(samplerTask, "eeg", 4096, nullptr, 5, nullptr, 1);
}

void loop() {
  static uint32_t tSend = 0, tSlow = 0;
  uint32_t now = millis();
  http.handleClient();
  wsService();
  if (now - tSend >= 40) { tSend = now; sendSamples(); }
  if (now - tSlow >= 1000) {
    tSlow = now; rssi = readRssi();
    if (wsOpen) led(0, 25, 0); else led(0, 0, (now / 1000) % 2 ? 25 : 0);
  }
  delay(1);
}
