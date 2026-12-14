// The dashboard, served at "/". One self-contained page: no external
// scripts, styles or fonts (the unit may be offline, on its own network).
// It polls /api/live (hits, 2/s), /api/status, /api/map, /api/scan and
// /api/history; see web.cpp for the JSON.
//
// Colours: the dataviz reference palette (series blue/orange, the blue
// sequential ramp for hit maps, status colours always with a text label).
#pragma once

#include "config.h"
#define MP_STR_(x) #x
#define MP_STR(x) MP_STR_(x)

static const char kPage[] = R"PAGE(<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Muon Panel</title>
<style>
:root{color-scheme:light;--s1:#fff;--s0:#f6f6f6;--s2:#ececec;--ln:#e4e4e4;--t1:#191919;--t2:#666;--c1:#257de0;--c2:#f47230;
--h:#cce3fd,#6aabf1,#2370cd,#0e3d7e;--good:#0aac23;--warn:#fbb315;--crit:#dc3c3d;--blue:#257de0}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--s1:#191919;--s0:#111;--s2:#262626;--ln:#2e2e2e;--t1:#efefef;--t2:#9c9c9c;
--c1:#338ced;--c2:#e76624;--h:#0e3d7e,#2370cd,#6aabf1,#cce3fd;--blue:#338ced}}
*{box-sizing:border-box}body{margin:0;font:14px/1.4 system-ui,sans-serif;background:var(--s0);color:var(--t1)}
header{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;padding:10px 16px;background:var(--s1);border-bottom:1px solid var(--ln)}
h1{font-size:18px;margin:0}h2{font-size:15px;margin:0 0 8px}main{max-width:1180px;margin:auto;padding:12px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(340px,100%),1fr));gap:12px}
.card{min-width:0;background:var(--s1);border:1px solid var(--ln);border-radius:8px;padding:12px}.wide{grid-column:1/-1}
.mut{color:var(--t2)}.row{display:flex;flex-wrap:wrap;gap:6px 16px}.kv b{font-weight:600}
.tile{min-width:92px}.tile .v{font-size:22px;font-weight:600}.tile .k{color:var(--t2);font-size:12px}
.dot{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px}
.blink{animation:bl 1s steps(2,start) infinite}@keyframes bl{to{visibility:hidden}}
canvas{width:100%;display:block}.hm{aspect-ratio:var(--hm)}.ch{height:170px}.sm{height:110px}
.mh{display:grid;grid-template-columns:minmax(0,1fr) 72px;gap:4px 6px}.sx{height:72px}
.units{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:3px 6px;border-bottom:1px solid var(--ln);text-align:left}
button,input,select{font:inherit;color:inherit;background:var(--s2);border:1px solid var(--ln);border-radius:6px;padding:4px 10px}button{cursor:pointer}
#tip{position:absolute;pointer-events:none;background:var(--t1);color:var(--s1);padding:3px 7px;border-radius:4px;font-size:12px;white-space:nowrap}
#fill{font-size:16px}#log{max-height:220px;overflow:auto;font-size:12px}code{background:var(--s2);padding:1px 4px;border-radius:4px}
.sw{display:inline-block;width:14px;height:3px;border-radius:2px;vertical-align:middle;margin:0 4px 0 8px}
.tabs button[aria-pressed=true]{background:var(--blue);color:#fff}
</style></head><body>
<header><h1>Muon Panel <span id="uid" class="mut"></span></h1>
<div id="light"></div><div id="mode" class="mut"></div><div id="hvs" class="mut"></div><div id="links" class="mut"></div></header>
<main>
<section class="card wide" id="fillc" hidden><h2>Fill mode: the LED grid is the gauge</h2><div id="fill"></div>
<p class="mut">Tap, don't hold. Green from 1.3 to 2.0 psi above the room; a minute in the green ends fill mode and starts a scan. Dots all over the grid flash above 3 psi: let go of the trigger.</p>
<button data-do="skipfill" data-ask="Leave fill mode without the gauge? The unit will scan with whatever gas is in it. (A unit that has never been filled stays in fill mode.)">Leave fill mode</button></section>
<section class="card"><h2>Hit map</h2><div class="tabs row"><button data-m="live" aria-pressed="true">live</button><button data-m="all">since reset</button><button data-m="coinc">coincident</button></div>
<div class="mh"><canvas id="map" class="hm"></canvas><canvas id="mapy"></canvas><canvas id="mapx" class="sx"></canvas><div></div></div>
<div class="mut" id="mapinfo">Bars: hits on each X strip (below, one a column) and each Y strip (right, one a row), whether or not the other layer fired. Amber bars, named: strips the strip check flags (Health).</div></section>
<section class="card"><h2>Rates</h2><div class="row" id="tiles"></div><canvas id="spark" class="sm"></canvas><div class="mut">Hit rate, last 5 minutes (Hz)</div>
<h2 style="margin-top:12px">High voltage</h2><div class="row kv" id="hv"></div></section>
<section class="card"><h2>Gas</h2><div class="row kv" id="gas"></div><div class="mut" id="gasnote"></div>
<h2 style="margin-top:12px">Health</h2><div id="health"></div></section>
<section class="card"><h2>Plateau scan</h2><div id="scaninfo" class="mut"></div><canvas id="scan" class="ch"></canvas>
<details><summary class="mut">table</summary><table id="scantab"></table></details></section>
<section class="card wide"><h2>Last 7 days <a class="mut" href="/api/history" download="history.csv">(CSV)</a></h2>
<div class="row" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:12px">
<div><canvas id="hrate" class="ch"></canvas><div class="mut">Hit rate (Hz, 10-minute means)</div></div>
<div><canvas id="hpres" class="ch"></canvas><div class="mut">Pressure (hPa): <span class="sw" style="background:var(--c1)"></span>gap <span class="sw" style="background:var(--c2)"></span>room</div></div>
<div><canvas id="hlead" class="ch"></canvas><div class="mut">Gap's lead over the room (mbar)</div></div></div></section>
<section class="card wide"><h2>All units</h2><div style="overflow-x:auto"><table id="utab"></table></div><div class="units" id="umaps" style="margin-top:8px"></div>
<div style="margin-top:10px"><canvas id="dt" class="sm"></canvas><div class="mut">Time differences of coincidences (us, their clock minus ours): the peak's width is the wireless clock error</div></div></section>
<section class="card"><h2>Settings</h2>
<div class="row" style="align-items:center">LED grid:<label><input type="radio" name="led" value="a"> all hits</label><label><input type="radio" name="led" value="c"> coincidences only</label><label><input type="radio" name="led" value="o"> off</label></div>
<div class="row" style="align-items:center;margin-top:6px"><label><input type="checkbox" id="xy"> coincidences must match X-Y cells (+-1 channel; stacked units)</label></div>
<div class="row" style="align-items:center;margin-top:6px">Threshold <input id="vth" type="number" min="10" max="1000" style="width:80px"> mV <button id="apply">Apply</button></div>
<div class="row" style="align-items:center;margin-top:6px">HV calibration <input id="hvcal" type="number" min="0.9" max="1.1" step="0.0001" style="width:80px"> <button id="applycal">Apply</button><span class="mut">the 3.3 V rail's measured volts / 3.300 (or this x an HV probe's reading / the measured HV above); re-scan after</span></div>
<h2 style="margin-top:14px">Wi-Fi</h2><div class="row"><input id="ssid" placeholder="network (empty: MuonPanel)"><input id="pass" type="password" placeholder="password"><button id="wifi">Save and restart</button></div>
<h2 style="margin-top:14px">Actions</h2><div class="row"><button data-do="rescan">Re-scan now</button><button data-do="fill">Fill mode</button><button data-do="clearfault">Clear fault</button>
<button data-do="resetmap">Reset hit map</button><button data-do="reboot">Restart</button><button data-do="forget" data-ask="Forget the fill, the scan and all settings?">Forget everything</button></div>
<p class="mut">Data for a laptop: <code id="nc"></code> gives one JSON line per hit, reading and event.</p></section>
<section class="card"><h2>Events</h2><div id="log"></div><div class="mut" id="diag"></div></section>
</main><div id="tip" hidden></div>
<script>
const $=s=>document.querySelector(s),NC=)PAGE" MP_STR(MP_COLUMNS) R"PAGE(,NR=)PAGE" MP_STR(MP_ROWS) R"PAGE(;
document.documentElement.style.setProperty('--hm',NC+'/'+(NR+1.4));
const css=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
let S=null,since=0,mapMode='live',scanD=null,histD=null,allMap=null,spark=[],lastScan=0,lastHist=0,lastMap=0;
const grid=()=>new Float32Array(NC*NR),live={},coincM=grid();
function addHit(m,x,y,w){for(let r=0;r<NR;r++)if(y>>r&1)for(let c=0;c<NC;c++)if(x>>c&1)m[r*NC+c]+=w}
// hits on each strip (this unit's recent, and all units' recent coincident ones); allX/allY since the reset
const liveX=new Float32Array(NC),liveY=new Float32Array(NR),coincX=new Float32Array(NC),coincY=new Float32Array(NR);let allX=null,allY=null;
function addStrips(sx,sy,x,y,w){for(let c=0;c<NC;c++)if(x>>c&1)sx[c]+=w;for(let r=0;r<NR;r++)if(y>>r&1)sy[r]+=w}
const hx=h=>[1,3,5].map(i=>parseInt(h.substr(i,2),16));
let RAMP=[];function seq(t){const st=RAMP,k=Math.min(st.length-1.001,Math.max(0,t)*(st.length-1)),i=Math.floor(k),f=k-i;
return'rgb('+st[i].map((v,j)=>Math.round(v+(st[i+1][j]-v)*f)).join()+')'}
const f1=v=>v==null||isNaN(v)?'-':(Math.abs(v)>=100?Math.round(v):v.toFixed(1));
function cv(el){const r=el.getBoundingClientRect(),d=devicePixelRatio||1;el.width=r.width*d;el.height=r.height*d;const g=el.getContext('2d');g.scale(d,d);g.font='11px system-ui,sans-serif';g.fillStyle=css('--s1');g.fillRect(0,0,r.width,r.height);return[g,r.width,r.height]}
function ticks(a,b,n){const s=Math.pow(10,Math.floor(Math.log10((b-a)/n))),e=(b-a)/n/s,st=s*(e>5?10:e>2?5:e>1?2:1),r=[];for(let v=Math.ceil(a/st)*st;v<=b+st*1e-6;v+=st)r.push(+v.toFixed(9));return r}
function heat(el,m,note){const[g,W,H]=cv(el),cw=W/NC,ch=(H-14)/NR,z=css('--s2');let mx=0;for(const v of m)mx=Math.max(mx,v);RAMP=css('--h').split(',').map(s=>hx(s.trim()));
for(let r=0;r<NR;r++)for(let c=0;c<NC;c++){const v=m[r*NC+c];g.fillStyle=v>0?seq(Math.sqrt(v/mx)):z;g.fillRect(c*cw+1,(NR-1-r)*ch+1,cw-2,ch-2)}
g.fillStyle=css('--t2');g.fillText('service edge (ports)',2,H-2);
el.tip=(x,y)=>{const c=Math.floor(x/cw),r=NR-1-Math.floor(y/ch);return c<0||c>=NC||r<0||r>=NR?null:`column ${c}, row ${r}: ${f1(m[r*NC+c])}${note||''}`}}
function chart(el,ser,o={}){const[g,W,H]=cv(el),L=46,R=o.R||10,T=10,B=20;let x0=1/0,x1=-1/0,y0=1/0,y1=-1/0;
for(const s of ser)for(const p of s.p)if(p[1]!=null){x0=Math.min(x0,p[0]);x1=Math.max(x1,p[0]);y0=Math.min(y0,p[1]);y1=Math.max(y1,p[1])}
if(!isFinite(x0)){g.fillStyle=css('--t2');g.fillText('no data yet',L,H/2);el.tip=null;return}
if(o.y0!=null)y0=Math.min(y0,o.y0);if(x1==x0)x1=x0+1;if(y1==y0){y1+=1;y0-=o.y0!=null?0:1}y1+=(y1-y0)*.08;
const X=v=>L+(v-x0)/(x1-x0)*(W-L-R),Y=v=>T+(1-(v-y0)/(y1-y0))*(H-T-B);g.lineWidth=1;
for(const v of ticks(y0,y1,4)){g.strokeStyle=css('--ln');g.beginPath();g.moveTo(L,Math.round(Y(v))+.5);g.lineTo(W-R,Math.round(Y(v))+.5);g.stroke();g.fillStyle=css('--t2');g.fillText(o.yf?o.yf(v):v,2,Y(v)+4)}
for(const v of ticks(x0,x1,o.nx||5)){const t=o.xf?o.xf(v):v,w=g.measureText(t).width;g.fillText(t,Math.min(W-w,Math.max(L,X(v)-w/2)),H-4)}
const used=[];for(const m of o.marks||[]){g.strokeStyle=css('--t2');g.setLineDash([4,3]);g.beginPath();g.moveTo(Math.round(X(m.x))+.5,T);g.lineTo(Math.round(X(m.x))+.5,H-B);g.stroke();g.setLineDash([]);
g.fillStyle=css('--t1');const w=g.measureText(m.t).width;let sd=m.side||1;if(sd>0&&X(m.x)+w+4>W-R)sd=-1;if(sd<0&&X(m.x)-w-4<L)sd=1;const lx=sd>0?X(m.x)+4:X(m.x)-w-4;let ly=H-B-6;while(used.some(u=>u[2]==ly&&lx<u[1]+4&&lx+w+4>u[0]))ly-=14;used.push([lx,lx+w,ly]);g.fillText(m.t,lx,ly)}
for(const s of ser){g.strokeStyle=s.c;g.lineWidth=2;g.lineJoin='round';g.beginPath();let up=1;for(const p of s.p){if(p[1]==null){up=1;continue}up?g.moveTo(X(p[0]),Y(p[1])):g.lineTo(X(p[0]),Y(p[1]));up=0}g.stroke();
if(s.dots){g.fillStyle=s.c;for(const p of s.p){g.beginPath();g.arc(X(p[0]),Y(p[1]),3,0,7);g.fill()}}
if(s.lab){const q=s.p.filter(p=>p[1]!=null).pop();if(q){g.fillStyle=css('--t1');g.fillText(s.lab,Math.min(W-g.measureText(s.lab).width-2,X(q[0])+4),Y(q[1])-5)}}}
el.tip=(x)=>{const v=x0+(x-L)/(W-L-R)*(x1-x0);let out=[];for(const s of ser){let b=null;for(const p of s.p)if(p[1]!=null&&(!b||Math.abs(p[0]-v)<Math.abs(b[0]-v)))b=p;if(b)out.push((s.name?s.name+' ':'')+f1(b[1])+(o.u||'')+' at '+(o.xf?o.xf(b[0]):b[0]))}return out.join('  |  ')||null}}
// One layer's histogram beside the map: X bars rise under its columns, Y bars run right of its rows.
function strips(el,v,ax,note,mapH){const Y=ax=='Y';if(Y)el.style.height=mapH+'px';const[g,W,H]=cv(el),n=v.length,st=S&&S.strips,
q=st?st['quiet'+ax]:0,z=st?st['noisy'+ax]:0,mx=Math.max(1e-9,...v),c=Y?(H-14)/n:W/n,len=Y?W-26:H-28,base=H-14;
const nm=i=>ax+String(i).padStart(2,'0'),fl=i=>q>>i&1?'not firing':z>>i&1?'noisy':'';
for(let i=0;i<n;i++){const f=fl(i),b=Math.max(f?2:0,len*v[i]/mx),r=Math.min(4,b,(c-2)/2);if(!(b>0))continue;g.fillStyle=css(f?'--warn':'--c1');g.beginPath();
if(Y){const y=(n-1-i)*c+1;g.roundRect?g.roundRect(0,y,b,c-2,[0,r,r,0]):g.rect(0,y,b,c-2)}else{const x=i*c+1;g.roundRect?g.roundRect(x,base-b,c-2,b,[r,r,0,0]):g.rect(x,base-b,c-2,b)}g.fill();
if(f){g.fillStyle=css('--t1');const t=nm(i),w=g.measureText(t).width;if(Y)g.fillText(t,W-w,(n-1-i)*c+c/2+4);else g.fillText(t,Math.min(W-w,Math.max(0,i*c+c/2-w/2)),11)}}
g.fillStyle=css('--t2');g.fillText(Y?'per Y strip':'per X strip · longest bar '+f1(mx)+(note.includes('since')?' hits':''),2,H-2);
el.tip=(x,y)=>{const i=Y?n-1-Math.floor(y/c):Math.floor(x/c);if(i<0||i>=n||Y&&y>H-14)return null;const f=fl(i);return`${nm(i)} (${Y?'row':'column'} ${i}): ${f1(v[i])}${note}${f?' · '+f+' in the last strip check':''}`}}
function bars(el,vals,bin,win){const[g,W,H]=cv(el),B=16,n=vals.length,bw=W/n,mx=Math.max(1,...vals);g.fillStyle=css('--c1');
vals.forEach((v,i)=>{const h=(H-B-4)*v/mx;if(v)g.fillRect(i*bw+1,H-B-h,bw-2,h)});g.fillStyle=css('--t2');
for(const t of[-win,0,win]){const s=t+' us',w=g.measureText(s).width;g.fillText(s,Math.min(W-w,Math.max(0,(t+win)/(2*win)*W-w/2)),H-3)}
el.tip=x=>{const i=Math.floor(x/bw);return i<0||i>=n?null:`${-win+i*bin} to ${-win+(i+1)*bin} us: ${vals[i]}`}}
const tip=$('#tip');document.addEventListener('mousemove',e=>{const el=e.target;if(el.tip){const r=el.getBoundingClientRect(),t=el.tip(e.clientX-r.left,e.clientY-r.top);
if(t){tip.textContent=t;tip.style.left=Math.min(e.pageX+12,innerWidth-tip.offsetWidth-4)+'px';tip.style.top=e.pageY+14+'px';tip.hidden=false;return}}tip.hidden=true});
async function get(u){const r=await fetch(u);if(!r.ok)throw r.status;return u.includes('history')?r.text():r.json()}
async function post(u,b){const r=await fetch(u,{method:'POST',headers:{'Content-Type':'application/x-www-form-urlencoded'},body:new URLSearchParams(b||{})});return r.ok}
const LIGHT={green:['--good','Working'],blue:['--blue','Starting up or re-scanning'],amber:['--warn','Top up'],red:['--crit','Fault'],off:['--t2','Off']};
function unitName(i){if(!i)return S?S.unit+' (this unit)':'this unit';const u=S&&S.units.find(u=>u.i==i);return u?u.id:'unit '+i}
async function pollLive(){try{const d=await get('/api/live?since='+since);since=d.seq;
for(const h of d.hits){const[u,f,x,y]=h;(live[u]||(live[u]=grid()));addHit(live[u],x,y,1);if(!u)addStrips(liveX,liveY,x,y,1);if(f&2){addHit(coincM,x,y,1);addStrips(coincX,coincY,x,y,1)}}
spark.push([Date.now()/1000,d.rate]);while(spark.length>600)spark.shift();if(d.more)return setTimeout(pollLive,50)}catch(e){}setTimeout(pollLive,500)}
function decay(){for(const k in live){const m=live[k];for(let i=0;i<m.length;i++)m[i]*=.97}for(let i=0;i<coincM.length;i++)coincM[i]*=.995;
for(const a of[liveX,liveY])for(let i=0;i<a.length;i++)a[i]*=.97;for(const a of[coincX,coincY])for(let i=0;i<a.length;i++)a[i]*=.995}
function drawMap(){const el=$('#map');let sx=liveX,sy=liveY,note=' (recent hits, fading)';
if(mapMode=='all'&&allMap){heat(el,allMap,' hits');sx=allX;sy=allY;note=' hits since the reset'}else if(mapMode=='coinc'){heat(el,coincM,' (recent coincident hits, fading)');sx=coincX;sy=coincY;note=' (recent coincident hits, fading)'}else heat(el,live[0]||grid(),note);
strips($('#mapx'),sx,'X',note);strips($('#mapy'),sy,'Y',note,el.getBoundingClientRect().height);
const um=$('#umaps');const ks=Object.keys(live).sort();if(ks.length>1||S&&S.units.length){const all=grid();for(const k of ks)live[k].forEach((v,i)=>all[i]+=v);
let html='';const list=['all',...ks];for(const k of list){if(!document.getElementById('um'+k)){const d=document.createElement('div');d.innerHTML=`<div class="mut">${k=='all'?'all units merged':unitName(+k)}</div><canvas id="um${k}" class="hm"></canvas>`;um.appendChild(d)}
heat(document.getElementById('um'+k),k=='all'?all:live[k],' (recent)')}}}
function tiles(){if(!S)return;const t=[['Hz now',S.rates.r10],['Hz, 1 min',S.rates.r60],['coinc. / s',S.rates.c10],['hits',S.rates.total]];
$('#tiles').innerHTML=t.map(([k,v])=>`<div class="tile"><div class="v">${k=='hits'?v:f1(v)}</div><div class="k">${k}</div></div>`).join('');
const t0=Date.now()/1000;chart($('#spark'),[{p:spark.map(p=>[p[0]-t0,p[1]]),c:css('--c1')}],{y0:0,xf:v=>Math.round(v)+' s',u:' Hz'})}
function volts(mv,low){return mv==null?'-':(mv/1000).toFixed(2)+' V'+(mv<low?' (low)':'')}
function input(v,i){if(v==null)return '-';const h=S.hv;return volts(v,h.vinLow)+', '+(i/1000).toFixed(2)+' A'+(i>h.iinHigh?' (high)':'')}
// Health: a brownout or crash of the ESP32, or an RP2040 restart nobody asked for (not its RESET button), in the last day
function restarts(s){const E=s.esp,R=s.rp,eB=(E.start=='brownout'||E.start=='crash')&&s.uptime<E.amberS,rB=R.rebootAgoS!=null&&R.rebootAgoS<E.amberS&&R.rebootWhy!='run',t=[];
if(eB)t.push(`ESP32 restarted after a ${E.start} ${fmtUp(s.uptime)} ago`+(E.start=='brownout'?': its supply dipped. Check the input, the 5.2 V rail and the cable':''));
if(rB)t.push(`RP2040 restarted on its own (${R.rebootWhy}) ${fmtUp(R.rebootAgoS)} ago`);
return[eB||rB,t.join('; '),`Restarts: this ESP32 started by ${E.start}; ${E.brownouts} brownouts and ${E.crashes} crashes in all`+(R.reboots?`; the RP2040 restarted ${R.reboots} times since`:'')]}
function stripCheck(T){const nm=(m,a,n)=>m==(1<<n)-1?['every '+a+' strip']:[...Array(n).keys()].filter(i=>m>>i&1).map(i=>a+String(i).padStart(2,'0'));
const q=[...nm(T.quietX,'X',NC),...nm(T.quietY,'Y',NR)],z=[...nm(T.noisyX,'X',NC),...nm(T.noisyY,'Y',NR)];
return[q.length+z.length>0,[q.length?`Strips not firing: ${q.join(', ')} (under a quarter of the median strip's ${T.median} hits)`:'',z.length?`Noisy strips: ${z.join(', ')} (over four times the median)`:''].filter(x=>x).join('; '),
!T.windows?`Strips: first check after ${T.window} hits in run mode (${T.count} so far)`:T.judged?`All ${NC+NR} strips firing (median ${T.median} hits a strip in the last ${T.window})`:'Strips: too few hits a strip to judge in the last check']}
function kv(o){return Object.entries(o).map(([k,v])=>`<span>${k} <b>${v}</b></span>`).join('')}
function render(){const s=S;if(!s)return;$('#uid').textContent=s.unit;document.title='Muon Panel '+s.unit;
const L=LIGHT[s.light]||LIGHT.off;let lab=L[1];if(s.mode=='fill')lab={below:'Fill: add gas','in band':'Fill: in the target band',above:'Fill: a little high',over:'Fill: too high, let go','no reading':'Fill: no reading'}[s.fill.zone]||'Fill';
$('#light').innerHTML=`<span class="dot${s.blink?' blink':''}" style="background:var(${L[0]})"></span><b>${lab}</b>`;
$('#mode').textContent=`${s.mode}: ${s.reason}`;$('#hvs').textContent=`HV ${s.hv.hv} V (target ${s.hv.target<0?'-':s.hv.target} V, ${s.hv.state})`;
$('#links').textContent=`${s.link?'RP2040 ok':'RP2040 NOT ANSWERING'} · ${s.net.state}${s.net.ssid?' '+s.net.ssid:''} · clock ${s.chain.on?'chain':s.sync.source}${s.chain.on?(s.chain.clk?'':' (not synced)'):(s.sync.pairs?'':' (not synced)')}${s.chain.on?` · chain: panel ${s.chain.pos+1} of ${s.chain.panels}`:''}`;
$('#fillc').hidden=s.mode!='fill';const g=s.gas;
if(s.mode=='fill')$('#fill').innerHTML=g.leadPa==null?'<b>No pressure reading.</b> Stop and check the sensors.':`Lead over the room <b>${f1(g.leadPa/100)} mbar</b> (${(g.leadPa/6895).toFixed(2)} psi), ${s.fill.rows} rows lit. ${s.fill.zone=='in band'?`In the band for <b>${s.fill.inBandS} s</b> of 60.`:''}`;
$('#hv').innerHTML=kv({state:s.hv.state,set:s.hv.set+' V',measured:s.hv.hv+' V',current:f1(s.hv.i/1000)+' uA',duty:f1(s.hv.duty/1e4)+' %',threshold:s.hv.vth+' mV','12 V rail':(s.hv.v12/1000).toFixed(1)+' V'+(s.hv.pg?'':' (low)'),input:input(s.hv.vin,s.hv.iin),'5.2 V rail':volts(s.hv.v5,s.hv.v5Low),sparks:s.hv.sparks+' /min'})+(s.fault.code?`<div style="margin-top:6px"><span class="dot" style="background:var(--crit)"></span><b>Fault ${s.fault.code}</b> ${s.fault.text}${s.fault.latched?' (latched: clear it below)':s.fault.retryS>=0?` · retry in ${s.fault.retryS} s`:''}</div>`:'');
$('#gas').innerHTML=kv({gap:g.gapOk?f1(g.gapPa/100)+' hPa, '+g.gapC.toFixed(1)+' °C':'no sensor',room:g.roomOk?f1(g.roomPa/100)+' hPa, '+g.roomC.toFixed(1)+' °C'+(g.rh==null?'':', '+f1(g.rh)+' %RH'):'no sensor',lead:g.leadPa==null?'-':f1(g.leadPa/100)+' mbar ('+(g.leadPa/6895).toFixed(2)+' psi)','density vs last scan':g.densityRel==null?'-':((g.densityRel-1)*100).toFixed(2)+' %'});
$('#gasnote').textContent=g.leakPaDay==null?'Leak rate: needs 12 h of readings since the last fill.':`Leak rate ${f1(-g.leakPaDay/100)} mbar/day at 20 °C`+(g.leadDays!=null?`; at that rate the lead lasts ~${Math.round(g.leadDays)} more days.`:'.');
const h=s.health,items=[[h.kneeDrift,`Knee up ${h.kneeDriftV} V since the fill: top up (amber above 300 V)`,`Knee ${h.kneeDriftV>=0?'up':'down'} ${Math.abs(h.kneeDriftV)} V since the fill`],
[h.rateDrop,`Rate ${f1(h.rate6h)} Hz, usual ${f1(h.rateRef)} Hz (amber below -10 %)`,h.rate6h==null?'Rate: learning the usual rate (6 h)':`Rate ${f1(h.rate6h)} Hz over 6 h, usual ${f1(h.rateRef)} Hz`],
[h.leadLost,`Gap below room pressure for ${(h.leadLostS/3600).toFixed(1)} h: refill`,h.leadLostS>0?`Gap below room pressure for ${(h.leadLostS/3600).toFixed(1)} h (amber after 24 h)`:'Gap above room pressure'],
[h.scanFailed,'Last scan found no plateau','Last scan found the plateau'],
[s.hv.vin!=null&&s.hv.vin<s.hv.vinLow,`Input ${volts(s.hv.vin)}: the cable to this unit loses too much. Use a shorter or heavier one, or a shorter chain`,s.hv.vin==null?'Input: not measured':`Input ${input(s.hv.vin,s.hv.iin)}, ${f1(s.hv.vin*s.hv.iin/1e6)} W`],
[s.hv.iin!=null&&s.hv.iin>s.hv.iinHigh,`Input ${(s.hv.iin/1000).toFixed(2)} A: near a 3 A charger's limit. Use a stronger charger or fewer units on it`,'Input current within a 3 A charger'],
[s.hv.v5!=null&&s.hv.v5<s.hv.v5Low,`5.2 V rail at ${volts(s.hv.v5)}: the boost is at its limit`,`5.2 V rail ${volts(s.hv.v5)}`],
restarts(s),stripCheck(s.strips)];
$('#health').innerHTML=items.map(([bad,t,ok])=>`<div><span class="dot" style="background:var(${bad?'--warn':'--good'})"></span>${bad?'<b>Amber: '+t+'</b>':ok}</div>`).join('')+`<div class="mut">Fills: ${s.persist.fills}. Last scan ${(s.persist.scanAgeS/86400).toFixed(1)} days ago; next weekly scan in ${Math.max(0,7-s.persist.scanAgeS/86400).toFixed(1)} days.</div>`;
const sc=s.scan;$('#scaninfo').textContent=s.mode=='scan'?`Scanning: ${sc.target} V, ${sc.phase}, ${sc.points} points so far (${sc.counts} hits at this step)`:s.persist.scanOk?`Knee ${s.persist.knee} V, plateau ${f1(s.persist.plateau)} Hz, working point ${s.persist.work} V at the scan's density (now ${s.hv.target} V)`:'No good scan yet';
$('#utab').innerHTML='<tr><th>unit</th><th>state</th><th>HV</th><th>rate</th><th>coinc. / s</th><th>our hits matched</th><th>clock</th><th>input</th><th>last heard</th><th>lost pkts</th></tr>'+
`<tr><td>${s.unit} (this)</td><td>${s.mode}</td><td>${s.hv.hv} V</td><td>${f1(s.rates.r10)} Hz</td><td>${f1(s.rates.c10)}</td><td>${s.dt.matched}</td><td>${s.chain.on?'chain':s.sync.source}</td><td>${input(s.hv.vin,s.hv.iin)}</td><td>-</td><td>-</td></tr>`+
s.units.map(u=>`<tr><td><a href="http://${u.ip}/">${u.id}</a></td><td>${u.mode}</td><td>${u.hv} V</td><td>${f1(u.rate)} Hz</td><td>${f1(u.crate)}</td><td>${u.coinc}</td><td>${u.chain?'chain':u.synced?'wifi':'not synced'}</td><td>${input(u.vin,u.iin)}</td><td>${f1(u.age)} s ago</td><td>${u.lost}</td></tr>`).join('');
bars($('#dt'),s.dt.bins,s.dt.binUs,s.dt.winUs);
if(document.activeElement.tagName!='INPUT'){for(const r of document.querySelectorAll('[name=led]'))r.checked=r.value==s.settings.led;$('#xy').checked=s.settings.xy;$('#vth').value=s.settings.vth;$('#hvcal').value=s.settings.hvcal;$('#ssid').value=s.settings.ssid}
$('#nc').textContent=`nc ${s.host}.local 2323   (or nc ${s.net.ip} 2323)`;
$('#log').innerHTML=s.log.slice().reverse().map(l=>`<div><span class="mut">${fmtUp(l[1])}</span> ${esc(l[2])}</div>`).join('');
$('#diag').textContent=`lines ok ${s.lines.ok}, bad ${s.lines.bad}, sent ${s.lines.sent} · RP2040 ${s.rp.ver||'?'} (${s.rp.reset||'?'}) · ESP-NOW tx ${s.net.tx} rx ${s.net.rx} drop ${s.net.rxDrop} · fit ${s.sync.pairs} pairs, ${f1(s.sync.ppm)} ppm, ${f1(s.sync.rmsUs)} us rms · chain tx ${s.chain.tx} rx ${s.chain.rx} bad ${s.chain.bad} dup ${s.chain.dup} · up ${fmtUp(s.uptime)}`}
const esc=t=>String(t).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const fmtUp=s=>s>=86400?(s/86400).toFixed(1)+' d':s>=3600?(s/3600).toFixed(1)+' h':Math.round(s/60)+' min';
function drawScan(){if(!scanD)return;const p=scanD.points,m=[];if(scanD.knee)m.push({x:scanD.knee,t:'knee'});if(scanD.work)m.push({x:scanD.work,t:'working point'});
chart($('#scan'),[{p:p.map(q=>[q[0],q[1]]),c:css('--c1'),dots:1}],{y0:0,marks:m,u:' Hz',xf:v=>(v/1000).toFixed(1)+' kV'});
$('#scantab').innerHTML='<tr><th>HV (V)</th><th>rate (Hz)</th><th>seconds</th></tr>'+p.map(q=>`<tr><td>${q[0]}</td><td>${q[1].toFixed(2)}</td><td>${q[2]}</td></tr>`).join('')}
function drawHist(){if(!histD)return;const rows=histD.trim().split('\n').slice(1).filter(l=>l&&l[0]!='#').map(l=>l.split(',').map(Number)),now=S?S.uptime/60:0,x=r=>(r[0]-now)/1440;
const nz=v=>v?v:null,df=v=>v.toFixed(1)+' d';
chart($('#hrate'),[{p:rows.map(r=>[x(r),r[1]/100]),c:css('--c1')}],{y0:0,xf:df,u:' Hz'});
chart($('#hpres'),[{p:rows.map(r=>[x(r),nz(r[3])&&r[3]/100]),c:css('--c1'),lab:'gap',name:'gap'},{p:rows.map(r=>[x(r),nz(r[5])&&r[5]/100]),c:css('--c2'),lab:'room',name:'room'}],{xf:df,u:' hPa',R:34});
chart($('#hlead'),[{p:rows.map(r=>[x(r),r[3]&&r[5]?(r[3]-r[5])/100:null]),c:css('--c1')}],{y0:0,xf:df,u:' mbar'})}
async function pollStatus(){try{S=await get('/api/status');render();const t=Date.now();
if(t-lastScan>(S.mode=='scan'?5000:60000)){lastScan=t;scanD=await get('/api/scan');drawScan()}
if(t-lastHist>300000){lastHist=t;histD=await get('/api/history');drawHist()}
if(t-lastMap>10000){lastMap=t;const d=await get('/api/map');allMap=new Float32Array(d.cells.flat());allX=d.x;allY=d.y}}catch(e){$('#links').textContent='unit not answering'}setTimeout(pollStatus,2000)}
for(const b of document.querySelectorAll('.tabs button'))b.onclick=()=>{mapMode=b.dataset.m;for(const o of document.querySelectorAll('.tabs button'))o.setAttribute('aria-pressed',o==b);drawMap()};
for(const b of document.querySelectorAll('[data-do]'))b.onclick=async()=>{if(b.dataset.ask&&!confirm(b.dataset.ask))return;await post('/api/do',{what:b.dataset.do});if(b.dataset.do=='resetmap'){for(const k in live)live[k].fill(0);coincM.fill(0);lastMap=0}};
for(const r of document.querySelectorAll('[name=led]'))r.onchange=()=>post('/api/set',{led:r.value});
$('#xy').onchange=()=>post('/api/set',{xy:$('#xy').checked?1:0});
$('#apply').onclick=()=>post('/api/set',{vth:$('#vth').value});
$('#applycal').onclick=async()=>{if(!await post('/api/set',{hvcal:$('#hvcal').value}))alert('HV calibration must be 0.90-1.10')};
$('#wifi').onclick=async()=>{if(confirm('Save the network and restart?'))await post('/api/set',{ssid:$('#ssid').value,pass:$('#pass').value})};
setInterval(()=>{decay();drawMap();tiles()},250);addEventListener('resize',()=>{drawScan();drawHist()});pollLive();pollStatus();
</script></body></html>
)PAGE";
