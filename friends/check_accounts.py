"""Restart and verify two real HTTP sessions against an isolated temporary board."""
import base64, http.cookiejar, json, os, secrets, socket, subprocess, sys
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import time, urllib.request, urllib.error

ROOT=Path(__file__).resolve().parent

@contextmanager
def serve(folder):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}/'
    # Launch the interpreter directly so Windows stops the actual server.
    env=dict(os.environ,FINDIT_FRIENDS_DIR=str(folder),PYTHONPATH=os.pathsep.join(sys.path))
    process=subprocess.Popen([getattr(sys,'_base_executable',sys.executable),'-m','uvicorn',
                              'app:app','--port',str(port),'--no-access-log','--log-level','error'],
                             cwd=ROOT,env=env)
    try:
        for i in range(600):
            if process.poll() is not None:
                raise RuntimeError('Server failed to start')
            try:
                with socket.create_connection(('127.0.0.1',port),timeout=.25):
                    break
            except OSError:
                time.sleep(.15)
        else:
            raise RuntimeError('Timed out starting the test server.')
        yield url+'api/'
    finally:
        process.terminate()
        process.wait(timeout=30)

def session(base):
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),
        urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def call(route,data=None,expect=200):
        request=urllib.request.Request(base+route,None if data is None else json.dumps(data).encode(),
             {'X-FindIt':'1','Content-Type':'application/json'})
        try:
            with client.open(request,timeout=60) as r:
                assert r.status==expect, (route,r.status,expect)
                return r.read() if r.headers.get_content_type()=='image/jpeg' else json.load(r)
        except urllib.error.HTTPError as e:
            assert e.code==expect,(route,e.code,expect)
    return call

def run():
    with TemporaryDirectory() as folder:
        def credentials(n):
            return dict(name=n,email=n+'@example.test',password=secrets.token_urlsafe(16))
        first,second=credentials('one'),credentials('two')
        with serve(folder) as url:
            a,b,guest=session(url),session(url),session(url)
            code=(Path(folder)/'signup-code.txt').read_text().strip()
            assert not guest('state')['classroom']
            guest('class/ravi',{},404)
            guest('account/register',dict(first,code='invalid'),403)
            for client,user in [(a,first),(b,second)]:
                client('account/register',dict(user,code=code))
            guest('account/register',dict(first,code=code),409)
            img=base64.b64encode((ROOT.parent/'demo/1-0.jpg').read_bytes()).decode()
            item=a('items',dict(kind='Found',title='Steel bottle',category='Bottles',
                  place='Library',day=str(date.today()),photos=[img]))['id']
            assert not guest('state')['items']
            guest('photo/'+str(item),expect=401)
            assert b('state')['items'][0]['id']==item
            original=b('photo/'+str(item))
            b('close/'+str(item),{},403)
            b('claim/'+str(item),dict(proof='Small mark under cap'))
            assert a('state')['claims'][0]['contact'] is None
            a('account/logout',{})
            assert not a('state')['user']
            print('PASS: code, duplicate email, separate sign-ins, privacy, photo sharing, claim and logout')
        with serve(folder) as url:
            a,b=session(url),session(url)
            a('account/login',dict(first,password='wrong-password'),401)
            a('account/login',first)
            b('account/login',second)
            assert b('photo/'+str(item))==original
            claim=a('state')['claims'][0]
            a('review/'+str(claim['id'])+'/Approved',{})
            assert b('state')['claims'][0]['contact']==first['email']
            a('close/'+str(item),{})
            assert a('state')['items'][0]['status']=='Recovered'
            print('PASS: database survived restart, photo identical, approval, contact and recovery')
if __name__=='__main__':
    run()
