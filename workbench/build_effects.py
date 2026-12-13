import json,subprocess,tempfile,sys
from pathlib import Path
e=Path(__file__).resolve().parent
r=e.parent/'INTERNAL-WINDOWS-X64'
q=r/'qml/SceneHubTools'
def read(name):return (e/name).read_text('utf8')
gl=read('effects.glsl')
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'live.frag'
 p.write_text(read('live.frag').replace('#include "effects.glsl"',gl),'utf8')
 subprocess.run([sys.argv[1],'--qt6','-o',str(q/'effects.frag.qsb'),str(p)],check=True)
for name in ['curves.js','Workbench.qml']:(q/name).write_text(read(name),'utf8')
(r/'scenehub_backend/_internal/app/static/fx2.js').write_text('const sharedShader='+json.dumps(gl)+';\n'+read('curves.js')+'\n'+read('presets.js'),'utf8')