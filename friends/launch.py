"""Start FindIt, manage invitations, or take a consistent SQLite backup."""
from datetime import datetime
import ipaddress
import socket
import sqlite3
import sys
import threading
import webbrowser
import accounts
import uvicorn

def run():
    mode=sys.argv[1] if len(sys.argv)>1 else 'local'
    if mode=='rotate':
        accounts.rotate_code()
        print('New signup code:',accounts.CODE.read_text().strip())
        return
    if mode=='backup':
        if not accounts.DATABASE.is_file():
            raise SystemExit('Start FindIt first to create your board.')
        folder=accounts.DATA/'backups'
        folder.mkdir(exist_ok=True)
        target=folder/datetime.now().strftime('friends-%Y%m%d-%H%M%S-%f.db')
        source=sqlite3.connect(str(accounts.DATABASE))
        dest=sqlite3.connect(str(target))
        try:
            source.backup(dest)
            if dest.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise RuntimeError('Backup failed its integrity check.')
            print('Verified backup:',target)
        finally:
            dest.close()
            source.close()
        return
    host='127.0.0.1'
    if mode=='wifi':
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1',80))
            host=s.getsockname()[0]
        ranges=('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')
        if not any(ipaddress.ip_address(host) in ipaddress.ip_network(a) for a in ranges):
            raise SystemExit('Connect to a trusted private network first.')
        print('Local Wi-Fi test only. HTTP is unencrypted. Use unique test passwords.')
    elif mode!='local':
        raise SystemExit('Choose local, wifi, rotate or backup.')
    from app import app
    url=f'http://{host}:8780/'
    print('Open',url,'on this computer' if mode=='local' else 'on devices on the same trusted network.')
    print('Private signup code:',accounts.CODE.read_text().strip())
    print('Keep this window open. Press Ctrl+C to stop.')
    threading.Timer(1.8,lambda:webbrowser.open(url)).start()
    uvicorn.run(app,host=host,port=8780,access_log=False,proxy_headers=False)

if __name__=='__main__':
    run()
