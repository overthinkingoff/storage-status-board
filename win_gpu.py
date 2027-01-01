"""Optional installed NVIDIA GPU read-only telemetry. Windows hardware unverified."""
import ctypes,os,re,stat,subprocess,sys
from pathlib import Path
from ctypes import wintypes as W
QUERY=("--query-gpu=temperature.gpu,utilization.gpu","--format=csv,noheader,nounits")
MAX_ROWS=32
MAX_OUTPUT=8192

def parse(raw):
    if not isinstance(raw,(bytes,str)):return []
    if isinstance(raw,bytes):
        if len(raw)>MAX_OUTPUT:return []
        try:raw=raw.decode("utf-8-sig")
        except UnicodeDecodeError:return []
    if len(raw)>MAX_OUTPUT:return []
    lines=[line.strip() for line in raw.splitlines() if line.strip()]
    if len(lines)>MAX_ROWS:return []
    out=[]
    def number(s,low,high):
        return int(s) if re.fullmatch(r"[0-9]{1,3}",s) and low<=int(s)<=high else None
    for line in lines:
        parts=[x.strip() for x in line.split(",")]
        # Reject a malformed shape, rather than guessing GPU identity from partial text.
        if len(parts)!=2:return []
        out.append({"temp_c":number(parts[0],1,125),"load_pct":number(parts[1],0,100)})
    return out

def os_paths():
    """Known OS paths only; never search PATH, registry user entries or working directory."""
    kernel=ctypes.WinDLL("kernel32",use_last_error=True,winmode=0x800)
    system=ctypes.create_unicode_buffer(32768);windows=ctypes.create_unicode_buffer(32768)
    if not 0<kernel.GetSystemDirectoryW(system,len(system))<len(system):return [],None
    if not 0<kernel.GetWindowsDirectoryW(windows,len(windows))<len(windows):return [],None
    roots=[Path(system.value)/"nvidia-smi.exe"]
    # NVIDIA's documented legacy install location; SHGetFolderPath is an OS API.
    try:
        shell=ctypes.WinDLL("shell32",use_last_error=True,winmode=0x800)
        pf=ctypes.create_unicode_buffer(260)
        if shell.SHGetFolderPathW(None,0x26,None,0,pf)==0 and pf.value:
            roots.append(Path(pf.value)/"NVIDIA Corporation"/"NVSMI"/"nvidia-smi.exe")
    except (OSError,AttributeError):pass
    return roots,(system.value,windows.value)

def regular_nonreparse(path):
    if not path.is_absolute() or path.name.lower()!="nvidia-smi.exe":return None
    if str(path).startswith(chr(92)*2):return None
    try:
        for parent in (path,*path.parents):
            st=parent.lstat()
            if getattr(st,"st_file_attributes",0)&0x400 or stat.S_ISLNK(st.st_mode):return None
            if parent!=path and not stat.S_ISDIR(st.st_mode):return None
            if parent==path and not stat.S_ISREG(st.st_mode):return None
        st=path.stat()
        return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    except OSError:return None

