"""Explicit host, no credentials in files. --sync provides a no-root iteration path."""
import argparse,subprocess,re,shlex,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser();p.add_argument('target',help='user@device-ip');p.add_argument('--sync',action='store_true');p.add_argument('--install',action='store_true');p.add_argument('--doctor',action='store_true');a=p.parse_args()
if not re.fullmatch(r'[a-zA-Z0-9_.-]+@[a-zA-Z0-9_.:-]+',a.target):p.error('Use an explicit user@host')
base=['ssh','-o','ConnectTimeout=8','-o','StrictHostKeyChecking=accept-new',a.target]
def remote(command):subprocess.run(base+[command],check=True)
if a.doctor:
 script=(ROOT/'tools/device_probe.py').read_text(encoding='utf-8')
 subprocess.run(base+['python3 -'],input=script,text=True,check=True);sys.exit()
if a.sync:
 remote('mkdir -p "$HOME/.local/share/pocket-market-zero-dev"')
 subprocess.run(['rsync','-az','--delete','--exclude=__pycache__','--exclude=.git','--exclude=dist','--exclude=tests','--exclude=assets/previews',str(ROOT)+'/',a.target+':.local/share/pocket-market-zero-dev/'],check=True)
 print('Updated development files. Reopen Pocket Market or use F5 to reload. Config is unchanged.');sys.exit()
packages=list((ROOT/'dist').glob('*.deb'))
if not packages:p.error('Build a package first: python3 tools/package.py')
pkg=max(packages,key=lambda p:p.stat().st_mtime)
remote('mkdir -p "$HOME/.cache/pocket-market-zero"')
subprocess.run(['scp',str(pkg),a.target+':.cache/pocket-market-zero/'+pkg.name],check=True)
command='sudo apt install "$HOME/.cache/pocket-market-zero/'+pkg.name+'"'
if a.install:subprocess.run(base[:-1]+['-t',a.target,command],check=True)
else:print('Transferred. Install on Zero:',command)
