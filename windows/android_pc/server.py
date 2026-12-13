"""Background server and private pairing window for the Windows portable app."""
import asyncio
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import ttk, messagebox

from gateway import ROOT, HERE, PORT, TAILNET, Gateway, addresses, tail_address
from standalone import Backend
sys.path.insert(0,str(next(HERE.glob('qrcode-*.whl'))))
import qrcode

class Controls:
    """Windows auto-reset events carry no credentials or commands."""
    def __init__(self):
        self.k=k=ctypes.WinDLL('kernel32',use_last_error=True)
        k.CreateEventW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.BOOL,wintypes.LPCWSTR]
        k.CreateEventW.restype=wintypes.HANDLE
        k.OpenEventW.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.LPCWSTR]
        k.OpenEventW.restype=wintypes.HANDLE
        k.SetEvent.argtypes=[wintypes.HANDLE]
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        k.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD]
        self.prefix='Local\\SceneHub-'+hashlib.sha256(str(ROOT).casefold().encode()).hexdigest()[:20]
        self.handles={}
    def notify(self,action):
        handle=self.k.OpenEventW(2,False,self.prefix+action)
        if not handle:return False
        try:return bool(self.k.SetEvent(handle))
        finally:self.k.CloseHandle(handle)
    def register(self):
        for key in ('show','stop'):
            h=self.k.CreateEventW(None,False,False,self.prefix+key)
            if not h:raise ctypes.WinError(ctypes.get_last_error())
            self.handles[key]=h
            if ctypes.get_last_error()==183:
                self.k.SetEvent(h)
                return False
        return True
    def pending(self,key):
        return self.k.WaitForSingleObject(self.handles[key],0)==0
    def close(self):
        for h in self.handles.values():self.k.CloseHandle(h)

def draw_code(window,server,view,info):
    data='scenehub://connect?host='+server.ip+'&pin='+server.pin+'&code='+server.code
    matrix=qrcode.QRCode(border=4)
    matrix.add_data(data)
    cells=matrix.get_matrix()
    im=tk.PhotoImage(master=window,width=len(cells),height=len(cells))
    im.put(' '.join('{'+' '.join('#000000' if c else '#ffffff' for c in row)+'}' for row in cells))
    view.image=im.zoom(4,4)
    view.config(image=view.image)
    key=server.pin[:16]+server.code
    info.config(text='PC address   '+server.ip+'\nPairing key   '+' '.join(key[i:i+4] for i in range(0,len(key),4)).upper())

