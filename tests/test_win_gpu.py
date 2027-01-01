import unittest,subprocess,json
from types import SimpleNamespace
from pathlib import PureWindowsPath
import win_gpu,win_telemetry
from windows_adapter import cards_from_windows
class GPU(unittest.TestCase):
 def setUp(self):
  self.path=PureWindowsPath(r"C:\Windows\System32\nvidia-smi.exe")
  self.paths=lambda:([self.path],(r"C:\Windows\System32",r"C:\Windows"))
  self.identity=lambda path:("file",1)
 def test_parse_two_cards_partial(self):
  self.assertEqual(win_gpu.parse(b"41, 0\r\n[N/A], 99\n"),[{"temp_c":41,"load_pct":0},{"temp_c":None,"load_pct":99}])
 def test_no_fake_temperature(self):
  for value in ("0","-1","126","NaN","1e2","42 C","PRIVATE_SENTINEL"):
   with self.subTest(value=value):self.assertIsNone(win_gpu.parse(value+", 10")[0]["temp_c"])
 def test_malformed_rows_and_limit(self):
  for raw in ("41, 20, name","error",b"\xff","41, 20\n"*33,"x"*8193):
   with self.subTest(rawlen=len(raw)):self.assertEqual(win_gpu.parse(raw),[])
 def test_fixed_query_no_shell_no_identifiers(self):
  calls=[]
  def run(args,**kw):calls.append((args,kw));return SimpleNamespace(returncode=0,stdout=b"41, 30")
  result=win_gpu.collect(platform="win32",paths=self.paths,inspect=self.identity,verify=lambda p:True,run=run)
  self.assertEqual(result,{"status":"ok","gpus":[{"temp_c":41,"load_pct":30}]})
  args,kw=calls[0];self.assertEqual(args,[str(self.path),*win_gpu.QUERY]);self.assertFalse(kw["shell"]);self.assertEqual(kw["timeout"],4)
  self.assertNotIn("serial",str(args));self.assertNotIn("uuid",str(args));self.assertNotIn("name",str(args))
  self.assertEqual(kw["cwd"],str(self.path.parent));self.assertEqual(set(kw["env"]),{"SystemRoot","WINDIR","PATH"})
 def test_reparse_or_signature_fail_closed(self):
  for inspect,verify in ((lambda p:None,lambda p:True),(self.identity,lambda p:False)):
   with self.subTest(inspect=inspect):
    result=win_gpu.collect(platform="win32",paths=self.paths,inspect=inspect,verify=verify,run=lambda *a,**kw:self.fail("must not execute"))
    self.assertEqual(result["status"],"not_verified")
 def test_changed_identity_rejected(self):
  seen=[]
  def identity(p):seen.append(1);return len(seen)
  self.assertEqual(win_gpu.collect(platform="win32",paths=self.paths,inspect=identity,verify=lambda p:True,run=lambda *a,**kw:self.fail("must not execute"))["status"],"not_verified")
 def test_timeout_and_missing(self):
  def run(*a,**kw):raise subprocess.TimeoutExpired("fixed",4)
  self.assertEqual(win_gpu.collect(platform="win32",paths=self.paths,inspect=self.identity,verify=lambda p:True,run=run)["status"],"failed")
  self.assertEqual(win_gpu.collect(platform="win32",paths=lambda:([],None))["status"],"unavailable")
 def test_non_windows_no_probe(self):
  self.assertEqual(win_gpu.collect(platform="darwin",paths=lambda:self.fail("must not probe"))["status"],"unsupported")
 def test_cards_separate_cpu_gpu_disk_unknown(self):
  data=win_telemetry.parse_normalize('{"p":"meta","s":"ok","r":[{"t":1000}]}',now=1000)
  cards=cards_from_windows(data,{"status":"ok","gpus":[{"temp_c":48,"load_pct":70},{"temp_c":None,"load_pct":0}]})
  cpu=next(c for c in cards if c["title"]=="CPU 온도");gpu1=next(c for c in cards if c["title"]=="GPU 1");gpu2=next(c for c in cards if c["title"]=="GPU 2")
  self.assertIsNone(cpu["temperature_c"]);self.assertEqual(gpu1["temperature_c"],48);self.assertEqual(gpu1["percent"],70);self.assertIsNone(gpu2["temperature_c"]);self.assertEqual(gpu2["state"],"unknown")
  self.assertNotIn("정상",str(gpu1["rows"]));self.assertNotIn("PRIVATE_SENTINEL",json.dumps(cards))
 def test_unsupported_reason(self):
  data=win_telemetry.parse_normalize('')
  cards=cards_from_windows(data,{"status":"not_verified","gpus":[]});g=next(c for c in cards if c["title"]=="GPU 온도")
  self.assertEqual(g["state"],"unknown");self.assertIsNone(g["temperature_c"]);self.assertIn("서명",str(g))
