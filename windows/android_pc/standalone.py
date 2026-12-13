"""Own an embedded loopback backend when the SceneHub desktop is closed."""
import asyncio
import os
import secrets
import socket
import subprocess
from pathlib import Path

import psutil
from aiohttp import ClientSession, ClientTimeout

class Backend:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.exe=self.root/'scenehub_backend/SceneHubBackend.exe'
        self.process=None
        self.origin=None
        self.pid=None
        self.job=None

    def existing(self):
        for process in psutil.process_iter(['name','exe']):
            if process.info['name']!='SceneHubBackend.exe' or Path(process.info['exe'] or '')!=self.exe:
                continue
            try:
                for c in process.net_connections(kind='tcp'):
                    if c.status=='LISTEN' and c.laddr.ip=='127.0.0.1':
                        return process.pid,'http://127.0.0.1:'+str(c.laddr.port)
            except (psutil.NoSuchProcess,psutil.AccessDenied):
                continue
        return None,None

    def alive(self):
        if not self.pid:return False
        try:
            p=psutil.Process(self.pid)
            return (self.process is None or self.process.poll() is None) and Path(p.exe())==self.exe and any(
                c.status=='LISTEN' and c.laddr.ip=='127.0.0.1' and self.origin=='http://127.0.0.1:'+str(c.laddr.port)
                for c in p.net_connections(kind='tcp'))
        except (psutil.Error,OSError):
            return False

    def spawn(self):
        data=self.root/'data/scenehub'
        if not (data/'.scenehub/library.sqlite3').is_file() or not (data/'settings.json').is_file():
            raise RuntimeError('Finish initial setup in SceneHub on this PC first.')
        with socket.socket() as s:
            s.bind(('127.0.0.1',0))
            port=str(s.getsockname()[1])
        env={k:v for k,v in os.environ.items() if not k.startswith('SCENEHUB_')}
        env.update(SCENEHUB_APP_ROOT=str(self.exe.parent/'_internal'),
            SCENEHUB_SETTINGS_PATH=str(data/'settings.json'),SCENEHUB_DATA_DIR=str(data/'.scenehub'),
            SCENEHUB_DESKTOP_MODE='1',SCENEHUB_DESKTOP_PORT=port,SCENEHUB_BRIDGE_KEY=secrets.token_hex(32))
        self.process=subprocess.Popen([str(self.exe),'--embedded',port],cwd=self.exe.parent,env=env,
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.pid,self.origin=self.process.pid,'http://127.0.0.1:'+port
        if os.name=='nt':
            self.job=own_job(self.process)

    async def start(self):
        self.pid,self.origin=await asyncio.to_thread(self.existing)
        try:
            if self.pid is None:await asyncio.to_thread(self.spawn)
            async with ClientSession(timeout=ClientTimeout(total=2)) as client:
                for i in range(90):
                    if self.process and self.process.poll() is not None:break
                    if await asyncio.to_thread(self.alive):
                        try:
                            async with client.get(self.origin+'/api/auth/status',allow_redirects=False) as res:
                                if res.status==200 and 'authenticated' in await res.json():return self.origin
                        except (OSError,ValueError,asyncio.TimeoutError):pass
                    await asyncio.sleep(.4)
            raise RuntimeError('SceneHub backend failed to start. Check the PC library and try again.')
        except BaseException:
            await self.stop()
            raise

    async def stop(self):
        process,self.process=self.process,None
        self.pid=self.origin=None
        if self.job:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(self.job))
            self.job=None
        if process and process.poll() is None:
            try:process.terminate()
            except OSError:pass
            try:await asyncio.to_thread(process.wait,8)
            except subprocess.TimeoutExpired:pass

def own_job(process):
    # The job handle is private to this launcher. Closing it releases only the
    # backend started here and its conversion workers, never a desktop instance.
    import ctypes as c
    from ctypes import wintypes as w
    k=c.WinDLL('kernel32',use_last_error=True)
    k.CreateJobObjectW.restype=w.HANDLE
    k.SetInformationJobObject.argtypes=[w.HANDLE,c.c_int,c.c_void_p,w.DWORD]
    k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE]
    k.CloseHandle.argtypes=[w.HANDLE]
    class Basic(c.Structure):
        _fields_=[('process_time',c.c_int64),('job_time',c.c_int64),('flags',w.DWORD),
            ('min_ws',c.c_size_t),('max_ws',c.c_size_t),('count',w.DWORD),
            ('affinity',c.c_size_t),('priority',w.DWORD),('sched',w.DWORD)]
    class Extended(c.Structure):
        _fields_=[('basic',Basic),('io',c.c_uint64*6),('memory',c.c_size_t*4)]
    handle=k.CreateJobObjectW(None,None)
    info=Extended()
    info.basic.flags=0x2000
    if handle and k.SetInformationJobObject(handle,9,c.byref(info),c.sizeof(info)) and k.AssignProcessToJobObject(handle,int(process._handle)):
        return handle
    if handle:k.CloseHandle(handle)
    raise RuntimeError('Windows could not supervise the background server. Start from a regular Windows session.')
