"""Deterministic Debian archive, built on macOS without dpkg or a cross compiler."""
from pathlib import Path
import hashlib,io,json,tarfile,time
ROOT=Path(__file__).resolve().parents[1];VERSION='0.1.1';PACKAGE='pocket-market-zero';epoch=1795392000
assert json.loads((ROOT/'app-builder.json').read_text())['version']==VERSION,'Package metadata version mismatch'
assert ('\"'+VERSION+'\"') in (ROOT/'pocket_market/__init__.py').read_text(),'Runtime version mismatch'
files={}
for directory in ['pocket_market','assets']:
 for p in sorted((ROOT/directory).rglob('*')):
  if p.is_file() and '__pycache__' not in p.parts and 'previews' not in p.parts:
   files['usr/share/APPLaunch/apps/'+PACKAGE+'/'+str(p.relative_to(ROOT))]=(p.read_bytes(),0o644)
files['usr/bin/'+PACKAGE]=((ROOT/'packaging/pocket-market-zero').read_bytes(),0o755)
icon_path='share/images/pocket-market-zero-v5.png'
files['usr/share/APPLaunch/'+icon_path]=((ROOT/'assets/icon.png').read_bytes(),0o644)
desktop=(ROOT/'packaging/pocket-market-zero.desktop').read_text(encoding='utf-8')
files['usr/share/APPLaunch/applications/'+PACKAGE+'.desktop']=(desktop.encode(),0o644)
files['usr/share/doc/'+PACKAGE+'/copyright']=((ROOT/'LICENSE').read_bytes(),0o644)
files['usr/share/doc/'+PACKAGE+'/README.md']=((ROOT/'README.md').read_bytes(),0o644)
control=f'''Package: {PACKAGE}
Version: {VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: Market Deck Zero
Installed-Size: {sum(len(v[0]) for v in files.values())//1024+1}
Depends: python3 (>= 3.9), python3-pygame, python3-qrcode, python3-evdev, fonts-noto-cjk, fonts-dejavu-core, ca-certificates, tzdata, network-manager
Description: Market Deck Zero stock watchlist for CardputerZero
 US, HK and A-share watchlist with charts, cards, search and phone editing.
 Python/SDL application; no root runtime and no background service.
'''.encode()
def tar(entries, include_directories=False):
 b=io.BytesIO()
 with tarfile.open(fileobj=b,mode='w:gz',format=tarfile.GNU_FORMAT) as archive:
  if include_directories:
   directories=set()
   for path in entries:
    directories.update(str(parent) for parent in Path(path).parents if str(parent) != '.')
   for path in sorted(directories,key=lambda value:(value.count('/'),value)):
    info=tarfile.TarInfo('./'+path+'/');info.type=tarfile.DIRTYPE;info.mode=0o755;info.uid=info.gid=0;info.uname=info.gname='root';info.mtime=epoch;archive.addfile(info)
  for path,(raw,mode) in sorted(entries.items()):
   info=tarfile.TarInfo('./'+path);info.size=len(raw);info.mode=mode;info.uid=info.gid=0;info.uname=info.gname='root';info.mtime=epoch;archive.addfile(info,io.BytesIO(raw))
 # gzip header mtime is normalized for repeatability.
 raw=bytearray(b.getvalue());raw[4:8]=(0).to_bytes(4,'little');return bytes(raw)
def ar_member(name,data):
 header=f'{name+"/":<16}{epoch:<12}{0:<6}{0:<6}{100644:<8}{len(data):<10}`\n'.encode();assert len(header)==60
 return header+data+(b'\n' if len(data)%2 else b'')
md5=''.join(hashlib.md5(raw).hexdigest()+'  '+path+'\n' for path,(raw,_) in sorted(files.items())).encode()
blob=b'!<arch>\n'+ar_member('debian-binary',b'2.0\n')+ar_member('control.tar.gz',tar({'control':(control,0o644),'md5sums':(md5,0o644)}))+ar_member('data.tar.gz',tar(files,include_directories=True))
out=ROOT/'dist'/f'{PACKAGE}_{VERSION}_all.deb';out.parent.mkdir(exist_ok=True);out.write_bytes(blob)
(ROOT/'dist/SHA256SUMS').write_text(hashlib.sha256(blob).hexdigest()+'  '+out.name+'\n')
print(out)
