"""Common, anonymous, read-only dashboard schema. No dependencies."""
import math
import re
import subprocess
from decimal import Decimal, InvalidOperation

NA = "측정 불가"
MAX_BYTES = 2**63 - 1
MAX_ROWS = 128
def integer(value, minimum=0, maximum=MAX_BYTES):
    if isinstance(value, bool) or value is None:return None
    if type(value) is int:n=value
    elif isinstance(value,str) and re.fullmatch(r'[0-9]{1,20}',value):n=int(value)
    else:return None
    return n if minimum<=n<=maximum else None
def decimal(value,minimum,maximum):
    if isinstance(value,bool) or value is None:return None
    try:
        if isinstance(value,str) and (len(value)>24 or not re.fullmatch(r'-?[0-9]+(?:\.[0-9]+)?',value)):return None
        n=float(value)
    except (TypeError,ValueError,OverflowError):return None
    return n if math.isfinite(n) and minimum<=n<=maximum else None
def human(n):
    if n is None:return NA
    f=float(n)
    for unit in ("B","KiB","MiB","GiB","TiB","PiB"):
        if f<1024 or unit=="PiB":return f"{f:.1f} {unit}"
        f/=1024
def state_for(pct):
    return "unknown" if pct is None else "bad" if pct>=95 else "warn" if pct>=85 else "ok"
def card(title,rows,state="ok",percent=None,note="",**metadata):
    assert state in ("ok","warn","bad","unknown")
    return {"title":title,"rows":rows,"state":state,"percent":decimal(percent,0,100),"note":note,**metadata}
def capacity(total,free):
    total=integer(total,1);free=integer(free)
    if total is None or free is None or free>total:return None,None,None
    return total,free,round((total-free)*100/total,2)
def storage(title,total,free,rows=None,note="",**metadata):
    total,free,pct=capacity(total,free)
    r=list(rows or [])+[["전체",human(total)],["여유",human(free)],["사용률",NA if pct is None else f"{pct:.1f}%"]]
    return card(title,r,state_for(pct),pct,note,capacity_bytes=total,free_bytes=free,**metadata)
def temperature(value):
    # A positive provider-reported Celsius value only. Zero is often unsupported;
    # do not infer temperature from wear/thermal warning/ambient/drive type.
    return decimal(value,1,125)
def temp_text(value):return NA if value is None else f"{value:g} °C"
def enum(value,options):
    if not isinstance(value,str):return None
    return options.get(value.strip().casefold())
FS={s.casefold():s for s in ("APFS","HFS","HFS+","NTFS","exFAT","FAT32","FAT","ReFS","msdos","hfs","udf")}
MEDIA={"ssd":"SSD","hdd":"HDD","scm":"SCM","3":"HDD","4":"SSD","5":"SCM"}
BUS={s.casefold():s for s in ("USB","NVMe","SATA","ATA","SAS","SCSI","RAID","MMC","SD","Virtual","File Backed Virtual","Storage Spaces")}
HEALTH={"healthy":"정상(제공자 보고)","warning":"주의(제공자 보고)","unhealthy":"문제(제공자 보고)","0":"정상(제공자 보고)","1":"주의(제공자 보고)","2":"문제(제공자 보고)"}
class ReadOnlyRunner:
    """Fixed arguments only from adapters. Timeouts don't pile up stuck processes."""
    def __init__(self):self.stuck={}
    def __call__(self,args,timeout=4,env=None,creationflags=0):
        key=tuple(args);old=self.stuck.get(key)
        if old is not None:
            if old.poll() is None:return None
            self.stuck.pop(key,None)
        try:
            proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                  env=env,creationflags=creationflags)
        except (OSError,ValueError):return None
        try:out=proc.communicate(timeout=timeout)[0]
        except (OSError,subprocess.TimeoutExpired):
            try:proc.kill();proc.wait(timeout=1)
            except (OSError,subprocess.TimeoutExpired):self.stuck[key]=proc
            if proc.stdout:proc.stdout.close()
            return None
        if proc.returncode!=0 or len(out)>1_048_576:return None
        # PS script emits UTF-8 JSON, Mac commands use explicit C locale.
        try:return out.decode("utf-8-sig")
        except UnicodeDecodeError:return None
