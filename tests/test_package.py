import io,subprocess,tarfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def members(data):
 if data[:8]!=b'!<arch>\n':raise ValueError('Invalid ar')
 pos=8;result={}
 while pos<len(data):
  h=data[pos:pos+60];size=int(h[48:58]);result[h[:16].decode().strip().strip('/')]=data[pos+60:pos+60+size];pos+=60+size+size%2
 return result
class PackageTest(unittest.TestCase):
 def test_install_paths_and_no_config_overwrite(self):
  built=subprocess.run(['python3',str(ROOT/'tools/package.py')],check=True,capture_output=True,text=True)
  deb=Path(built.stdout.strip().splitlines()[-1]);archive=members(deb.read_bytes());self.assertEqual(archive['debian-binary'],b'2.0\n')
  control=tarfile.open(fileobj=io.BytesIO(archive['control.tar.gz']),mode='r:gz').extractfile('./control').read().decode();self.assertIn('Architecture: all',control);self.assertIn('python3-pygame',control)
  with tarfile.open(fileobj=io.BytesIO(archive['data.tar.gz']),mode='r:gz') as tar:
   names=tar.getnames();self.assertTrue(all(n == './usr' or n.startswith('./usr/') for n in names));self.assertFalse(any('/home/' in n or '/etc/' in n or '__pycache__' in n for n in names));self.assertIn('./usr/share/APPLaunch/applications/pocket-market-zero.desktop',names)
   launch=tar.extractfile('./usr/share/APPLaunch/applications/pocket-market-zero.desktop').read().decode()
   icon=next(line[5:] for line in launch.splitlines() if line.startswith('Icon='))
   self.assertEqual(tar.extractfile('./usr/share/APPLaunch/'+icon).read(),(ROOT/'assets/icon.png').read_bytes())
   executable=tar.getmember('./usr/bin/pocket-market-zero');self.assertEqual(executable.mode,0o755)
   seen=set()
   for member in tar.getmembers():
    for parent in Path(member.name).parents:
     if str(parent) != '.':self.assertIn('./'+str(parent),seen,'Parent directory must precede contents')
    seen.add(member.name.rstrip('/'))
    if member.isdir():self.assertEqual(member.mode,0o755)
   for n in names:
    if not tar.getmember(n).isfile():continue
    raw=tar.extractfile(n).read()
    self.assertNotIn(str(ROOT).encode(),raw)
    self.assertNotIn(str(Path.home()).encode(),raw)
if __name__=='__main__':unittest.main()
