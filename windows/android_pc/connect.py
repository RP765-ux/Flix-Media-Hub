import asyncio
import sys
import tkinter as tk
from tkinter import ttk
from gateway import HERE, Gateway, PORT, addresses, backend

sys.path.insert(0,str(next(HERE.glob('qrcode-*.whl'))))
import qrcode

async def main():
    window=tk.Tk()
    window.title('SceneHub  |  Connect Android')
    window.configure(bg='#111116')
    window.resizable(False,False)
    running=True
    server=None
    busy=False
    def close():
        nonlocal running
        running=False
    window.protocol('WM_DELETE_WINDOW',close)
    def label(text,size,fg='#eeeeef'):
        l=tk.Label(window,text=text,bg='#111116',fg=fg,font=('Segoe UI',size),wraplength=470,justify='center')
        l.pack(padx=18,pady=4)
        return l
    label('SCENEHUB    /    ANDROID',12,'#ff6372')
    label('Connect to local PC',21)
    label('Open SceneHub on this PC. Choose the private network your phone is using.',11)
    choices=list(addresses())
    select=ttk.Combobox(window,state='readonly',width=48,values=[a+'   '+ip for a,ip,_ in choices])
    select.pack(pady=10,padx=20)
    if choices:select.current(next((i for i,(a,_,_) in enumerate(choices) if 'wi-fi' in a.lower()),0))
    status=label('Sharing is off.' if choices else 'Connect to a private network and reopen this window.',10,'#c5c6ce')
    qr=tk.Label(window,bg='#111116',bd=0)
    qr.pack()
    code=label('',12)
    notice=label('Start only on a trusted network. Keep the pairing key private.',10,'#c5c6ce')
    async def toggle():
        nonlocal busy,server
        if busy:return
        busy=True
        button.configure(state='disabled')
        try:
            if server:
                await server.close()
                server=None
                select.configure(state='readonly')
                qr.configure(image='')
                qr.ref=None
                status.configure(text='Sharing is off.')
                code.configure(text='')
                notice.configure(text='Start only on a trusted network. Keep the pairing key private.')
                button.configure(text='Start sharing')
                return
            if select.current()<0:return
            adapter,ip,net=choices[select.current()]
            status.configure(text='Checking SceneHub…')
            try:
                origin=await asyncio.to_thread(backend)
            except Exception:
                status.configure(text='Open the SceneHub PC app and sign in first.')
                return
            srv=Gateway(ip,net,origin)
            await srv.start()
            server=srv
            select.configure(state='disabled')
            button.configure(text='Stop sharing')
            key=srv.pin[:16]+srv.code
            code.configure(text='PC address   '+ip+'\nPairing key   '+' '.join(key[i:i+4] for i in range(0,len(key),4)).upper())
            notice.configure(text='Scan with the phone camera to open SceneHub, or enter the address and pairing key in the app. Sign in with your own PC account. Closing this window disconnects all phones.')
            data='scenehub://connect?host='+ip+'&pin='+srv.pin+'&code='+srv.code
            matrix=qrcode.QRCode(border=4)
            matrix.add_data(data)
            cells=matrix.get_matrix()
            picture=tk.PhotoImage(width=len(cells),height=len(cells))
            picture.put(' '.join('{'+' '.join('#000000' if c else '#ffffff' for c in row)+'}' for row in cells))
            qr.ref=picture.zoom(4,4)
            qr.configure(image=qr.ref)
        except Exception as e:
            if server:
                await server.close()
                server=None
            status.configure(text='Could not start sharing. Check OpenSSL, the network address and port '+str(PORT)+'. '+type(e).__name__)
        finally:
            busy=False
            button.configure(state='normal')
    button=tk.Button(window,text='Start sharing',font=('Segoe UI',12,'bold'),fg='white',bg='#c61e36',padx=28,pady=8,relief='flat',command=lambda:asyncio.create_task(toggle()))
    button.pack(pady=16)
    try:
        check=0
        while running or busy:
            window.update()
            if server and not busy and asyncio.get_running_loop().time()>check:
                check=asyncio.get_running_loop().time()+3
                active=server
                active.purge()
                status.configure(text=f'Sharing on {server.ip}:{PORT}    •    {len(active.sessions)} connected')
                try:
                    valid=any(ip==active.ip and net==active.net for _,ip,net in addresses()) and await asyncio.to_thread(backend)==active.origin
                except Exception:
                    valid=False
                if server is active and not valid:
                    await toggle()
                    status.configure(text='PC network or SceneHub session changed. Sharing stopped.')
            await asyncio.sleep(.035)
    finally:
        if server:await server.close()
        window.destroy()

if __name__=='__main__':
    asyncio.run(main())
