"""Local-only classroom server. The private board never imports this module."""
import os
import sys
import secrets
import tempfile
from datetime import date
from pathlib import Path
import uvicorn
from fastapi import Depends, Request, Response

def main():
    if 'accounts' in sys.modules or 'app' in sys.modules:
        raise RuntimeError('Run classroom.py in a separate Python process.')
    with tempfile.TemporaryDirectory(prefix='findit-class-') as folder:
        os.environ['FINDIT_FRIENDS_DIR']=folder
        import app as board
        import accounts
        accounts.COOKIE='findit_classroom'
        board.app.state.classroom=True
        roles={}
        c=board.connect()
        try:
            with c:
                for role in ('asha','ravi'):
                    salt=secrets.token_bytes(16)
                    pw=secrets.token_urlsafe(20)
                    email=role+'@example.test'
                    roles[role]=dict(email=email,password=pw)
                    c.execute('INSERT INTO users(name,email,salt,pw) VALUES(?,?,?,?)',
                              (role.title(),email,salt,accounts.password_hash(pw,salt)))
                gallery=[('Canvas backpack','Bags'),('Steel bottle','Bottles'),
                         ('Wireless headphones','Electronics'),('Notebook','Books'),
                         ('Wallet','Accessories'),('Watch','Electronics')]
                for i,(title,category) in enumerate(gallery+[('My bottle','Bottles')]):
                    lost=i==len(gallery)
                    file='1-1.jpg' if lost else f'{i}-0.jpg'
                    query=board.insert(c,2 if lost else 1,
                        dict(kind='Lost' if lost else 'Found',title=title,category=category,
                             place='Library',day=str(date.today())),
                        (Path(__file__).resolve().parents[1]/'demo'/file).read_bytes())
        finally:
            c.close()

        @board.app.post('/api/class/{role}')
        def choose(role:str, request:Request, response:Response, c=Depends(board.connection)):
            board.require(role in roles,'Unknown role.',404)
            accounts.authenticate('login',roles[role],request,response,c)
            return {'query':query if role=='ravi' else None}

        print('Open http://127.0.0.1:8784/ and choose Ravi. Ctrl+C ends this temporary board.',flush=True)
        uvicorn.run(board.app,host='127.0.0.1',port=8784,proxy_headers=False,access_log=False)

if __name__=='__main__':
    main()
