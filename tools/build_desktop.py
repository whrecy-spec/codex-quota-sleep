"""Build the single-file Windows x64 GUI, with private, verified CPython.
Developer-only command: python tools/build_desktop.py . No pip or admin rights.
"""
import hashlib
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from brand_icon import icon

ROOT=Path(__file__).resolve().parents[1]
VERSION='3.13.15'
SHA='791ada5e20aba24524f8d939cdeb069976d632a699fe5cb65274b23f4545e68a'
URL=f'https://www.python.org/ftp/python/{VERSION}/python-{VERSION}-embeddable-amd64.zip'
def build():
    if os.name!='nt': raise SystemExit('Requires Windows x64 and .NET Framework 4.8.')
    build=ROOT/'build';dist=ROOT/'dist';build.mkdir(exist_ok=True);dist.mkdir(exist_ok=True)
    cached=build/f'cpython-{VERSION}-amd64.zip'
    if not cached.exists():
        with urllib.request.urlopen(URL,timeout=30) as r: raw=r.read()
        if hashlib.sha256(raw).hexdigest()!=SHA: raise SystemExit('Downloaded CPython SHA-256 mismatch.')
        cached.write_bytes(raw)
    if hashlib.sha256(cached.read_bytes()).hexdigest()!=SHA: raise SystemExit('Cached CPython SHA-256 mismatch.')
    fw=Path(os.environ['WINDIR'])/'Microsoft.NET'/'Framework64'/'v4.0.30319'
    csc=fw/'csc.exe';wpf=fw/'WPF'
    with tempfile.TemporaryDirectory(prefix='desktop-',dir=build) as work:
        work=Path(work); payload=work/'payload.zip'
        with zipfile.ZipFile(payload,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as out:
            with zipfile.ZipFile(cached) as runtime:
                for n in runtime.namelist(): out.writestr('python/'+n,runtime.read(n))
            for p in sorted((ROOT/'quotasleep').glob('*.py')): out.write(p,'app/quotasleep/'+p.name)
            for p,name in [(ROOT/'quota_sleep.py','quota_sleep.py'),(ROOT/'desktop/bridge.py','bridge.py')]:
                out.write(p,'app/'+name)
            out.write(ROOT/'LICENSE','LICENSE-project.txt')
            out.write(ROOT/'desktop/THIRD-PARTY.txt','THIRD-PARTY.txt')
        ident=work/'build.id';ident.write_text(hashlib.sha256(payload.read_bytes()).hexdigest()[:24],encoding='ascii')
        exe=work/'QuotaSleep.exe'; ico=work/'QuotaSleep.ico';ico.write_bytes(icon())
        subprocess.run([str(csc),'/nologo','/target:winexe','/platform:x64','/optimize+','/utf8output','/codepage:65001',
                        '/out:'+str(exe),'/win32icon:'+str(ico),'/resource:'+str(payload)+',payload.zip','/resource:'+str(ident)+',build.id',
                        '/resource:'+str(ROOT/'desktop/Dashboard.xaml')+',dashboard.xaml',
                        '/resource:'+str(ROOT/'desktop/strings.json')+',strings.json','/win32manifest:'+str(ROOT/'desktop/app.manifest'),
                        *['/reference:'+str(wpf/(a+'.dll')) for a in ['WindowsBase','PresentationCore','PresentationFramework']],
                        '/reference:System.Xaml.dll','/reference:System.Windows.Forms.dll','/reference:System.Web.Extensions.dll',
                        '/reference:System.IO.Compression.dll','/reference:System.IO.Compression.FileSystem.dll',
                        str(ROOT/'desktop/LanguagePreference.cs'),str(ROOT/'desktop/Localization.cs'),str(ROOT/'desktop/Program.cs')],check=True)
        shutil.copyfile(exe,ROOT/'QuotaSleep.exe')
        with zipfile.ZipFile(dist/'QuotaSleep-Windows-x64.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            z.write(exe,'QuotaSleep.exe')
            z.write(ROOT/'desktop/QUICKSTART.txt','快速开始.txt')
            z.write(ROOT/'desktop/QUICKSTART.en.txt','QUICKSTART.en.txt')
            z.write(ROOT/'LICENSE','LICENSE.txt')
            z.write(ROOT/'desktop/THIRD-PARTY.txt','THIRD-PARTY.txt')
    print('Desktop:',ROOT/'QuotaSleep.exe', (ROOT/'QuotaSleep.exe').stat().st_size,'bytes')
    print('SHA256:',hashlib.sha256((ROOT/'QuotaSleep.exe').read_bytes()).hexdigest())
if __name__=='__main__': build()
