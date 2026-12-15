#!/usr/bin/env python3
"""重新打包發布 ZIP：掃描私人/密鑰 → manifest.json → SHA256SUMS.txt → ZIP。
用法：python scripts/package.py [--out ../openroad-taiwan-github-prep.zip]
"""
import argparse, hashlib, json, pathlib, re, sys, zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "tw_phone": re.compile(r"(?<!\d)(?:09\d{2}[- ]?\d{3}[- ]?\d{3}|0[2-8]-\d{3,4}-\d{4})(?!\d)"),
    "secret_assign": re.compile(r"(?i)(api[_-]?key|client_secret|access_token|password)\s*[:=]\s*[\"'][^\"']+"),
    "bearer": re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{16,}"),
}

def collect():
    return sorted(p for p in ROOT.rglob("*") if p.is_file()
                  and "__pycache__" not in str(p) and ".pytest_cache" not in str(p)
                  and p not in (ROOT / "manifest.json", ROOT / "SHA256SUMS.txt"))

def main(argv=None):
    ap = argparse.ArgumentParser(description="打包發布 ZIP")
    ap.add_argument("--out", default=str(ROOT.parent / "openroad-taiwan-github-prep.zip"))
    a = ap.parse_args(argv)
    files = collect()
    hits = []
    for p in files:
        if p.suffix in {".py", ".md", ".html", ".js", ".json", ".txt", ".yml", ".svg"} \
                and p.name not in ("test_demo.py", "package.py"):
            t = p.read_text(encoding="utf-8", errors="ignore")
            for name, pat in PATTERNS.items():
                if pat.search(t):
                    hits.append((str(p.relative_to(ROOT)), name))
    if hits:
        print("SCAN FAIL", hits); return 1
    manifest = {"name": "openroad-taiwan", "version": "0.1.0-alpha",
                "status": "v0.1.0-alpha published at https://github.com/guantingliu/openroad-taiwan",
                "license": "Apache-2.0", "copyright": "Copyright 2026 guantingliu",
                "demo": "fully synthetic fictional roads", "files": []}
    for p in files:
        data = p.read_bytes()
        manifest["files"].append({"path": str(p.relative_to(ROOT)),
                                  "bytes": len(data),
                                  "sha256": hashlib.sha256(data).hexdigest()})
    manifest["file_count_excluding_manifest_and_sums"] = len(files)
    (ROOT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    sums = [f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT)}"
            for p in files + [ROOT / "manifest.json"]]
    (ROOT / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    out = pathlib.Path(a.out)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files + [ROOT / "manifest.json", ROOT / "SHA256SUMS.txt"]:
            z.write(p, p.relative_to(ROOT))
    data = out.read_bytes()
    print(json.dumps({"zip": str(out), "bytes": len(data),
                      "sha256": hashlib.sha256(data).hexdigest(),
                      "entries": len(files) + 2, "scan": "PASS"},
                     ensure_ascii=False))
    return 0

if __name__ == "__main__":
    sys.exit(main())
