"""Run host checks, build the deb, and attach explicit hardware-verification limits."""
from pathlib import Path
import subprocess,sys,json,re,hashlib,zipfile
ROOT=Path(__file__).resolve().parents[1];out=ROOT/'dist';out.mkdir(exist_ok=True)
version=json.loads((ROOT/'app-builder.json').read_text())['version']
r=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,text=True,capture_output=True);log=(r.stdout+r.stderr).replace(str(ROOT),'/build/pocket-market-zero')
(out/'test-results.txt').write_text(log,encoding='utf-8');print(log[-220:]);r.check_returncode()
match=re.search(r'Ran (\d+) tests',log);count=int(match[1])
subprocess.run([sys.executable,str(ROOT/'tools/check_views.py')],cwd=ROOT,check=True)
subprocess.run([sys.executable,str(ROOT/'tools/package.py')],cwd=ROOT,check=True)
record={'version':version,'host_tests':count,'passed':count,'official_interfaces':['BMI270 IIO -> screen y,-x,z','BQ battery sysfs','backlight sysfs','NetworkManager/nmcli','APPLaunch Sysplause desktop entry'],'live_quotes':['usBRK.B','usBMNU','hk00700','sh600519'],'live_daily_charts':['usBRK.B','usBMNU','hk00700','sh600519'],'live_search':['BMNU','腾讯'],'device_ssh':'still unreachable; native Terminal also timed out','device_installed':False,'device_ui_imu_power_verified':False,'published':False}
record['continuous_navigation_runtime']=json.loads((out/'live-runtime.json').read_text()) if (out/'live-runtime.json').exists() else None
(out/'verification.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
label=version.replace('~','-');archive_path=out/f'pocket-market-zero-{label}-source.zip'
with zipfile.ZipFile(archive_path,'w',zipfile.ZIP_DEFLATED) as archive:
 for folder in ['pocket_market','assets','tools','tests','docs','packaging']:
  for p in sorted((ROOT/folder).rglob('*')):
   if p.is_file() and '__pycache__' not in p.parts:archive.write(p,str(p.relative_to(ROOT)))
 for name in ['README.md','LICENSE','app-builder.json']:archive.write(ROOT/name,name)
(out/'SHA256SUMS').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in sorted(out.iterdir()) if p.is_file() and p.name!='SHA256SUMS'))
print(f'{version}: {count} host checks passed; device verification remains pending')
