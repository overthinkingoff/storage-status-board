import ctypes, json, subprocess, sys, time

# Fixed script. Keep it free of double quotes so Windows argv quoting is trivial.
PS_SCRIPT = r'''$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'
function Send($p,$s,$r) {
  [Console]::Out.WriteLine((ConvertTo-Json -InputObject @{p=$p;s=$s;r=@($r)} -Depth 3 -Compress))
  [Console]::Out.Flush()
}
function Collect($p,$b) {
  try { $r=@(& $b); $s='ok' }
  catch [System.Management.Automation.CommandNotFoundException] { $r=@(); $s='unsupported' }
  catch { $r=@(); $s='error' }
  Send $p $s $r
}
Send 'meta' 'ok' @(@{t=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()})
Collect 'memory' {
  Get-CimInstance -ClassName Win32_OperatingSystem -Property FreePhysicalMemory,TotalVisibleMemorySize -OperationTimeoutSec 3 -ErrorAction Stop |
    Select-Object -First 1 | ForEach-Object { @{freeKiB=$_.FreePhysicalMemory; totalKiB=$_.TotalVisibleMemorySize} }
}
Collect 'cpu' {
  Get-CimInstance -ClassName Win32_Processor -Property LoadPercentage,NumberOfLogicalProcessors -OperationTimeoutSec 5 -ErrorAction Stop |
    Select-Object -First 64 | ForEach-Object { @{load=$_.LoadPercentage; logical=$_.NumberOfLogicalProcessors} }
}
Collect 'volumes' {
  Get-Volume -ErrorAction Stop |
    Where-Object { $_.DriveLetter -and ('Fixed','Removable' -contains [string]$_.DriveType) } |
    Sort-Object DriveLetter | Select-Object -First 32 |
    ForEach-Object { @{kind=([string]$_.DriveType).ToLowerInvariant(); size=$_.Size; free=$_.SizeRemaining; fs=[string]$_.FileSystem} }
}
Collect 'disks' {
  Get-PhysicalDisk -ErrorAction Stop | Select-Object -First 16 | ForEach-Object {
    $d=$_; $t=$null
    try { $t=($d | Get-StorageReliabilityCounter -ErrorAction Stop | Select-Object -First 1).Temperature } catch { }
    @{media=[string]$d.MediaType; health=[string]$d.HealthStatus; size=$d.Size; tempC=$t; bus=[string]$d.BusType}
  }
}'''
PROVIDERS = ('memory', 'cpu', 'volumes', 'disks')
LIMITS = {'meta': 1, 'memory': 1, 'cpu': 64, 'volumes': 32, 'disks': 16}
STATUSES = ('ok', 'unsupported', 'error')
MEDIA = {'HDD': 'hdd', 'SSD': 'ssd', 'SCM': 'scm'}
HEALTH = {'Healthy': 'healthy', 'Warning': 'warning', 'Unhealthy': 'unhealthy'}
FS = {x.casefold():x for x in ('NTFS','ReFS','exFAT','FAT32','FAT','UDF')}
BUS = {x.casefold():x for x in ('USB','NVMe','SATA','ATA','SAS','SCSI','RAID','MMC','SD','Virtual','Storage Spaces')}
MAX_RAW, MAX_BYTES, STALE_S = 65536, 1 << 60, 120

def _int(v, lo, hi):
    # type() rejects bool, strings and floats (including inf from 1e400)
    return v if type(v) is int and lo <= v <= hi else None

def _enum(v, table):
    return table.get(v, 'unknown') if isinstance(v, str) else 'unknown'

