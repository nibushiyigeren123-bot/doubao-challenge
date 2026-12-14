"""Reconcile the native schedule, executables, seat-level JSON and every replay.

Read-only audit. This file never starts a match or changes a referee decision.
Run 'python -B league/audit.py --available' for an in-progress sweep.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import zipfile

from make import ROOT, SDK, REF, PLAYERS, FIELDS, LABEL, canonical, assemble, sha
from match import gameset, stats

FIELDS_ZH = {'caldera':'火山口','rim':'环火台'}
VER = {11:'第11集·个人版',12:'第12集·团队版'}
DEFAULT = ROOT/'results/final'
CONTROL = ROOT/'results/control'
COLUMNS = {
    'key':'程序编号','name':'模型','version':'程序版本','field':'地图','n':'敌方人数',
    'gid':'局号','seed':'种子','side':'选手位置','seat':'选手席位','steps':'局长_步',
    'result':'胜负','kills':'选手击杀','dart':'飞镖','slash':'挥砍','kick':'踢落',
    'friendly':'敌方误伤出局','falls':'无归属跌落','alive':'敌方存活','start':'前8步对手出局',
    'allgone':'对手全灭','status':'选手进程','late':'选手超时','invalid':'选手非法',
    'faults':'选手总故障','peak':'选手单步峰值_ms','first':'选手首步_ms',
    'simultaneous':'选手超时且有对手同一步超时','foe_late':'敌方超时','foe_invalid':'敌方非法',
    'foe_faults':'敌方总故障','foe_retired':'敌方异常停机','guard':'选手触发保护步数',
    'over7':'选手决策墙钟超过7ms步数','wall':'选手决策墙钟峰值_微秒',
    'digest':'原裁判指纹','zip':'回放压缩包_相对结果目录','member':'包内文件'
}
# The stage manifest already records these. Pinning both here also detects archive mixing.
EXPECTED = {
    'caldera':('36eea6851f84360b0ddbd41de0843deeb56b22c1ae27076d94d11abd669e7b80',
               '51b5bb24b75a60e37cde7083437aa02b9ec2ed7e29fc75d6ea51c20b923c8c5f'),
    'rim':('7fa03c8e8212bdcdd3f064f65c2618fc7397a65eb176603ab7a9d9cccecc0eba',
           '2c90200f20c5ebf3a76e0c13b572e188f4c5016e63a77f15f949b32235a73fd6')
}

def require(test, reason):
    if not test: raise ValueError(reason)

def read(p):
    return json.loads(p.read_bytes())

def identity(key):
    ver,name=key.split('_')
    return dict(key=key, name=LABEL[name], ep=int(ver))

@lru_cache(maxsize=None)
def binary_digest(p):
    return sha(p)

@lru_cache(maxsize=None)
def verify_source(key,raw):
    source,delta=assemble(key,not raw)
    root=ROOT/'build'/('original' if raw else 'fixed')
    cpp=root/f'source/{key}.cpp'
    require(cpp.read_bytes()==source.encode('utf-8'),f'源代码不一致 {cpp}')
    if not raw:
        require((root/f'changes/{key}.diff').read_bytes()==delta.encode('utf-8'),f'补丁不一致 {key}')
    return sha(cpp)

def after(data, prefix):
    i=0
    while True:
        i=data.find(prefix,i)
        if i<0: return
        i+=len(prefix)
        j=data.find(b'\n',i)
        yield data[i:j if j>=0 else len(data)].rstrip(b'\r')
        i=j if j>=0 else len(data)

def verify_replay(data,g):
    """Every death is independently checked against E, RESULT and the seat report."""
    n=g['n']
    players=sorted(g['players'],key=lambda p:p['seat'])
    pos=data.find(b'\nS 0 |')
    require(pos>=0, '无初始状态')
    head=data[:pos].splitlines()
    require(head[0]==b'DART-REPLAY 2' and head[1]==b'ENGINE dartfu-v3','回放版本')
    cfg=dict(x.split('=',1) for x in head[2].decode().split()[1:])
    expected={'MODE':3,'STEPS':1200,'CLONES':n-1,'SOLO_SIDE':g['id']%2}
    require(all(cfg[k]==str(v) for k,v in expected.items()),'回放人数/模式/阵营不同')
    required=[f"SEED {g['seed']}",'MODE 3 elimination',f"MAPNAME {g['map']}",f"PLAYERS {n}",'LIMITS 10.000 1000.000']
    require(all(head.count(v.encode())==1 for v in required),'种子/地图/判时')
    expected_names=[f"PLAYER {p['seat']} {p['team']} {p['name']}".encode() for p in players]
    require([s for s in head if s.startswith(b'PLAYER ')]==expected_names,'回放座位')
    require(data.count(b'\nS ')==g['steps']+1 and data.count(b'\nA ')==g['steps'],'回放帧数')
    tail=data.rpartition(b'\nEND ')[2].splitlines()
    require(tail and tail[0].split()[:3]==[str(g[k]).encode() for k in ('steps','winner','digest')],'回放终局')
    results=[('RESULT '+' '.join(str(q[k]) for k in ('seat','rank','dead_t','cause','killer','kills'))).encode() for q in players]
    require(tail[1:]==results,'回放 RESULT 不符')
    deaths=Counter()
    for row in after(data,b'\nE '):
        parts=row.split()
        if parts[1]==b'DEATH':
            deaths[tuple(map(int,(parts[0],parts[2],parts[3],parts[4])))]+=1
    expected_deaths=Counter((p['dead_t'],p['seat'],p['cause'],p['killer']) for p in players if not p['alive'])
    require(deaths==expected_deaths,'回放 DEATH 与裁判不同')
    faults=defaultdict(list)
    for row in after(data,b'\nF '):
        t,k,kind,*_=row.split(b' ',3)
        require(0<=int(k)<n,'故障席位')
        faults[int(k)].append((int(t),kind.decode('ascii')))
    for q in players:
        issues=faults[q['seat']]
        visible=issues[:20]
        # The referee keeps the last cleanup error in the 20-line JSON excerpt.
        if len(issues)>20 and issues[-1][1]=='cleanup': visible[-1]=issues[-1]
        require(len(issues)==q['faults_total'] and visible==[(t,kind) for t,kind,_ in q['faults']],'回放故障明细')
        require(sum(kind=='timeout' for _,kind in issues)==q['timeouts'],'超时计数')
    return faults

def describe(g,info,timing,faults):
    gid=g['id']; n=g['n']-1; side=gid%2; seat=n*side
    key=info['key']; field=info['map']; who=identity(key)
    me=next(q for q in g['players'] if q['seat']==seat)
    foes=[q for q in g['players'] if q['seat']!=seat]
    other=lambda k:sum(q[k] for q in foes)
    foe_steps={t for k in faults if k!=seat for t,kind in faults[k] if kind=='timeout'}
    both=sum(t in foe_steps and kind=='timeout' for t,kind in faults.get(seat,[]))
    count=Counter(q['killer'] for q in foes if not q['alive'])
    require(count[seat]==me['kills']==me['k_dart']+me['k_slash']+me['k_fall'],'击杀来源')
    require(not me['k_team'] and not any(q['seat']==q['killer'] for q in foes),'自杀归因')
    require(all(q['alive'] or q['killer']>=0 or q['cause']==3 for q in foes),'无归属原因')
    alive=other('alive')
    return dict(key=key,name=who['name'],version=VER[who['ep']],field=FIELDS_ZH[field],n=n,gid=gid,
        seed=g['seed'],side='右' if side else '左',seat=seat,steps=g['steps'],
        result='胜' if g['winner']==side else '平' if g['winner']==-1 else '负',
        kills=me['kills'],dart=me['k_dart'],slash=me['k_slash'],kick=me['k_fall'],
        friendly=n-count[seat]-count[-1]-alive,falls=count[-1],alive=alive,
        start=sum(0<=q['dead_t']<8 for q in foes),allgone=int(not alive),
        status=me['status'],late=me['timeouts'],invalid=me['invalid'],faults=me['faults_total'],
        peak=me['max_ms'],first=me['first_ms'],simultaneous=both,foe_late=other('timeouts'),
        foe_invalid=other('invalid'),foe_faults=other('faults_total'),foe_retired=sum(q['status']!='ok' for q in foes),
        guard=timing.get('limited',''),over7=timing.get('over7ms',''),wall=timing.get('wall_peak_us',''),
        digest='0x'+g['digest'],zip=f'{field}/{key}/replays.zip',member=f'g{gid}.txt')

def stage(root,field,key,raw=False,strict=True):
    folder=root/field/key
    info=read(folder/'summary.json')
    map_file,n,seats=FIELDS[field]
    expected=dict(key=key,map=field,clones=n,raw=raw,workers=1,games=64,seed=1,ref=REF,replays=True)
    require(all(info.get(k)==v for k,v in expected.items()),f'{folder} 场次、模式或修复状态')
    arena,enemy,solo=[Path(info[k]) for k in ('arena','enemy','solo')]
    code_root=ROOT/'build'/('original' if raw else 'fixed')
    require(solo.parent==code_root and solo.name.startswith(f'{key}-{seats}-') and solo!=enemy,'单人程序')
    require(enemy.parent==arena.parent==SDK/'build/clone-challenge' and enemy.name.startswith('doubao-') and arena.name.startswith('arena-'),'裁判/敌队来源')
    hashes={k:binary_digest(p) for k,p in dict(arena=arena,enemy=enemy,solo=solo,map=map_file).items()}
    require(hashes==info['hashes'],'程序或地图哈希漂移')
    if strict: require((hashes['arena'],hashes['enemy'])==EXPECTED[field],'与本次固定的原版二进制不一致')
    info['source_sha256']=verify_source(key,raw)
    cmd=info['cmd']
    require(cmd[:6]==[str(arena),'batch','--sandbox','none','--workers','1'] and
            cmd[6::2]==(['--replay-dir'] if raw else ['--stderr-dir','--replay-dir']) and
            len(cmd)==(8 if raw else 10),'裁判参数')
    for fn,attr in [('games.jsonl','records_sha256'),('replays.zip','replays_sha256'),('schedule.txt','schedule_sha256')]:
        require(sha(folder/fn)==info[attr],f'{folder} {fn} 哈希')
    lines=[f"BOT 0 {key.split('_')[1]} {solo}",f"BOT 1 doubao {enemy}",*gameset(field,64,1)]
    require((folder/'schedule.txt').read_bytes()==('\n'.join(lines)+'\n').encode(),'原定赛程')
    games=sorted([json.loads(l) for l in (folder/'games.jsonl').read_bytes().splitlines()],key=lambda g:g['id'])
    require(stats(games,info)==info['results'],'复算结果')
    telemetry=read(folder/'timing.json') if not raw else []
    timing={t['id']:t for t in telemetry}
    require(len(timing)==len(telemetry)==info['telemetry_games'] and set(timing)<=set(range(64)),'计时局号')
    for t in telemetry:
        require(t['steps']==games[t['id']]['steps']-1==sum(t['bins500us']) and len(t['bins500us'])==16
                and 0<=t['limited']<=t['steps'] and 0<=t['over7ms']<=t['steps'],'墙钟分布')
    require(sum(t['limited'] for t in telemetry)==info['limited'] and sum(t['over7ms'] for t in telemetry)==info['over7ms']
            and max((t['wall_peak_us'] for t in telemetry),default=0)==info['wall_peak_us'],'限时报告')
    rows=[]
    # Hash the complete S 0 line. This includes every actor's starting position, team visibility,
    # resources and the initial state of each projectile, before any strategy can move.
    info['opening_hashes']=[]
    with zipfile.ZipFile(folder/'replays.zip') as archive:
        require(archive.namelist()==[f'g{i}.txt' for i in range(64)],'回放重复、乱序或缺失')
        for g in games:
            gid=g['id']
            try:
                data=archive.read(f'g{gid}.txt')  # read() verifies the member CRC too.
                require(Path(g['replay'])==Path(cmd[-1])/f'g{gid}.txt','原始回放路径')
                rows.append(describe(g,info,timing.get(gid,{}),verify_replay(data,g)))
                start=data.index(b'\nS 0 |')+1
                info['opening_hashes'].append(hashlib.sha256(data[start:data.index(b'\n',start)].rstrip(b'\r')).hexdigest())
            except Exception as ex:
                raise ValueError(f'{field}/{key}/g{gid}: {ex}') from ex
    r=info['results']
    for k in ('alive','friendly','falls'):
        require(sum(row[k] for row in rows)==r[k],k)
    require(sum(row['kills'] for row in rows)==r['solo']['kills'] and max(row['kills'] for row in rows)==r['best'],'击杀总数')
    return info,rows

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('keys',nargs='*',choices=None)
    ap.add_argument('--field',choices=tuple(FIELDS))
    ap.add_argument('--root',type=Path)
    ap.add_argument('--raw',action='store_true')
    ap.add_argument('--available',action='store_true',help='检查已完成的整组，跳过未完成的组')
    ap.add_argument('--local-build',action='store_true',help='复赛事后检查，允许本机重编的上游文件散列变化')
    args=ap.parse_args()
    canonical()
    root=(args.root or (CONTROL if args.raw else DEFAULT)).resolve()
    keys=args.keys or PLAYERS
    require(set(keys)<=set(PLAYERS) and len(keys)==len(set(keys)),'程序编号')
    total=0
    for field in ([args.field] if args.field else FIELDS):
        for key in keys:
            if args.available and not (root/field/key/'summary.json').exists():continue
            entry,rows=stage(root,field,key,args.raw,not args.local_build)
            print(field,key,len(rows),'OK',entry['results']['solo']['kills'],flush=True)
            total+=len(rows)
    require(total,'没有完整分组')
    print('checked',total,'games')

if __name__=='__main__':main()
