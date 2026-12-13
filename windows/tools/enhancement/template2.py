import re,time,tempfile,struct,json,os
from pathlib import Path
def prune(days=7):
 root=Path(tempfile.gettempdir())/'SceneHub-reels'
 total=0
 def plain(p):
  return not p.is_symlink() and not (getattr(p.lstat(),'st_file_attributes',0)&1024)
 if not root.is_dir() or not plain(root):return 0
 # Treat even an indexed copy of an old render as library media.
 # Lazily consult the catalogue only when an eligible job exists.
 protected=None
 cutoff=time.time()-86400*days
 for job in root.iterdir():
  try:
   if not re.fullmatch('[a-f0-9]{32}',job.name) or not job.is_dir() or not plain(job) or job.stat().st_mtime>=cutoff:continue
   files=list(job.iterdir())
   if not {'key','request.json','result','done'}<={f.name for f in files}:continue
   if any(not plain(f) or not f.is_file() or f.stat().st_mtime>=cutoff or not re.fullmatch(r'key|done|request\.json|result|pieces\.json|cancel|join\.txt|fx\d+\.mp4|\d+\.mov|mask\.raw',f.name) for f in files):continue
   if (job/'key').stat().st_size!=64 or not re.fullmatch('[a-f0-9]{64}',(job/'key').read_text()):continue
   if protected is None:
    import sqlite3,contextlib
    catalog=Path('data/scenehub/.scenehub/library.sqlite3')
    protected=set()
    if catalog.is_file():
     try:
      with contextlib.closing(sqlite3.connect(catalog.resolve().as_uri()+'?mode=ro',uri=True)) as conn:
       for path, in conn.execute('select path from scenes where path is not null'):
        protected.add(Path(path).parent)
     except sqlite3.Error:return 0
   if job in protected or any(f.stat().st_nlink>1 for f in files):continue
   for f in sorted(files,key=lambda f:f.suffix not in ('.mp4','.mov')):
    n=f.stat().st_size;f.unlink();total+=n
   job.rmdir()
  except (OSError,UnicodeError):continue
 return total

def polaroid(raw):
 # Only called for the verified 797 project. Its 128-byte position records
 # contain big-endian time and XYZ values. Collapse repeated hold targets.
 points=[]
 for block in raw.split(b'ADBE Position')[1:]:
  track=block.split(b'tdmn',1)[0]
  if b'ldat' not in track:continue
  records=track.split(b'ldat',1)[1]
  for i in range(4,4+int.from_bytes(records[:4],'big'),128):
   xyz=struct.unpack_from('>3d',records,i+56)
   if not points or points[-1]!=xyz:points.append(xyz)
 assert len(points)==7
 return {'polaroid':True,'targets':[list(p) for p in points],
   'report':'Mapped photo board and camera targets. Timing, 3D depth and captions are adapted. Use a rendered MP4 for exact editor effects.'}

def validate(p):
 if p.get('format')!='SceneHub-2':return
 if len(json.dumps(p,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())>5256:raise ValueError('Oversize preset')
 if p['kind'] not in ('transition','overlay','slideshow_layout') or p.get('frames',24) not in (24,48,60) or not .1<=p['seconds']<=2:raise ValueError('Invalid preset')
 for key in ('transformA','transformB'):
  last=-1
  for frame in p.get(key,[]):
   t=frame['offset']
   if not 0<=t<=1 or t<=last:raise ValueError('Invalid keyframe')
   last=t
