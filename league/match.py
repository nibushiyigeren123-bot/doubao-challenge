"""Run the fixed-field solo tournament with untouched published Doubao clones."""
from pathlib import Path
import argparse, collections, json, os, platform, subprocess, sys, tempfile, time, zipfile
from make import ROOT, EP, MODELS, FIELDS, PLAYERS, REF, build, author, canonical, compile_one, original, sha
sys.path.insert(0,str(ROOT/'runner'))
from run import validate_player

def save(p,obj):
    t=p.with_suffix('.tmp')
    t.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    t.replace(p)

def gameset(field, count, seed):
    # Use the published schedule. Only the map, starting seed and number of games vary.
    f,n,seats=FIELDS[field]
    prev=(author.MAP,author.GAMES,author.SEED_BASE)
    author.MAP,author.GAMES,author.SEED_BASE=f,count,seed
    try:return author.stage_schedule(n)
    finally:author.MAP,author.GAMES,author.SEED_BASE=prev

def stats(games,info):
    field=info['map']; n=FIELDS[field][1]; count=info['games']
    name=info['key'].split('_')[1]; start=info['seed']
    if len(games)!=count or sorted(g['id'] for g in games)!=list(range(count)):raise ValueError('局号重复或缺失')
    groups=[collections.Counter(),collections.Counter()]
    out=collections.Counter({k:0 for k in ('wins','draws','losses','clean_games','clean_kills','under20','falls','friendly','alive','steps')})
    for g in games:
        gid=g['id'];side=gid%2;seat=n*side
        if (g['map'],g['n'],g['seed'],g['mode'],g['formation_errors'])!=(field,n+1,start+gid//2,3,['','']) or g['winner'] not in (-1,0,1):
            raise ValueError('赛程异常')
        p=sorted(g['players'],key=lambda q:q['seat'])
        if [x['seat'] for x in p]!=list(range(n+1)): raise ValueError('席位异常')
        me=p[seat]; by=collections.Counter(); mates=collections.Counter()
        fault=[False,False]
        for k,a in enumerate(p):
            other=int(k!=seat); s=groups[other]
            target=Path(info['enemy' if other else 'solo'])
            validate_player(a,target,n+1)
            if (a['team'],a['name'])!=((side^other),'doubao' if other else name):raise ValueError('阵营或选手对不上')
            for stat in ('timeouts','invalid','faults_total','kills','k_fall','k_dart','k_slash'):
                s[stat]+=a[stat]
            if a['faults_total']:fault[other]=True
            s['retired']+=int(a['status']!='ok')
            s['peak_ms']=max(s['peak_ms'],a['max_ms'])
            s['first_ms']=max(s['first_ms'],a['first_ms'])
            s['cpu_ms']+=a['cpu_total_ms']
            killer=a['killer']
            if killer>=0 and killer!=k:
                by[killer]+=1
                if p[killer]['team']==a['team']:mates[killer]+=1
            if other:
                if a['alive']:out['alive']+=1
                elif killer==seat:pass
                elif killer>=0 and killer!=k:out['friendly']+=1
                elif a['cause_name']=='fall':out['falls']+=1
                else:raise ValueError('未归类的淘汰')
                if not a['alive'] and a['dead_t']<20:out['under20']+=1
        if any((q['kills'],q['k_team'])!=(by[k],mates[k]) for k,q in enumerate(p)):raise ValueError('killer 与选手击杀计数不符')
        for s,flag in zip(groups,fault):s['fault_games']+=int(flag)
        if not any(fault):
            out['clean_games']+=1;out['clean_kills']+=me['kills']
        out['steps']+=g['steps']
        out['wins' if g['winner']==side else 'draws' if g['winner']==-1 else 'losses']+=1
        out['best']=max(out['best'],me['kills'])
        out['left' if not side else 'right']+=me['kills']
    if groups[0]['kills']+out['friendly']+out['falls']+out['alive']!=n*count: raise ValueError('归因总数不平')
    return {**dict(out),'solo':dict(groups[0]),'enemy':dict(groups[1])}

def run_one(key, field, out, count=64, seed=1, workers=1, raw=False, replays=True, resume=False):
    f,n,seats=FIELDS[field]
    arena,enemy=original(field)
    solo=compile_one(key,seats,not raw)
    name=key.split('_')[1]
    folder=out/field/key
    report=folder/'summary.json'
    digest={k:sha(p) for k,p in dict(arena=arena,enemy=enemy,solo=solo,map=f).items()}
    if report.exists() and resume:
        saved=json.loads(report.read_text('utf-8'))
        for k,v in dict(hashes=digest,games=count,seed=seed,workers=workers,raw=raw,replays=replays).items():
            if saved[k]!=v: raise RuntimeError(f'不能混用不同条件 {folder} {k}')
        if sha(folder/'games.jsonl')!=saved['records_sha256']: raise RuntimeError('逐局记录已变')
        return saved
    folder.mkdir(exist_ok=False,parents=True)
    # Absolute executable paths are also echoed back by the referee for every seat.
    lines=[f'BOT 0 {name} {solo}',f'BOT 1 doubao {enemy}',*gameset(field,count,seed)]
    data=('\n'.join(lines)+'\n').encode()
    (folder/'schedule.txt').write_bytes(data)
    env=os.environ.copy()
    env.pop('DART_CYCLES_PER_MS',None)
    env.pop('DART_TIMING',None)
    info=dict(key=key,map=field,clones=n,hashes=digest,solo=str(solo),enemy=str(enemy),arena=str(arena),
              raw=raw,workers=workers,games=count,seed=seed,ref=REF,replays=replays,
              machine=platform.platform(),compiler=build.find_cxx(),schedule_sha256=sha(folder/'schedule.txt'))
    records=folder/'games.jsonl'
    t0=time.perf_counter()
    with tempfile.TemporaryDirectory(dir=folder,prefix='stage-') as scratch:
        tmp=Path(scratch);logs=tmp/'stderr';reps=tmp/'replays'
        cmd=[arena,'batch','--sandbox','none','--workers',str(workers)]
        if not raw:
            logs.mkdir()
            cmd+=['--stderr-dir',logs]
        if replays:
            reps.mkdir()
            cmd+=['--replay-dir',reps]
        info['cmd']=[str(x) for x in cmd]
        with records.open('xb') as outlog,(folder/'arena.log').open('wb') as err:
            subprocess.run(cmd,input=data,env=env,stdout=outlog,stderr=err,check=True)
        info['seconds']=round(time.perf_counter()-t0,3)
        games=sorted([json.loads(l) for l in records.read_bytes().splitlines()],key=lambda g:g['id'])
        if replays:
            path=folder/'replays.zip'
            with zipfile.ZipFile(path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=2) as z:
                for g in games:
                    p=reps/('g%d.txt'%g['id'])
                    content=p.read_bytes()
                    if f"END {g['steps']} {g['winner']} {g['digest']} ".encode() not in content:raise ValueError('回放结尾与原始记录不符')
                    z.writestr(p.name,content)
            info['replays_sha256']=sha(path)
        telemetry=[]
        if not raw:
            for g in games:
                gid=g['id']; p=logs/f'g{gid}_p{n*(gid%2)}.txt'
                line=next((l for l in p.read_text('utf-8',errors='replace').splitlines() if l.startswith('LEAGUE ')),None)
                if not line:continue
                st,cut,slow,peak,init,*hist=map(int,line.split()[1:])
                if st!=g['steps']-1 or sum(hist)!=st or len(hist)!=16:raise ValueError('选手步数与裁判不符')
                telemetry.append(dict(id=gid,steps=st,limited=cut,over7ms=slow,wall_peak_us=peak,first_us=init,bins500us=hist))
            save(folder/'timing.json',telemetry)
        info['telemetry_games']=len(telemetry)
        info['limited']=sum(t['limited'] for t in telemetry)
        info['over7ms']=sum(t['over7ms'] for t in telemetry)
        info['wall_peak_us']=max((t['wall_peak_us'] for t in telemetry),default=0)
        info['records_sha256']=sha(records)
        info['results']=stats(games,info)
    save(report,info)
    s=info['results'];me=s['solo'];they=s['enemy']
    print(f"{key:12s} {field:7s} {s['wins']:2d}/{count} K={me['kills']:4d} max={s['best']:2d} "
          f"TO={me['timeouts']}/{they['timeouts']} exit={me['retired']}/{they['retired']} "
          f"peak={me['peak_ms']:6.2f}ms guard={info['limited']}/{s['steps']-count} "
          f"telemetry={len(telemetry)} wall>7ms={info['over7ms']} {info['seconds']:.1f}s",flush=True)
    return info

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('keys',nargs='*')
    p.add_argument('--field',choices=(*FIELDS,'both'),default='both')
    p.add_argument('--games',type=int,default=64)
    p.add_argument('--seed',type=int,default=1)
    p.add_argument('--workers',type=int,default=1,choices=(1,2,3,4))
    p.add_argument('--raw',action='store_true',help='对照组，使用修复前的单人程序')
    p.add_argument('--no-replays',action='store_true')
    p.add_argument('--resume',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.games<2 or a.games%2 or a.seed<1:p.error('需要正偶数局、正种子')
    keys=a.keys or PLAYERS
    if set(keys)-set(PLAYERS) or len(set(keys))!=len(keys):p.error('选手重复或不存在')
    for field in (FIELDS if a.field=='both' else [a.field]):
        for key in keys:
            run_one(key,field,a.out.resolve(),a.games,a.seed,a.workers,a.raw,not a.no_replays,a.resume)
if __name__=='__main__':main()
