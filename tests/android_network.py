"""Private routing and permission checks. Does not bind any network address."""
import asyncio, json, sys
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,'windows/android_pc')
import gateway as g

async def run():
    ip='100.70.15.1'
    info=dict(BackendState='Running',TailscaleIPs=[ip])
    def status(*a,**kw):
        assert a[0][1:]==['status','--json']
        return SimpleNamespace(stdout=json.dumps(info).encode())
    with patch.object(g.Path,'is_file',return_value=True),patch.object(g.subprocess,'run',side_effect=status),\
            patch.object(g.psutil,'net_if_addrs',return_value={'VPN':[SimpleNamespace(address=ip)]}):
        assert g.tail_address()==('Tailscale',ip,g.TAILNET)
        info['BackendState']='Stopped'
        assert g.tail_address() is None
        try:await g.Gateway(ip,g.TAILNET,'http://127.0.0.1:1').start()
        except RuntimeError as e:assert 'Tailscale' in str(e)
        else:raise AssertionError('Disconnected VPN was accepted')
        info['BackendState']='Running'
        info['TailscaleIPs']=['100.70.15.2']
        assert g.tail_address() is None
        info['TailscaleIPs']=[]
        info['Self']={'TailscaleIPs':[ip]}
        assert g.tail_address()==('Tailscale',ip,g.TAILNET)
    with patch.object(g.Path,'is_file',return_value=False):
        assert g.tail_address() is None
    for kind in ('trailer','teaser'):
        path='/api/generated-promos/3/'+kind
        assert g.allowed(path,'GET',False) and g.allowed(path,'POST',True)
        assert not g.allowed(path,'POST',False) and not g.allowed(path,'DELETE',True)
    assert not g.allowed('/api/generated-promos/1/other','POST',True)
    print('Passed Tailscale status, local adapter, offline, missing service and promo permission checks')

if __name__=='__main__':asyncio.run(run())
