import ctypes,http.client,json,os,plistlib,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock
from core import *
from mac_adapter import collect_mac,parse_mounts,parse_df,mac_details
from windows_adapter import cards_from_windows
import win_telemetry
from progress_adapter import read_progress,progress_card
from dashboard import Board,Server,make_handler,demo_cards
class Common(unittest.TestCase):
 def test_bool_negative_capacity(self):self.assertEqual(capacity(True,-1),(None,None,None))
 def test_free_exceeds_total(self):self.assertEqual(capacity(100,101),(None,None,None))
 def test_exact_capacity_and_threshold(self):
  self.assertEqual(capacity(100,15),(100,15,85.0));self.assertEqual(state_for(85),"warn");self.assertEqual(state_for(95),"bad")
 def test_temperature_unknown(self):
  for x in (None,0,-1,255,float('nan'),float('inf'),True):self.assertIsNone(temperature(x))
 def test_temperature_actual_value(self):self.assertEqual(temperature(42),42.0)
 def test_runner_timeout_no_hang(self):
  r=ReadOnlyRunner();self.assertIsNone(r([sys.executable,"-c","import time;time.sleep(2)"],timeout=.1))
 def test_runner_utf8(self):
  r=ReadOnlyRunner();self.assertEqual(r([sys.executable,"-c","print('ok')"]).strip(),"ok")
class MacSynthetic(unittest.TestCase):
 MOUNT="/dev/disk1s1 on /System/Volumes/Data (apfs, local)\n/dev/disk2s1 on /Volumes/PRIVATE_SENTINEL (exfat, local, read-only)\n/dev/disk3s1 on /Volumes/HIDDEN_SENTINEL (apfs, local, nobrowse)\nserver on /Volumes/REMOTE_SENTINEL (smbfs, mounted by user)"
 def runner(self,args,**kwargs):
  if args==["/sbin/mount"]:return self.MOUNT
  if args[:2]==["/bin/df","-kP"]:return f"Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/disk1 100 75 25 75% {args[-1]}"
  if args[:2]==["/usr/sbin/sysctl","-n"]:return {"hw.ncpu":"8","hw.memsize":"1024000"}.get(args[-1])
  if args==["/bin/ps","-A","-o","%cpu="]:return "40\n40"
  if args==["/usr/bin/vm_stat"]:return 'Mach Virtual Memory Statistics: (page size of 4096 bytes)\nAnonymous pages: 100.\nPages purgeable: 10.\nPages wired down: 10.\nPages occupied by compressor: 10.'
  if args==["/usr/bin/pmset","-g","batt"]:return "Now drawing from 'AC Power'\n -InternalBattery id=PRIVATE 100%; charging;"
 def test_hidden_network_no_leak(self):
  cards=collect_mac(self.runner,thermal=lambda:2);data=json.dumps(cards,ensure_ascii=False)
  self.assertNotIn("SENTINEL",data);self.assertNotIn("/Volumes",data);self.assertNotIn("/dev/disk",data)
  self.assertEqual(len([c for c in cards if c.get("connected") is True]),2)
 def test_volume_readonly_actual(self):
  cards=collect_mac(self.runner,thermal=lambda:2);c=next(x for x in cards if x["title"]=="추가 로컬 볼륨 1")
  self.assertTrue(c["readonly"]);self.assertEqual(c["percent"],75.0);self.assertIsNone(c["temperature_c"])
 def test_heat_not_temperature(self):
  c=next(x for x in collect_mac(self.runner,thermal=lambda:2) if x["title"]=="열 상태")
  self.assertEqual(c["thermal_pressure"],2);self.assertIsNone(c["temperature_c"])
 def test_internal_only_no_external_df(self):
  calls=[]
  def r(a,**kw):calls.append(a);return self.runner(a,**kw)
  collect_mac(r,internal_only=True,thermal=lambda:0)
  self.assertFalse(any(a[:2]==["/bin/df","-kP"] and "/Volumes/" in a[-1] and not a[-1].startswith("/System/") for a in calls))
  self.assertFalse(any(a[0]=="/usr/sbin/diskutil" for a in calls))
 def test_unmounted_df_mismatch_unknown(self):
  def r(a,**kw):
   if a[:2]==["/bin/df","-kP"]:return "/dev/disk1 100 75 25 75% /"
   return self.runner(a,**kw)
  c=next(x for x in collect_mac(r,thermal=lambda:0) if x["title"]=="추가 로컬 볼륨 1");self.assertIsNone(c["percent"])
 def test_physical_info_only_allowlisted(self):
  data=plistlib.dumps({"SolidState":True,"VirtualOrPhysical":"Physical","Internal":False,"BusProtocol":"USB","VolumeUUID":"PRIVATE_SENTINEL"}).decode()
  self.assertEqual(mac_details(data),("SSD",False,"USB"));self.assertEqual(mac_details("bad"),(None,None,None))
 def test_virtual_media_unknown(self):
  data=plistlib.dumps({"SolidState":False,"VirtualOrPhysical":"Virtual","Internal":True}).decode();self.assertIsNone(mac_details(data)[0])
