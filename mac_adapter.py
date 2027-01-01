"""macOS adapter adapted from the existing status board's mount/df and OS thermal check."""
import ctypes,os,plistlib,re,sys,unicodedata
from core import *
MAC_ENV={"LC_ALL":"C","PATH":"/usr/bin:/bin:/usr/sbin:/sbin"}
def run_mac(runner,args):return runner(args,env=MAC_ENV)
def nfc(s):return unicodedata.normalize("NFC",s)
def parse_mounts(text):
    table={}
    for line in (text or "").splitlines():
        m=re.match(r"^(.*?) on (/.*) \(([^()]*)\)$",line)
        if m:
            dev,point,opts=m.groups();parts=[x.strip() for x in opts.split(",")]
            if len(point)<=4096 and dev.startswith("/dev/disk") and parts:
                table[nfc(point)]=(point,dev,parts[0],"read-only" in parts,"nobrowse" in parts)
    return table
def parse_df(text):
    try:
        m=re.search(r"\s(\d+)\s+(\d+)\s+(-?\d+)\s+\d+%\s+(/.*)$",text.rstrip("\n").split("\n")[-1])
        total=int(m.group(1))*1024;free=int(m.group(3))*1024
        return total,free,m.group(4)
    except (AttributeError,TypeError,ValueError):return None
def parse_vm_stat(text):
    try:
        page=int(re.search(r"page size of (\d+) bytes",text).group(1))
        v={k.strip().strip('"'):int(n) for k,n in re.findall(r"^([^:\n]+):\s+(\d+)\.",text,re.M)}
        return (max(v["Anonymous pages"]-v.get("Pages purgeable",0),0)+v["Pages wired down"]+v["Pages occupied by compressor"])*page
    except (AttributeError,KeyError,TypeError,ValueError):return None
def thermal_state():
    """OS heat pressure only, not a degrees-C measurement."""
    if sys.platform!="darwin":return None
    try:
        ctypes.CDLL("/System/Library/Frameworks/Foundation.framework/Foundation")
        objc=ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        objc.objc_getClass.restype=ctypes.c_void_p;objc.objc_getClass.argtypes=[ctypes.c_char_p]
        objc.sel_registerName.restype=ctypes.c_void_p;objc.sel_registerName.argtypes=[ctypes.c_char_p]
        address=ctypes.cast(objc.objc_msgSend,ctypes.c_void_p).value
        get_object=ctypes.CFUNCTYPE(ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p)(address)
        get_long=ctypes.CFUNCTYPE(ctypes.c_long,ctypes.c_void_p,ctypes.c_void_p)(address)
        info=get_object(objc.objc_getClass(b"NSProcessInfo"),objc.sel_registerName(b"processInfo"))
        value=get_long(info,objc.sel_registerName(b"thermalState")) if info else None
        return value if value in (0,1,2,3) else None
    except Exception:return None
def mac_details(text):
    try:
        x=plistlib.loads(text.encode("utf-8")) if text else {}
        if not isinstance(x,dict):x={}
    except Exception:x={}
    media="SSD" if x.get("SolidState") is True and x.get("VirtualOrPhysical")=="Physical" else "HDD" if x.get("SolidState") is False and x.get("VirtualOrPhysical")=="Physical" else None
    internal=x.get("Internal") if type(x.get("Internal")) is bool else None
    return media,internal,enum(x.get("BusProtocol"),BUS)
def collect_mac(runner,internal_only=False,storage_detail=False,thermal=thermal_state):
    def run(args):return run_mac(runner,args)
    def sysctl(name):
        x=run(["/usr/sbin/sysctl","-n",name]);return x.strip() if isinstance(x,str) else None
    cores=integer(sysctl("hw.ncpu"),1,4096);cpu=None
    try:
        vals=[float(x) for x in run(["/bin/ps","-A","-o","%cpu="]).split()]
        if vals and all(math.isfinite(x) and x>=0 for x in vals) and cores:cpu=min(sum(vals)/cores,100.)
    except (TypeError,ValueError,AttributeError):pass
    cards=[card("CPU",[["논리 코어",cores if cores is not None else NA],["사용률(근사)",NA if cpu is None else f"{cpu:.1f}%"],["CPU 온도",NA]],"unknown" if cpu is None else "ok",cpu,temperature_c=None)]
    total=integer(sysctl("hw.memsize"),1);used=parse_vm_stat(run(["/usr/bin/vm_stat"]))
    if total is None or used is None or not 0<=used<=total:used=None
    pct=round(used*100/total,2) if used is not None else None
    cards.append(card("메모리",[["전체",human(total)],["사용(근사)",human(used)]],state_for(pct),pct,"vm_stat 기반 근사값입니다.",capacity_bytes=total,used_bytes=used))
    batt=run(["/usr/bin/pmset","-g","batt"]) or "";source=re.search(r"drawing from '([^']+)'",batt);level=re.search(r"(\d+)%",batt)
    src={"AC Power":"전원 어댑터","Battery Power":"배터리"}.get(source.group(1)) if source else None
    charge=integer(level.group(1),0,100) if level else None
    cards.append(card("전원",[["전원",src or NA],["배터리",NA if charge is None else f"{charge}%"]],"ok" if src else "unknown"))
    heat=thermal();names=("정상","약간 높음","높음","매우 높음")
    cards.append(card("열 상태",[["OS 열 압박 단계",names[heat] if type(heat) is int and 0<=heat<=3 else NA],["센서 온도",NA]],("ok","warn","bad","bad")[heat] if type(heat) is int and 0<=heat<=3 else "unknown",note="열 압박은 온도 측정이 아닙니다.",temperature_c=None,thermal_pressure=heat if type(heat) is int and 0<=heat<=3 else None))
    raw=run(["/sbin/mount"]);table=parse_mounts(raw)
    internal="/System/Volumes/Data" if "/System/Volumes/Data" in table else "/"
    targets=[internal]
    if not internal_only:targets += sorted(p for p,dev,fs,ro,hidden in table.values() if os.path.dirname(p)=="/Volumes" and not hidden and p!=internal)[:MAX_ROWS-1]
    cards.append(card("볼륨 연결 현황",[["조회된 로컬 볼륨",len([x for x in targets if nfc(x) in table]) if raw is not None else NA]],"ok" if raw is not None else "unknown",note="연결 해제된 볼륨은 다음 정상 조회에서 목록에서 빠집니다. 추가 볼륨이 반드시 외장형이라는 뜻은 아닙니다."))
    for i,point in enumerate(targets):
        title="내장 볼륨" if i==0 else f"추가 로컬 볼륨 {i}"
        entry=table.get(nfc(point));m=entry is not None
        if not m:
            cards.append(storage(title,None,None,[["마운트",NA]],note="마운트 목록 확인 실패 또는 연결 해제",connected=None,temperature_c=None,media_type=None));continue
        _,dev,fs,ro,_=entry;d=parse_df(run(["/bin/df","-kP",point]))
        total,free=d[:2] if d and nfc(d[2])==nfc(point) else (None,None)
        media,inside,bus=mac_details(run(["/usr/sbin/diskutil","info","-plist",point])) if storage_detail else (None,None,None)
        rows=[["마운트","연결됨 (읽기 전용)" if ro else "연결됨"],["파일시스템",enum(fs,FS) or NA],["매체",media or NA],["연결 방식",bus or NA],["SMART 온도",NA]]
        cards.append(storage(title,total,free,rows,note="APFS 공유 컨테이너 사용분 포함 가능. 번호는 임시 표시용.",connected=True,readonly=ro,media_type=media,internal=inside,temperature_c=None))
    return cards
