import os,sys,subprocess as sp,tempfile,threading,shutil,uuid
from pathlib import Path
tools=Path('tools').resolve()
root=tools/'enhancement'
src=Path(sys.argv[1])
mode=sys.argv[2]
target=Path.home()/'Videos'/'SceneHub'
target.mkdir(parents=True,exist_ok=True)
if shutil.disk_usage(target).free < max(src.stat().st_size*4,256*1024**2): sys.exit(1)
duration=float(sp.check_output([tools/'ffprobe.exe','-v','quiet','-show_entries','format=duration','-of','csv=p=0',src]))
jobs=[]
def stop():
    os.read(0,1)
    for p in jobs:
        if p.poll() is None:p.kill()
with tempfile.TemporaryDirectory(dir=target) as tmp:
    out=Path(tmp)/'video.mkv'
    args=[tools/'ffmpeg.exe','-nostdin','-loglevel','error','-progress','pipe:1','-i',src]
    upstream=None
    if mode=='vsmlrt':
        script=Path(tmp)/'job.vpy'
        template=(root/'live.vpy').read_text()
        template=template.replace('core.num_threads=2',f"core.num_threads=2\ncore.std.LoadPlugin(str(root/'ffms2.dll'))\nvideo_in=core.ffms2.Source({str(src)!r},cache=False)")
        script.write_text(template.replace("Path('tools/enhancement/vapoursynth').resolve()",f"Path({str(root/'vapoursynth')!r})"),encoding='utf8')
        upstream=sp.Popen([root/'vapoursynth/vspipe.exe','--container','y4m',script,'-'],cwd=root/'vapoursynth',stdin=sp.DEVNULL,stdout=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
        jobs.append(upstream)
        args+=['-i','pipe:0','-map','1:v:0']
    else:
        filters={'light':'hqdn3d=0.8:0.8:1.6:1.6,unsharp=5:5:0.2','balanced':'hqdn3d=1.5:1.5:3:3,unsharp=5:5:0.4'}
        for key,file in [('fsrcnn','fsrcnnx'),('anime4k','anime4k')]:
            filters[key]='libplacebo=w=iw*2:h=ih*2:format=yuv420p:custom_shader_path=tools/enhancement/'+file+'.glsl'
        args+=['-map','0:v:0','-vf',filters[mode]]
    args+=['-map','0:a?','-map','0:s?','-c','copy','-c:v','libx264','-threads','3','-preset','fast','-crf','18',out]
    p=sp.Popen(args,stdin=upstream.stdout if upstream else sp.DEVNULL,stdout=sp.PIPE,creationflags=sp.CREATE_NO_WINDOW)
    jobs.append(p)
    if upstream: upstream.stdout.close()
    threading.Thread(target=stop,daemon=True).start()
    for line in p.stdout:
        if line.startswith(b'out_time_us=') and line[12:].strip().isdigit():
            print(f'{min(99,int(line[12:])/10000/duration):.1f}%')
    if p.wait() or (upstream and upstream.wait()): sys.exit(1)
    dest=target/(src.stem[:80]+'-'+mode+'-'+uuid.uuid4().hex[:6]+'.mkv')
    out.rename(dest)
    sys.stdout.buffer.write(('Saved '+str(dest)+'\n').encode())