class WindowsSynthetic(unittest.TestCase):
 def test_cards_independent_and_privacy(self):
  rows=[{"p":"meta","s":"ok","r":[{"t":1000}]},{"p":"volumes","s":"ok","r":[{"kind":"fixed","size":1000,"free":100,"fs":"NTFS","label":"PRIVATE_SENTINEL"}]},{"p":"disks","s":"ok","r":[{"media":"SSD","health":"Healthy","tempC":42,"size":4000,"bus":"USB","serial":"PRIVATE_SENTINEL"}]}]
  cards=cards_from_windows(win_telemetry.parse_normalize("\n".join(json.dumps(x) for x in rows),now=1000))
  self.assertNotIn("PRIVATE_SENTINEL",json.dumps(cards));logical=next(c for c in cards if c["title"]=="논리 볼륨 1");physical=next(c for c in cards if c["title"]=="물리 저장장치 1")
  self.assertEqual(logical["percent"],90);self.assertIsNone(logical["temperature_c"]);self.assertEqual(physical["temperature_c"],42)
 def test_unsupported_provider_unknown(self):
  q=win_telemetry.parse_normalize('{"p":"disks","s":"unsupported","r":[]}',now=1000);cards=cards_from_windows(q)
  self.assertFalse(any(c["title"].startswith("물리 저장장치 ") for c in cards));self.assertTrue(any(c["title"]=="조회 상태" for c in cards))
 def test_timeout_partial_retained(self):
  fixture=b'{"p":"volumes","s":"ok","r":[{"kind":"fixed","size":100,"free":10}]}\n'
  class Kernel:
   def GetSystemDirectoryW(self,buf,n):buf.value="X:\\Windows\\System32";return len(buf.value)
  class Wind:kernel32=Kernel()
  with mock.patch.object(sys,"platform","win32"),mock.patch.object(ctypes,"windll",Wind(),create=True),mock.patch.object(subprocess,"CREATE_NO_WINDOW",0,create=True),mock.patch("subprocess.run",side_effect=subprocess.TimeoutExpired("fixed",15,output=fixture)) as run:
   out=win_telemetry.collect();self.assertEqual(out["storage"][0]["used_pct"],90)
   args=run.call_args.args[0];self.assertIn("-NoProfile",args);self.assertIn("-NonInteractive",args);self.assertNotIn("-ExecutionPolicy",args)
 def test_stale_display_warning(self):
  c=cards_from_windows(win_telemetry.parse_normalize('{"p":"meta","s":"ok","r":[{"t":1}]}',now=1000));self.assertTrue(all("오래된 값" in x["note"] for x in c))
