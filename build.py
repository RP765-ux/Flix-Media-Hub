"""Build clean Windows releases from a verified runtime. Run under CPython 3.14."""
import argparse,hashlib,json,shutil,sys,zipfile
from pathlib import Path
from editions import ROOT, SAFE,FULL,brand,web_edition
from windows.compile import backend,desktop

DIST=ROOT/'dist'
def files(folder):
    return sorted(p for p in folder.rglob('*') if p.is_file() and '__pycache__' not in p.parts)

def build(runtime,name,out):
    folder=out/(name+'-Windows-x64')
    folder.mkdir(exist_ok=False,parents=True)
    hashes=json.loads((ROOT/'runtime-sha256.json').read_text('utf8'))
    with zipfile.ZipFile(runtime) as base:
        for path,sha in hashes.items():
            dst=folder/path
            assert dst.resolve().is_relative_to(folder.resolve()) and not path.startswith('data/')
            dst.parent.mkdir(exist_ok=True,parents=True)
            with base.open(path) as f,dst.open('xb') as g:shutil.copyfileobj(f,g,1024*1024)
            with dst.open('rb') as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=sha:raise ValueError('Wrong runtime asset '+path)
    for path in files(ROOT/'windows'):
        rel=path.relative_to(ROOT/'windows')
        if len(rel.parts)==1 and path.suffix not in {'.bat','.cmd'}:continue
        dst=folder/rel
        if path.suffix in {'.bat','.cmd'}:dst=dst.with_name(path.name.replace('SceneHub','Media'))
        dst.parent.mkdir(exist_ok=True,parents=True)
        if path.suffix in {'.bat','.cmd','.py','.qml'}:
            src=path.read_text('utf-8-sig')
            if path.name=='fullscreen_priority.py':
                src=src.replace('PortableMediaCenter.exe',name+'.exe')
            if path.suffix=='.qml' or path.suffix in {'.bat','.cmd'} or 'android_pc' in path.parts:
                src=brand(src,name)
            dst.write_text(src,'utf8',newline='\r\n' if path.suffix in {'.cmd','.bat'} else '\n')
        else:shutil.copyfile(path,dst)
    web=folder/'scenehub_backend/_internal/app/static'
    shutil.copytree(ROOT/'web',web,dirs_exist_ok=True)
    web_edition(web,name)
    host=folder/(name+'.exe')
    (folder/'PortableMediaCenter.exe').rename(host)
    desktop(host,name,ROOT/'art'/('kailash.png' if name==SAFE else 'everest.png'))
    backend(folder/'scenehub_backend/SceneHubBackend.exe',name==SAFE)
    print('Compiled',name,flush=True)
    return folder

def pack(folder):
    if (folder/'data').exists():raise ValueError('Only package a fresh build')
    with zipfile.ZipFile(folder.with_suffix('.zip'),'x',zipfile.ZIP_DEFLATED,compresslevel=3) as archive:
        for f in files(folder):archive.write(f,f.relative_to(folder.parent))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--runtime',type=Path,default=DIST/'Flix-Runtime-Windows-x64.zip')
    parser.add_argument('--out',type=Path,default=DIST)
    parser.add_argument('--edition',choices=[SAFE,FULL])
    parser.add_argument('--unpacked',action='store_true')
    args=parser.parse_args()
    if sys.version_info[:2]!=(3,14):sys.exit('Use Python 3.14')
    for name in [args.edition] if args.edition else [SAFE,FULL]:
        folder=build(args.runtime,name,args.out)
        if not args.unpacked:pack(folder)
