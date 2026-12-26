import json, urllib.request as http, http.cookiejar, urllib.error
import urllib.request as req
base='http://127.0.0.1:7860'
def session():
    client=req.build_opener(req.ProxyHandler({}),req.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def fetch(path,data=None):
        r=req.Request(base+path,None if data is None else json.dumps(data).encode(),{'Content-Type':'application/json','X-FindIt':'1'})
        with client.open(r,timeout=30) as resp:
            return json.load(resp)
    return fetch
a,b=session(),session()
print(a('/healthz'))
assert len(a('/api/state')['items'])==len(b('/api/state')['items'])==6
item=a('/api/sample',{})['id']
matches=a(f'/api/rank/{item}?images=true')
print(matches)
assert matches[0]['id']==5
assert len(b('/api/state')['items'])==6
try: b(f'/api/photo/{item}')
except urllib.error.HTTPError as e: assert e.code==404
else: raise AssertionError()
a('/api/claim/5',dict(proof='Test mark on cap'))
a('/api/switch',{})
assert a('/api/state')['user']['name']=='Asha'
a('/api/review/1/Approved',{})
assert a('/api/state')['claims'][0]['status']=='Approved'
assert b('/api/state')['claims']==[]
print('Isolation and claims passed')