async def serve(controls):
    app=tk.Tk()
    app.title('SceneHub Server')
    app.configure(bg='#111116')
    app.resizable(False,False)
    bg='#111116'
    def label(text,size=10,fg='#c4c6d2'):
        v=tk.Label(app,text=text,bg=bg,fg=fg,font=('Segoe UI',size),wraplength=470,justify='center')
        v.pack(padx=16,pady=3)
        return v
    label('SCENEHUB     /     SERVER',12,'#ff7182')
    label('Stream from this PC',21,'white')
    label('Choose a trusted network. The PC handles your library and video conversions.')
    source=ttk.Combobox(app,state='readonly',width=48)
    source.pack(pady=6,padx=16)
    use_tail=tk.BooleanVar()
    remote=tk.Checkbutton(app,text='Also share with my Tailscale network',variable=use_tail,
        bg=bg,fg='white',selectcolor='#272732',activebackground=bg,activeforeground='white',font=('Segoe UI',11))
    remote.pack()
    status=label('Checking networks…')
    target=ttk.Combobox(app,state='readonly',width=42)
    qr=tk.Label(app,bg=bg,bd=0)
    qr.pack()
    key=label('',12,'white')
    note=label('Leave the server running while watching. Only pair phones you trust.')
    actions=tk.Frame(app,bg=bg)
    actions.pack(pady=10)
    owner=Backend(ROOT)
    active=[]
    options=[]
    busy=closing=False
    def show():
        app.deiconify()
        app.lift()
    def hide():
        if active:app.withdraw()
        elif not busy:quit_server()
    def quit_server():
        nonlocal closing
        closing=True
    app.protocol('WM_DELETE_WINDOW',hide)
    def display(event=None):
        if active:draw_code(app,active[max(target.current(),0)],qr,key)
    target.bind('<<ComboboxSelected>>',display)

    async def refresh():
        nonlocal options,busy
        if busy or active:return
        busy=True
        try:
            local=list(addresses())
            local.sort(key=lambda t:('wi-fi' not in t[0].casefold() and 'ethernet' not in t[0].casefold(),t[0]))
            tail=await asyncio.to_thread(tail_address)
            options=local+[None]
            source['values']=[a+'    '+ip for a,ip,n in local]+['Off • Tailscale only']
            source.current(len(local) if tail else 0)
            remote.config(state='normal' if tail else 'disabled')
            use_tail.set(bool(tail))
            status.config(text='Tailscale is connected.' if tail else 'For remote access, install and sign in to Tailscale on both devices, then refresh.')
        finally:busy=False

    async def stop():
        for server in active:await server.close()
        active.clear()
        await owner.stop()
        target.pack_forget()
        qr.config(image='')
        qr.image=None
        key.config(text='')
        source.config(state='readonly')
        start.config(text='Start server')
        background.config(state='disabled')
        reload.config(state='normal')

    async def toggle():
        nonlocal busy
        if busy:return
        busy=True
        start.config(state='disabled')
        try:
            if active:
                await stop()
                status.config(text='Server stopped.')
                note.config(text='Refresh to change the available networks.')
                busy=False
                await refresh()
                return
            chosen=[]
            lan=options[source.current()]
            if lan:
                if lan not in list(addresses()):raise RuntimeError('Network changed. Refresh before starting.')
                chosen.append(lan)
            if use_tail.get():
                tail=await asyncio.to_thread(tail_address)
                if not tail:raise RuntimeError('Connect Tailscale, then refresh.')
                chosen.append(tail)
            if not chosen:raise RuntimeError('Select a private network or connect Tailscale.')
            status.config(text='Starting SceneHub…')
            source.config(state='disabled')
            remote.config(state='disabled')
            reload.config(state='disabled')
            origin=await owner.start()
            for adapter,ip,net in chosen:
                srv=Gateway(ip,net,origin)
                await srv.start()
                active.append(srv)
            target['values']=[('Tailscale • away from home' if n==TAILNET else 'Home network')+'    '+ip for _,ip,n in chosen]
            target.current(0)
            target.pack(before=qr,pady=5)
            display()
            background.config(state='normal')
            start.config(text='Stop server')
            note.config(text='Choose a connection above the QR. Scan with your camera and sign in to SceneHub. Hide this window to keep streaming. Run the start BAT again to reopen it.')
            status.config(text='Sharing enabled.')
        except Exception as exc:
            await stop()
            busy=False
            await refresh()
            status.config(text=str(exc) if isinstance(exc,RuntimeError) else 'Could not start. Check OpenSSL and TCP port '+str(PORT)+' on the chosen network.')
        finally:
            busy=False
            start.config(state='normal')

    def action(title,cmd,main=False):
        b=tk.Button(actions,text=title,bg='#cc334b' if main else '#30303d',fg='white',font=('Segoe UI',10,'bold'),
            padx=10,pady=7,relief='flat',command=cmd)
        b.pack(side='left',padx=4)
        return b
    start=action('Start server',lambda:asyncio.create_task(toggle()),True)
    background=action('Hide',hide)
    background.config(state='disabled')
    reload=action('Refresh',lambda:asyncio.create_task(refresh()))
    action('Quit',quit_server)
    try:
        asyncio.create_task(refresh())
        check=0
        while not closing or busy:
            app.update()
            if controls.pending('stop'):closing=True
            if controls.pending('show'):show()
            if active and not busy and asyncio.get_running_loop().time()>check:
                check=asyncio.get_running_loop().time()+4
                available=list(addresses())
                if any(s.net==TAILNET for s in active):available.append(await asyncio.to_thread(tail_address))
                if not await asyncio.to_thread(owner.alive) or any(
                        not any(a and (s.ip,s.net)==a[1:] for a in available) for s in active):
                    await toggle()
                    show()
                    status.config(text='Backend or network changed. Sharing stopped. Restart when ready.')
                else:
                    for srv in active:srv.purge()
                    status.config(text='Server running   •   '+str(sum(len(s.sessions) for s in active))+' connected   •   '+('Background backend' if owner.process else 'Using open desktop'))
            await asyncio.sleep(.10 if app.state()=='withdrawn' else .035)
    finally:
        await stop()
        app.destroy()

def main():
    controls=Controls()
    if '--stop' in sys.argv:
        if not controls.notify('stop'):print('SceneHub Server is already stopped.')
    elif '--background' in sys.argv:
        try:
            if controls.register():asyncio.run(serve(controls))
        except Exception as ex:
            messagebox.showerror('SceneHub Server','Could not start server controls. '+str(ex)[:220])
        finally:controls.close()
    elif not controls.notify('show'):
        # The UI owns the server lifetime even after the launching terminal exits.
        exe=Path(sys.executable).with_name('pythonw.exe')
        subprocess.Popen([str(exe if exe.exists() else sys.executable),'-B',str(Path(__file__).resolve()),'--background'],
            cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)

if __name__=='__main__':main()