def _kib(v):
    n = _int(v, 0, MAX_BYTES // 1024)
    return None if n is None else n * 1024

def _capacity(total, free):
    total, free = _int(total, 1, MAX_BYTES), _int(free, 0, MAX_BYTES)
    if total is None or free is None or free > total:
        return {'total_bytes': total, 'free_bytes': None, 'used_pct': None}
    return {'total_bytes': total, 'free_bytes': free,
            'used_pct': round(100 * (total - free) / total, 1)}

def _safe_enum(v,table):
    return table.get(v.strip().casefold()) if type(v) is str else None

def _records(raw):
    if isinstance(raw, (bytes, bytearray)):
        raw = bytes(raw).decode('utf-8', 'replace')
    if not isinstance(raw, str) or len(raw) > MAX_RAW:
        return {}
    out = {}
    for line in raw.lstrip('\ufeff').splitlines():
        try:
            rec = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if not isinstance(rec, dict):
            continue
        p, s, rows = rec.get('p'), rec.get('s'), rec.get('r')
        if not isinstance(p, str) or p not in LIMITS or p in out or s not in STATUSES:
            continue
        if isinstance(rows, dict):  # singleton, or PS 5.1 {value, Count} wrapper
            rows = rows['value'] if isinstance(rows.get('value'), list) else [rows]
        if s != 'ok' or not isinstance(rows, list):
            rows = []
        out[p] = (s, [r for r in rows[:LIMITS[p]] if isinstance(r, dict)])
    return out

def _card(ident, scope, kind, capacity, health=None, temp_c=None):
    return {'id': ident, 'scope': scope, 'kind': kind, **capacity,
            'health': health, 'temp_c': temp_c}

def parse_normalize(raw, now=None):
    recs = _records(raw)
    rows = lambda p: recs.get(p, ('missing', []))[1]
    first = lambda p: (rows(p) or [{}])[0]
    now = time.time() if now is None else now
    t = _int(first('meta').get('t'), 1, 1 << 40)
    mem = first('memory')
    loads = [_int(r.get('load'), 0, 100) for r in rows('cpu')]
    counts = [_int(r.get('logical'), 1, 4096) for r in rows('cpu')]
    logical = sum(counts) if counts and None not in counts else None
    load = None
    if logical and None not in loads:  # weighted across sockets; never a partial average
        load = round(sum(a * b for a, b in zip(loads, counts)) / logical)
    vols = [r for r in rows('volumes') if r.get('kind') in ('fixed', 'removable')]
    cards = [_card(f'volume-{i}', 'logical', r['kind'], _capacity(r.get('size'), r.get('free')))
             | {'filesystem': _safe_enum(r.get('fs'),FS)}
             for i, r in enumerate(vols, 1)]
    cards += [_card(f'disk-{i}', 'physical', _enum(r.get('media'), MEDIA),
                    _capacity(r.get('size'), None), _enum(r.get('health'), HEALTH),
                    _int(r.get('tempC'), 1, 120))  # 0 and implausible values are unknown
              | {'bus': _safe_enum(r.get('bus'),BUS)}
              for i, r in enumerate(rows('disks'), 1)]
    return {'schema': 1, 'platform': 'windows', 'preview': True, 'collected_at': t,
            'stale': t is None or not -5 <= now - t <= STALE_S,
            'providers': {p: recs.get(p, ('missing',))[0] for p in PROVIDERS},
            'memory': _capacity(_kib(mem.get('totalKiB')), _kib(mem.get('freeKiB'))),
            'cpu': {'load_pct': load, 'logical_processors': logical},
            'storage': cards}

def collect(timeout=15):
    if sys.platform != 'win32':
        return parse_normalize('')
    buf = ctypes.create_unicode_buffer(260)  # system directory from the OS, not PATH or env
    if not 0 < ctypes.windll.kernel32.GetSystemDirectoryW(buf, 260) < 260:
        return parse_normalize('')
    exe = buf.value + r'\WindowsPowerShell\v1.0\powershell.exe'
    try:
        raw = subprocess.run(
            [exe, '-NoLogo', '-NoProfile', '-NonInteractive', '-Command', PS_SCRIPT],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, creationflags=subprocess.CREATE_NO_WINDOW).stdout
    except subprocess.TimeoutExpired as e:
        raw = e.stdout or b''  # keep providers that finished
    except OSError:
        raw = b''
    return parse_normalize(raw)