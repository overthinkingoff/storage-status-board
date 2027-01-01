"""Local Storage Status Board. Python standard library, local read-only browser UI."""
import argparse,json,socketserver,sys,threading,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from core import ReadOnlyRunner,card,NA
from progress_adapter import progress_card,read_progress
HERE=Path(__file__).resolve().parent
VERSION="0.1.0-preview"
class Board:
    def __init__(self,collect,interval,mode):
        self.collect=collect;self.interval=interval;self.mode=mode;self.lock=threading.Lock();self.data=None;self.stamp=None;self.started=None;self.worker=None
    def _work(self):
        try:cards=self.collect()
        except Exception:cards=[card("시스템",[["상태",NA]],"unknown",note="읽기 실패; 실제 장치 오류로 단정하지 않습니다.")]
        with self.lock:self.data=cards;self.stamp=time.monotonic()
    def snapshot(self,force=False,wait=False):
        now=time.monotonic()
        with self.lock:
            working=self.worker is not None and self.worker.is_alive()
            due=self.stamp is None or now-self.stamp>=self.interval or (force and (self.started is None or now-self.started>=1))
            if not working and due:
                self.started=now;self.worker=threading.Thread(target=self._work,daemon=True);self.worker.start();working=True
            worker=self.worker if working else None
        # A one-shot UI request waits for the one existing collection, never starts a second.
        if wait and worker is not None:worker.join(timeout=20)
        with self.lock:
            now=time.monotonic()
            working=self.worker is not None and self.worker.is_alive()
            age=int(max(now-self.stamp,0)) if self.stamp is not None else None
            return {"cards":self.data or [],"age":age,"interval":self.interval,"stale":age is None or age>self.interval*3 or (wait and working),
                    "collecting":working,"mode":self.mode,"schema_version":1,"app_version":VERSION}

class Server(ThreadingHTTPServer):
    daemon_threads=True;block_on_close=False
    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name,self.server_port=self.server_address[:2]
    def handle_error(self,request,client_address):pass
def make_handler(board,page):
    class Handler(BaseHTTPRequestHandler):
        timeout=5
        def log_message(self,*args):pass
        def reply(self,code,kind,body):
            self.send_response(code);self.send_header("Content-Type",kind+"; charset=utf-8")
            self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; connect-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command!="HEAD":
                try:self.wfile.write(body)
                except (BrokenPipeError,ConnectionError):pass
        def do_GET(self):
            port=self.server.server_address[1];hosts=(f"127.0.0.1:{port}",f"localhost:{port}")
            host=self.headers.get("Host");origin=self.headers.get("Origin")
            if host not in hosts or (origin and origin!="http://"+host) or self.headers.get("Sec-Fetch-Site") in ("cross-site","same-site"):
                return self.reply(403,"text/plain",b"forbidden")
            if self.path=="/":return self.reply(200,"text/html",page)
            if self.path in ("/api","/api?refresh=1"):
                try:body=json.dumps(board.snapshot(self.path.endswith("?refresh=1"),wait=self.path.endswith("?refresh=1")),ensure_ascii=False,allow_nan=False).encode("utf-8")
                except Exception:return self.reply(503,"application/json",b'{"status":"unavailable"}')
                return self.reply(200,"application/json",body)
            return self.reply(404,"text/plain",b"not found")
        do_HEAD=do_GET
        def reject(self):return self.reply(405,"text/plain",b"read only")
        do_POST=do_PUT=do_PATCH=do_DELETE=do_OPTIONS=do_CONNECT=do_TRACE=reject
    return Handler
def demo_cards():
    from core import storage
    return [card("CPU (예시)",[["사용률(예시)","23%"],["온도",NA]],percent=23,temperature_c=None),
            storage("볼륨 1 (예시)",512*1024**3,120*1024**3,[["파일시스템","NTFS"],["온도",NA]],temperature_c=None),
            storage("볼륨 2 (예시)",1024**4,70*1024**3,[["파일시스템","exFAT"],["온도",NA]],temperature_c=None),
            progress_card({"total_bytes":100000,"completed_bytes":40000,"updated_at":time.time(),"status":"copying"},configured=True)]
def main():
    if sys.version_info<(3,10):raise SystemExit('Python 3.10+ required; no automatic install.')
    ap=argparse.ArgumentParser(description="로컬 읽기 전용 저장장치 상태판")
    ap.add_argument("--version",action="version",version=VERSION)
    ap.add_argument("--port",type=int,default=8765);ap.add_argument("--interval",type=int,default=8)
    ap.add_argument("--demo",action="store_true",help="합성 예시 데이터, 실제 장치 조회 없음")
    ap.add_argument("--open",action="store_true",help="로컬 주소를 기본 브라우저로 열기")
    ap.add_argument("--internal-only",action="store_true",help="Mac에서 내장 볼륨만 조회")
    ap.add_argument("--storage-detail",action="store_true",help="Mac 추가 읽기 전용 diskutil 조회 (잠든 드라이브를 깨울 수 있음)")
    ap.add_argument("--progress-file",type=Path,help="선택한 로컬 상태 JSON, 기본값 없음")
    a=ap.parse_args()
    if not (a.port==0 or 1024<=a.port<=65535) or not 5<=a.interval<=120:ap.error("포트 0(자동) 또는 1024–65535, 간격 5–120초")
    runner=ReadOnlyRunner()
    if a.demo:collect=demo_cards;mode="demo"
    elif sys.platform=="darwin":
        from mac_adapter import collect_mac
        collect=lambda:collect_mac(runner,a.internal_only,a.storage_detail);mode="mac"
    elif sys.platform=="win32":
        from windows_adapter import collect_windows
        collect=lambda:collect_windows(runner);mode="windows-preview"
        a.interval=max(30,a.interval)
    else:ap.error("macOS/Windows만 지원 후보입니다. --demo로 예시 화면 확인 가능.")
    if not a.demo:
        actual_collect=collect
        progress_reader=Board(lambda:[progress_card(read_progress(a.progress_file),configured=a.progress_file is not None)],a.interval,mode)
        def collect():
            cards=actual_collect();data=progress_reader.snapshot(force=True,wait=True)
            cards.extend(data["cards"] or [progress_card(configured=a.progress_file is not None)])
            if data["stale"] and a.progress_file:
                cards[-1]={**cards[-1],"state":"warn","note":"상태 파일 읽기 지연 또는 오래된 값입니다."}
            return cards
    board=Board(collect,a.interval,mode);page=(HERE/"ui.html").read_bytes()
    try:
        with Server(("127.0.0.1",a.port),make_handler(board,page)) as server:
            url=f"http://127.0.0.1:{server.server_address[1]}/";print(f"로컬 상태판: {url}",flush=True)
            if a.open:
                import webbrowser
                t=threading.Timer(.4,lambda:webbrowser.open(url));t.daemon=True;t.start()
            server.serve_forever()
    except KeyboardInterrupt:return
if __name__=="__main__":main()
