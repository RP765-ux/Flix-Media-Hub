"""Temporary lossless WebM for the embedded browser. No network listener."""
import sys,sqlite3,uuid,tempfile,re,subprocess as sp,time,shutil,base64
from pathlib import Path
def folder(key):
 if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError()
 return Path(tempfile.gettempdir())/('pmc-home-'+key)
def dispatch(x):
 if x['op']=='homePreview':
  key=uuid.uuid4().hex;p=folder(key);p.mkdir()
  sp.Popen([sys.executable,__file__,key,str(int(x['scene'])),str(int(x['at']))],stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
  return key
 p=folder(x['key'])
 if x['op']=='homeStop':
  if p.exists():(p/'stop').touch()
  return True
 done=(p/'done').exists() or not p.exists()
 if not (p/'v.webm').exists():return dict(done=done,data='')
 with (p/'v.webm').open('rb') as f:
  f.seek(int(x['offset']));data=f.read(2*1024*1024)
 return dict(done=done and not data,data=base64.b64encode(data).decode())
if __name__=='__main__':
 p=folder(sys.argv[1]);proc=None
 try:
  db=sqlite3.connect('file:data/scenehub/.scenehub/library.sqlite3?mode=ro',uri=True)
  path=Path(db.execute('select path from scenes where id=?',(int(sys.argv[2]),)).fetchone()[0]).resolve(strict=True);db.close()
  cmd=['tools/ffmpeg.exe','-nostdin','-loglevel','error','-ss',str(max(0,int(sys.argv[3]))),'-i',str(path),'-t','7','-map','0:v:0','-an','-c:v','libvpx-vp9','-lossless','1','-deadline','realtime','-cpu-used','8','-threads','6','-row-mt','1','-lag-in-frames','0','-cluster_time_limit','200','-flush_packets','1','-live','1','-fs','180000000',str(p/'v.webm')]
  proc=sp.Popen(cmd,creationflags=sp.CREATE_NO_WINDOW)
  until=time.monotonic()+35
  while time.monotonic()<until and not (p/'stop').exists():
   if proc.poll() is not None and not (p/'done').exists():(p/'done').touch()
   time.sleep(.15)
 finally:
  if proc:proc.kill();proc.wait()
  shutil.rmtree(p,ignore_errors=True)
