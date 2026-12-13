"""Local desktop gallery and cut plans, independent of the web server port."""
import json,sys,sqlite3,base64
x=json.loads(sys.stdin.buffer.read())
user=str(x['user'])
op=x['op']
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
if op == 'androidCompanion':
 # Only open the local controls. Sharing requires a separate click in that window.
 import os
 root=Path(__file__).resolve().parents[2]
 launcher=root/'Connect Android.cmd'
 if not launcher.is_file() or not (root/'android_pc/connect.py').is_file():raise FileNotFoundError()
 os.startfile(str(launcher),arguments='silent',cwd=str(root),show_cmd=0)
 print('true')
 sys.exit(0)
if op == 'fullscreenPriority':
 import fullscreen_priority
 print(json.dumps(fullscreen_priority.switch(x)))
 sys.exit(0)
if op == 'actorCredits':
 from credits import build_index
 print(json.dumps(build_index(Path.cwd())))
 sys.exit(0)
import template2
db=sqlite3.connect("data/scenehub/.scenehub/movie-gallery.sqlite3")
db.execute('create table if not exists images(id integer primary key autoincrement,user text,metadata text,content blob)')
db.execute('create table if not exists plans(user text,movie integer,key text,plan text,primary key(user,movie,key))')
db.execute('create table if not exists categories(user text,name text,primary key(user,name))')
result=True
with db:
 if op=='pruneReels':result=template2.prune(1)
 elif op=='templateArchive':
  import zipfile,hashlib,io
  from pathlib import PurePosixPath
  try:
   data=base64.b64decode(x['data'],validate=True)
   if len(data)>16777216:raise ValueError()
   def convert(name,raw):
    if name.lower().endswith('.aep'):
     if hashlib.sha256(raw).hexdigest()=='f1c206a93a7cae638244832ecf3c616e4eabe53bb53eb168365af210d4519b1d':
      return template2.polaroid(raw)
     return {'error':'No supported curve mapping. Layers, expressions and plugins need an MP4 export. For reusable effects export a reveal or black-background overlay.'}
    return {'name':name,'data':base64.b64encode(raw).decode()}
   if data.startswith(b'RIFX'):
    result=convert('project.aep',data)
   else:
    with zipfile.ZipFile(io.BytesIO(data)) as z:
     files=[t for t in z.infolist() if not t.is_dir() and not t.filename.startswith('__MACOSX/') and not PurePosixPath(t.filename).name.startswith('.') and PurePosixPath(t.filename).suffix.lower() in {'.json','.mp4','.mov','.avi','.gif','.webm','.aep'} and 0<t.file_size<=16777216 and t.compress_type in (0,8)]
     if not files:result={'error':'No compatible mapping. Proprietary compositions, expressions and plugins require a rendered MP4. Export a reveal or overlay for reuse.'}
     elif len(files)>200:raise ValueError()
     elif len(files)>1 and 'index' not in x:result={'choices':[t.filename[:200] for t in files]}
     else:
      entry=files[int(x.get('index',0))]
      result=convert(PurePosixPath(entry.filename).name,z.read(entry))
  except Exception:result={'error':'Cannot read this package. Choose an unencrypted ZIP up to 16 MiB.'}
 elif op=='storageStats':
  import os,tempfile,time
  from pathlib import Path
  root=Path("data/scenehub/.scenehub")
  result={}
  deadline=time.monotonic()+2
  def size(path):
   if time.monotonic()>deadline:raise TimeoutError()
   if path.is_symlink() or getattr(path,'is_junction',lambda:False)():return 0
   if path.is_dir():return sum(size(child) for child in path.iterdir())
   return path.stat().st_size if path.exists() else 0
  folders={child.name:child for child in root.iterdir() if child.name!='cache'}
  folders.update({'cache / '+child.name:child for child in (root/'cache').glob('*') if child.is_dir()})
  try:result['cache / thumbnails']=sum(size(c) for c in (root/'cache').glob('*') if c.is_file())
  except OSError:result['cache / thumbnails']=None
  folders.update({'Older renders & match plans':Path(tempfile.gettempdir())/'SceneHub-reels','Desktop settings & catalog':Path('data/native'),'Screenshots':Path('data/screenshots'),'Server logs':root.parent/'logs'})
  for label,path in sorted(folders.items()):
   try:result[label]=size(path)
   except OSError:result[label]=None
  result['Your motion presets (inside movie-gallery)']=db.execute("select coalesce(sum(length(cast(plan as blob))),0) from plans where user=? and movie=-1 and key like 'Custom %'",(user,)).fetchone()[0]
  if db.execute("select 1 from sqlite_master where name='fx_blobs'").fetchone():
   result['Your compressed effects (shared inside movie-gallery)']=db.execute('select coalesce(sum(length(data)),0) from fx_blobs join fx_access using(key) where user=?',(user,)).fetchone()[0]
  try:result['Enhanced output folder']=size(Path.home()/'Videos'/'SceneHub')
  except OSError:result['Enhanced output folder']=None
  label='Indexed scene files (distinct paths, can include exports)'
  result[label]=None
  try:
   with sqlite3.connect((root/'library.sqlite3').resolve().as_uri()+'?mode=ro',uri=True) as catalog:
    paths={Path(p) for p, in catalog.execute('select distinct path from scenes') if p}
    if all(p.is_file() and time.monotonic()<deadline for p in paths):result[label]=sum(size(p) for p in paths)
  except (OSError,sqlite3.Error):pass
  for kind in ('trailer','teaser'):
   result['Your master '+kind+' plans (inside movie-gallery)']=db.execute("select coalesce(sum(length(cast(plan as blob))),0) from plans where user=? and key like ? and key like ?",(user,'["master",%', '%,"'+kind+'",%')).fetchone()[0]
 elif op=='livePlan':
  template2.validate(x.get('preset') or {})
  from pathlib import Path
  catalog=sqlite3.connect('file:data/scenehub/.scenehub/library.sqlite3?mode=ro',uri=True)
  paths=dict(catalog.execute('select id,path from scenes where movie_id=?',(int(x['movie']),)))
  for shot in x['clips']:
   shot['path']=paths[int(shot['scene_id'])]
  for path in {shot['path'] for shot in x['clips']}:
   if not Path(path).is_file():raise ValueError('Source missing')
  if x.get('matte'):
   sys.path.insert(0,str(Path(__file__).resolve().parent))
   import matte
   x['mask']=base64.b64encode(matte.get(db,user,x['matte'])).decode()
  result=x
 elif op in ('render' ,'renderStatus','cancelRender'):
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parent))
  import reel_fx
  result=reel_fx.dispatch(x)
 elif op in ('readMatte','convertMatte','saveMatte'):
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parent))
  import matte
  try:result=matte.dispatch(db,x)
  except Exception:result={'error':'Use a black-to-white matte up to 15 seconds or a valid SceneHub template.'}
 elif op=='exportTemplate':
  from pathlib import Path
  from uuid import uuid4
  out=Path('data/scenehub/Exported templates')
  out.mkdir(exist_ok=True)
  target=out/('SceneHub-'+uuid4().hex[:10]+'.json')
  with target.open('x',encoding='utf8') as f:json.dump(x['template'],f)
  result=str(target.resolve())
 elif op in ('homePreview','homeChunk','homeStop'):
  from pathlib import Path
  sys.path.insert(0,str(Path(__file__).resolve().parent))
  import home_preview
  result=home_preview.dispatch(x)
 elif op=='list':
  result=[dict(json.loads(m),id=i) for i,m in db.execute('select id,metadata from images where user=? order by id',(user,))]
 elif op=='categories':
  result=[r[0] for r in db.execute('select name from categories where user=? order by name',(user,))]
 elif op=='category':
  name=x['name'].strip()
  if not 0<len(name)<=80:raise ValueError()
  db.execute('insert or ignore into categories values(?,?)',(user,name))
 elif op=='add':
  content=base64.b64decode(x['content'],validate=True)
  if not 0<len(content)<=20971520:raise ValueError()
  db.execute('insert into images(user,metadata,content) values(?,?,?)',(user,json.dumps(x['metadata']),content))
 elif op=='get':
  row=db.execute('select content from images where user=? and id=?',(user,x['id'])).fetchone()
  result=base64.b64encode(row[0]).decode()
 elif op=='delete':
  db.execute('delete from images where user=? and id=?',(user,x['id']))
 elif op=='browsePlans':
  # Reuse the existing settings read for the first page. Leave unusually
  # large edit plans for an explicit request when the movie opens.
  template2.prune()
  ids={-2,-1}
  ids.update(int(i) for i in x['movies'][:24] if int(i)>0)
  result={i:{} for i in ids}
  budget=524288
  for i in sorted(ids):
   for key,value in db.execute('select key,plan from plans where user=? and movie=?',(user,i)):
    if i!=-2 and len(key)+len(value)>budget:
     del result[i]
     break
    result[i][key]=value
    budget-=len(key)+len(value)
 elif op=='plans':
  if x['movie']==-2:template2.prune()
  result=dict(db.execute('select key,plan from plans where user=? and movie=?',(user,x['movie'])))
 elif op=='save':
  if x['movie']==-1:template2.validate(json.loads(x['plan']) or {})
  db.execute('insert or replace into plans values(?,?,?,?)',(user,x['movie'],x['key'],x['plan']))
 else:raise ValueError()
print(json.dumps(result))
