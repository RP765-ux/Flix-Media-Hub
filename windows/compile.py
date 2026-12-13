"""Build the two branded hosts from the hash-checked Windows runtime."""
import ctypes as c
from ctypes import wintypes as w
import dis, importlib.util, marshal, re, struct, subprocess,sys,tempfile,zlib
from pathlib import Path

HERE=Path(__file__).resolve().parent

def backend(path,safe):
    raw=path.read_bytes()
    cookie=struct.Struct('!8sIIII64s')
    magic,size,toc,length,ver,lib=cookie.unpack(raw[-cookie.size:])
    base=len(raw)-size
    index=bytearray(raw[base+toc:-cookie.size])
    i=0
    while i<length:
        n,offset,stored,full,zipped,kind=struct.unpack_from('!IIIIBc',index,i)
        if index[i+18:i+n].rstrip(b'\0')==b'PYZ.pyz':break
        i+=n
    assert i<length and not zipped and offset+stored==toc
    archive=raw[base+offset:base+toc]
    if archive[:8]!=b'PYZ\0'+importlib.util.MAGIC_NUMBER:
        raise RuntimeError("Build Windows editions with CPython 3.14")
    directory=marshal.loads(archive[struct.unpack_from('!I',archive,8)[0]:])
    data=bytearray(archive[:17])
    output=[]
    replaced=False
    for module,(mode,start,count) in directory:
        block=archive[start:start+count]
        if module=='app.main':
            original=marshal.loads(zlib.decompress(block))
            ins=list(dis.get_instructions(original))
            pos=next(j for j,v in enumerate(ins) if v.opname=='STORE_NAME' and v.argval=='ACTOR_IMAGE_LIBRARY_DEFAULT_CATEGORIES')
            assert ins[pos-1].opname=='LIST_EXTEND' and ins[pos-2].opname=='LOAD_CONST'
            idx=ins[pos-2].arg
            fields=list(original.co_consts)
            assert isinstance(fields[idx],tuple) and len(fields[idx])>0
            fields[idx]=()
            original=original.replace(co_consts=tuple(fields))
            if safe:
                source=(HERE/'neutral.py').read_text('utf8')
                wrapper=compile("exec('BASE_MODULE')\n"+source+"\nimport app.metadata_scraper as _catalog\n"+"enable_neutral(app, _catalog)\n",original.co_filename,'exec')
                original=wrapper.replace(co_consts=tuple(original if item=='BASE_MODULE' else item for item in wrapper.co_consts))
            block=zlib.compress(marshal.dumps(original),6)
            replaced=True
        output.append((module,(mode,len(data),len(block))))
        data.extend(block)
    assert replaced
    struct.pack_into('!I',data,8,len(data))
    data.extend(marshal.dumps(output))
    struct.pack_into('!II',index,i+8,len(data),len(data))
    delta=len(data)-stored
    footer=cookie.pack(magic,size+delta,toc+delta,length,ver,lib)
    path.write_bytes(raw[:base+offset]+data+index+footer)

def win_icons(path,icons):
    k=c.WinDLL('kernel32',use_last_error=True)
    k.BeginUpdateResourceW.argtypes=[w.LPCWSTR,w.BOOL]
    k.BeginUpdateResourceW.restype=w.HANDLE
    k.UpdateResourceW.argtypes=[w.HANDLE,c.c_void_p,c.c_void_p,w.WORD,c.c_void_p,w.DWORD]
    k.EndUpdateResourceW.argtypes=[w.HANDLE,w.BOOL]
    h=k.BeginUpdateResourceW(str(path),False)
    if not h:raise c.WinError(c.get_last_error())
    def set_resource(kind,idx,blob):
        if not k.UpdateResourceW(h,kind,idx,1033,blob,len(blob)):raise c.WinError(c.get_last_error())
    group=struct.pack('<HHH',0,1,len(icons))
    try:
        for idx,(size,blob) in enumerate(icons.items(),1):
            set_resource(3,idx,blob)
            group+=struct.pack('<BBBBHHIH',size%256,size%256,0,0,1,32,len(blob),idx)
        set_resource(14,c.cast(c.c_wchar_p('IDI_ICON1'),c.c_void_p),group)
    except BaseException:
        k.EndUpdateResourceW(h,True)
        raise
    if not k.EndUpdateResourceW(h,False):raise c.WinError(c.get_last_error())

def desktop(path,name,logo):
    with tempfile.TemporaryDirectory() as temp:
        subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(HERE/'icons.ps1'),
                       '-Source',str(logo),'-Out',temp],check=True,creationflags=subprocess.CREATE_NO_WINDOW)
        icons={s:(Path(temp)/f'{s}.png').read_bytes() for s in (16,24,32,48,64,128,256)}
    b=bytearray(path.read_bytes())
    # Qt's embedded PNG supplies the window and taskbar. The icon group supplies Explorer.
    png=b.index(b'\x89PNG\r\n')
    cap=struct.unpack_from('>I',b,png-4)[0]
    image=max((p for p in icons.values() if len(p)<=cap),key=len)
    b[png-4:png+cap]=struct.pack('>I',len(image))+image.ljust(cap,b'\0')
    for start in (0x2ccfc8,0x2e33d1):
        length,original=struct.unpack_from('>II',b,start-8)
        old=zlib.decompress(b[start:start+length-4])
        assert len(old)==original
        qml=re.sub(r'\bSceneHub\b',name,old.decode('utf8'))
        qml=qml.replace('SceneHubDesktop',name+'Desktop').replace('PMCSceneHubProfile',name+'Profile')
        qml=qml.replace('Portable Media Center',name)
        new=qml.encode('utf8')
        compressed=zlib.compress(new,9)
        room=length-4
        if len(compressed)>room:
            extra=len(compressed)-room
            assert b[start+room:start+room+extra+4]==bytes(extra+4)
            room+=extra
        b[start-8:start+room]=struct.pack('>II',len(compressed)+4,len(new))+compressed.ljust(room,b'\0')
    for label in ('FileDescription','ProductName'):
        key=(label+'\0').encode('utf-16le')
        pos=b.rindex(key)
        start=(pos+len(key)+3)&~3
        old='Portable Media Center'.encode('utf-16le')
        if b[start:start+len(old)]==old:
            b[start:start+len(old)]=name.encode('utf-16le').ljust(len(old),b'\0')
            struct.pack_into('<H',b,pos-4,len(name)+1)
    path.write_bytes(b)
    win_icons(path,icons)
