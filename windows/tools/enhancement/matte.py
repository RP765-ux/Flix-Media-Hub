"""Portable SceneHub matte: 24 grayscale frames, 256 by 144, black to white."""
import subprocess as sp, tempfile,base64,hashlib,sqlite3,zlib
from pathlib import Path
size=256*144
def convert(data,count=24,rgb=False):
 stride=size*(3 if rgb else 1)
 fmt="rgb24" if rgb else "gray"
 with tempfile.TemporaryDirectory() as tmp:
  f=Path(tmp)/'input';f.write_bytes(data)
  args=['-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,avi,gif','-i',str(f)]
  def run(tool,opts):
   return sp.check_output(['tools/'+tool+'.exe',*args,*opts],creationflags=sp.CREATE_NO_WINDOW,timeout=6,stderr=sp.DEVNULL)
  duration=float(run('ffprobe',['-show_entries','format=duration','-of','csv=p=0']))
  if not .05<=duration<=15:raise ValueError('Use a matte up to 15 seconds.')
  frames=run('ffmpeg',['-an','-vf',f'fps={count/duration},scale=256:144,format={fmt}','-frames:v',str(count),'-f','rawvideo','-'])
  if len(frames)<stride*2:raise ValueError('No animation found.')
  frames+=frames[-stride:]*(count-len(frames)//stride)
  if rgb:return frames
  if sum(frames[:size])>sum(frames[-size:]):frames=frames.translate(bytes(reversed(range(256))))
  if sum(frames[:size])/size>70 or sum(frames[-size:])/size<185:raise ValueError('Use a matte starting black and ending white.')
  return bytes(size)+frames[size:-size]+bytes([255])*size
def tables(db):
 db.execute('create table if not exists fx_blobs(key text primary key,data blob not null)')
 db.execute('create table if not exists fx_access(user text,key text,primary key(user,key))')
 if db.execute("select 1 from sqlite_master where name='mattes'").fetchone():
  db.execute("insert or ignore into fx_blobs select key,data from mattes")
  db.execute("insert or ignore into fx_access select user,key from mattes")
  db.execute('drop table mattes')
def get(db,user,key):
 tables(db)
 row=db.execute('select data from fx_blobs join fx_access using(key) where user=? and key=?',(user,key)).fetchone()
 if not row:raise ValueError('Missing or inaccessible effect. Import the preset again.')
 decoder=zlib.decompressobj()
 raw=decoder.decompress(row[0],size*60*3+1)
 if not decoder.eof or decoder.unused_data or len(raw) not in {size*f*c for f in (24,48,60) for c in (1,3)} or hashlib.sha256(raw).hexdigest()!=key:
  raise ValueError('Damaged effect. Import the original preset again.')
 return raw
def dispatch(db,x):
 if x['op']=='readMatte':return base64.b64encode(get(db,x['user'],x['key'])).decode()
 tables(db)
 raw=base64.b64decode(x['data'],validate=True)
 count=x.get('frames',24);rgb=x.get('kind')=='overlay'
 if count not in (24,48,60) or not 0<len(raw)<=16*1024*1024:raise ValueError()
 if x['op']=='convertMatte':raw=convert(raw,count,rgb)
 if len(raw)!=count*size*(3 if rgb else 1):raise ValueError()
 key=hashlib.sha256(raw).hexdigest()
 db.execute('insert or ignore into fx_blobs values(?,?)',(key,zlib.compress(raw)))
 db.execute('insert or ignore into fx_access values(?,?)',(x['user'],key))
 return key
def prepare(p,x):
 with sqlite3.connect('file:data/scenehub/.scenehub/movie-gallery.sqlite3?mode=ro',uri=True) as db:
  raw=get(db,x['user'],x['recipe']['matte'])
 with (p/'mask.raw').open('wb') as f:
  for i in range(24):f.write(raw[i*size:(i+1)*size]*3)
