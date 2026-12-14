"""Стандарт Python сангаар ажиллах дотоод веб сервер."""
import json
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from library import Library, LibraryError


def make_server(library, host='127.0.0.1', port=8000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send_data(self, status, data, content_type='application/json; charset=utf-8'):
            body = json.dumps(data, ensure_ascii=False).encode() if not isinstance(data,bytes) else data
            self.send_response(status)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            try:
                url = urlsplit(self.path)
                if url.path == '/':
                    self.send_data(200,Path(__file__).with_name('index.html').read_bytes(),'text/html; charset=utf-8')
                elif url.path == '/api/books':
                    self.send_data(200,library.books(parse_qs(url.query).get('q',[''])[0]))
                elif url.path == '/api/loans':
                    self.send_data(200,library.loans())
                elif url.path == '/health':
                    library.books()
                    self.send_data(200,{'status':'ok'})
                else:
                    self.send_data(404,{'error':'Хаяг олдсонгүй.'})
            except LibraryError as e:
                self.send_data(e.status,{'error':str(e)})

        def do_POST(self):
            try:
                size = int(self.headers.get('Content-Length','0'))
                if not 0 < size <= 4096:
                    raise ValueError()
                data = json.loads(self.rfile.read(size))
                if not isinstance(data,dict):
                    raise ValueError()
                if self.path == '/api/borrow':
                    result = library.borrow(data.get('member_id'),data.get('book_id'),data.get('days'))
                    self.send_data(201,result)
                elif self.path == '/api/return':
                    self.send_data(200,library.return_book(data.get('loan_id')))
                else:
                    self.send_data(404,{'error':'Хаяг олдсонгүй.'})
            except LibraryError as e:
                self.send_data(e.status,{'error':str(e)})
            except (ValueError, UnicodeError):
                self.send_data(400,{'error':'Оролтын өгөгдөл буруу байна.'})
    return ThreadingHTTPServer((host,port),Handler)


if __name__ == '__main__':
    server = make_server(Library(Path(__file__).with_name('library.db')))
    print('Номын сан: http://127.0.0.1:8000 (Ctrl+C дарж зогсооно)')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
