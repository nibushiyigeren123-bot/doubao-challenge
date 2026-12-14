"""Pure statistics on validated one-row-per-game records. No match execution."""
from collections import Counter
import random
from audit import FIELDS, FIELDS_ZH, identity, PLAYERS, require, VER

RANK_FIELDS = {
    'rank':'总名次','key':'程序编号','name':'模型','version':'版本','kills':'总击杀',
    'mean':'场均击杀','caldera':'火山口击杀','caldera_rank':'火山口名次','rim':'环火台击杀','rim_rank':'环火台名次',
    'best':'单局最高','wins':'胜场','zero_kill_wins':'零杀胜场','draws':'平局','losses':'负场','games':'对局数','allgone':'对手全灭局数',
    'win_kills':'胜局中的击杀','draw_kills':'平局中的击杀','loss_kills':'负局中的击杀',
    'dart':'飞镖','slash':'挥砍','kick':'踢落','friendly':'敌方友伤出局','falls':'无归属跌落','alive':'敌方存活',
    'late':'选手超时','late_games':'选手超时局','invalid':'选手非法','retired':'选手异常停机','peak':'选手单步峰值_ms',
    'steps':'普通步数','guard':'触发限时保护步数','foe_late':'敌方超时','foe_invalid':'敌方非法',
    'foe_retired':'敌方异常停机','clean_games':'双方无故障局数','clean_kills':'双方无故障局选手击杀',
    'left':'选手在左击杀','right':'选手在右击杀','clean_foe_games':'敌队无故障局数','clean_foe_kills':'敌队无故障局选手击杀'
}
PAIRED_FIELDS = {
    'rank':'正式名次','key':'程序编号','name':'模型','version':'版本','sample':'范围','games':'各版本局数',
    'raw_kills':'修前击杀','kills':'修后击杀','diff_kills':'击杀变化','raw_wins':'修前胜场','wins':'修后胜场',
    'raw_late':'修前超时','late':'修后超时','raw_late_games':'修前超时局数','late_games':'修后超时局数',
    'raw_retired':'修前异常停机','retired':'修后异常停机','raw_invalid':'修前非法','invalid':'修后非法',
    'higher':'击杀增加局数','equal':'击杀相同局数','lower':'击杀减少局数',
    'raw_foe_late':'未修选手面对的敌队超时','foe_late':'修复选手面对的敌队超时',
    'raw_foe_retired':'未修选手面对的敌队停机','foe_retired':'修复选手面对的敌队停机'
}

def aggregate(rows):
    require(rows,'缺少数据')
    c=Counter()
    statuses=Counter()
    for row in rows:
        statuses[row['status']]+=1
        for k in ['n','kills','dart','slash','kick','friendly','falls','alive','start','allgone','late','invalid',
                  'faults','simultaneous','foe_late','foe_invalid','foe_faults','foe_retired','over7','guard']:
            c[k]+=row[k] or 0
        c['steps']+=row['steps']-1
        c['telemetry']+=int(row['wall']!='')
        c['late_in_games_without_slow_decisions']+=row['late'] if row['over7']==0 else 0
        c['late_monitored']+=row['late'] if row['over7']!='' else 0
        c['late_without_same_tick_and_with_slow_decisions']+=(row['late']-row['simultaneous']) if row['over7'] else 0
        c['early_failures']+=int(row['status']!='ok' and row['late']<20)
        c['left' if row['side']=='左' else 'right']+=row['kills']
        c[{'胜':'wins','负':'losses','平':'draws'}[row['result']]]+=1
        c[{'胜':'win_kills','负':'loss_kills','平':'draw_kills'}[row['result']]]+=row['kills']
        c['zero_kill_wins']+=int(row['result']=='胜' and row['kills']==0)
        c['retired']+=int(row['status']!='ok')
        c['late_games']+=int(row['late']>0)
        c['foe_late_games']+=int(row['foe_late']>0)
        c['clean_games']+=int(not row['faults'] and not row['foe_faults'])
        c['clean_kills']+=row['kills'] if not row['faults'] and not row['foe_faults'] else 0
        c['clean_foe_games']+=int(not row['foe_faults'])
        c['clean_foe_kills']+=row['kills'] if not row['foe_faults'] else 0
        c['solo_clean_games']+=int(not row['faults'])
        c['max_late']=max(c['max_late'],row['late'])
        c['best']=max(c['best'],row['kills'])
        c['peak']=max(c['peak'],row['peak'])
        c['peak_wall_us']=max(c['peak_wall_us'],row['wall'] or 0)
    for k in ('wins','losses','draws','left','right','win_kills','loss_kills','draw_kills'): c[k]+=0
    require(c['n']==c['kills']+c['friendly']+c['falls']+c['alive'],'总人数')
    require(c['kills']==c['dart']+c['slash']+c['kick']==c['left']+c['right'],'击杀分布')
    require(c['kills']==c['win_kills']+c['loss_kills']+c['draw_kills'],'分胜负击杀统计')
    require(len(rows)==c['wins']+c['draws']+c['losses'],'局数')
    return dict(c,games=len(rows),mean=round(c['kills']/len(rows),4),status=dict(statuses))

