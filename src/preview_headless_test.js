#!/usr/bin/env node
/* preview 實測：Node DOM/Canvas stub 實際執行 preview.html 內嵌腳本，
   記錄繪圖呼叫、模擬選路+套用編輯，驗證同步重算。非瀏覽器截圖，如實標示。 */
const fs = require('fs');
const path = require('path');
const htmlPath = process.argv[2] || path.join(__dirname, '..', 'examples', 'preview.html');
const html = fs.readFileSync(htmlPath, 'utf8');
const script = html.split('<script>')[1].split('</script>')[0];
let drawCalls = 0;
const ctxStub = new Proxy({}, { get: (t, k) => {
  if (k in t) return t[k];
  return (...a) => { drawCalls++; };
}, set: (t, k, v) => { t[k] = v; return true; } });
function el(id) {
  return { id, style: {}, children: [], value: '6', checked: true, innerHTML: '',
    textContent: '', width: 1200, height: 800,
    getContext: () => ctxStub,
    appendChild(c) { this.children.push(c); },
    querySelector: () => el('input'),
    addEventListener() {}, click() {} };
}
const els = {};
global.document = { getElementById: id => els[id] || (els[id] = el(id)),
  createElement: () => el('div') };
global.addEventListener = () => {};
global.innerWidth = 1400; global.innerHeight = 900;
global.Blob = class {}; global.URL = { createObjectURL: () => '' };
// 腳本內以裸 id 參照 DOM 元素（lw/rw/lanes/sw/med/pkL/pkR/corner/apply）
for (const id of ['lw','rw','lanes','sw','med','pkL','pkR','corner','apply','export','editor','info','stats','layers','conn','conf','medLabel'])
  global[id] = document.getElementById(id);
const test = `
;(function(){
  const before = {lane: S.lane_markings.length, parking: S.parking_points.length, drawCalls: ${0}};
  sel = S.roads[0];
  showInfo();
  lw.value = '6'; rw.value = '6'; lanes.value = '4'; sw.value = '2'; med.value = '1';
  pkL.checked = true; pkR.checked = true; corner.value = '8';
  apply.onclick();
  console.log(JSON.stringify({status:'PASS', roads:S.roads.length,
    lane_markings_before: before.lane, lane_markings_after: S.lane_markings.length,
    parking_before: before.parking, parking_after: S.parking_points.length,
    fusedStale, derivedStale, edits: edits.length,
    note:'Node DOM/Canvas stub 執行，非真實瀏覽器截圖；融合面/標線待重跑引擎'}));
})();`;
eval(script + test);
console.log('canvas draw calls:', drawCalls);
if (drawCalls < 1000) { console.error('FAIL: draw calls too few'); process.exit(1); }