def verified_offline(path):
    """Microsoft WinVerifyTrust Authenticode policy, only local certificate/cache lookup.
    Valid signature, exact expected NVIDIA publisher display name and fixed protected location.
    Any failure is unsupported; never run unsigned executable or ask for elevation.
    """
    class GUID(ctypes.Structure):
        _fields_=[("d1",W.DWORD),("d2",W.WORD),("d3",W.WORD),("d4",ctypes.c_ubyte*8)]
    class FILE(ctypes.Structure):
        _fields_=[("cbStruct",W.DWORD),("pcwszFilePath",W.LPCWSTR),("hFile",W.HANDLE),("pgKnownSubject",ctypes.c_void_p)]
    class TRUST(ctypes.Structure):
        _fields_=[("cbStruct",W.DWORD),("pPolicyCallbackData",ctypes.c_void_p),("pSIPClientData",ctypes.c_void_p),
                  ("dwUIChoice",W.DWORD),("fdwRevocationChecks",W.DWORD),("dwUnionChoice",W.DWORD),("pFile",ctypes.POINTER(FILE)),
                  ("dwStateAction",W.DWORD),("hWVTStateData",W.HANDLE),("pwszURLReference",W.LPWSTR),
                  ("dwProvFlags",W.DWORD),("dwUIContext",W.DWORD),("pSignatureSettings",ctypes.c_void_p)]
    guid=GUID(0x00AAC56B,0xCD44,0x11D0,(ctypes.c_ubyte*8)(0x8C,0xC2,0,0xC0,0x4F,0xC2,0x95,0xEE))
    file=FILE(ctypes.sizeof(FILE),str(path),None,None)
    trust=TRUST();trust.cbStruct=ctypes.sizeof(TRUST);trust.dwUIChoice=2;trust.dwUnionChoice=1
    trust.pFile=ctypes.pointer(file);trust.dwStateAction=1;trust.dwProvFlags=0x1000 # WTD_CACHE_ONLY_URL_RETRIEVAL
    try:
        lib=ctypes.WinDLL("wintrust",use_last_error=True,winmode=0x800)
        fun=lib.WinVerifyTrust;fun.argtypes=[W.HWND,ctypes.POINTER(GUID),ctypes.POINTER(TRUST)];fun.restype=W.LONG
        result=fun(None,ctypes.byref(guid),ctypes.byref(trust))
        try:
            if result!=0 or not trust.hWVTStateData:return False
            # Only the verified leaf signer, never its timestamp countersigner.
            prov=lib.WTHelperProvDataFromStateData;prov.argtypes=[W.HANDLE];prov.restype=ctypes.c_void_p
            signer=lib.WTHelperGetProvSignerFromChain;signer.argtypes=[ctypes.c_void_p,W.DWORD,W.BOOL,W.DWORD];signer.restype=ctypes.c_void_p
            class CERT_HEAD(ctypes.Structure):
                _fields_=[("cbStruct",W.DWORD),("pCert",ctypes.c_void_p)]
            cert=lib.WTHelperGetProvCertFromChain;cert.argtypes=[ctypes.c_void_p,W.DWORD];cert.restype=ctypes.POINTER(CERT_HEAD)
            data=prov(trust.hWVTStateData)
            leaf_signer=signer(data,0,False,0) if data else None
            leaf=cert(leaf_signer,0) if leaf_signer else None
            if not leaf or not leaf.contents.pCert:return False
            crypt=ctypes.WinDLL("crypt32",use_last_error=True,winmode=0x800)
            name=crypt.CertGetNameStringW;name.argtypes=[ctypes.c_void_p,W.DWORD,W.DWORD,ctypes.c_void_p,W.LPWSTR,W.DWORD];name.restype=W.DWORD
            buf=ctypes.create_unicode_buffer(256)
            size=name(leaf.contents.pCert,4,0,None,buf,len(buf)) # CERT_NAME_SIMPLE_DISPLAY_TYPE
            return 1<size<=len(buf) and buf.value.strip().casefold()=="nvidia corporation"
        finally:
            trust.dwStateAction=2;fun(None,ctypes.byref(guid),ctypes.byref(trust))
    except (OSError,AttributeError,ValueError,TypeError,ctypes.ArgumentError):return False

def collect(*,platform=None,paths=os_paths,inspect=regular_nonreparse,verify=verified_offline,run=subprocess.run):
    unknown=lambda status:{"status":status,"gpus":[]}
    if (platform or sys.platform)!="win32":return unknown("unsupported")
    try: candidates,system=paths()
    except (OSError,AttributeError,ValueError):return unknown("unavailable")
    if not system:return unknown("unavailable")
    for exe in candidates[:2]:
        before=inspect(exe)
        if before is None:continue
        if not verify(exe) or inspect(exe)!=before:continue
        # Avoid arbitrary PATH/current directory DLL lookup. No user data, IDs or names queried.
        env={"SystemRoot":system[1],"WINDIR":system[1],"PATH":os.pathsep.join([system[0],str(exe.parent)])}
        try:
            result=run([str(exe),*QUERY],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                       cwd=str(exe.parent),env=env,timeout=4,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),shell=False)
        except (OSError,subprocess.TimeoutExpired):return unknown("failed")
        if result.returncode!=0:return unknown("failed")
        rows=parse(result.stdout)
        return {"status":"ok" if rows else "failed","gpus":rows}
    return unknown("not_verified")
