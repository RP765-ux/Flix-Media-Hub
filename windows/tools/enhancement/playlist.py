import json,sys,sqlite3,math
from pathlib import Path
x=json.loads(sys.stdin.buffer.read())
db=sqlite3.connect('file:data/scenehub/.scenehub/library.sqlite3?mode=ro',uri=True)
paths=dict(db.execute('select id,path from scenes where movie_id=?',(int(x['movie']),)))
lines=['# mpv EDL v0']
if x.get('job'):
 sys.path.insert(0,str(Path(__file__).resolve().parent))
 from reel_fx import folder
 p=folder(x['job'])
 spec=json.loads((p/'request.json').read_text())
 if spec['user']!=x['user'] or spec['movie']!=x['movie']:raise ValueError()
 x['segments']=json.loads((p/'pieces.json').read_text())
 for piece in x['segments']:
  if 'group' in piece:
   g=int(piece['group'])
   paths[-g-1]=p/('fx'+str(g)+'.mp4')
   piece['scene_id']=-g-1
resolved={}
for seg in x['segments']:
 sid=int(seg['scene_id'])
 if sid not in resolved:
  p=Path(paths[sid]).resolve(strict=True)
  if not p.is_file():raise ValueError()
  resolved[sid]=p.as_posix()
 start,length=float(seg['start']),float(seg['length'])
 if not (0<=start<1e7 and 0<length<1e7):raise ValueError()
 name=resolved[sid]
 lines.append(f'%{len(name.encode())}%{name},{start:.6f},{length:.6f}')
sys.stdout.buffer.write(('\n'.join(lines)+'\n').encode())
