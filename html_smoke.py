"""HTML файлыг HTTP сервер бодитоор илгээж буй эсэхийг шалгана."""
from tempfile import TemporaryDirectory
from pathlib import Path
import threading
from urllib.request import urlopen
from app import make_server
from library import Library

with TemporaryDirectory() as d:
    server=make_server(Library(Path(d)/'smoke.db'),port=0)
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    try:
        with urlopen(f'http://127.0.0.1:{server.server_port}/',timeout=3) as r:
            html=r.read().decode()
            assert r.status==200 and 'Ном зээлэх' in html and '/api/borrow' in html and '/api/return' in html
            print('HTML01 PASS: HTTP 200; HTML, borrow form and API paths present. Browser interaction not verified.')
    finally:
        server.shutdown();server.server_close();t.join()
