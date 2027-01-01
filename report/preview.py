"""Read-only localhost preview for the published files, with MP4 range support."""
import os,sys,re,mimetypes,shutil,urllib.parse
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from pathlib import Path
ROOT=(Path(__file__).resolve().parents[1]/'docs').resolve()
class Handler(BaseHTTPRequestHandler):
    def do_HEAD(self):self.respond(False)
    def do_GET(self):self.respond(True)
    def respond(self,body):
        component=urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/') or 'index.html'
        file=(ROOT/component).resolve()
        if not file.is_relative_to(ROOT) or not file.is_file() or file.name.startswith('.'):
            self.send_error(404);return
        size=file.stat().st_size;start=0;end=size-1
        h=self.headers.get('Range','')
        if h:
            m=re.fullmatch(r'bytes=(\d+)-(\d*)',h)
            if not m:self.send_error(416);return
            start=int(m[1]);end=min(end,int(m[2])) if m[2] else end
            if start>end:self.send_error(416);return
        self.send_response(206 if h else 200)
        if h:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Type',mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
        self.send_header('Content-Length',str(end-start+1))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        if body:
            try:
                with file.open('rb') as src:
                    src.seek(start);left=end-start+1
                    while left>0:
                        chunk=src.read(min(left,1024*256))
                        if not chunk:break
                        self.wfile.write(chunk);left-=len(chunk)
            except (ConnectionResetError,BrokenPipeError,ConnectionAbortedError):pass
if __name__=='__main__':
    port=int(sys.argv[1]) if len(sys.argv)>1 else 8816
    with ThreadingHTTPServer(('127.0.0.1',port),Handler) as srv:
        print(f'http://127.0.0.1:{port}/',flush=True)
        srv.serve_forever()
