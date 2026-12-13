"""Edition policy loaded inside the Windows API at application startup."""
def enable_neutral(app, scraper):
    import json
    from starlette.responses import JSONResponse
    initial=scraper._config
    def config(*args,**kw):
        return {**initial(*args,**kw),'default_provider':'tmdb'}
    scraper._config=config

    class ProviderPolicy:
        def __init__(self,app):
            self.app=app
        async def __call__(self,scope,receive,send):
            path=scope.get('path','')
            if scope['type']!='http' or not path.startswith('/api/metadata/'):
                return await self.app(scope,receive,send)
            async def blocked():
                await JSONResponse({'detail':'This edition supports TMDB and local records.'},403)(scope,receive,send)
            if path.startswith('/api/metadata/extended-source-') or path.endswith(('/repair-performer-aliases','/alternate-actor-profile')):
                return await blocked()
            if scope['method']=='POST' and path.endswith(('/config','/provider-search','/auto-scrape','/search-selected','/custom-metadata/save','/apply-selected','/candidate-preview')):
                buf=bytearray()
                while True:
                    packet=await receive()
                    if packet['type']=='http.disconnect':return
                    buf.extend(packet.get('body',b''))
                    if len(buf)>16*1024*1024:return await blocked()
                    if not packet.get('more_body'):break
                try:body=json.loads(buf or b'{}')
                except (ValueError,UnicodeError):return await blocked()
                def excluded(obj):
                    if isinstance(obj,list):return any(excluded(v) for v in obj)
                    if not isinstance(obj,dict):return False
                    if any(str(obj.get(key,'')).casefold() in {'tpdb','stashdb','iafd','iafd_manual','adult','theporndb'}
                           for key in ('provider','default_provider','content_type','source','template')):return True
                    return any(excluded(v) for v in obj.values() if isinstance(v,(dict,list)))
                if excluded(body):return await blocked()
                if isinstance(body,dict) and path.endswith('/config'):
                    body['default_provider']='tmdb'
                    for key in ('token','stashdb_api_key','clear_token','clear_stashdb_api_key'):body.pop(key,None)
                    buf=json.dumps(body).encode()
                sent=False
                async def replay():
                    nonlocal sent
                    if sent:return await receive()
                    sent=True
                    return {'type':'http.request','body':bytes(buf),'more_body':False}
                return await self.app(scope,replay,send)
            return await self.app(scope,receive,send)
    app.add_middleware(ProviderPolicy)
