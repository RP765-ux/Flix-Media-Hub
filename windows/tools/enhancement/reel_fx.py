"""Prepare continuous, frame-aligned previews for libmpv. Never write to source media."""
import json,sys,subprocess as sp,sqlite3,tempfile,time,uuid,re,shutil,math,hashlib
from pathlib import Path
root=Path(tempfile.gettempdir())/'SceneHub-reels'
flags=sp.CREATE_NO_WINDOW
effects={'Fade':'fade','Fade to black':'fadeblack','Slide':'slideleft','Wipe':'wiperight',
         'Speed sweep':'smoothleft','Zoom':'zoomin','Light bloom':'fadewhite','Pixel glitch':'pixelize',
         'Distortion':'hblur','Iris mask':'circleopen','Visual match':'match','Cut':'cut'}

def folder(job):
 if not re.fullmatch('[a-f0-9]{32}',job):raise ValueError()
 return root/job

def dispatch(x):
 op=x['op']
 if op=='render':
  if not x.get('prepareFullCopy') and (x['recipe'].get('continuous',True) or x['recipe']['steps']!=['Visual match']):
   raise ValueError('Explicit preparation required')
  root.mkdir(exist_ok=True)
  db=sqlite3.connect('file:data/scenehub/.scenehub/library.sqlite3?mode=ro',uri=True)
  paths=dict(db.execute('select id,path from scenes where movie_id=?',(int(x['movie']),)))
  db.close()
  sources=[(paths[i],Path(paths[i]).stat().st_mtime_ns) for i in sorted({int(s['scene_id']) for s in x['segments']})]
  key=hashlib.sha256(json.dumps([x,sources,Path(__file__).stat().st_mtime_ns],sort_keys=True).encode()).hexdigest()
  hit=None
  for old in root.iterdir():
   if (old/'done').exists() and (old/'pieces.json').exists() and (old/'key').exists() and (old/'key').read_text()==key and 'times' in json.loads((old/'result').read_text()):
    (old/"done").touch();hit=old.name
  if hit:return hit
  job=uuid.uuid4().hex
  p=folder(job);p.mkdir()
  (p/'key').write_text(key)
  (p/'request.json').write_text(json.dumps(x))
  sp.Popen([sys.executable,str(Path(__file__).resolve()),job],creationflags=flags,stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL)
  return job
 p=folder(x['job'])
 if json.loads((p/'request.json').read_text())['user']!=x['user']:raise ValueError()
 if op=='cancelRender':(p/'cancel').touch();return True
 if (p/'done').exists():return json.loads((p/'result').read_text())
 return {'count':len(list(p.glob('*.mov')))}

def run(args):
 r=sp.run(['tools/ffmpeg.exe','-nostdin','-hide_banner','-loglevel','error','-filter_complex_threads','2',*(format(a,'.9f') if isinstance(a,float) else str(a) for a in args)],capture_output=True,creationflags=flags,timeout=180)
 if r.returncode:raise RuntimeError(r.stderr.decode(errors='replace')[-350:])
 return r.stdout

def sample(path,start):
 return run(['-ss',start,'-i',path,'-frames:v',1,'-vf','scale=12:8','-pix_fmt','rgb24','-f','rawvideo','-'])

