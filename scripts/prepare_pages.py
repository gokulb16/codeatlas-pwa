import base64, hashlib, pathlib, shutil
root=pathlib.Path(__file__).resolve().parents[1]
app=root/"app"; dist=root/"dist"
if dist.exists():shutil.rmtree(dist)
shutil.copytree(app,dist,ignore=shutil.ignore_patterns("*.b64"))
for name in ("icon-180.png","icon-192.png","icon-512.png"):
    p=dist/name
    if not p.exists():p.write_bytes(base64.b64decode((app/(name+".b64")).read_text()))
sw=dist/"sw.js"
digest=hashlib.sha256()
for p in sorted(dist.iterdir()):
    if p.is_file() and p.name not in ("sw.js","catalog-snapshot.json"):digest.update(p.read_bytes())
digest.update(sw.read_bytes())
sw.write_text(sw.read_text().replace("__BUILD_ID__",digest.hexdigest()[:16]))
(dist/".nojekyll").touch()
