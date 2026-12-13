"""Authenticated LAN and private Tailscale access to the SceneHub backend."""
import asyncio
import hashlib
import hmac
import ipaddress
import json
import os
import re
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
from aiohttp import ClientSession, ClientTimeout, DummyCookieJar, web
from yarl import URL

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from tools.enhancement.credits import build_index

def backend():
    from standalone import Backend
    _,origin=Backend(ROOT).existing()
    if not origin:raise RuntimeError('Start the desktop app first.')
    return origin

PORT = 8444
LIFETIME = 4 * 60 * 60
PRIVATE = tuple(ipaddress.ip_network(n) for n in ('10.0.0.0/8','192.168.0.0/16','172.16.0.0/12'))
TAILNET=ipaddress.ip_network('100.64.0.0/10')

def tail_address():
    # A CGNAT address alone is insufficient. Verify the local Tailscale service
    # and ensure the address belongs to its connected interface.
    cli=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Tailscale/tailscale.exe'
    if not cli.is_file():return None
    try:
        proc=subprocess.run([str(cli),'status','--json'],capture_output=True,timeout=4,
            check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        info=json.loads(proc.stdout)
        if info.get('BackendState')!='Running':return None
        ips=info.get('TailscaleIPs',[]) or info.get('Self',{}).get('TailscaleIPs',[])
        for name,entries in psutil.net_if_addrs().items():
            for addr in entries:
                if addr.address in ips and ipaddress.ip_address(addr.address) in TAILNET:
                    return ('Tailscale',addr.address,TAILNET)
    except (ValueError,OSError,subprocess.SubprocessError):pass
    return None
# No host control, local file picker, program installation, account administration
# or desktop player credentials on the mobile channel.
READ = set('library continue-watching favourites custom-libraries movies scenes actors directors actor-image-library actor-appearance positions random-queue search preview-behavior preview-settings poster-settings settings status stats shorts metadata generated-promos generated-promo-media scene-posters movie-posters video-luts plugins'.split())
WRITE = set('favourites custom-libraries continue-watching positions random-queue shorts preview-session library'.split())
ADMIN = set('metadata actor-image-library actor-appearance movie-posters scene-posters preview-settings preview-cache poster-settings scan'.split())

def addresses():
    for adapter, entries in psutil.net_if_addrs().items():
        for entry in entries:
            if not entry.netmask or entry.family.name != 'AF_INET':
                continue
            ip = ipaddress.ip_address(entry.address)
            net = ipaddress.ip_network((entry.address, entry.netmask), strict=False)
            if any(ip in n and net.subnet_of(n) for n in PRIVATE):
                yield adapter, str(ip), net

def certificate(ip):
    ip = str(ipaddress.IPv4Address(ip))
    exe = shutil.which('openssl') or str(Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Git/usr/bin/openssl.exe')
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    with tempfile.TemporaryDirectory() as temp:
        key = Path(temp)/'key.pem'
        cert = Path(temp)/'cert.pem'
        config = Path(temp)/'cert.cnf'
        config.write_text('[req]\ndistinguished_name=dn\nx509_extensions=ext\nprompt=no\n[dn]\nCN=SceneHub\n[ext]\nsubjectAltName=IP:'+ip+'\nbasicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n')
        subprocess.run([exe,'req','-new','-x509','-nodes','-newkey','rsa:2048','-days','90',
                        '-config',str(config),'-keyout',str(key),'-out',str(cert)],
                       capture_output=True, check=True, timeout=20,
                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        ctx.load_cert_chain(cert, key)
        pin = hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
    return ctx,pin

def allowed(path,method,admin):
    if not path.startswith('/api/') or any(t in path for t in ('\\','%','..','//','\x00')):
        return False
    seg = path.split('/')[2:]
    if not seg or any(s in ('','.','pmc-source','pmc-subtitle-source','desktop-asset','mpv','import-folder') for s in seg):
        return False
    if path in ('/api/auth/status','/api/auth/logout'):
        return method == ('GET' if path.endswith('status') else 'POST')
    if path.startswith('/api/playback/'):
        return path in ('/api/playback/start','/api/playback/stop','/api/playback/ping','/api/playback/engine-decision','/api/playback/subtitles/scene-track')
    if method in ('GET','HEAD'):
        if path in ('/api/folder-catalog','/api/media-roots'):return admin
        return seg[0] in READ and (admin or not path.startswith('/api/metadata/config'))
    if method not in ('POST','DELETE','PUT','PATCH'):
        return False
    if path == '/api/metadata/actor-profile-photos':
        return method=='POST'
    if seg[0]=='generated-promos':
        return admin and method=='POST' and len(seg)==3 and seg[1].isdigit() and seg[2] in ('trailer','teaser')
    if seg[0]=='scenes' and len(seg)>2 and seg[1].isdigit():
        return seg[2] in {'transcode','preview','positions','position-marks','subtitles','thumbnail','poster','shorts-transcode',
            'clip-transcode','lut-transcode','track-transcode','live-english-subtitles','transcribe-english'}
    if seg[0]=='movies' and len(seg)>2 and seg[1].isdigit():
        return seg[2] in {'poster','preview','generated-promos'} or (admin and seg[2] in {'clip-cast','refresh'})
    if path in ('/api/positions/catalog/import','/api/positions/catalog/reset','/api/metadata/extended-source-import-file'):
        return False
    return seg[0] in WRITE or (admin and seg[0] in ADMIN)

def problem(text,status=403):
    return web.json_response({'detail':text}, status=status, headers={'Cache-Control':'no-store'})

class Gateway:
    def __init__(self, ip, net, origin, port=PORT):
        self.ip, self.net, self.origin, self.port = ip,net,origin,port
        self.sessions, self.attempts = {},{}
        self.gallery_slots=asyncio.Semaphore(3)
        self.code = secrets.token_hex(4)
        self.runner = None

    async def start(self):
        if self.net==TAILNET and await asyncio.to_thread(tail_address)!=('Tailscale',self.ip,TAILNET):
            raise RuntimeError('Sign in to Tailscale on the PC first.')
        ctx,self.pin = await asyncio.to_thread(certificate,self.ip)
        self.client = ClientSession(cookie_jar=DummyCookieJar(),auto_decompress=False,
            timeout=ClientTimeout(total=None,sock_connect=8,sock_read=120),
            headers={'Accept-Encoding':'identity'})
        app = web.Application(client_max_size=25*1024*1024)
        app.router.add_route('*','/{path:.*}',self.handle)
        self.runner = web.AppRunner(app, access_log=None, shutdown_timeout=1, handler_cancellation=True)
        try:
            await self.runner.setup()
            await web.TCPSite(self.runner,self.ip,self.port,ssl_context=ctx).start()
        except Exception:
            await self.close()
            raise

    async def close(self):
        self.sessions.clear()
        if self.runner:
            await self.runner.cleanup()
        if hasattr(self,'client'):
            await self.client.close()

    def purge(self):
        for k,(expiry,_,_) in tuple(self.sessions.items()):
            if expiry <= time.monotonic():
                self.sessions.pop(k,None)

    async def login(self,r):
        now=time.monotonic()
        if now-self.attempts.get(r.remote,-10)<2:
            return problem('Wait two seconds and retry.',429)
        self.attempts[r.remote]=now
        if not r.content_length or r.content_length>4096:
            return problem('Invalid sign-in request.',400)
        try:
            body=await r.json()
            if not isinstance(body,dict) or not all(isinstance(body.get(k),str) for k in ('username','password','code')):
                raise ValueError()
        except (ValueError,TypeError):
            return problem('Invalid sign-in request.',400)
        if not hmac.compare_digest(body['code'].lower().encode(),self.code.encode()):
            return problem('Check the current pairing code on your PC.',401)
        async with self.client.post(self.origin+'/api/auth/login',
            json={k:body[k] for k in ('username','password')},allow_redirects=False) as res:
            if res.status!=200 or not res.cookies:
                return problem('Check your SceneHub username and password.',401)
            cookies={k:v.value for k,v in res.cookies.items()}
        async with self.client.get(self.origin+'/api/auth/status',cookies=cookies,allow_redirects=False) as res:
            data=await res.json()
            if not data.get('authenticated'):
                return problem('SceneHub did not accept the session.',401)
            user=data['user']
        token=secrets.token_urlsafe(32)
        self.sessions[token]=(now+LIFETIME,cookies,user.get('is_admin') is True)
        return web.json_response({'session':token,'username':user['username']},headers={'Cache-Control':'no-store'})

    async def gallery(self,r,cookies,token):
        # Authorize through the desktop session on every call, including after account deletion.
        async with self.client.get(self.origin+'/api/auth/status',cookies=cookies,allow_redirects=False) as res:
            if res.status!=200:return problem('Reconnect to this PC.',401)
            data=await res.json()
            if not data.get('authenticated'):return problem('Reconnect to this PC.',401)
            user=data['user']['username']
        try:
            body=await r.json()
            op,args=body['op'],body['args']
            if not isinstance(args,dict) or op not in ('actorCredits','list','categories','get','category','add','delete'):
                raise ValueError()
            query=dict(user=user,op=op)
            if op in ('get','delete'):
                query['id']=int(args['id'])
            elif op=='category':
                query['name']=str(args['name'])
            elif op=='add':
                m=args['metadata']
                if m['file']['type'] not in ('image/jpeg','image/png','image/webp','image/gif','image/avif') or not m['thumb'].startswith('data:image/webp;base64,'):
                    raise ValueError()
                if len(json.dumps(m))>512000:raise ValueError()
                query.update(metadata=m,content=args['content'])
        except (TypeError,KeyError,ValueError,AttributeError):
            return problem('Invalid gallery request.',400)
        if op=='actorCredits':
            # Recheck membership for every request, including after a library edit.
            # Read the local cast in parallel with the authorized movie list.
            async def visible_movies():
                async with self.client.get(self.origin+'/api/library',cookies=cookies,allow_redirects=False) as res:
                    if res.status!=200:return None
                    return {m['id'] for m in (await res.json())['movies']}
            async with self.gallery_slots:
                try:
                    visible,index=await asyncio.gather(visible_movies(),asyncio.to_thread(build_index,ROOT))
                except Exception:
                    return problem('PC cast index unavailable.',503)
            if token not in self.sessions or visible is None:return problem('Reconnect to this PC.',401)
            for actor in index['actors']:
                actor['movies']=[m for m in actor['movies'] if m in visible]
            index['actors']=[a for a in index['actors'] if a['movies']]
            return web.json_response(index,headers={'Cache-Control':'no-store'})
        async with self.gallery_slots:
            if token not in self.sessions:return problem('Session expired.',401)
            try:
                root=ROOT
                result=await asyncio.to_thread(subprocess.run,
                    [sys.executable,'-I','-B',str(root/'tools/enhancement/library_store.py')],cwd=root,
                    input=json.dumps(query).encode(),capture_output=True,timeout=30,
                    creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
            except (OSError,subprocess.SubprocessError):
                return problem('PC gallery unavailable.',503)
        if token not in self.sessions:return problem('Session expired.',401)
        return web.Response(body=result.stdout,content_type='application/json',headers={'Cache-Control':'no-store'})

    async def handle(self,r):
        if not r.remote or ipaddress.ip_address(r.remote) not in self.net or r.host!=f'{self.ip}:{self.port}' or 'Origin' in r.headers:
            return problem('Local Android connections only.')
        self.purge()
        if not r.raw_path.startswith('/') or r.raw_path.startswith('//'):return problem('Invalid request.')
        if r.path=='/connect' and r.method=='POST':
            if self.net==TAILNET and await asyncio.to_thread(tail_address)!=('Tailscale',self.ip,TAILNET):
                return problem('This server requires a connected Tailscale network.',403)
            return await self.login(r)
        auth=r.headers.get('Authorization','')
        token=auth[7:] if auth.startswith('Bearer ') else ''
        current=self.sessions.get(token)
        if not current:
            return problem('Reconnect to this PC.',401)
        expiry,cookies,admin=current
        if r.method=='GET' and r.path=='/api/network':
            return web.json_response({'urls':[]})
        if r.method=='GET' and r.path=='/api/folder-catalog' and not admin:
            return web.json_response({'folders':[]})
        if r.path=='/api/mobile/gallery' and r.method=='POST':
            return await self.gallery(r,cookies,token)
        if not allowed(r.path,r.method,admin):
            return problem('This action requires the desktop app.')
        if r.path=='/api/auth/logout':
            self.sessions.pop(token,None)
        if r.path=='/api/settings/player-preference':
            return web.json_response({'active_player_engine':'browser'})
        headers={k:r.headers[k] for k in ('Range','If-Range','Content-Type','Accept') if k in r.headers}
        payload=await r.read() if r.method not in ('GET','HEAD') else None
        async with self.client.request(r.method,URL(self.origin+r.raw_path,encoded=True),
                cookies=cookies,headers=headers,data=payload,allow_redirects=False) as upstream:
            if upstream.status==401:
                self.sessions.pop(token,None)
            if 300<=upstream.status<400:
                return problem('External redirects are unavailable.',502)
            headers={k:upstream.headers[k] for k in ('Content-Type','Content-Length','Content-Range','Accept-Ranges','Content-Encoding') if k in upstream.headers}
            headers.update({'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
            reply=web.StreamResponse(status=upstream.status,headers=headers)
            try:
                await reply.prepare(r)
                if r.method!='HEAD':
                    async for chunk in upstream.content.iter_chunked(131072):
                        if r.path!='/api/auth/logout' and (token not in self.sessions or time.monotonic()>=expiry):
                            break
                        await reply.write(chunk)
            except ConnectionResetError:
                # The phone discarded an in-flight range during a seek or clip switch.
                if r.transport and not r.transport.is_closing():raise
                reply.force_close()
            return reply