def rank(stats,metric):
    vals=sorted((r[metric] for r in stats),reverse=True)
    return {r['key']:vals.index(r[metric])+1 for r in stats}

def paired(current,previous):
    require(len(current)==len(previous),'配对数')
    for a,b in zip(current,previous):
        require(all(a[k]==b[k] for k in ('key','n','field','gid','seed','side','seat')),'对照条件不同')
    fixed=aggregate(current)
    raw=aggregate(previous)
    delta=[a['kills']-b['kills'] for a,b in zip(current,previous)]
    return dict(fixed,**{'raw_'+k:v for k,v in raw.items()},diff_kills=sum(delta),
                higher=sum(d>0 for d in delta),lower=sum(d<0 for d in delta),equal=delta.count(0))

def leaderboard(by_key,control=None):
    out=[]
    for key in PLAYERS:
        rows=by_key[key]
        require(len(rows)==128 and Counter(x['n'] for x in rows)=={38:64,62:64},'赛程不全')
        item=identity(key)
        item.update(aggregate(rows))
        item['version']=VER[item['ep']]
        for field in FIELDS:
            item[field]=sum(row['kills'] for row in rows if row['field']==FIELDS_ZH[field])
        out.append(item)
    for field in ['kills',*FIELDS]:
        order=rank(out,field)
        for item in out:item['rank' if field=='kills' else field+'_rank']=order[item['key']]
    out.sort(key=lambda e:e['rank'])
    comparison=[]
    if control:
        for item in out:
            key=item['key']
            for field in ['双图',*FIELDS_ZH.values()]:
                def subset(index):return [row for row in index[key] if field=='双图' or field==row['field']]
                entry=paired(subset(by_key),subset(control))
                entry.update({k:item[k] for k in ('rank','key','name','version')})
                entry['sample']=field
                comparison.append(entry)
    return out,comparison

def lead_check(board,by_key,draws=20000):
    """Descriptive paired-seed resampling. Do not turn this into a formal test."""
    top,runner=board[:2]
    def values(key):
        sums=Counter()
        for row in by_key[key]:sums[row['seed']]+=row['kills']
        require(sorted(sums)==list(range(1,33)),'种子组')
        return sums
    a,b=values(top['key']),values(runner['key'])
    deltas=[a[i]-b[i] for i in range(1,33)]
    require(sum(deltas)==top['kills']-runner['kills'],'前两名差距')
    rng=random.Random(20261214)
    samples=sorted(sum(rng.choices(deltas,k=32)) for _ in range(draws))
    return dict(higher=top['key'],other=runner['key'],gap=sum(deltas),seeds_ahead=sum(v>0 for v in deltas),
                seeds_behind=sum(v<0 for v in deltas),seeds_equal=deltas.count(0),seed_delta=deltas,
                resampling=dict(draws=draws,seed=20261214,unit='seed_both_sides_and_both_maps',
                                central95=[samples[draws//40],samples[-draws//40-1]]))

def map_totals(rows):
    return {'both':aggregate(rows),**{field:aggregate([r for r in rows if r['field']==title]) for field,title in FIELDS_ZH.items()}}

def diagnostics(board,by_key):
    # Filter only as a secondary robustness check. No sets below change the official order.
    vec=[[r for r in by_key[item['key']]] for item in board]
    for group in zip(*vec):
        require(len({(r['field'],r['gid'],r['seed'],r['side']) for r in group})==1,'逐局种子')
    left,right=vec[:2]
    duo=[(a,b) for a,b in zip(left,right) if not (a['foe_faults'] or a['faults'] or b['foe_faults'] or b['faults'])]
    pairwise=dict(common_clean_games=len(duo),leader_kills=sum(a['kills'] for a,b in duo),second_kills=sum(b['kills'] for a,b in duo))
    version=[]
    stats={s['key']:s for s in board}
    for key in PLAYERS:
        if key.startswith('12_'):
            personal=stats['11_'+key[3:]]
            team=stats[key]
            version.append(dict(name=team['name'],team=team['kills'],personal=personal['kills'],delta=team['kills']-personal['kills']))
    equalmap=sorted(board,key=lambda e:-(e['caldera']*62+e['rim']*38))
    score=lambda e:e['caldera']*62+e['rim']*38
    equivalent=[e['key'] for e in equalmap if score(e)==score(equalmap[0])]
    return dict(paired_seeds=lead_check(board,by_key),same_clean=pairwise,versions=version,
                normalized_leaders=equivalent)