def render(p,x):
 db=sqlite3.connect('file:data/scenehub/.scenehub/library.sqlite3?mode=ro',uri=True)
 paths=dict(db.execute('select id,path from scenes where movie_id=?',(int(x['movie']),)))
 db.close()
 seq=x['segments'];recipe=x['recipe']
 names=[effects[e] for e in recipe['steps']]
 if recipe.get('matte'):
  sys.path.insert(0,str(Path(__file__).resolve().parent))
  import matte
  matte.prepare(p,x)
 seconds=float(recipe['seconds'])
 if not names or not .1<=seconds<=2 or not 0<len(seq)<=20000:raise ValueError('Invalid transition.')
 audio={}
 shots=[]
 # Cumulative rounding avoids timing drift on short teasers.
 elapsed=0
 for i,s in enumerate(seq):
  path=Path(paths[int(s['scene_id'])]).resolve(strict=True)
  start=float(s['start']);length=float(s['length'])
  if not 0<=start<1e7 or not 0<length<=3600:raise ValueError()
  frames=max(1,round((elapsed+length)*30)-round(elapsed*30));elapsed+=length
  effect=names[(i-1)%len(names)] if i else 'cut'
  overlap=0 if effect in ('cut','match') else min(round(seconds*30),shots[-1][2]//3,frames//3)
  shots.append([path,start,frames,effect,overlap])
 norm='fps=30,scale=1280:720:force_original_aspect_ratio=decrease:force_divisible_by=2:reset_sar=1,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv444p,tpad=stop_mode=clone:stop_duration=2,settb=1/30,setpts=N'
 times=[];total=0;pieces=[];groups={};dims={}
 continuous=recipe.get('continuous',True)
 ends={}
 if shots:
  for src in {t[0] for t in shots}:
   if src in dims:continue
   info=json.loads(sp.check_output(['tools/ffprobe.exe','-v','error','-show_streams','-of','json',str(src)],creationflags=flags,timeout=20))['streams']
   audio[src]=any(t['codec_type']=='audio' for t in info)
   v=next(t for t in info if t['codec_type']=='video')
   try:ends[src]=float(v.get('duration','inf'))
   except ValueError:ends[src]=math.inf
   width,height=v['width'],v['height']
   sar=v.get('sample_aspect_ratio','1:1').split(':')
   if len(sar)==2 and all(int(a)>0 for a in sar):width=round(width*int(sar[0])/int(sar[1]))
   if any(abs(t.get('rotation',0))%180==90 for t in v.get('side_data_list',[])):width,height=height,width
   dims[src]=((width+1)//2*2,(height+1)//2*2)
 canvas=tuple(map(max,zip(*dims.values())))
 for shot in shots:
  shot[1]=min(shot[1],max(0,ends[shot[0]]-max(.12,shot[2]/30)))
 for i,(path,start,frames,effect,overlap) in enumerate(shots):
  if (p/'cancel').exists():raise RuntimeError('Cancelled')
  outgoing=shots[i+1][4] if i+1<len(shots) else 0
  count=frames-outgoing
  duration=count/30
  times.append(total/30);total+=count
  if i:
   prev,at,n,*_=shots[i-1]
   if effect=='match':
    ref=sample(prev,at+max(0,(n-2)/30))
    def distance(t):
     img=sample(path,t)
     return sum((a-b)**2 for a,b in zip(ref,img)) if ref and img else math.inf
    start=min([start,max(0,start-seconds/2),max(0,start-seconds)],key=distance)
    shots[i][1]=start
  body={'scene_id':seq[i]['scene_id'],'start':start+overlap/30,'length':(count-overlap)/30}
  if not overlap and not continuous:
   pieces.append(body);continue
  width,height=canvas if continuous else map(max,zip(dims[path],dims[prev]))
  if not continuous:count=overlap;duration=count/30
  group=groups.setdefault((width,height),{'id':len(groups),'frames':0,'files':[]})
  if not continuous:pieces.extend([{'group':group['id'],'start':group['frames']/30,'length':duration},body])
  group['frames']+=count
  group['files'].append(f"file '{i}.mov'\nduration {duration:.9f}\n")
  args=['-ss',start,'-i',path]
  graph='[0:v:0]'+norm+'[v]'
  if overlap:
   args+=['-ss',min(at+(n-overlap)/30,max(0,ends[prev]-.1)),'-t',overlap/30+.15,'-i',prev]
   graph='[0:v:0]'+norm+'[b];[1:v:0]'+norm+'[a];[a][b]xfade=transition='+effect+':duration='+str(overlap/30)+':offset=0[v]'
   if recipe.get('matte'):
    args+=['-f','rawvideo','-pixel_format','yuv444p','-video_size','256x144','-framerate',f'720/{overlap}','-i',p/'mask.raw']
    graph='[0:v:0]'+norm+'[b];[1:v:0]'+norm+',trim=end_frame='+str(overlap)+',tpad=stop_mode=clone:stop=-1[a];[2:v]tpad=stop_mode=clone:stop=-1,fps=30,scale=1280:720,setsar=1,settb=1/30,setpts=N[m];[a][b][m]maskedmerge[v]'
  graph=graph.replace('1280:720',f'{width}:{height}')
  for idx,src in enumerate((path,prev) if overlap else (path,)):
   aud=f'[{idx}:a:0]aresample=48000,aformat=channel_layouts=stereo,apad' if audio[src] else 'anullsrc=r=48000:cl=stereo'
   fade=f',afade=t={"out" if idx else "in"}:d={overlap/30:.9f}' if overlap else ''
   graph+=f';{aud},atrim=end_sample={count*1600},asetpts=N/SR/TB{fade}[s{idx}]'
  graph+=';[s0][s1]amix=inputs=2:normalize=0[sound]' if overlap else ';[s0]anull[sound]'
  run(args+['-filter_complex',graph,'-map','[v]','-map','[sound]','-t',duration,'-c:v','libx264','-threads','4','-preset','veryfast','-crf','16','-bf','0','-pix_fmt','yuv420p','-c:a','pcm_s16le','-ac','2',p/f'{i}.mov'])
  if (p/f'{i}.mov').stat().st_size<1024:raise RuntimeError('Empty excerpt')
 for group in groups.values():
  (p/'join.txt').write_text(''.join(group['files']))
  run(['-f','concat','-safe','1','-i',p/'join.txt','-c:v','copy',*(['-c:a','aac','-b:a','192k'] if continuous else ['-c:a','copy']),'-f','mov',p/('fx'+str(group['id'])+'.mp4')])
 if continuous:pieces=[dict(group=0,start=0,length=total/30)]
 (p/'pieces.json').write_text(json.dumps(pieces))
 return {'times':times,'length':total/30,'starts':[shot[1] for shot in shots]}

if __name__=='__main__':
 p=folder(sys.argv[1])
 try:result=render(p,json.loads((p/'request.json').read_text()))
 except Exception as e:result={'error':str(e) or 'Cannot render preview.'}
 (p/'mask.raw').unlink(missing_ok=True)
 for f in p.glob('*.mov'):f.unlink(missing_ok=True)
 (p/'result').write_text(json.dumps(result));(p/'done').touch()
