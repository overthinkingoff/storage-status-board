"""Opt-in external producer metadata only. Never inspect or manipulate copied files."""
import datetime,json,math,os,stat,time
from pathlib import Path
from core import *
MAX_PROGRESS=65536
STATES={"copying":"복사 진행 보고","verifying":"검증 진행 보고","done":"완료 보고(무결성 미검증)","error":"오류 보고","paused":"일시 중지 보고"}
def _unique_object(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError("duplicate JSON key")
        out[key]=value
    return out

def _reject_constant(value):
    raise ValueError("nonstandard JSON constant")

def _finite_float(value):
    result=float(value)
    if not math.isfinite(result):raise ValueError("nonfinite JSON number")
    return result

def _read_regular(fd):
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        if not stat.S_ISREG(a.st_mode) or not 0<a.st_size<=MAX_PROGRESS:return None
        raw=f.read(MAX_PROGRESS+1);b=os.fstat(f.fileno())
    if len(raw)>MAX_PROGRESS or a.st_size!=len(raw) or (a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_size,b.st_mtime_ns,b.st_ctime_ns):return None
    return raw

def _read_posix(path):
    # Each component is opened relative to an already pinned directory FD.
    if not hasattr(os,"O_NOFOLLOW") or not hasattr(os,"O_DIRECTORY") or os.open not in os.supports_dir_fd:return None
    directory_flags=os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW
    fd=os.open(path.anchor,directory_flags)
    try:
        for part in path.parts[1:-1]:
            nxt=os.open(part,directory_flags,dir_fd=fd)
            os.close(fd);fd=nxt
        before=os.stat(path.name,dir_fd=fd,follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or not 0<before.st_size<=MAX_PROGRESS:return None
        leaf=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|getattr(os,"O_NONBLOCK",0),dir_fd=fd)
        after=os.fstat(leaf)
        if (before.st_dev,before.st_ino)!=(after.st_dev,after.st_ino):
            os.close(leaf);return None
        return _read_regular(leaf)
    finally:os.close(fd)

def _read_windows(path):
    # Native no-follow handles pin every existing ancestor without DELETE sharing.
    # Untested on a real Windows machine; any unsupported native operation fails closed.
    import ctypes,msvcrt
    from ctypes import wintypes as w
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    create=kernel.CreateFileW
    create.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,w.LPVOID,w.DWORD,w.DWORD,w.HANDLE]
    create.restype=w.HANDLE
    close=kernel.CloseHandle;close.argtypes=[w.HANDLE];close.restype=w.BOOL
    info=kernel.GetFileInformationByHandleEx
    info.argtypes=[w.HANDLE,ctypes.c_int,w.LPVOID,w.DWORD];info.restype=w.BOOL
    drive=kernel.GetDriveTypeW;drive.argtypes=[w.LPCWSTR];drive.restype=w.UINT
    class AttributeTag(ctypes.Structure):
        _fields_=[("attributes",w.DWORD),("tag",w.DWORD)]
    if drive(path.anchor) not in (2,3,5,6):return None
    if any(Path(part).is_reserved() for part in path.parts[1:]):return None
    invalid=ctypes.c_void_p(-1).value
    handles=[]
    def open_checked(name,directory):
        # FILE_READ_ATTRIBUTES or GENERIC_READ; share read/write ONLY.
        h=create(chr(92)*2+"?"+chr(92)+str(name),0x80 if directory else 0x80000000,3,None,3,0x02200000,None)
        if h is None or h==invalid:raise OSError("native path unavailable")
        handles.append(h)
        attrs=AttributeTag()
        if not info(h,9,ctypes.byref(attrs),ctypes.sizeof(attrs)):raise OSError("native attributes unavailable")
        if attrs.attributes&0x400 or bool(attrs.attributes&0x10)!=directory:raise OSError("reparse or unexpected path type")
        return h
    try:
        parent=Path(path.anchor);open_checked(parent,True)
        for part in path.parts[1:-1]:
            parent=parent/part;open_checked(parent,True)
        leaf=open_checked(parent/path.name,False)
        fd=msvcrt.open_osfhandle(leaf,os.O_RDONLY|os.O_BINARY)
        handles.pop() # descriptor now owns the native handle
        return _read_regular(fd)
    finally:
        for h in reversed(handles):close(h)