class Progress(unittest.TestCase):
 def test_unconfigured(self):self.assertEqual(progress_card(configured=False)["state"],"unknown")
 def test_stale_does_not_claim_stopped(self):
  r=progress_card({"status":"copying","completed_bytes":5,"total_bytes":10,"updated_at":1000},now=1201,configured=True);self.assertTrue(r["stale"]);self.assertEqual(r["percent"],50);self.assertNotIn("중단",str(r))
 def test_invalid_completion(self):
  r=progress_card({"status":"done","completed_bytes":4,"total_bytes":10,"updated_at":1000},now=1000,configured=True);self.assertEqual(r["rows"][0][1],"완료 여부 미확인")
 def test_producer_private_fields_removed(self):
  r=progress_card({"phase":"copy","bytes":1,"total_bytes":2,"files":1,"total_files":2,"time":1700000000,"pid":987654,"secret":"PRIVATE_SENTINEL","errors":["PRIVATE_SENTINEL"],"inventory_errors":[]},now=1700000000,configured=True)
  self.assertNotIn("PRIVATE_SENTINEL",str(r));self.assertNotIn("987654",str(r));self.assertEqual(r["percent"],50)
 def test_negative_counters_unknown(self):
  r=progress_card({"completed_bytes":-1,"total_bytes":5},configured=True);self.assertIsNone(r["percent"])
 def test_explicit_read_and_symlink_reject(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d).resolve()/"p.json";f.write_text('{"status":"copying"}');self.assertEqual(read_progress(f)["status"],"copying")
   link=Path(d).resolve()/"l.json";link.symlink_to(f);self.assertIsNone(read_progress(link));self.assertIsNone(read_progress(Path("relative.json")))
 def test_parent_symlink_and_traversal_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d).resolve();target=base/"target";target.mkdir()
   f=target/"status.json";f.write_text('{"status":"copying"}')
   link=base/"link";link.symlink_to(target,target_is_directory=True)
   self.assertEqual(read_progress(f)["status"],"copying")
   self.assertIsNone(read_progress(link/"status.json"))
   self.assertIsNone(read_progress(target/".."/"target"/"status.json"))
 def test_strict_json_rejects_duplicate_nested_and_nonfinite(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d).resolve()/"status.json"
   for bad in ('{"status":"error","status":"done"}','{"meta":{"x":1,"x":2}}','{"x":NaN}','{"x":Infinity}','{"x":-Infinity}','{"x":1e999}'):
    with self.subTest(bad=bad):
     f.write_text(bad);self.assertIsNone(read_progress(f))
   f.write_text('{"status":"copying","x":1.25}');self.assertEqual(read_progress(f)["x"],1.25)
 def test_ambiguous_names_and_special_files(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d).resolve()
   for name in ("file:stream","foo.","foo "):
    with self.subTest(name=name):
     self.assertIsNone(read_progress(base/name))
   if hasattr(os,"mkfifo"):
    fifo=base/"pipe";os.mkfifo(fifo);self.assertIsNone(read_progress(fifo))
 def test_large_file_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d).resolve()/"p.json";f.write_bytes(b"x"*70000);self.assertIsNone(read_progress(f))
class ServerTests(unittest.TestCase):
 def test_same_host_readonly(self):
  board=Board(lambda:demo_cards(),5,"demo")
  with Server(("127.0.0.1",0),make_handler(board,b"test")) as s:
   t=threading.Thread(target=s.serve_forever,daemon=True);t.start();port=s.server_address[1]
   def request(method,p,headers={}):
    c=http.client.HTTPConnection("127.0.0.1",port,timeout=3);c.request(method,p,headers=headers);r=c.getresponse();body=r.read();code=r.status;c.close();return code,body
   self.assertEqual(request("GET","/")[0],200)
   self.assertEqual(request("GET","/api")[0],200)
   self.assertEqual(request("GET","/api",{"Host":"evil.example"})[0],403)
   self.assertEqual(request("GET","/api",{"Origin":"https://evil.example"})[0],403)
   self.assertEqual(request("POST","/api")[0],405)
   self.assertEqual(request("GET","/path/to/file")[0],404)
   s.shutdown();t.join(2)
 def test_force_wait_one_collection(self):
  calls=[]
  def collect():calls.append(1);time.sleep(.04);return demo_cards()
  b=Board(collect,5,"demo");result=b.snapshot(force=True,wait=True)
  self.assertEqual(len(calls),1);self.assertTrue(result["cards"]);self.assertFalse(result["collecting"]);self.assertEqual(result["age"],0)
  b.snapshot(force=True,wait=True);self.assertEqual(len(calls),1)
 def test_nested_status_worker_single_fresh_result(self):
  calls=[]
  def status():calls.append(1);return [progress_card({"status":"copying","completed_bytes":5,"total_bytes":10,"updated_at":time.time()},configured=True)]
  inner=Board(status,5,"demo")
  outer=Board(lambda:inner.snapshot(force=True,wait=True)["cards"],5,"demo")
  r=outer.snapshot(force=True,wait=True)
  self.assertEqual(calls,[1]);self.assertEqual(r["cards"][0]["percent"],50);self.assertFalse(r["collecting"])
 def test_wait_reuses_inflight_without_second_collection(self):
  calls=[];gate=threading.Event()
  def collect():calls.append(1);gate.wait(1);return demo_cards()
  b=Board(collect,5,"demo");b.snapshot(force=True)
  threading.Timer(.03,gate.set).start();result=b.snapshot(force=True,wait=True)
  self.assertEqual(len(calls),1);self.assertTrue(result["cards"]);self.assertFalse(result["collecting"])
 def test_single_inflight(self):
  gate=threading.Event();calls=[]
  def collect():calls.append(1);gate.wait(1);return demo_cards()
  b=Board(collect,5,"demo")
  for _ in range(5):b.snapshot(force=True)
  self.assertEqual(len(calls),1);gate.set();b.worker.join(2);self.assertTrue(b.snapshot()["cards"])
if __name__=="__main__":unittest.main()
