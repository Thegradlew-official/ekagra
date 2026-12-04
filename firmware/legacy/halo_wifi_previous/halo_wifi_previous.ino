/*
  Neurobooster Halo - Wi-Fi dashboard + Neuro Glider game (single file)
  Board: ESP32S3 Dev Module (esp32 core 3.x). No extra libraries.
  Wiring: Pill VCC -> 3V3, GND -> GND, OUT -> GPIO4
  Use: join Wi-Fi "Neurobooster-Halo" (password halo1234), open http://192.168.4.1
*/
#include <WiFi.h>
#include <WebServer.h>
#include "esp_wifi.h"
#include "mbedtls/sha1.h"
#include "mbedtls/base64.h"

const char* AP_SSID = "Neurobooster-Halo";
const char* AP_PASS = "halo1234";          // at least 8 characters
const int EEG_PIN = 4;                     // BioAmp EXG Pill OUT
const int FS = 250;                        // samples per second

const char PAGE[] = R"HTML(<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Neurobooster Halo - Wi-Fi dashboard</title>
<style>
:root{--bg:#0b1020;--card:#141b30;--line:#26304d;--txt:#e6ecff;--dim:#8a97bd;--ok:#3ddc97;--warn:#ffc857;--bad:#ff5d73;--acc:#5ee7ff;--pink:#c77dff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,sans-serif}
header{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line)}
h1{font-size:17px;margin:0 10px 0 0;letter-spacing:.6px}h2{font-size:15px;margin:0 0 10px}
.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 10px;color:var(--dim)}.chip b{color:var(--txt)}
main{display:grid;gap:14px;padding:14px;grid-template-columns:repeat(auto-fit,minmax(330px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}.wide{grid-column:1/-1}
canvas{width:100%;display:block;background:#0a0f1d;border-radius:10px}
button{background:#1f2a48;color:var(--txt);border:1px solid var(--line);border-radius:10px;padding:8px 14px;font:inherit;cursor:pointer}
button:hover{border-color:var(--acc)}button.main{background:#1d5c6b;border-color:var(--acc)}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0}
.light{display:flex;align-items:center;gap:8px;margin:5px 0}.dot{width:12px;height:12px;border-radius:50%;background:var(--dim);flex:none}
.ok{background:var(--ok)}.warn{background:var(--warn)}.bad{background:var(--bad)}
.bar{display:grid;grid-template-columns:64px 1fr 44px;align-items:center;gap:8px;margin:5px 0}
.bar div{background:#0a0f1d;border-radius:5px;height:12px}.bar i{display:block;height:12px;border-radius:5px;background:var(--acc);width:0;transition:width .2s}
.bar span:last-child{text-align:right;color:var(--dim)}
.big{font-size:30px;font-weight:700}.meter{height:14px;background:#0a0f1d;border-radius:7px;overflow:hidden}.meter i{display:block;height:100%;width:0;background:linear-gradient(90deg,#5ee7ff,#c77dff);transition:width .3s}
small{color:var(--dim)}#msg{font-weight:600}
</style></head><body>
<header><h1>NEUROBOOSTER HALO &middot; Wi-Fi dashboard</h1>
<span class="chip">Wi-Fi signal <b id="rssi">-</b></span><span class="chip">Lost packets <b id="lost">0</b></span>
<span class="chip">Status <b id="st">connecting...</b></span>
<span class="chip">Samples/s <b id="sps">-</b></span>
<span class="chip">Blinks <b id="blinks">0</b></span></header>
<main>
<section class="card wide"><h2>Neuro Glider <small>- blink hard (or clench your jaw) to flap. Fly through the gaps.</small></h2>
<div class="row"><button id="gstart">Start game</button><button id="calib">Calibrate blink</button>
<label class="chip">Blink sensitivity <input id="sens" type="range" min="2.5" max="12" step=".5" value="4" style="vertical-align:middle;direction:rtl"></label>
<span class="chip">Score <b id="score">0</b></span><span class="chip">Best <b id="best">0</b></span>
<small>Space bar = flap by hand (to try the game without the headset)</small></div>
<canvas id="game" height="320"></canvas></section>

<section class="card wide"><h2>Live brain signal <small>(1-45 Hz, mains hum removed, last 4 s)</small></h2><canvas id="trace" height="160"></canvas></section>

<section class="card"><h2>Pad contact</h2><div id="lights"></div><p id="msg">Connect the headset to start.</p></section>

<section class="card"><h2>Brain waves</h2><div id="bars"></div></section>

<section class="card"><h2>Your state right now</h2>
<p>Focus <span class="big" id="focus">-</span></p><div class="meter"><i id="fm"></i></div>
<p>Relax (alpha) <span class="big" id="relax">-</span></p><div class="meter"><i id="rm"></i></div>
<p><small>Focus rises with beta waves (thinking hard, e.g. counting back by 7s). Relax rises with alpha waves (eyes closed, calm). Numbers are compared with your own first 20 s.</small></p></section>
</main>
<script>
const FS=250,N=256,$=id=>document.getElementById(id);
// ---------------- Wi-Fi link
let count=0,lastSeq=-1,lost=0;
function connect(){const ws=new WebSocket(`ws://${location.hostname}:81/`);ws.binaryType='arraybuffer';
 ws.onopen=()=>{$('st').textContent='connected (Wi-Fi)';lastSeq=-1};
 ws.onclose=()=>{$('st').textContent='reconnecting...';setTimeout(connect,1000)};
 ws.onerror=()=>ws.close();
 ws.onmessage=e=>{const u=new Uint16Array(e.data),s=new Int16Array(e.data);
  if(lastSeq>=0)lost+=((u[0]-lastSeq-1+65536)%65536)%1000;lastSeq=u[0];
  $('rssi').textContent=s[3]?s[3]+' dBm':'-';
  const n=u[4];for(let i=0;i<n;i++){addSample(u[5+i]);count++}}}
setTimeout(connect,0);
setInterval(()=>{$('sps').textContent=count;$('lost').textContent=lost;count=0;lost=0},1000);
// ---------------- filters
function Bq(t,f,q){const w=2*Math.PI*f/FS,c=Math.cos(w),s=Math.sin(w),a=s/(2*q);let b0,b1,b2;
 if(t=='hp'){b0=(1+c)/2;b1=-(1+c);b2=b0}else if(t=='lp'){b0=(1-c)/2;b1=1-c;b2=b0}else{b0=1;b1=-2*c;b2=1}
 const a0=1+a;Object.assign(this,{b0:b0/a0,b1:b1/a0,b2:b2/a0,a1:-2*c/a0,a2:(1-a)/a0,x1:0,x2:0,y1:0,y2:0})}
Bq.prototype.p=function(x){const y=this.b0*x+this.b1*this.x1+this.b2*this.x2-this.a1*this.y1-this.a2*this.y2;this.x2=this.x1;this.x1=x;this.y2=this.y1;this.y1=y;return y};
const hp=new Bq('hp',1,.707),n50=new Bq('n',50,20),n100=new Bq('n',100,20),lp=new Bq('lp',45,.707);
const hpBuf=new Float32Array(1024),disp=new Float32Array(1000),raw=new Uint16Array(FS);
let hpI=0,dI=0,rI=0,total=0,primed=false;
function addSample(v){raw[rI]=v;rI=(rI+1)%FS;const mv=v*3300/4095;
 if(!primed){for(let i=0;i<3000;i++)hp.p(mv);primed=true}
 const h=hp.p(mv);hpBuf[hpI]=h;hpI=(hpI+1)%1024;const f=lp.p(n100.p(n50.p(h)));disp[dI]=f;dI=(dI+1)%1000;total++;trig(f)}
// ---------------- blink / clench detector
const T={base:.02,env:0,last:0,k:+(localStorage.haloK||4),hits:0,flash:0};
$('sens').value=T.k;
$('sens').oninput=e=>{T.k=+e.target.value;localStorage.haloK=T.k};
// Calibrate: 6 s, blink hard 3 times; threshold is set to ~45% of your blink size (remembered in this browser)
const C={on:false,t0:0,max:0,base:0};
$('calib').onclick=()=>{if(total<FS*3){alert('Connect the headset and wait a few seconds first.');return}
 Object.assign(C,{on:true,t0:performance.now(),max:0,base:T.base});G.state='idle';beep(880)};
function trig(f){T.env=Math.max(Math.abs(f),T.env*.97);
 if(total<FS*3){T.base+=.01*(T.env-T.base);return}
 const now=performance.now();
 if(C.on){C.max=Math.max(C.max,T.env);
  if(now-C.t0>6000){C.on=false;T.k=Math.max(2.5,Math.min(12,Math.round(.45*C.max/C.base*2)/2));$('sens').value=T.k;localStorage.haloK=T.k;beep(990);setTimeout(()=>beep(990),250)}
  return}
 if(T.env>T.k*T.base){T.base+=.0005*(T.env-T.base);if(now-T.last>400){T.last=now;T.hits++;$('blinks').textContent=T.hits;flap()}}
 else T.base+=.002*(T.env-T.base)}
// ---------------- spectrum + brain info
const win=new Float32Array(N).map((_,i)=>.5-.5*Math.cos(2*Math.PI*i/(N-1)));
function spectrum(){const re=new Float32Array(N),im=new Float32Array(N);
 for(let i=0;i<N;i++)re[i]=hpBuf[(hpI-N+i+1024)%1024]*win[i];
 for(let i=1,j=0;i<N;i++){let b=N>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){const t=re[i];re[i]=re[j];re[j]=t}}
 for(let len=2;len<=N;len<<=1){const ang=-2*Math.PI/len,hl=len>>1;for(let i=0;i<N;i+=len)for(let k=0;k<hl;k++){
  const c=Math.cos(ang*k),s=Math.sin(ang*k),p=i+k,q=p+hl,tr=re[q]*c-im[q]*s,ti=re[q]*s+im[q]*c;re[q]=re[p]-tr;im[q]=im[p]-ti;re[p]+=tr;im[p]+=ti}}
 const P=new Float32Array(N/2);for(let i=0;i<N/2;i++)P[i]=re[i]*re[i]+im[i]*im[i];return P}
const band=(P,a,b)=>{let s=0;for(let i=Math.ceil(a*N/FS);i<=Math.floor(b*N/FS);i++)s+=P[i];return s};
const BANDS=[['Delta',1,4,'deep / blinks'],['Theta',4,8,'drowsy'],['Alpha',8,13,'relaxed'],['Beta',13,30,'focused'],['Gamma',30,45,'muscle / fast']];
$('bars').innerHTML=BANDS.map(b=>`<div class="bar"><span title="${b[3]}">${b[0]}</span><div><i id="b${b[0]}"></i></div><span id="v${b[0]}">-</span></div>`).join('')+'<small>Delta = deep/blinks, Theta = drowsy, Alpha = relaxed, Beta = focused, Gamma = muscle</small>';
const cal={f:[],a:[]};let B=null;
setInterval(()=>{if(total<FS*2)return;const P=spectrum(),tot=band(P,1,45)||1e-12;B={};
 BANDS.forEach(([n,a,b])=>{B[n]=band(P,a,b)/tot;$('b'+n).style.width=(100*B[n]).toFixed(1)+'%';$('v'+n).textContent=(100*B[n]).toFixed(0)+'%'});
 const mains=band(P,48,52)/tot,fi=Math.log(B.Beta/(B.Theta+B.Alpha+1e-12)),ai=Math.log(B.Alpha+1e-12);
 if(cal.f.length<80){cal.f.push(fi);cal.a.push(ai)}                       // first 20 s = personal baseline
 const sc=(x,arr)=>{const m=arr.reduce((p,q)=>p+q,0)/arr.length,sd=Math.max(.15,Math.sqrt(arr.reduce((p,q)=>p+(q-m)**2,0)/arr.length));return Math.max(0,Math.min(100,50+20*(x-m)/sd))};
 const F=sc(fi,cal.f),R=sc(ai,cal.a);
 $('focus').textContent=cal.f.length<80?'learning...':F.toFixed(0);$('fm').style.width=F+'%';
 $('relax').textContent=cal.a.length<80?'learning...':R.toFixed(0);$('rm').style.width=R+'%';
 let mn=4095,mx=0,s=0,s2=0;for(const v of raw){if(v<mn)mn=v;if(v>mx)mx=v;s+=v;s2+=v*v}const mean=s/FS,sd=Math.sqrt(Math.max(0,s2/FS-mean*mean));
 const L=[['Signal present',sd<1.5?'bad':'ok','No signal: check Pill VCC to 3V3, GND to GND, OUT to GPIO4.'],
  ['Not saturating',(mn<=15||mx>=4080)?'bad':(mean<400||mean>3700)?'warn':'ok','A pad is loose or off: press all 3 pads, check the left-ear REF pad.'],
  ['Mains hum',mains>1?'bad':mains>.3?'warn':'ok','Mains hum: unplug the laptop charger, clean the skin, use fresh gel pads.'],
  ['Muscle noise',B.Gamma>.35?'bad':B.Gamma>.2?'warn':'ok','Muscle noise: relax your jaw and forehead.']];
 $('lights').innerHTML=L.map(l=>`<div class="light"><span class="dot ${l[1]}"></span>${l[0]}</div>`).join('');
 const bad=L.find(l=>l[1]=='bad')||L.find(l=>l[1]=='warn');$('msg').textContent=bad?bad[2]:'Good contact on all pads.';
 $('msg').style.color=bad?(bad[1]=='bad'?'var(--bad)':'var(--warn)'):'var(--ok)'},250);
// ---------------- Neuro Glider game
const G={state:'idle',y:.5,vy:0,pipes:[],next:0,score:0,best:0,over:0,last:performance.now()};
function startGame(){Object.assign(G,{state:'play',y:.5,vy:0,pipes:[],next:.5,score:0});beep(660)}
function flap(){T.flash=performance.now();if(G.state=='play'){G.vy=-.42;beep(900,.06)}else if(G.state=='over'&&performance.now()-G.over>1500)startGame()}
$('gstart').onclick=startGame;
addEventListener('keydown',e=>{if(e.code=='Space'){e.preventDefault();if(G.state!='play')startGame();else{G.vy=-.42;beep(900,.06)}}});
function beep(f,len){try{const c=window.ac||(window.ac=new AudioContext()),o=c.createOscillator(),g=c.createGain();o.frequency.value=f;g.gain.value=.12;o.connect(g).connect(c.destination);o.start();o.stop(c.currentTime+(len||.2))}catch(e){}}
function drawGame(){const c=$('game'),x=c.getContext('2d'),d=devicePixelRatio,W=c.width=c.clientWidth*d,H=c.height=320*d;
 const now=performance.now(),dt=Math.min(.05,(now-G.last)/1000);G.last=now;
 const bx=W*.25,br=13*d,pw=60*d,gap=.38,spd=.15*W;
 if(G.state=='play'){G.vy+=.9*dt;G.y+=G.vy*dt;G.next-=dt;
  if(G.next<=0){G.pipes.push({x:W,c:.25+Math.random()*.5,done:false});G.next=3}
  for(const p of G.pipes){p.x-=spd*dt;if(!p.done&&p.x+pw<bx){p.done=true;G.score++;beep(1300,.08)}
   if(bx+br>p.x&&bx-br<p.x+pw&&(G.y*H-br<(p.c-gap/2)*H||G.y*H+br>(p.c+gap/2)*H))end()}
  G.pipes=G.pipes.filter(p=>p.x>-pw);if(G.y>1||G.y<0)end()}
 // sky
 const sky=x.createLinearGradient(0,0,0,H);sky.addColorStop(0,'#101a3a');sky.addColorStop(1,'#0a0f1d');x.fillStyle=sky;x.fillRect(0,0,W,H);
 x.fillStyle='rgba(255,255,255,.5)';for(let i=0;i<40;i++){const sx=((i*137.5+now*.01*(1+i%3))%W+W)%W;x.fillRect(W-sx,(i*71)%H,1.5*d,1.5*d)}
 // gates
 for(const p of G.pipes){x.fillStyle='#c77dff';x.shadowColor='#c77dff';x.shadowBlur=14*d;
  x.fillRect(p.x,0,pw,(p.c-gap/2)*H);x.fillRect(p.x,(p.c+gap/2)*H,pw,H)}x.shadowBlur=0;
 // glider
 const fl=now-T.flash<200,yy=G.y*H,tilt=Math.max(-.5,Math.min(.8,G.vy*1.5));
 x.save();x.translate(bx,yy);x.rotate(tilt);
 const gr=x.createRadialGradient(0,0,2,0,0,br*2.2);gr.addColorStop(0,'#fff');gr.addColorStop(.45,fl?'#3ddc97':'#5ee7ff');gr.addColorStop(1,'rgba(0,0,0,0)');
 x.fillStyle=gr;x.beginPath();x.arc(0,0,br*2.2,0,7);x.fill();
 x.fillStyle=fl?'#3ddc97':'#5ee7ff';x.beginPath();x.moveTo(-br*.2,0);x.lineTo(-br*1.6,fl?-br*1.4:-br*.6);x.lineTo(-br*.9,br*.3);x.fill();
 x.fillStyle='#0b1020';x.beginPath();x.arc(br*.45,-br*.25,br*.18,0,7);x.fill();x.restore();
 // blink meter
 const mx=W-28*d,mh=H*.7,my=H*.15,lvl=Math.min(1,T.env/(T.k*T.base*1.6||1));
 x.fillStyle='#0a0f1d';x.fillRect(mx,my,12*d,mh);x.fillStyle=fl?'#3ddc97':'#5ee7ff';x.fillRect(mx,my+mh*(1-lvl),12*d,mh*lvl);
 x.strokeStyle='#ffc857';x.lineWidth=2*d;x.beginPath();x.moveTo(mx-4*d,my+mh*(1-1/1.6));x.lineTo(mx+16*d,my+mh*(1-1/1.6));x.stroke();
 x.fillStyle='#8a97bd';x.font=`${11*d}px system-ui`;x.fillText('blink',mx-6*d,my-6*d);
 // text
 x.fillStyle='#e6ecff';x.font=`bold ${20*d}px system-ui`;
 if(G.state=='play')x.fillText(G.score,W/2,40*d);
 x.font=`${16*d}px system-ui`;
 if(C.on){x.fillStyle='#ffc857';x.fillText(`Calibrating: BLINK HARD 3 times... ${Math.max(0,6-(now-C.t0)/1000).toFixed(0)} s`,20*d,H/2);x.fillStyle='#e6ecff'}
 else if(G.state=='idle')x.fillText(total?'Press Start game, then BLINK to flap. Blink now: the glider flashes green.':'Waiting for the headset signal...',20*d,H/2);
 if(G.state=='over'){x.fillText(`Crashed! Score ${G.score}.  Blink or press Start to fly again.`,20*d,H/2)}
 if(fl){x.fillStyle='#3ddc97';x.fillText('BLINK!',bx-24*d,yy-34*d)}
 $('score').textContent=G.score;$('best').textContent=G.best}
function end(){if(G.state!='play')return;G.state='over';G.over=performance.now();G.best=Math.max(G.best,G.score);beep(200,.35)}
// ---------------- trace
function drawTrace(){const c=$('trace'),x=c.getContext('2d'),d=devicePixelRatio,W=c.width=c.clientWidth*d,H=c.height=160*d;
 let m=.05;for(let i=0;i<1000;i++)m=Math.max(m,Math.abs(disp[i]));
 x.strokeStyle='#26304d';x.beginPath();x.moveTo(0,H/2);x.lineTo(W,H/2);x.stroke();
 x.strokeStyle='#5ee7ff';x.lineWidth=1.5*d;x.beginPath();
 for(let i=0;i<1000;i++){const v=disp[(dI+i)%1000],px=i*W/999,py=H/2-v/m*H*.45;i?x.lineTo(px,py):x.moveTo(px,py)}x.stroke();
 x.fillStyle='#8a97bd';x.font=`${12*d}px system-ui`;x.fillText(`scale +/-${m.toFixed(2)} mV`,8*d,16*d)}
(function frame(){drawGame();drawTrace();requestAnimationFrame(frame)})();
</script></body></html>
)HTML";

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
  WiFi.softAP(AP_SSID, AP_PASS);
  Serial.printf("\nJoin Wi-Fi \"%s\" (password %s), then open http://", AP_SSID, AP_PASS);
  Serial.println(WiFi.softAPIP());
  http.on("/", []() { http.send(200, "text/html", PAGE); });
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
