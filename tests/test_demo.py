import json, re, subprocess, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]

def test_synthetic_demo(tmp_path):
    out = tmp_path / 'scene.json'
    subprocess.run([sys.executable, str(ROOT / 'src/road_engine.py'),
                    '--input', str(ROOT / 'examples/demo-overpass.json'),
                    '--center', '23.5000,121.0000',
                    '--overrides', str(ROOT / 'examples/overrides.json'),
                    '--out', str(out)], check=True, cwd=ROOT / 'examples')
    d = json.loads(out.read_text(encoding='utf-8'))
    assert len(d['roads']) == 2 and len(d['intersections']) == 1

def test_no_secrets_or_private_info():
    patterns = [
        re.compile(r'(?i)(api[_-]?key|client_secret|access_token|password)\s*[:=]\s*["\'][^"\']+'),
        re.compile(r'(?i)bearer\s+[A-Za-z0-9._-]{16,}'),
        re.compile(r'[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9.-]+\.[A-Za-z]{2,}'),
    ]
    for p in ROOT.rglob('*'):
        if (p.is_file() and p.suffix in {'.py', '.md', '.json', '.html', '.txt', '.yml'}
                and 'test_demo' not in p.name and '__pycache__' not in str(p)):
            t = p.read_text(encoding='utf-8', errors='ignore')
            assert not any(pat.search(t) for pat in patterns), p
