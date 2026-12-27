import base64, sqlite3, asyncio
from pathlib import Path
from datetime import date,timedelta,datetime,timezone
import accounts
from fastapi import FastAPI, Request, Response, HTTPException, Depends
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
import sys
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from matching import photo, rank, foreground
import io

ROOT = Path(__file__).resolve().parent
app = FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
app.mount('/static',StaticFiles(directory=ROOT/'static'))
fields = """id,owner,kind,title,category,description,color,place,day,status,pic IS NOT NULL AS image,
    (SELECT count(*) FROM angles WHERE item=items.id) AS extras"""

def connect():
    c = sqlite3.connect(accounts.DATABASE,timeout=10,check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init():
    c = connect()
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE NOT NULL,name TEXT NOT NULL,salt BLOB NOT NULL,pw BLOB NOT NULL);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER REFERENCES users,expires REAL);
    CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires);

    CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,owner INTEGER REFERENCES users,kind TEXT,
        title TEXT,category TEXT,description TEXT,color TEXT,place TEXT,day TEXT,pic BLOB,vec BLOB,
        status TEXT DEFAULT 'Open');
    CREATE TABLE IF NOT EXISTS claims(id INTEGER PRIMARY KEY,item INTEGER REFERENCES items,
        claimant INTEGER REFERENCES users,proof TEXT,status TEXT DEFAULT 'Pending',UNIQUE(item,claimant));
    CREATE TABLE IF NOT EXISTS angles(item INTEGER REFERENCES items,slot INTEGER,pic BLOB,vec BLOB,
        PRIMARY KEY(item,slot));
    """)
    c.close()
init()

inference=asyncio.Semaphore(1)
if not accounts.CODE.exists():
    accounts.rotate_code()

def require(ok,msg='Access denied',code=400):
    if not ok:
        raise HTTPException(code,msg)

def connection():
    c = connect()
    try:
        yield c
    finally:
        c.close()

def current(request:Request,c=Depends(connection)):
    return accounts.viewer(request,c)

def member(u=Depends(current)):
    require(u,'Please sign in again.',401)
    return u['id']

def field(d,key,n=80,minimum=1):
    v = d.get(key,'')
    require(isinstance(v,str) and minimum<=len(v.strip())<=n,f'Check {key} ({minimum}–{n} characters).')
    return v.strip()

@app.middleware('http')
async def guard(request:Request,call_next):
    if request.method=='POST' and request.headers.get('x-findit')!='1':
        return Response(status_code=403)
    if request.method=='POST':
        size = request.headers.get('content-length','')
        maximum = 8500000 if request.url.path.startswith(('/api/items','/api/views/')) else 10000
        if not size.isdecimal() or len(size)>9 or int(size)>maximum:
            from fastapi.responses import JSONResponse
            return JSONResponse({'detail':'Request too large. Use smaller images.'},413)
    if request.url.path.startswith(('/api/items','/api/preview/','/api/views/','/api/rank/')):
        async with inference:
            r = await call_next(request)
    else:
        r = await call_next(request)
    r.headers['Cache-Control']='no-store'
    r.headers['Content-Security-Policy']="default-src 'self'; img-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'"
    return r

@app.get('/')
def home():
    return FileResponse(ROOT/'static/index.html')

@app.get('/healthz')
def health():
    return {'status':'ready'}

@app.post('/api/account/{action}')
def account(action:str,d:dict,request:Request,response:Response,c=Depends(connection)):
    return accounts.authenticate(action,d,request,response,c)

@app.get('/api/state')
def state(c=Depends(connection),u=Depends(current)):
    if not u:
        return dict(user=None,items=[],claims=[],recovered=0, classroom=getattr(app.state,'classroom',False))
    uid=u['id']
    items=c.execute(f"SELECT {fields} FROM items WHERE status='Open' OR owner=? OR id IN (SELECT item FROM claims WHERE claimant=? AND status='Approved') ORDER BY id DESC",(uid,uid))
    claims=c.execute("""SELECT claims.*,items.title,items.owner,users.name,
        CASE WHEN claims.status='Approved' THEN users.email END AS contact
        FROM claims JOIN items ON items.id=claims.item JOIN users ON users.id=
        CASE WHEN claimant=? THEN owner ELSE claimant END
        WHERE owner=? OR claimant=? ORDER BY claims.id DESC""",(uid,uid,uid))
    return dict(user=dict(u) if u else None,items=list(map(dict,items)),claims=list(map(dict,claims)),
                recovered=c.execute("SELECT count(*) FROM items WHERE status='Recovered'").fetchone()[0])

@app.get('/api/photo/{item}')
def image(item:int,c=Depends(connection),slot:int=0,uid=Depends(member)):
    allowed=c.execute("""SELECT 1 FROM items WHERE id=? AND
       (status='Open' OR owner=? OR EXISTS
       (SELECT 1 FROM claims WHERE item=items.id AND claimant=? AND status='Approved'))""",
       (item,uid,uid)).fetchone()
    require(allowed,'Photo unavailable',404)
    r=(c.execute('SELECT pic FROM angles WHERE item=? AND slot=?',(item,slot)) if slot else
       c.execute('SELECT pic FROM items WHERE id=?',(item,))).fetchone()
    require(r and r[0],'Photo unavailable',404)
    return Response(r[0],media_type='image/jpeg')

@app.get('/api/preview/{item}')
def preview(item:int,slot:int=0,uid=Depends(member),c=Depends(connection)):
    require(c.execute('SELECT id FROM items WHERE id=? AND owner=?',(item,uid)).fetchone(),
            'Report unavailable.',403)
    im,isolated=foreground(image(item,c,slot,uid).body)
    im.thumbnail((480,480))
    buf=io.BytesIO()
    im.save(buf,'JPEG',quality=90)
    return dict(isolated=isolated,src='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode())

def insert(c,uid,d,data):
    kind=field(d,'kind')
    require(kind in ('Lost','Found'),'Invalid report type.')
    day=field(d,'day',10)
    try:
        require(date.fromisoformat(day)<=(datetime.now(timezone.utc)+timedelta(hours=14)).date(),'Date cannot be in the future.')
    except ValueError:
        raise HTTPException(400,'Invalid date.')
    pic=vec=None
    if data:
        try:
            pic,vec=photo(data)
        except (ValueError,OSError,SyntaxError,OverflowError):
            raise HTTPException(400,'Choose a valid JPEG, PNG or WebP up to 2 megapixels.')
    return c.execute("""INSERT INTO items(owner,kind,title,category,description,color,place,day,pic,vec)
        VALUES(?,?,?,?,?,?,?,?,?,?)""",(uid,kind,field(d,'title'),field(d,'category'),field(d,'description',600,0),
        field(d,'color',35,0),field(d,'place'),day,pic,vec)).lastrowid

def uploads(d):
    files=d.get('photos') or ([d['photo']] if d.get('photo') else [])
    require(isinstance(files,list) and len(files)<=3,'Select up to three photos.')
    try:
        return [base64.b64decode(field({'photo':s},'photo',8400000),validate=True) for s in files]
    except ValueError:
        raise HTTPException(400,'Invalid image.')

def add_views(c,item,files):
    count=c.execute('SELECT count(*) FROM angles WHERE item=?',(item,)).fetchone()[0]
    require(count+len(files)<=2,'A report can have up to three photos.')
    for slot,data in enumerate(files,count+1):
        try:
            pic,vec=photo(data)
        except (ValueError,OSError,SyntaxError,OverflowError):
            raise HTTPException(400,'Invalid extra photo. Use JPEG, PNG or WebP.')
        c.execute('INSERT INTO angles VALUES(?,?,?,?)',(item,slot,pic,vec))

@app.post('/api/items')
def report(d:dict,uid=Depends(member),c=Depends(connection)):
    files=uploads(d)
    with c:
        item=insert(c,uid,d,files[0] if files else None)
        add_views(c,item,files[1:])
        return dict(id=item)

@app.post('/api/views/{item}')
def more_views(item:int,d:dict,uid=Depends(member),c=Depends(connection)):
    files=uploads(d)
    require(files,'Select a photo first.')
    with c:
        c.execute('BEGIN IMMEDIATE')
        require(c.execute("SELECT id FROM items WHERE id=? AND owner=? AND status='Open' AND pic IS NOT NULL",
                          (item,uid)).fetchone(),'Report unavailable.',403)
        add_views(c,item,files)
    return dict(id=item)

@app.get('/api/rank/{item}')
def matches(item:int,uid=Depends(member),c=Depends(connection),images:bool=False):
    q=c.execute("SELECT * FROM items WHERE id=? AND owner=?",(item,uid)).fetchone()
    require(q,'Report unavailable.',404)
    candidates=c.execute("""SELECT id,title,description,color,place,vec FROM items
        WHERE owner!=? AND kind!=? AND status='Open' ORDER BY id DESC""",
        (uid,q['kind'])).fetchall()
    q=dict(q)
    candidates=list(map(dict,candidates))
    rows={r['id']:r for r in [q]+candidates}
    for extra in c.execute('SELECT item,vec FROM angles'):
        if extra['item'] in rows:
            rows[extra['item']]['vec']+=extra['vec']
    if images:
        return rank(q,candidates,{'image':1})[:5]
    return rank(q,candidates)[:5]

@app.post('/api/claim/{item}')
def claim(item:int,d:dict,uid=Depends(member),c=Depends(connection)):
    with c:
        c.execute('BEGIN IMMEDIATE')
        r=c.execute("SELECT * FROM items WHERE id=? AND kind='Found' AND status='Open' AND owner!=?",(item,uid)).fetchone()
        require(r,'This item is unavailable.')
        try:
            c.execute("INSERT INTO claims(item,claimant,proof) VALUES(?,?,?)",(item,uid,field(d,'proof',500,10)))
        except sqlite3.IntegrityError:
            raise HTTPException(409,'You have already claimed this item.')
    return {}

@app.post('/api/review/{claim_id}/{decision}')
def review(claim_id:int,decision:str,uid=Depends(member),c=Depends(connection)):
    with c:
        c.execute('BEGIN IMMEDIATE')
        row=c.execute("""SELECT item FROM claims JOIN items ON items.id=item WHERE claims.id=?
                      AND owner=? AND claims.status='Pending' AND items.status='Open'""",(claim_id,uid)).fetchone()
        require(row and decision in ('Approved','Rejected'),'Claim unavailable.')
        c.execute('UPDATE claims SET status=? WHERE id=?',(decision,claim_id))
        if decision=='Approved':
            c.execute("UPDATE items SET status='Reserved' WHERE id=?",row)
            c.execute("UPDATE claims SET status='Rejected' WHERE item=? AND status='Pending'",row)
    return {}

@app.post('/api/close/{item}')
def close_report(item:int,uid=Depends(member),c=Depends(connection)):
    with c:
        require(c.execute("UPDATE items SET status='Recovered' WHERE id=? AND owner=? AND status!='Recovered'",(item,uid)).rowcount,'Report unavailable.',403)
        c.execute("UPDATE claims SET status='Rejected' WHERE item=? AND status='Pending'",(item,))
    return {}

if __name__=='__main__':
    uvicorn.run(app,host='127.0.0.1',port=8780,proxy_headers=False,access_log=False)

