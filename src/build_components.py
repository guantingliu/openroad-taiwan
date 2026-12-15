#!/usr/bin/env python3
"""交通設施組件總覽：逐項查看標線/標誌/號誌/行人安全設施。
程式繪製 2D 圖例（非官方圖檔）、參數可調即時重繪、法規條文與實作狀態。
用法：python src/build_components.py --db data/regulation_db.json --out examples/components.html"""
import argparse, json, pathlib
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = pathlib.Path(__file__).resolve().parents[1]
_ap = argparse.ArgumentParser(description="建立組件總覽頁")
_ap.add_argument("--db", default=str(ROOT / "data/regulation_db.json"))
_ap.add_argument("--out", default=str(ROOT / "examples/components.html"))
_args = _ap.parse_args()
db = json.load(open(_args.db, encoding='utf-8'))
html = r"""<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="utf-8">
<title>OpenRoad Taiwan 交通設施組件總覽</title>
<style>body{margin:0;font-family:sans-serif;background:#f4f1ea}
header{padding:14px 20px;background:#234;color:#fff}header h2{margin:0 0 4px}
.bar{padding:10px 20px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}
button{padding:6px 14px;border:1px solid #888;border-radius:16px;background:#fff;cursor:pointer}
button.on{background:#234;color:#fff}input[type=search]{padding:6px;width:220px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:12px;padding:0 20px 30px}
.card{background:#fff;border:1px solid #ccc;border-radius:8px;padding:10px}
.card canvas{width:100%;height:130px;background:#555;border-radius:4px}
.card h4{margin:6px 0 2px;font-size:15px}.meta{font-size:12px;color:#444;line-height:1.5}
.badge{display:inline-block;padding:1px 8px;border-radius:8px;font-size:11px;color:#fff}
.done{background:#2a7}.todo{background:#999}.data{background:#c73}
label{font-size:12px}input[type=range]{width:110px;vertical-align:middle}</style></head>
<body><header><h2>OpenRoad Taiwan 交通設施組件總覽</h2>
<div id="sub"></div></header>
<div class="bar" id="filters"></div>
<div class="bar"><input type="search" id="q" placeholder="搜尋名稱/代號/條文">
<label>圖例尺寸 <input type="range" id="size" min="50" max="150" value="100"></label>
<label>線寬/間隔 <input type="range" id="lw" min="50" max="200" value="100"></label>
<span id="count"></span></div>
<div id="grid"></div>
<script>
const DB=__DB__;
const cats={all:'全部',marking:'標線',sign:'標誌',signal:'號誌',facility:'行人安全設施'};
let cur='all';
document.getElementById('sub').textContent=
 `法規基準：${DB.meta.regulation_baseline.law}（${DB.meta.regulation_baseline.latest_amendment}）｜共 ${DB.meta.summary.total} 項｜圖例為程式參數化繪製，非官方圖檔｜下游 3D 整合 可直接引用組件庫`;
Object.entries(cats).forEach(([k,label])=>{const b=document.createElement('button');
 b.textContent=label+(k==='all'?'':` (${DB.meta.summary.by_category[k]||0})`);
 if(k==='all')b.className='on';
 b.onclick=()=>{cur=k;document.querySelectorAll('#filters button').forEach(x=>x.className='');
  b.className='on';render()};document.getElementById('filters').appendChild(b)});
function badge(s){return s.startsWith('部分')?'<span class="badge done">'+s+'</span>'
 :s==='待圖資'?'<span class="badge data">待圖資</span>':'<span class="badge todo">待實作</span>'}
function draw(cv,it,S,L){const c=cv.getContext('2d');cv.width=cv.clientWidth*2;cv.height=260;
 const W=cv.width,H=cv.height;c.fillStyle='#555';c.fillRect(0,0,W,H);
 const cx=W/2,cy=H/2,u=S/100,lw=L/100,n=it.name_zh,id=it.component_id;
 c.lineWidth=4*u;
 const line=(x1,y1,x2,y2,col,w,dash)=>{c.beginPath();c.setLineDash(dash||[]);
  c.strokeStyle=col;c.lineWidth=(w||6)*u*2;c.moveTo(x1,y1);c.lineTo(x2,y2);c.stroke();c.setLineDash([])};
 const rect=(x,y,w,h,col)=>{c.fillStyle=col;c.fillRect(x,y,w,h)};
 const text=(t,x,y,col,px)=>{c.fillStyle=col;c.font=`bold ${(px||44)*u}px sans-serif`;
  c.textAlign='center';c.textBaseline='middle';c.fillText(t,x,y)};
 if(it.category==='marking'){
  const yellow=/黃|分向|禁止超車|禁行機車|速度/.test(n),red=/紅|臨時停車/.test(n);
  const col=red?'#e33':yellow?'#ffd400':'#fff';
  if(/枕木/.test(n)){for(let x=cx-150*u;x<cx+150*u;x+=55*lw*u)rect(x,cy-60*u,26*lw*u,120*u,'#fff')}
  else if(/斑馬/.test(n)){line(cx-160*u,cy-55*u,cx+160*u,cy-55*u,'#fff',5);
   line(cx-160*u,cy+55*u,cx+160*u,cy+55*u,'#fff',5);
   c.save();c.beginPath();c.rect(cx-160*u,cy-55*u,320*u,110*u);c.clip();
   for(let x=cx-260*u;x<cx+260*u;x+=44*lw*u)line(x,cy+80*u,x+110*u,cy-80*u,'#fff',16*lw);c.restore()}
  else if(/槽化|網狀/.test(n)){c.beginPath();c.moveTo(cx-170*u,cy+70*u);
   c.lineTo(cx+170*u,cy+70*u);c.lineTo(cx+60*u,cy-70*u);c.lineTo(cx-60*u,cy-70*u);c.closePath();
   c.strokeStyle=col;c.lineWidth=7*u;c.stroke();c.save();c.clip();
   for(let x=cx-320*u;x<cx+320*u;x+=36*lw*u)line(x,cy+90*u,x+140*u,cy-90*u,col,13*lw);c.restore()}
  else if(/指向|縮減標線/.test(n)){c.fillStyle='#fff';c.beginPath();
   c.moveTo(cx-14*u,cy+80*u);c.lineTo(cx+14*u,cy+80*u);c.lineTo(cx+14*u,cy-10*u);
   c.lineTo(cx+52*u,cy-10*u);c.lineTo(cx,cy-85*u);c.lineTo(cx-52*u,cy-10*u);
   c.lineTo(cx-14*u,cy-10*u);c.closePath();c.fill()}
  else if(/停放線|停車格/.test(n)){c.strokeStyle='#fff';c.lineWidth=6*u;
   [-150,-50,50].forEach(dx=>c.strokeRect(cx+dx*u,cy-70*u,90*u,140*u))}
  else if(/停等區|待轉區/.test(n)){c.strokeStyle='#fff';c.lineWidth=7*u;
   c.strokeRect(cx-150*u,cy-55*u,300*u,110*u);text(n.includes('待轉')?'待轉區':'停等區',cx,cy,'#fff',40)}
  else if(/專用車道標線/.test(n)){c.strokeStyle='#fff';c.lineWidth=7*u;c.beginPath();
   c.moveTo(cx,cy-85*u);c.lineTo(cx+45*u,cy);c.lineTo(cx,cy+85*u);c.lineTo(cx-45*u,cy);
   c.closePath();c.stroke();text('專用',cx,cy+105*u,'#fff',30)}
  else if(/標字|「/.test(n)){const t=(n.match(/「(.+?)」/)||[])[1]||n.slice(0,4);
   text(t,cx,cy,col,t.length>3?52:76)}
  else if(/減速/.test(n)){for(let i=0;i<6;i++)rect(cx-160*u,cy-70*u+i*26*lw*u,320*u,9*lw*u,'#fff')}
  else if(/讓路/.test(n)){c.strokeStyle='#fff';c.lineWidth=8*u;c.beginPath();
   c.moveTo(cx-70*u,cy-50*u);c.lineTo(cx+70*u,cy-50*u);c.lineTo(cx,cy+70*u);c.closePath();c.stroke()}
  else{const dbl=/雙|分向限制/.test(n),dash=/虛|分向線|車道線|導引|穿越虛|界線/.test(n)&&!/實/.test(n);
   const offs=dbl?[-22,22]:[0];
   offs.forEach(o=>line(cx-180*u,cy+o*u,cx+180*u,cy+o*u,col,9*lw,
    dash?[52*lw*u,40*lw*u]:null))}
 }else if(it.category==='sign'){
  const sub=it.subcategory;
  if(sub==='警告標誌'){c.beginPath();c.moveTo(cx,cy-95*u);c.lineTo(cx+95*u,cy+75*u);
   c.lineTo(cx-95*u,cy+75*u);c.closePath();c.fillStyle='#fff';c.fill();
   c.strokeStyle='#e33';c.lineWidth=16*u;c.stroke();text('!',cx,cy+18*u,'#000',84)}
  else if(/停車再開/.test(n)){c.beginPath();for(let i=0;i<8;i++){const a=Math.PI/8+i*Math.PI/4;
   const x=cx+92*u*Math.cos(a),y=cy+92*u*Math.sin(a);i?c.lineTo(x,y):c.moveTo(x,y)}
   c.closePath();c.fillStyle='#e33';c.fill();text('停',cx,cy,'#fff',72)}
  else if(/讓路/.test(n)){c.beginPath();c.moveTo(cx-95*u,cy-70*u);c.lineTo(cx+95*u,cy-70*u);
   c.lineTo(cx,cy+90*u);c.closePath();c.fillStyle='#fff';c.fill();
   c.strokeStyle='#e33';c.lineWidth=15*u;c.stroke();text('讓',cx,cy-22*u,'#000',56)}
  else if(sub==='禁制標誌'){const comply=/遵/.test(id);
   c.beginPath();c.arc(cx,cy,88*u,0,7);c.fillStyle=comply?'#2456c8':'#fff';c.fill();
   if(!comply){c.strokeStyle='#e33';c.lineWidth=17*u;c.stroke();
    line(cx-60*u,cy-60*u,cx+60*u,cy+60*u,'#e33',13)}
   text(n.replace(/（.*）/,'').slice(0,4),cx,cy,comply?'#fff':'#000',40)}
  else if(sub==='指示標誌'){rect(cx-150*u,cy-62*u,300*u,124*u,
    /觀光|遊憩|自行車路線/.test(n)?'#7a4a21':'#176b3a');
   c.strokeStyle='#fff';c.lineWidth=5*u;c.strokeRect(cx-150*u,cy-62*u,300*u,124*u);
   text(n.replace(/（.*）/,'').slice(0,6),cx,cy-12*u,'#fff',40);
   text('→',cx,cy+38*u,'#fff',44)}
  else{rect(cx-130*u,cy-70*u,260*u,140*u,/施工|拒馬|錐/.test(n)?'#e8760a':'#f2c400');
   text(n.replace(/（.*）/,'').slice(0,5),cx,cy,'#000',42)}
 }else if(it.category==='signal'){
  const ped=/行人專用/.test(n),lane=/車道管制/.test(n);
  rect(cx-52*u,cy-112*u,104*u,(ped||lane?168:224)*u,'#14532d');
  const cols=ped?['#e33','#2c4']:lane?['#e33','#fc0','#2c4']:['#e33','#fc0','#2c4'];
  cols.forEach((col,i)=>{c.beginPath();
   c.arc(cx,cy-62*u+i*62*u,25*u,0,7);c.fillStyle=col;c.fill()});
  if(ped)text('行人',cx,cy+92*u,'#fff',34);
  line(cx,cy+112*u,cx,cy+128*u,'#ddd',10);
 }else{ // facility top view
  if(/防撞柱/.test(n)){[-90,0,90].forEach(dx=>{c.beginPath();c.arc(cx+dx*u,cy,30*u,0,7);
   c.fillStyle='#e33';c.fill();c.strokeStyle='#fff';c.lineWidth=6*u;c.stroke()})}
  else if(/庇護島|交通島|槽化島/.test(n)){rect(cx-160*u,cy-45*u,320*u,90*u,'#2a7');
   rect(cx-34*u,cy-45*u,68*u,90*u,'#ddd');text('切口',cx,cy,'#333',30)}
  else if(/外推|人行道/.test(n)){rect(cx-180*u,cy+10*u,360*u,80*u,'#cbb');
   rect(cx-90*u,cy-55*u,180*u,65*u,'#fa0');text('外推',cx,cy-22*u,'#000',36)}
  else if(/抬升/.test(n)){for(let x=cx-150*u;x<cx+150*u;x+=55*lw*u)
   rect(x,cy-55*u,26*lw*u,110*u,'#e8e');line(cx-180*u,cy+75*u,cx+180*u,cy+75*u,'#fff',6)}
  else if(/坡道/.test(n)){c.fillStyle='#09c';c.beginPath();c.moveTo(cx-110*u,cy+70*u);
   c.lineTo(cx+110*u,cy+70*u);c.lineTo(cx+110*u,cy-50*u);c.closePath();c.fill();
   text('1:12',cx,cy+28*u,'#fff',38)}
  else if(/防護欄/.test(n)){line(cx-180*u,cy-25*u,cx+180*u,cy-25*u,'#9cf',9);
   line(cx-180*u,cy+25*u,cx+180*u,cy+25*u,'#9cf',9);
   [-150,-50,50,150].forEach(dx=>line(cx+dx*u,cy-45*u,cx+dx*u,cy+45*u,'#9cf',8))}
  else{rect(cx-150*u,cy-60*u,300*u,120*u,'#8a7');text(n.slice(0,6),cx,cy,'#fff',40)}
 }
}
function render(){const q=document.getElementById('q').value.trim();
 const S=+document.getElementById('size').value,L=+document.getElementById('lw').value;
 const list=DB.items.filter(it=>(cur==='all'||it.category===cur)&&
  (!q||(it.name_zh+it.component_id+it.regulation.article).includes(q)));
 document.getElementById('count').textContent=`顯示 ${list.length} 項`;
 const g=document.getElementById('grid');g.innerHTML='';
 list.forEach(it=>{const d=document.createElement('div');d.className='card';
  const std=Object.entries(it.standard||{}).map(([k,v])=>`${k}：${typeof v==='object'?JSON.stringify(v):v}`).join('；');
  d.innerHTML=`<canvas></canvas><h4>${it.name_zh}</h4>
   <div class="meta">${badge(it.implementation_status)} ${it.component_id}｜${it.subcategory}<br>
   法規：${it.regulation.law} ${it.regulation.article}（${it.regulation.version}）<br>
   標準：${std}<br>NPC：${it.traffic_behavior.npc_rule}<br>
   2D：${it.generation_2d}｜3D：${it.generation_3d}</div>`;
  g.appendChild(d);draw(d.querySelector('canvas'),it,S,L)})}
['q','size','lw'].forEach(id=>document.getElementById(id).addEventListener('input',render));
render();
</script></body></html>
"""
pathlib.Path(_args.out).parent.mkdir(parents=True, exist_ok=True)
pathlib.Path(_args.out).write_text(html.replace('__DB__', json.dumps(db, ensure_ascii=False)), encoding='utf-8')
print(_args.out, len(db['items']), 'items')
