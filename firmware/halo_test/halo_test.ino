/*
  Neurobooster Halo - bench / wireless / placement test firmware
  ---------------------------------------------------------------
  Board   : ESP32-S3-WROOM (Arduino IDE: "ESP32S3 Dev Module"), esp32 core 3.x
  Sensor  : Upside Down Labs BioAmp EXG Pill, powered from 3V3
  Libraries: none (only what ships with the esp32 core)

  What it does
   - Samples the Pill output at 250 Hz on GPIO4 (ADC1, safe to use with Wi-Fi).
   - Makes its own Wi-Fi network (or joins yours, see USE_AP_MODE).
   - Serves a test page at http://192.168.4.1 with: live signal, link quality,
     pad-placement checks, and a small "Focus Orb" game.
   - Streams samples to the page over a WebSocket on port 81.
   - Battery voltage on GPIO5 (optional). No START button in this version.

  Wiring and test steps: see firmware/README.md
*/
#include <WiFi.h>
#include <WebServer.h>
#include "esp_wifi.h"
#include "mbedtls/sha1.h"
#include "mbedtls/base64.h"
// ---- test page (was page.h) ----
// Test page served by the headset at http://192.168.4.1
const char PAGE[] = R"HTML(<!doctype html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Neurobooster Halo - test</title>
<style>
:root{--bg:#0b1020;--card:#141b30;--line:#26304d;--txt:#e6ecff;--dim:#8a97bd;--ok:#3ddc97;--warn:#ffc857;--bad:#ff5d73;--acc:#5ee7ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:14px/1.45 system-ui,sans-serif}
header{display:flex;flex-wrap:wrap;gap:8px;align-items:center;padding:12px 16px;border-bottom:1px solid var(--line)}
h1{font-size:17px;margin:0 10px 0 0;letter-spacing:.6px}h2{font-size:15px;margin:0 0 10px}
.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 10px;color:var(--dim)}
.chip b{color:var(--txt);font-weight:600}
main{display:grid;gap:14px;padding:14px;grid-template-columns:repeat(auto-fit,minmax(340px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
.wide{grid-column:1/-1}canvas{width:100%;display:block;background:#0a0f1d;border-radius:10px}
.row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0}
button{background:#1f2a48;color:var(--txt);border:1px solid var(--line);border-radius:10px;padding:8px 12px;font:inherit;cursor:pointer}
button:hover{border-color:var(--acc)}
.light{display:flex;align-items:center;gap:8px;margin:5px 0}.dot{width:12px;height:12px;border-radius:50%;background:var(--dim);flex:none}
.ok{background:var(--ok)}.warn{background:var(--warn)}.bad{background:var(--bad)}
.bar{display:grid;grid-template-columns:64px 1fr 44px;align-items:center;gap:8px;margin:4px 0}
.bar div{background:#0a0f1d;border-radius:5px;height:10px}.bar i{display:block;height:10px;border-radius:5px;background:var(--acc);width:0}
.bar span:last-child{text-align:right;color:var(--dim)}
#msg{font-weight:600}#testout{color:var(--dim);min-height:2.8em;white-space:pre-line}
small{color:var(--dim)}
</style></head><body>
<header><h1>NEUROBOOSTER HALO &middot; test</h1>
<span class="chip">Link <b id="link">connecting...</b></span>
<span class="chip">Samples/s <b id="sps">-</b></span>
<span class="chip">Lost packets <b id="loss">-</b></span>
<span class="chip">Wi-Fi signal <b id="rssi">-</b></span>
<span class="chip">Battery <b id="batt">-</b></span>
<b id="btn" hidden>0</b></header>
<main>
<section class="card wide"><h2>&#9733; Blink Jump demo <small>- blink hard (or clench your jaw) to jump over the gates</small></h2>
<div class="row"><button id="jstart">Start Blink Jump</button>
<label class="chip">Sensitivity <input id="sens" type="range" min="2.5" max="8" step=".5" value="4" style="vertical-align:middle;direction:rtl"></label>
<span class="chip">Jumps <b id="jn">0</b></span><span class="chip">Gates cleared <b id="jc">0</b></span><span class="chip">Bumped <b id="jb">0</b></span></div>
<canvas id="jump" height="240"></canvas>
<p><small>Bar on the right = live signal strength; crossing the line = jump. Too many false jumps: move the slider left. Blinks not caught: move it right.</small></p></section>
<section class="card wide"><h2>1 &middot; Live signal <small>(filtered 1-45 Hz, 50/100 Hz removed, last 4 s)</small></h2>
<canvas id="trace" height="170"></canvas><p><small id="linkmsg">Wireless check: waiting for data.</small></p></section>
<section class="card"><h2>2 &middot; Pad placement check</h2>
<div id="lights"></div><p id="msg">Waiting for data...</p>
<div class="row"><button id="tBlink">Blink test</button><button id="tJaw">Jaw clench test</button><button id="tEyes">Eyes-closed test (20 s)</button></div>
<p id="testout"></p></section>
<section class="card"><h2>Brain-wave bands <small>(share of 1-45 Hz power)</small></h2><div id="bars"></div>
<p><small>Focus index (beta / (theta+alpha)): <b id="fidx">-</b></small></p></section>
<section class="card wide"><h2>3 &middot; Focus Orb game</h2>
<div class="row"><button id="play">Start game</button><span class="chip" id="gstate">idle - press Start</span></div>
<canvas id="game" height="280"></canvas></section>
</main>
<script>
const FS=250,N=256,$=id=>document.getElementById(id);
// ---------- filters
function Biquad(t,f,q){const w=2*Math.PI*f/FS,c=Math.cos(w),s=Math.sin(w),a=s/(2*q);let b0,b1,b2;
 if(t=='hp'){b0=(1+c)/2;b1=-(1+c);b2=b0}else if(t=='lp'){b0=(1-c)/2;b1=1-c;b2=b0}else{b0=1;b1=-2*c;b2=1}
 const a0=1+a;this.b0=b0/a0;this.b1=b1/a0;this.b2=b2/a0;this.a1=-2*c/a0;this.a2=(1-a)/a0;this.x1=this.x2=this.y1=this.y2=0}
Biquad.prototype.p=function(x){const y=this.b0*x+this.b1*this.x1+this.b2*this.x2-this.a1*this.y1-this.a2*this.y2;
 this.x2=this.x1;this.x1=x;this.y2=this.y1;this.y1=y;return y};
let hp,n50,n100,lp;function resetFilters(){hp=new Biquad('hp',1,.707);n50=new Biquad('n',50,20);n100=new Biquad('n',100,20);lp=new Biquad('lp',45,.707);primed=false}
const hpBuf=new Float32Array(1024),disp=new Float32Array(1000),raw=new Uint16Array(FS);
let hpI=0,dI=0,rI=0,total=0,primed=false;resetFilters();
function addSample(v){raw[rI]=v;rI=(rI+1)%FS;const mv=v*3300/4095;
 if(!primed){for(let i=0;i<3000;i++)hp.p(mv);primed=true}
 const h=hp.p(mv);hpBuf[hpI]=h;hpI=(hpI+1)%1024;
 const f=lp.p(n100.p(n50.p(h)));disp[dI]=f;dI=(dI+1)%1000;total++;
 if(test&&test.kind=='blink')test.peak=Math.max(test.peak,Math.abs(f));trig(f)}
// ---------- blink / clench trigger
const T={base:.02,env:0,last:0,k:4,hits:0,flash:0};
function trig(f){const a=Math.abs(f);T.env=Math.max(a,T.env*.97);
 if(total<FS*3){T.base+=.01*(T.env-T.base);return}             // learn the background level first
 const now=performance.now();
 if(T.env>T.k*T.base){T.base+=.0005*(T.env-T.base);if(now-T.last>450){T.last=now;T.hits++;onTrigger()}}
 else T.base+=.002*(T.env-T.base)}
// ---------- spectrum
const win=new Float32Array(N).map((_,i)=>.5-.5*Math.cos(2*Math.PI*i/(N-1)));
function spectrum(){const re=new Float32Array(N),im=new Float32Array(N);
 for(let i=0;i<N;i++)re[i]=hpBuf[(hpI-N+i+1024)%1024]*win[i];
 for(let i=1,j=0;i<N;i++){let b=N>>1;for(;j&b;b>>=1)j^=b;j^=b;if(i<j){let t=re[i];re[i]=re[j];re[j]=t}}
 for(let len=2;len<=N;len<<=1){const ang=-2*Math.PI/len,hl=len>>1;
  for(let i=0;i<N;i+=len)for(let k=0;k<hl;k++){const c=Math.cos(ang*k),s=Math.sin(ang*k),p=i+k,q=p+hl,
   tr=re[q]*c-im[q]*s,ti=re[q]*s+im[q]*c;re[q]=re[p]-tr;im[q]=im[p]-ti;re[p]+=tr;im[p]+=ti}}
 const P=new Float32Array(N/2);for(let i=0;i<N/2;i++)P[i]=re[i]*re[i]+im[i]*im[i];return P}
function band(P,a,b){let s=0;for(let i=Math.ceil(a*N/FS);i<=Math.floor(b*N/FS);i++)s+=P[i];return s}
const BANDS=[['Delta',1,4],['Theta',4,8],['Alpha',8,13],['Beta',13,30],['Gamma',30,45]];
$('bars').innerHTML=BANDS.map(b=>`<div class="bar"><span>${b[0]}</span><div><i id="b${b[0]}"></i></div><span id="v${b[0]}">-</span></div>`).join('');
let B=null;
function analyse(){
 if(total<FS*2)return;
 const P=spectrum(),tot=band(P,1,45)||1e-9;B={tot};
 BANDS.forEach(([n,a,b])=>{B[n]=band(P,a,b);$('b'+n).style.width=(100*B[n]/tot).toFixed(1)+'%';$('v'+n).textContent=(100*B[n]/tot).toFixed(0)+'%'});
 B.mains=band(P,48,52)/tot;B.muscle=B.Gamma/tot;B.alphaRel=B.Alpha/tot;B.focus=B.Beta/(B.Theta+B.Alpha+1e-12);
 $('fidx').textContent=B.focus.toFixed(2);
 let mn=4095,mx=0,s=0,s2=0;for(const v of raw){if(v<mn)mn=v;if(v>mx)mx=v;s+=v;s2+=v*v}
 const mean=s/FS,sd=Math.sqrt(Math.max(0,s2/FS-mean*mean));
 const L=[
  ['Signal present',sd<1.5?'bad':'ok','No signal: check Pill VCC to 3V3, GND to GND, OUT to GPIO4.'],
  ['Not saturating',(mn<=15||mx>=4080)?'bad':(mean<400||mean>3700)?'warn':'ok','Signal hits the rail: a pad is loose or off. Press all 3 pads, check REF (left ear) and the snap clips.'],
  ['Mains hum (50 Hz)',B.mains>1?'bad':B.mains>.3?'warn':'ok','Mains hum: weak pad contact. Clean the skin with an alcohol wipe, use fresh gel pads, move away from chargers and power cables.'],
  ['Muscle noise',B.muscle>.35?'bad':B.muscle>.2?'warn':'ok','Muscle noise: relax the jaw and forehead, stop talking, sit still.']];
 $('lights').innerHTML=L.map(l=>`<div class="light"><span class="dot ${l[1]}"></span>${l[0]}</div>`).join('');
 const bad=L.find(l=>l[1]=='bad')||L.find(l=>l[1]=='warn');
 $('msg').textContent=bad?bad[2]:'Good signal. Pads are placed well.';
 $('msg').style.color=bad?(bad[1]=='bad'?'var(--bad)':'var(--warn)'):'var(--ok)';
 testStep();gameStep()}
// ---------- guided tests
let test=null;
function out(t){$('testout').textContent=t}
function beep(f){try{const c=window.ac||(window.ac=new AudioContext()),o=c.createOscillator(),g=c.createGain();
 o.frequency.value=f||880;g.gain.value=.15;o.connect(g).connect(c.destination);o.start();o.stop(c.currentTime+.25)}catch(e){}}
function rms(){let s=0;for(let i=0;i<FS;i++){const v=disp[(dI-1-i+1000)%1000];s+=v*v}return Math.sqrt(s/FS)}
function startTest(kind){
 if(!B){out('Wait until the live signal is running for a few seconds.');return}
 const t0=performance.now();beep(880);
 if(kind=='blink'){test={kind,t0,dur:5000,base:rms(),peak:0};out('Blink hard 3 times now...')}
 if(kind=='jaw'){test={kind,t0,dur:4000,base:B.Gamma,max:0};out('Clench your teeth hard now, hold 3 s...')}
 if(kind=='eyes'){test={kind,t0,dur:20000,open:[],closed:[],beeped:false};out('Keep eyes OPEN and still for 10 s, look at one spot...')}}
function testStep(){if(!test||!B)return;const el=performance.now()-test.t0;
 if(test.kind=='jaw')test.max=Math.max(test.max,B.Gamma);
 if(test.kind=='eyes'){if(el<10000){if(el>2000)test.open.push(B.alphaRel)}else{if(!test.beeped){test.beeped=true;beep(660);out('Now CLOSE your eyes and relax for 10 s (wait for the beep)...')}if(el>12000)test.closed.push(B.alphaRel)}}
 if(el<test.dur)return;
 let r;
 if(test.kind=='blink'){const k=test.peak/(test.base||1e-9);r=k>5?`PASS - blinks clearly seen (${k.toFixed(1)}x background). Forehead pad (IN+) is working.`:`FAIL - blinks barely visible (${k.toFixed(1)}x). Re-seat the forehead pad and check its wire.`}
 if(test.kind=='jaw'){const k=test.max/(test.base||1e-12);r=k>4?`PASS - jaw muscle seen (${k.toFixed(1)}x). Ear pads (IN-, REF) are connected.`:`FAIL - little change (${k.toFixed(1)}x). Check the ear pads and their snap clips.`}
 if(test.kind=='eyes'){const a=avg(test.open),b=avg(test.closed),k=b/(a||1e-9);beep(990);setTimeout(()=>beep(990),300);
  r=k>1.3?`PASS - alpha rose ${k.toFixed(2)}x with eyes closed. The headset is reading real brain activity.`:`NOT CLEAR - alpha changed ${k.toFixed(2)}x (want > 1.3). Fix any red/yellow light, relax fully, try again. Some people show a weak alpha change at the forehead; it is not always a fault.`}
 out(r);test=null}
function avg(a){return a.length?a.reduce((x,y)=>x+y,0)/a.length:0}
$('tBlink').onclick=()=>startTest('blink');$('tJaw').onclick=()=>startTest('jaw');$('tEyes').onclick=()=>startTest('eyes');
// ---------- game
const G={state:'idle',t0:0,cal:[],mean:0,sd:1,score:0,focus:50,trail:[]};
function startGame(){if(G.state=='cal'||G.state=='play')return;if(!B){$('gstate').textContent='no signal yet';return}
 Object.assign(G,{state:'cal',t0:performance.now(),cal:[],score:0,focus:50,trail:[]});beep(660)}
$('play').onclick=startGame;
function gameStep(){if(!B)return;const el=performance.now()-G.t0,L=Math.log(B.focus+1e-12);
 if(G.state=='cal'){G.cal.push(L);if(el>15000){G.mean=avg(G.cal);G.sd=Math.max(.15,Math.sqrt(avg(G.cal.map(x=>(x-G.mean)**2))));G.state='play';G.t0=performance.now();beep(990)}}
 else if(G.state=='play'){const z=(L-G.mean)/G.sd,t=Math.max(0,Math.min(100,50+20*z));G.focus+=.3*(t-G.focus);
  G.trail.push(G.focus);if(G.trail.length>240)G.trail.shift();
  if(G.focus>=60&&B.muscle<=.35)G.score+=.25;if(el>60000){G.state='done';beep(520)}}}
function drawGame(){const c=$('game'),x=c.getContext('2d'),d=devicePixelRatio,W=c.width=c.clientWidth*d,H=c.height=280*d;
 const el=(performance.now()-G.t0)/1000,ty=H*(1-.6);
 x.fillStyle='rgba(94,231,255,.07)';x.fillRect(0,0,W,ty);x.strokeStyle='rgba(94,231,255,.5)';x.setLineDash([8*d,6*d]);x.beginPath();x.moveTo(0,ty);x.lineTo(W,ty);x.stroke();x.setLineDash([]);
 x.strokeStyle='rgba(94,231,255,.35)';x.lineWidth=2*d;x.beginPath();G.trail.forEach((f,i)=>{const px=W*.75-(G.trail.length-1-i)*W*.003,py=H*(1-f/100);i?x.lineTo(px,py):x.moveTo(px,py)});x.stroke();
 const oy=H*(1-G.focus/100),on=G.focus>=60&&G.state=='play',r=18*d;
 const gr=x.createRadialGradient(W*.75,oy,2,W*.75,oy,r*2.2);gr.addColorStop(0,on?'#fff':'#9fb4ff');gr.addColorStop(.4,on?'#5ee7ff':'#5b6ea8');gr.addColorStop(1,'rgba(0,0,0,0)');
 x.fillStyle=gr;x.beginPath();x.arc(W*.75,oy,r*2.2,0,7);x.fill();
 x.fillStyle='#e6ecff';x.font=`${15*d}px system-ui`;
 let s='';if(G.state=='idle')s='Press Start. Sit still, then FOCUS to lift the orb above the line.';
 else if(G.state=='cal')s=`Calibrating: relax, eyes open, look at the orb... ${Math.max(0,15-el).toFixed(0)} s`;
 else if(G.state=='play')s=`FOCUS! (count back from 300 by 7s)  time ${Math.max(0,60-el).toFixed(0)} s   score ${G.score.toFixed(1)}`;
 else s=`Done! Score ${G.score.toFixed(1)} s above the line out of 60. Press Start to play again.`;
 x.fillText(s,14*d,26*d);
 if(G.state=='play'&&B&&B.muscle>.35){x.fillStyle='#ffc857';x.fillText('Muscle noise - relax your jaw (not counted)',14*d,50*d)}
 $('gstate').textContent=G.state}
// ---------- trace
function drawTrace(){const c=$('trace'),x=c.getContext('2d'),d=devicePixelRatio,W=c.width=c.clientWidth*d,H=c.height=170*d;
 let m=.05;for(let i=0;i<1000;i++)m=Math.max(m,Math.abs(disp[i]));
 x.strokeStyle='#26304d';x.beginPath();x.moveTo(0,H/2);x.lineTo(W,H/2);x.stroke();
 x.strokeStyle='#5ee7ff';x.lineWidth=1.5*d;x.beginPath();
 for(let i=0;i<1000;i++){const v=disp[(dI+i)%1000],px=i*W/999,py=H/2-v/m*H*.45;i?x.lineTo(px,py):x.moveTo(px,py)}x.stroke();
 x.fillStyle='#8a97bd';x.font=`${12*d}px system-ui`;x.fillText(`scale +/-${m.toFixed(2)} mV at ADC`,8*d,16*d)}
// ---------- Blink Jump game
const J={on:false,y:0,vy:0,gates:[],next:1.5,jumps:0,cleared:0,bumped:0,hit:0,last:performance.now()};
$('sens').oninput=e=>T.k=+e.target.value;
$('jstart').onclick=()=>{Object.assign(J,{on:true,y:0,vy:0,gates:[],next:1.5,jumps:0,cleared:0,bumped:0});beep(660)};
function onTrigger(){T.flash=performance.now();if(J.on&&J.y<=.001){J.vy=1.6;J.jumps++}}
function drawJump(){const c=$('jump'),x=c.getContext('2d'),d=devicePixelRatio,W=c.width=c.clientWidth*d,H=c.height=240*d;
 const now=performance.now(),dt=Math.min(.05,(now-J.last)/1000);J.last=now;
 const gy=H*.85,ph=gy-H*.1,ox=W*.2,r=14*d,spd=.22*W,gh=.22,gw=.035*W;
 if(J.on){J.vy-=3.2*dt;J.y=Math.max(0,J.y+J.vy*dt);if(J.y==0)J.vy=0;
  J.next-=dt;if(J.next<=0){J.gates.push({x:W+gw,done:false,hit:false});J.next=2+Math.random()*1.5}
  for(const g of J.gates){g.x-=spd*dt;
   if(!g.hit&&g.x<ox+r&&g.x+gw>ox-r&&J.y*ph<gh*ph-r*.3){g.hit=true;J.bumped++;J.hit=now;beep(220)}
   if(!g.done&&g.x+gw<ox-r){g.done=true;if(!g.hit){J.cleared++;beep(1200)}}}
  J.gates=J.gates.filter(g=>g.x>-gw)}
 x.fillStyle=now-J.hit<300?'rgba(255,93,115,.18)':'rgba(94,231,255,.04)';x.fillRect(0,0,W,H);
 x.strokeStyle='#26304d';x.lineWidth=2*d;x.beginPath();x.moveTo(0,gy);x.lineTo(W,gy);x.stroke();
 for(const g of J.gates){x.fillStyle=g.hit?'#ff5d73':'#c77dff';x.shadowColor=x.fillStyle;x.shadowBlur=12*d;x.fillRect(g.x,gy-gh*ph,gw,gh*ph)}
 x.shadowBlur=0;const oy=gy-r-J.y*ph,fl=now-T.flash<200;
 const gr=x.createRadialGradient(ox,oy,2,ox,oy,r*2);gr.addColorStop(0,'#fff');gr.addColorStop(.45,fl?'#3ddc97':'#5ee7ff');gr.addColorStop(1,'rgba(0,0,0,0)');
 x.fillStyle=gr;x.beginPath();x.arc(ox,oy,r*2,0,7);x.fill();
 const bx=W-30*d,bh=H*.7,by=H*.1,lvl=Math.min(1,T.env/(T.k*T.base*1.6||1));                 // signal meter
 x.fillStyle='#0a0f1d';x.fillRect(bx,by,14*d,bh);x.fillStyle=fl?'#3ddc97':'#5ee7ff';x.fillRect(bx,by+bh*(1-lvl),14*d,bh*lvl);
 x.strokeStyle='#ffc857';x.beginPath();x.moveTo(bx-4*d,by+bh*(1-1/1.6));x.lineTo(bx+18*d,by+bh*(1-1/1.6));x.stroke();
 x.fillStyle='#e6ecff';x.font=`${15*d}px system-ui`;
 x.fillText(!B?'Waiting for signal...':J.on?(fl?'BLINK DETECTED - JUMP!':'Blink to jump'):'Press "Start Blink Jump". Blink now to test: the orb flashes green.',14*d,26*d);
 $('jn').textContent=J.jumps;$('jc').textContent=J.cleared;$('jb').textContent=J.bumped}
function frame(){drawJump();drawTrace();drawGame();requestAnimationFrame(frame)}frame();
setInterval(analyse,250);
// ---------- link
let ws,lastSeq=-1,rx=0,lost=0,secS=0,lastPress=null,rssi=0;
function connect(){ws=new WebSocket(`ws://${location.hostname}:81/`);ws.binaryType='arraybuffer';
 ws.onopen=()=>{$('link').textContent='connected';lastSeq=-1};
 ws.onclose=()=>{$('link').textContent='reconnecting...';setTimeout(connect,1000)};
 ws.onerror=()=>ws.close();
 ws.onmessage=e=>{const u=new Uint16Array(e.data),s=new Int16Array(e.data),seq=u[0];
  if(lastSeq>=0){const gap=(seq-lastSeq-1+65536)%65536;if(gap<1000)lost+=gap}lastSeq=seq;rx++;
  $('batt').textContent=u[1]>2500?(u[1]/1000).toFixed(2)+' V':'not wired';
  if(lastPress!==null&&u[2]!==lastPress)startGame();lastPress=u[2];$('btn').textContent=u[2];
  rssi=s[3];const n=u[4];for(let i=0;i<n;i++)addSample(u[5+i]);secS+=n}}
connect();
setInterval(()=>{$('sps').textContent=secS;const lp=rx+lost?100*lost/(rx+lost):0;$('loss').textContent=lp.toFixed(1)+'%';
 $('rssi').textContent=rssi?rssi+' dBm ('+(rssi>-60?'strong':rssi>-75?'ok':'weak')+')':'-';
 const good=secS>=240&&secS<=260&&lp<1;
 $('linkmsg').textContent=secS==0?'Wireless check: no data. Is the laptop on the Neurobooster-Halo Wi-Fi?':good?'Wireless check: GOOD - full 250 samples/s, no loss.':'Wireless check: data is dropping. Move closer, keep the laptop out of other Wi-Fi traffic, check the battery.';
 $('linkmsg').style.color=secS==0?'var(--dim)':good?'var(--ok)':'var(--warn)';secS=0;rx=0;lost=0},1000);
</script></body></html>)HTML";

// ------------------------------------------------------------------ settings
#define USE_AP_MODE 1                    // 1 = headset makes its own Wi-Fi, 0 = join your router
const char* AP_SSID  = "Neurobooster-Halo";
const char* AP_PASS  = "halo1234";       // at least 8 characters
const char* STA_SSID = "Xyler-2.4g";   // used only when USE_AP_MODE is 0
const char* STA_PASS = "Broposts@123";

const int EEG_PIN    = 4;    // BioAmp EXG Pill OUT  (ADC1_CH3)
const int BATT_PIN   = 5;    // 18650 + through 100k/100k divider (optional)
const int FS         = 250;  // samples per second (needs FreeRTOS tick = 1 kHz, the Arduino default)

// ------------------------------------------------------------------ sampling (own task, core 1)
const uint32_t RING = 1024;
volatile uint16_t ring[RING];
volatile uint32_t head = 0;              // only the sampler task writes this
uint32_t tail = 0;                       // only loop() touches this
uint32_t overruns = 0;

void samplerTask(void*) {
  TickType_t last = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(1000 / FS);   // 4 ms
  for (;;) {
    vTaskDelayUntil(&last, period);
    uint32_t s = 0;
    for (int i = 0; i < 4; i++) s += analogRead(EEG_PIN);  // 4x average, cuts ADC noise
    ring[head % RING] = s >> 2;
    head = head + 1;
  }
}

// ------------------------------------------------------------------ tiny WebSocket server (one viewer)
WebServer http(80);
WiFiServer wsServer(81);
WiFiClient wsClient;
bool wsOpen = false;

bool wsHandshake(WiFiClient& c) {
  c.setTimeout(1000);
  String key;
  for (int i = 0; i < 40; i++) {                       // read request headers
    String line = c.readStringUntil('\n');
    line.trim();
    if (line.length() == 0) break;
    if (line.startsWith("Sec-WebSocket-Key:")) { key = line.substring(18); key.trim(); }
  }
  if (key.length() == 0) return false;
  String src = key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
  uint8_t sha[20];
  mbedtls_sha1((const unsigned char*)src.c_str(), src.length(), sha);
  unsigned char b64[40]; size_t olen = 0;
  mbedtls_base64_encode(b64, sizeof(b64), &olen, sha, 20);
  b64[olen] = 0;
  c.print("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ");
  c.print((char*)b64);
  c.print("\r\n\r\n");
  return true;
}

void wsService() {
  WiFiClient n = wsServer.accept();
  if (n) {                                             // newest viewer replaces the old one (page reload)
    if (wsHandshake(n)) {
      if (wsClient) wsClient.stop();
      wsClient = n; wsClient.setNoDelay(true); wsOpen = true;
      tail = head;                                     // start fresh
      Serial.println("Viewer connected");
    } else n.stop();
  }
  if (wsOpen) {
    if (!wsClient.connected()) { wsOpen = false; wsClient.stop(); Serial.println("Viewer left"); return; }
    while (wsClient.available()) {                     // browser sends nothing useful; close frame = 0x88
      int b = wsClient.read();
      if (b == 0x88) { wsOpen = false; wsClient.stop(); Serial.println("Viewer closed"); return; }
    }
  }
}

void wsSendBinary(const uint8_t* data, size_t len) {
  uint8_t hdr[4]; size_t h;
  hdr[0] = 0x82;                                       // FIN + binary
  if (len < 126) { hdr[1] = len; h = 2; }
  else { hdr[1] = 126; hdr[2] = len >> 8; hdr[3] = len & 0xFF; h = 4; }
  uint8_t buf[4 + 160];
  memcpy(buf, hdr, h); memcpy(buf + h, data, len);
  if (wsClient.write(buf, h + len) != h + len) { wsOpen = false; wsClient.stop(); }
}

// ------------------------------------------------------------------ status values
uint16_t seq = 0, battMv = 0, presses = 0;
int16_t rssi = 0;

int16_t readRssi() {
#if USE_AP_MODE
  wifi_sta_list_t l;
  if (esp_wifi_ap_get_sta_list(&l) == ESP_OK && l.num > 0) return l.sta[0].rssi;
  return 0;
#else
  return WiFi.RSSI();
#endif
}

void sendSamples() {
  uint32_t h = head;
  if (!wsOpen) { tail = h; return; }
  if (h - tail > RING) { overruns++; tail = h - RING; }
  // packet: [seq, battery mV, START presses, RSSI, n, n samples] as 16-bit values
  static uint16_t pkt[5 + 64];
  while (wsOpen && h != tail) {
    uint16_t n = (h - tail) > 64 ? 64 : (h - tail);
    pkt[0] = seq++; pkt[1] = battMv; pkt[2] = presses; pkt[3] = (uint16_t)rssi; pkt[4] = n;
    for (uint16_t i = 0; i < n; i++) pkt[5 + i] = ring[(tail + i) % RING];
    tail += n;
    wsSendBinary((uint8_t*)pkt, (5 + n) * 2);
  }
}

// ------------------------------------------------------------------ LED
// (START button removed for now - the game starts from the web page)
void led(uint8_t r, uint8_t g, uint8_t b) {
#ifdef RGB_BUILTIN
  rgbLedWrite(RGB_BUILTIN, r, g, b);                   // on-board RGB LED (GPIO48 on most S3 DevKits)
#endif
}

// ------------------------------------------------------------------ setup / loop
void setup() {
  Serial.begin(115200);
  delay(300);
  analogReadResolution(12);
  analogSetPinAttenuation(EEG_PIN, ADC_11db);          // 0 - ~3.1 V
  analogSetPinAttenuation(BATT_PIN, ADC_11db);

#if USE_AP_MODE
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASS);
  IPAddress ip = WiFi.softAPIP();
  Serial.printf("\nWi-Fi \"%s\"  password \"%s\"\n", AP_SSID, AP_PASS);
#else
  WiFi.mode(WIFI_STA);
  WiFi.begin(STA_SSID, STA_PASS);
  Serial.print("\nJoining Wi-Fi");
  while (WiFi.status() != WL_CONNECTED) { delay(300); Serial.print('.'); led(0, 0, 20); }
  WiFi.setSleep(false);
  IPAddress ip = WiFi.localIP();
#endif
  Serial.print("Open http://"); Serial.println(ip);

  http.on("/", []() { http.send(200, "text/html", PAGE); });
  http.begin();
  wsServer.begin();

  xTaskCreatePinnedToCore(samplerTask, "eeg", 4096, nullptr, 5, nullptr, 1);
}

void loop() {
  static uint32_t tSend = 0, tSlow = 0, tStat = 0;
  uint32_t now = millis();
  http.handleClient();
  wsService();

  if (now - tSend >= 40) { tSend = now; sendSamples(); }        // 25 packets/s, ~10 samples each

  if (now - tSlow >= 1000) {
    tSlow = now;
    rssi = readRssi();
    uint32_t mv = analogReadMilliVolts(BATT_PIN) * 2;           // 100k/100k divider
    battMv = mv;
    if (wsOpen) led(0, 25, 0);                                  // green: viewer connected
    else led(0, 0, (now / 1000) % 2 ? 25 : 0);                  // blinking blue: waiting
  }
  if (now - tStat >= 5000) {
    tStat = now;
    Serial.printf("viewer:%s  rssi:%d dBm  batt:%u mV  overruns:%lu  last sample:%u\n",
                  wsOpen ? "yes" : "no", rssi, battMv, (unsigned long)overruns, ring[(head - 1) % RING]);
  }
  delay(1);
}
