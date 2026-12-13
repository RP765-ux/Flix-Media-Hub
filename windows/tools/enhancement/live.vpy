import vapoursynth as vs
from pathlib import Path
root=Path('tools/enhancement/vapoursynth').resolve()
core=vs.core
core.num_threads=2
if not hasattr(core,'ncnn'): core.std.LoadPlugin(str(root/'vsncnn.dll'))
clip=core.resize.Bicubic(video_in, format=vs.RGBS, matrix_in_s='709')
device=0
for i in range(8):
 try:
  if core.ncnn.DeviceProperties(i)['type']==0:
   device=i
   break
 except vs.Error: break
clip=core.ncnn.Model([clip],network_path=str(root/'model.onnx'),builtin=False,tilesize=[160,120],overlap=[8,8],device_id=device,num_streams=1)
core.resize.Bicubic(clip,format=vs.YUV420P8,matrix_s='709').set_output()
