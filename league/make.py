"""Build all restored entrants from checked-in, pinned originals. Does not patch the opponents."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse, difflib, hashlib, importlib, json, os, re, runpy, subprocess, sys, tempfile
ROOT = Path(__file__).resolve().parents[1]
EP = ROOT / 'upstream/boomerang-team'
SDK = EP / 'workspace'
CACHE=ROOT / 'build'
sys.dont_write_bytecode=True
sys.path[:0]=[str(ROOT),str(EP)]
import clone_challenge as author
from clone_challenge import build
if '-D_WIN32_WINNT=0x0A00' not in build.ARENA_FLAGS:
    build.ARENA_FLAGS.append('-D_WIN32_WINNT=0x0A00')
REF='262ec02493d111448c0db48a228c989d81ac7138'
MODELS={'astra':'gpt-6.2-astra',**author.OPPONENTS}
LABEL={'astra':'GPT-6.2 Astra','sol':'GPT-6.2 Sol','fable':'Claude Fable 5.2','opus':'Claude Opus 5.5',
       'carbon':'Gemini 4 Carbon','hydrogen':'Gemini 4 Hydrogen','grok':'Grok 4.7','glm':'GLM 5.3',
       'kimi':'Kimi K3.1 Pro','deepseek':'DeepSeek V4.1 Flash','qwen':'Qwen4 Max','mimo':'MiMo V2.6 Pro','doubao':'豆包 Seed Evolving'}
FIX={'openai':'astra sol','claude':'fable opus kimi','gemini':'carbon hydrogen','others':'deepseek glm grok','personal':'qwen mimo doubao'}
PATCH={n:mod for mod,names in FIX.items() for n in names.split()}
PLAYERS=[f'{episode}_{name}' for episode in (11,12) for name,model in MODELS.items()
         if episode==11 or (EP/'bots'/model/'player.cpp').is_file()]
assert len(PLAYERS)==23 and len(set(PLAYERS))==len(PLAYERS)
FIELDS={'caldera':(SDK/'maps/caldera.txt',38,40),'rim':(ROOT/'maps/rim.txt',62,63)}
PIN={v['path']:v['sha'] for f in ('tree','solo') for v in json.loads((ROOT/f'provenance/{f}.json').read_text('utf8')) if v['type']=='blob'}

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def checked(p):
    raw=p.read_bytes()
    actual=hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()
    if actual!=PIN[p.relative_to(ROOT/'upstream').as_posix()]:
        raise RuntimeError(f'上游源码已变化 {p}')
    return raw.decode('utf-8-sig').replace('\r\n','\n')

def canonical():
    for p in ('build_engine.py','clone_challenge.py','engine/arena.cpp','engine/json.hpp','workspace/dart.hpp',
              'workspace/maps/caldera.txt','clone-bots/fable_radio.hpp','clone-bots/doubao-seed-evolving/player.cpp',
              '../boomerang/bots/doubao-seed-evolving/player.cpp'):
        checked((EP/p).resolve())

def original(field):
    canonical()
    f,n,seats=FIELDS[field]
    cxx=build.find_cxx()
    arena,enemy=[author.compile_program(nm,cxx,seats) for nm in ('arena','doubao')]
    cap=int(subprocess.check_output([arena,'clone-capacity','--map',f]))
    if cap!=seats-1 or n>cap: raise ValueError(f'{f}: {cap}')
    return arena,enemy

def assemble(key,patched=True):
    if key not in PLAYERS: raise KeyError(key)
    ver,name=key.split('_'); ep=int(ver); model=MODELS[name]
    src=(EP if ep==12 else EP.parent/'boomerang')/'bots'/model/'player.cpp'
    raw=checked(src)
    base=raw
    wrapper=''
    if ep==11 and name!='astra':
        folder=EP/'clone-bots'/model
        wrapper=checked(folder/'player.cpp')
        prep=folder/'prepare.py'
        if prep.exists():
            checked(prep)
            with tempfile.TemporaryDirectory() as tmp:
                inc=Path(tmp)/'prepared.inc'
                runpy.run_path(str(prep))['prepare'](inc)
                base=inc.read_text(encoding='utf8')
    revised=importlib.import_module('fixes.'+PATCH[name]).patch(name,ep,base) if patched else base
    if patched and revised==base: raise ValueError('empty patch '+key)
    if wrapper:
        wrapped=wrapper.replace('../fable_radio.hpp','fable_radio.hpp')
        rev,count=re.subn(r'^#include "[^"]+(?:player\.cpp|_team_policy\.inc)"\s*$',lambda _:revised,wrapped,flags=re.M)
        if count!=1: raise ValueError('wrapper '+key)
    else: rev=revised
    buf=('#include "limit.hpp"\n' if patched else '')+rev+'\n'
    return buf,''.join(difflib.unified_diff(base.splitlines(True),revised.splitlines(True),
                               fromfile=f'published/{key}.cpp',tofile=f'patched/{key}.cpp',n=3))

def put(p,data):
    b=data.encode('utf8')
    if not p.exists() or p.read_bytes()!=b:
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(b)

def compile_one(key,seats=63,patched=True):
    source,delta=assemble(key,patched)
    path=CACHE/('fixed' if patched else 'original')
    cpp=path/'source'/f'{key}.cpp'
    put(cpp,source)
    if patched:put(path/'changes'/f'{key}.diff',delta)
    flags=[*build.BOT_FLAGS,f'-DDART_MAX_PLAYERS={seats}','-I',str(SDK),'-I',str(EP/'clone-bots'),'-I',str(ROOT/'league')]
    cxx=build.find_cxx()
    signature=hashlib.sha256((repr((cxx,flags))+source+sha(SDK/'dart.hpp')+sha(EP/'clone-bots/fable_radio.hpp')+
                                  (sha(ROOT/'league/limit.hpp') if patched else '')).encode()).hexdigest()
    out=path/f'{key}-{seats}-{signature[:16]}.exe'
    if not out.exists():
        with tempfile.TemporaryDirectory(dir=path) as td:
            build.run_compile(cxx,[*flags,str(cpp),'-o','player.exe'],Path(td),key)
            try:(Path(td)/'player.exe').rename(out)
            except FileExistsError:pass
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('keys',nargs='*')
    p.add_argument('--seats',nargs='+',type=int,default=[63,40])
    p.add_argument('--raw',action='store_true')
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();canonical()
    def job(it):
        k,s=it
        try:print(compile_one(k,s,not a.raw).name,flush=True)
        except (Exception,SystemExit) as e:
            print(k,s,'ERROR',e,flush=True)
            return 1
        return 0
    bad=0
    with ThreadPoolExecutor(a.jobs) as pool:
        for s in a.seats:bad+=sum(pool.map(job,[(k,s) for k in (a.keys or PLAYERS)]))
    if bad:raise SystemExit(f'编译失败 {bad} 项')
if __name__=='__main__':main()

