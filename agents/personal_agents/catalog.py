"""Local-only catalog. Roots are configured on the host, not through the web UI."""
import hashlib, os
from pathlib import Path
SUPPORTED={'.shp','.geojson','.json','.gpkg','.tif','.tiff'}
def approved(path, roots):
    p=Path(path).resolve(strict=True)
    if not p.is_file() or p.suffix.lower() not in SUPPORTED: raise ValueError("Unsupported dataset file")
    if not any(p.is_relative_to(Path(r).resolve(strict=True)) for r in roots): raise ValueError("Dataset is outside authorized roots")
    return p
def candidates(roots,limit=500):
    files=[]
    for root in roots:
        root=Path(root).resolve(strict=True)
        if not root.is_dir(): raise ValueError("Catalog root must be a directory")
        for base,dirs,names in os.walk(root, followlinks=False):
            dirs[:]=sorted(d for d in dirs if not Path(base,d).is_symlink())
            for name in sorted(names):
                p=Path(base,name)
                if p.suffix.lower() in SUPPORTED and not p.is_symlink():
                    files.append(str(approved(p,roots)))
                    if len(files)>limit: raise ValueError(f"Catalog exceeds {limit} datasets; authorize a narrower folder")
    return sorted(set(files))
def fingerprint(path):
    p=Path(path)
    files=[p]
    if p.suffix.lower()=='.shp':
        files += [p.with_suffix(ext) for ext in ('.shx','.dbf','.prj','.cpg','.qpj') if p.with_suffix(ext).exists()]
    if p.suffix.lower()=='.gpkg':
        files += [Path(str(p)+ext) for ext in ('-wal','-shm') if Path(str(p)+ext).exists()]
    h=hashlib.sha256()
    for f in sorted(files):
        st=f.stat(); h.update(f.name.encode());h.update(f"{st.st_size}:{st.st_mtime_ns}".encode())
        if st.st_size<=64*1024*1024:
            with f.open('rb') as fp:
                for block in iter(lambda:fp.read(1024*1024),b''): h.update(block)
    return h.hexdigest()
def dataset_id(path, layer=""):
    return hashlib.sha256((str(path)+"\0"+layer).encode()).hexdigest()[:24]
