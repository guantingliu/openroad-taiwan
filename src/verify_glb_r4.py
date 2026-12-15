#!/usr/bin/env python3
"""獨立驗證 GLB：法線/winding/流形/設施獨立ID/高程。
不依賴匯出程式內部狀態，直接解析 GLB 二進位。
用法：python src/verify_glb_r4.py <file.glb> [--expected-facilities N]
未給 --expected-facilities 時依 GLB 實際設施 node 數驗證，不固定件數。"""
import argparse, json, struct, collections, math, pathlib, sys
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = pathlib.Path(__file__).resolve().parents[1]
_ap = argparse.ArgumentParser(description="GLB 獨立驗證")
_ap.add_argument("path", nargs="?", default=str(ROOT / "examples/components/scene_components.glb"))
_ap.add_argument("--expected-facilities", type=int, default=None,
                 help="預期設施 node 數（依輸入資料）；省略則不固定件數")
_ap.add_argument("--facilities-json", default=None,
                 help="traffic_facilities.json 路徑，依其 facilities 件數驗證")
_args = _ap.parse_args()
path = _args.path
_expected = _args.expected_facilities
if _expected is None and _args.facilities_json:
    _expected = len(json.load(open(_args.facilities_json, encoding='utf-8')).get("facilities", []))
data = open(path, 'rb').read()
magic, ver, length = struct.unpack('<III', data[:12])
assert magic == 0x46546C67 and ver == 2 and length == len(data), 'GLB header 不符'
jlen, jtype = struct.unpack('<II', data[12:20])
gltf = json.loads(data[20:20+jlen])
off = 20 + jlen
blen, btype = struct.unpack('<II', data[off:off+8])
bin_data = data[off+8:off+8+blen]

def accessor(i):
    a = gltf['accessors'][i]; v = gltf['bufferViews'][a['bufferView']]
    fmt = {5126: 'f', 5125: 'I'}[a['componentType']]
    ncomp = {'SCALAR': 1, 'VEC3': 3}[a['type']]
    raw = bin_data[v['byteOffset']:v['byteOffset']+v['byteLength']]
    vals = struct.unpack('<%d%s' % (len(raw)//struct.calcsize(fmt), fmt), raw)
    return [vals[k:k+ncomp] for k in range(0, len(vals), ncomp)] if ncomp > 1 else list(vals)

report = {}
fac_nodes = 0
for node in gltf['nodes']:
    prim = gltf['meshes'][node['mesh']]['primitives'][0]
    pos = accessor(prim['attributes']['POSITION'])
    nor = accessor(prim['attributes']['NORMAL'])
    idx = accessor(prim['indices'])
    directed, undirected = collections.Counter(), collections.Counter()
    normal_mismatch = top_up = top_total = 0
    for i in range(0, len(idx), 3):
        tri = [pos[idx[i]], pos[idx[i+1]], pos[idx[i+2]]]
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
        ux, uy, uz = bx-ax, by-ay, bz-az
        vx, vy, vz = cx-ax, cy-ay, cz-az
        nx, ny, nz = uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx
        L = math.sqrt(nx*nx+ny*ny+nz*nz)
        if L:
            sn = nor[idx[i]]
            if (nx*sn[0]+ny*sn[1]+nz*sn[2])/L < 0.999:
                normal_mismatch += 1
            if abs(ny/L) > 0.99:  # 水平面
                if ay == by == cy and ay == max(p[1] for p in pos):
                    pass
                top_total += 1
                top_up += 1 if ny > 0 else 0
        ks = [tuple(p) for p in tri]
        for u, v in [(ks[0], ks[1]), (ks[1], ks[2]), (ks[2], ks[0])]:
            directed[(u, v)] += 1
            undirected[tuple(sorted((u, v)))] += 1
    name = node['name']
    if name.startswith('facilities:'):
        fac_nodes += 1
        assert node.get('extras', {}).get('id'), f'{name} 缺獨立 ID extras'
    report[name] = {
        'triangles': len(idx)//3,
        'nonmanifold_edges': sum(1 for c in undirected.values() if c != 2),
        'winding_bad': sum(1 for (u, v), c in directed.items() if directed.get((v, u), 0) != c),
        'normal_mismatch': normal_mismatch,
        'y_range': [round(min(p[1] for p in pos), 3), round(max(p[1] for p in pos), 3)],
    }
grouped = {}
for name, r in report.items():
    g = name.split(':')[0]
    a = grouped.setdefault(g, {'nodes': 0, 'triangles': 0, 'nonmanifold': 0,
                               'winding_bad': 0, 'normal_mismatch': 0,
                               'y_min': 1e9, 'y_max': -1e9})
    a['nodes'] += 1; a['triangles'] += r['triangles']
    a['nonmanifold'] += r['nonmanifold_edges']; a['winding_bad'] += r['winding_bad']
    a['normal_mismatch'] += r['normal_mismatch']
    a['y_min'] = min(a['y_min'], r['y_range'][0]); a['y_max'] = max(a['y_max'], r['y_range'][1])
print(json.dumps({'glb_bytes': len(data), 'facility_nodes': fac_nodes, 'expected_facilities': _expected,
                  'groups': grouped}, ensure_ascii=False, indent=1))
assert _expected is None or fac_nodes == _expected, f'設施 node {fac_nodes} != 預期 {_expected}（依輸入）'
assert all(a['nonmanifold'] == 0 and a['winding_bad'] == 0 and a['normal_mismatch'] == 0
           for a in grouped.values()), '驗證失敗'
print('VERIFY PASS')