def read_progress(path):
    if not path:return None
    path=Path(path)
    # No UNC, traversal, alternate data streams, or ambiguous path aliases.
    if not path.is_absolute() or not path.name or str(path).startswith((chr(92)*2,"//")):return None
    if any(part==".." or ":" in part or part.endswith((".", " ")) for part in path.parts[1:]):return None
    try:
        raw=(_read_windows(path) if os.name=="nt" else _read_posix(path))
        if raw is None:return None
        data=json.loads(raw,object_pairs_hook=_unique_object,parse_constant=_reject_constant,parse_float=_finite_float)
        return data if type(data) is dict else None
    except (OSError,ValueError,UnicodeError,TypeError,AttributeError,ImportError,RecursionError):return None

def legacy_metadata(data):
    """Explicitly supplied old producer JSON; select only known numeric/enum fields."""
    phase=data.get("phase")
    mapping={"copy":"copying","copying":"copying","verify":"verifying","verifying":"verifying","done":"done","complete":"done","completed":"done","finished":"done","success":"done","failed":"error","error":"error","aborted":"error","cancelled":"error","stopped":"error","paused":"paused"}
    stamp=data.get("time")
    if type(stamp) in (int,float) and stamp>1e12:stamp=stamp/1000
    elif isinstance(stamp,str):
        try:
            t=datetime.datetime.fromisoformat(stamp.replace("Z","+00:00"))
            stamp=t.timestamp() if t.tzinfo is not None else None
        except ValueError:stamp=None
    count=lambda x:len(x) if type(x) in (list,dict) else integer(x)
    return {"status":mapping.get(phase.casefold()) if type(phase) is str else None,"updated_at":stamp,
            "completed_bytes":data.get("bytes"),"total_bytes":data.get("total_bytes"),"completed_files":data.get("files"),"total_files":data.get("total_files"),
            "error_count":count(data.get("errors")),"inventory_error_count":count(data.get("inventory_errors"))}
def progress_card(data=None,now=None,configured=False):
    if not configured:return card("복사 진행",[["상태","연결된 상태 파일 없음"]],"unknown",note="선택한 생산자 JSON만 읽습니다. 일반 복사를 자동 감지하지 않습니다.")
    now=time.time() if now is None else now
    if type(data) is not dict:return card("복사 진행",[["상태","상태 파일 확인 불가"]],"unknown",note="복사 작업이 멈췄다는 뜻은 아닙니다.")
    if "phase" in data and "status" not in data:data=legacy_metadata(data)
    total=integer(data.get("total_bytes"),1);done=integer(data.get("completed_bytes"))
    if total is None or done is None or done>total:total=done=None
    files=integer(data.get("completed_files"));allfiles=integer(data.get("total_files"),1)
    if files is None or allfiles is None or files>allfiles:files=allfiles=None
    updated=decimal(data.get("updated_at"),0,now+5)
    age=max(now-updated,0) if updated is not None else None
    status=data.get("status")
    label=STATES.get(status) if type(status) is str else None
    stale=age is None or age>120
    pct=round(done*100/total,2) if total is not None else round(files*100/allfiles,2) if allfiles is not None else None
    basis="용량 기준" if total is not None else "파일 수 기준" if allfiles is not None else NA
    errors=integer(data.get("error_count"));inv_errors=integer(data.get("inventory_error_count"))
    if status=="done" and (total is None or pct!=100 or (files is not None and files!=allfiles)):label="완료 여부 미확인"
    return card("복사 진행",[["상태",label or NA],["복사 용량",f"{human(done)} / {human(total)}"],["파일 수",f"{files} / {allfiles}" if files is not None else NA],["진행 기준",basis],["오류 건수",errors if errors is not None else NA],["목록 조사 오류",inv_errors if inv_errors is not None else NA],["마지막 갱신",NA if age is None else f"{int(age)}초 전"]],
                "unknown" if not label else "warn" if stale else "bad" if status=="error" else "warn" if (errors or inv_errors) else "ok",pct,
                "오래되었거나 갱신 시각 불명. 현재 진행 여부 미확인." if stale else "상태 생산자가 보고한 값입니다. 무결성 검증 또는 복사 제어 기능 없음.",
                completed_bytes=done,total_bytes=total,completed_files=files,total_files=allfiles,stale=stale)
