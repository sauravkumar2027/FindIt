"""Shared local storage and account sessions for a single FindIt host."""
import hashlib, hmac, os, re, secrets, sqlite3, time, threading
from collections import defaultdict, deque
from pathlib import Path
from fastapi import HTTPException, Request, Response

DATA = Path(os.environ.get("FINDIT_FRIENDS_DIR", Path(__file__).resolve().parent / "data"))
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
DATABASE = DATA / "friends.db"
CODE = DATA / "signup-code.txt"
COOKIE = "findit_friends"
TTL = 7 * 24 * 3600
failures = defaultdict(deque)
lock = threading.Lock()

def rotate_code():
    code = secrets.token_hex(6).upper()
    temp = CODE.with_suffix('.tmp')
    temp.write_text(code + '\n', encoding='ascii')
    temp.replace(CODE)

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def password_hash(password, salt):
    return hashlib.pbkdf2_hmac('sha256',password.encode(),salt,600000)

def viewer(request, c):
    token = request.cookies.get(COOKIE)
    if not token:
        return None
    return c.execute("""SELECT users.id,name,email FROM users JOIN sessions ON users.id=uid
                      WHERE token=? AND expires>?""",(digest(token),time.time())).fetchone()

def authenticate(action: str, d: dict, request: Request, response: Response, c):
    old = digest(request.cookies.get(COOKIE,''))
    if action == 'logout':
        with c:
            c.execute("DELETE FROM sessions WHERE token=?", (old,))
        response.delete_cookie(COOKIE,path='/')
        return {}
    if action not in ('register','login'):
        raise HTTPException(404,'Unknown action.')
    ip = request.client.host if request.client else 'local'
    now = time.monotonic()
    with lock:
        attempts = failures[ip]
        while attempts and now-attempts[0]>120:
            attempts.popleft()
        if len(attempts)>=12:
            raise HTTPException(429,'Too many attempts. Wait two minutes before trying again.')
        attempts.append(now)
    def read(key):
        value = d.get(key,'')
        return value.strip() if isinstance(value,str) else ''
    email = read('email').casefold()
    password = d.get('password')
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email) or len(email)>180:
        raise HTTPException(400,'Enter a valid email address.')
    if not isinstance(password,str) or not 8<=len(password)<=128 or not password.strip():
        raise HTTPException(400,'Choose a password of 8 to 128 characters.')
    if action == 'register':
        supplied=read('code').upper().encode()
        expected=CODE.read_bytes().strip()
        if not expected or not hmac.compare_digest(supplied,expected):
            raise HTTPException(403,'Incorrect signup code. Ask the board owner for the current code.')
        name=read('name')
        if not 1<=len(name)<=50:
            raise HTTPException(400,'Enter a display name of up to 50 characters.')
        salt=secrets.token_bytes(16)
        hashed=password_hash(password,salt)
    else:
        user=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
        computed=password_hash(password,user['salt'] if user else bytes(16))
        if not user or not hmac.compare_digest(computed,user['pw']):
            raise HTTPException(401,'Incorrect email or password.')
    token=secrets.token_urlsafe(32)
    with c:
        if action=='register':
            try:
                uid=c.execute('INSERT INTO users(name,email,salt,pw) VALUES(?,?,?,?)',
                              (name,email,salt,hashed)).lastrowid
            except sqlite3.IntegrityError:
                raise HTTPException(409,'Email already registered. Sign in instead.')
        else:
            uid=user['id']
        c.execute('DELETE FROM sessions WHERE token=? OR expires<=?',(old,time.time()))
        c.execute('INSERT INTO sessions(token,uid,expires) VALUES(?,?,?)',
                  (digest(token),uid,time.time()+TTL))
    with lock:
        failures.pop(ip,None)
    response.set_cookie(COOKIE,token,httponly=True,samesite='strict',secure=request.url.scheme=='https',max_age=TTL)
    return {}
