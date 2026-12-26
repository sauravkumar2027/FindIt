"""One disposable board per browser. Run exactly one Uvicorn worker."""
import asyncio
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from pathlib import Path
import secrets
import shutil
import tempfile
import time

from fastapi.responses import JSONResponse

storage = tempfile.TemporaryDirectory(prefix="findit-demo-")
root = Path(storage.name)
template = root / "starter.db"
active_db = ContextVar("active_db", default=template)
boards = {}
busy = set()
inference = asyncio.Semaphore(1)
lifetime = 1800

def purge():
    for key, deadline in list(boards.items()):
        if deadline <= time.monotonic() and key not in busy:
            try:
                (root / (key + ".db")).unlink(missing_ok=True)
            except PermissionError:
                continue
            boards.pop(key,None)

async def cleanup():
    while True:
        await asyncio.sleep(60)
        purge()

@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(cleanup())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task

async def isolate(request, call_next):
    path = request.url.path
    if not path.startswith('/api/'):
        return await call_next(request)
    key = request.cookies.get('board','')
    purge()
    new = key not in boards
    if new:
        if path != '/api/state':
            return JSONResponse({'detail':'Demo expired. Reload to start again.'},401)
        if len(boards) >= 80:
            return JSONResponse({'detail':'All demo slots are busy. Try again later.'},503)
        key = secrets.token_urlsafe(32)
        shutil.copyfile(template,root/(key+'.db'))
    boards[key] = time.monotonic()+lifetime
    token = active_db.set(root/(key+'.db'))
    heavy = path.startswith(('/api/items','/api/preview/','/api/views/','/api/sample'))
    if request.method=='POST':
        size = request.headers.get('content-length','')
        if not size.isdecimal() or len(size)>9 or int(size)> (8500000 if heavy else 10000):
            active_db.reset(token)
            return JSONResponse({'detail':'Request too large. Try a smaller photo.'},413)
    try:
        if heavy:
            if key in busy or len(busy)>=4:
                return JSONResponse({'detail':'Model busy. Retry in a few seconds.'},429)
            busy.add(key)
            try:
                async with inference:
                    response = await call_next(request)
            finally:
                busy.discard(key)
        else:
            response = await call_next(request)
        if new:
            response.set_cookie('board',key,httponly=True,samesite='lax',
                secure=request.url.hostname not in ('127.0.0.1','localhost'))
        return response
    finally:
        active_db.reset(token)
