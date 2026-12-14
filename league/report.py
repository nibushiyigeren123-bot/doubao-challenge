"""Publish one offline, inspectable 23-entry table, after full native record checks."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from make import ROOT, PLAYERS, FIELDS, REF, canonical, sha, SDK, EP
from audit import (COLUMNS, FIELDS_ZH, DEFAULT, CONTROL, identity, read, require, stage)
from scores import RANK_FIELDS, PAIRED_FIELDS, leaderboard, diagnostics, map_totals
from writeup import writeup

def write_json(path, obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf-8',newline='\n')

def export_csv(path, columns, records):
    with path.open('w',newline='',encoding='utf-8-sig') as fo:
        w=csv.writer(fo)
        w.writerow(columns.values())
        for row in records:
            w.writerow(row[k] for k in columns)

def minimal(info):
    return {k:info[k] for k in ('games','seed','clones','limited','telemetry_games','over7ms','wall_peak_us','results')}

def provenance(root,info):
    folder=root/info['map']/info['key']
    r={k:info[k] for k in ('key','map','clones','games','seed','raw','workers','ref','replays','seconds',
        'hashes','records_sha256','schedule_sha256','source_sha256','replays_sha256','machine')}
    r['summary_sha256']=sha(folder/'summary.json')
    if not info['raw']:r['timing_sha256']=sha(folder/'timing.json')
    return r

def profile(base,field,key):
    telemetry=read(base/field/key/'timing.json')
    hist=[sum(t['bins500us'][i] for t in telemetry) for i in range(16)]
    def upper(p):
        if not sum(hist):return None
        for i in range(16):
            if sum(hist[:i+1])>=p*sum(hist):
                return (i+1)*500 if i<15 else None
    return dict(key=key,field=field,games=len(telemetry),decisions=sum(hist),histogram=hist,
                p50_below_us=upper(.5),p95_below_us=upper(.95),p99_below_us=upper(.99))

def idle_control(main):
    result=[]
    for field,(_,n,_) in FIELDS.items():
        folder=ROOT/f'tests/idle{n}/doubao/1v{n}'
        if not folder.exists():return None
        index=read(folder/'summary.json')
        checksum=index['sha256']
        check=main['11_doubao'][field]['hashes']
        if any(checksum[k]!=check[target] for k,target in [('opponent','enemy'),('arena','arena'),('map','map')]):
            return None
        require(checksum['games']==sha(folder/'games.jsonl'),'空动作对照记录已变')
        games=[json.loads(l) for l in (folder/'games.jsonl').read_bytes().splitlines()]
        samples=[q for g in games for q in g['players'] if q['seat']==n*(g['id']%2)]
        require(len(samples)==len(games)==16 and all(q['status']=='ok' and q['kills']==0 for q in samples),'空动作对照')
        result.append(dict(field=field,games=len(samples),steps=sum(g['steps']-1 for g in games),
                           timeouts=sum(q['timeouts'] for q in samples),
                           timeout_peaks_ms=[q['max_ms'] for q in samples if q['timeouts']],hashes=checksum))
    return result

def scan(root,raw,strict=True):
    rows={key:[] for key in PLAYERS}
    infos={key:{} for key in PLAYERS}
    records=[]
    for field in FIELDS:
        for key in PLAYERS:
            info,stage_rows=stage(root,field,key,raw,strict)
            infos[key][field]=info
            rows[key].extend(stage_rows)
            records.append(provenance(root,info))
            print('control' if raw else 'fixed',field,key,'64 OK',flush=True)
        for name in ['enemy','map','arena']:
            require(len({infos[key][field]['hashes'][name] for key in PLAYERS})==1,f'不同的 {field}/{name}')
        require(len({tuple(infos[key][field]['opening_hashes']) for key in PLAYERS})==1,f'{field} 初始状态有差异')
    return infos,rows,records

def best(rows):
    # Most credited kills, win preferred on ties, then fewer solo faults, then earliest game.
    return max(rows,key=lambda r:(r['kills'],r['result']=='胜',-r['faults'],-r['gid']))

def pair(raw_rows,fixed_rows):
    # A visible example of the original failure mode. Never select using the change in kills.
    before=max(raw_rows,key=lambda r:(r['late'],r['status']=='timeout_limit',r['faults'],-r['gid']))
    after=next(r for r in fixed_rows if r['gid']==before['gid'])
    require((before['seed'],before['side'],before['field'])==(after['seed'],after['side'],after['field']),'对照回放')
    return before,after

def title(row,role):
    kind='个人' if row['key'].startswith('11_') else '团队'
    side=row['side']
    label=row['name']+' '+kind
    if role=='最高击杀': detail=f"{row['kills']} 杀 · {row['result']}"
    else: detail=f"{row['kills']} 杀 · {row['late']} 次超时"
    return f"{label} · {role} · 1 对 {row['n']} · 种子 {row['seed']}{side} · {detail}"

def artwork(out,key,samples):
    result=out/'replays'/f'{key}.html'
    cmd=[sys.executable,'-B','-X','utf8',str(ROOT/'viewer/build.py'),'-o',str(result)]
    report=[]
    with tempfile.TemporaryDirectory() as tmp:
        for seq,(root,row,role) in enumerate(samples,1):
            with zipfile.ZipFile(root/row['zip']) as archive:data=archive.read(row['member'])
            txt=Path(tmp)/f'{seq}.txt'
            txt.write_bytes(data)
            label=title(row,role)
            cmd.extend(['--match',label,str(txt)])
            report.append(dict(key=key,seq=seq,role=role,mode='control' if role=='对照·修前' else 'fixed',
                              title=label,url=f'replays/{key}.html#{seq}',replay_sha256=sha(txt),game=row))
        subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
    return report

def zero_win(out,base,by_key):
    # A transparent example of why victories and credited eliminations are different.
    group=[r for r in by_key['12_fable'] if r['field']=='火山口']
    cases=[r for r in group if r['result']=='胜' and r['kills']==0 and r['falls']==r['n']
           and not r['faults'] and not r['foe_faults']]
    if not cases:return None
    example=cases[0]
    fn='零杀获胜.html'
    with zipfile.ZipFile(base/example['zip']) as z, tempfile.TemporaryDirectory() as td:
        txt=Path(td)/example['member']
        txt.write_bytes(z.read(example['member']))
        subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'viewer/build.py'),'-o',str(out/fn),
                        '--match',title(example,'正赛'),str(txt)],check=True,stdout=subprocess.DEVNULL)
        fingerprint=sha(txt)
    return dict(game=example,url=fn,replay_sha256=fingerprint,group_wins=sum(r['result']=='胜' for r in group),
                group_kills=sum(r['kills'] for r in group),zero_wins=sum(r['result']=='胜' and r['kills']==0 for r in group))

def feature_reel(out,base,secondary,clips,summary):
    """One playlist for direct opening, with every clip traced to an already audited member."""
    featured=[]
    def select(clip,category):
        r=clip['game']
        featured.append(dict(title=category+' · '+clip.get('title',title(r,'正赛')),
                            game=r,mode=clip.get('mode','fixed'),replay_sha256=clip['replay_sha256']))
    winners=[]
    for idx in (1,2):
        choices=[c for c in clips if c['seq']==idx]
        winners.append(max(choices,key=lambda c:(c['game']['kills'],c['game']['result']=='胜',-c['game']['faults'])))
    for c in sorted(winners,key=lambda c:-c['game']['kills']):
        select(c,c['game']['field']+'纪录')
    select(max((c for c in clips if c['key']=='11_doubao' and c['seq']<=2),
               key=lambda c:c['game']['kills']),'豆包内战')
    if summary['zero_win']:select(summary['zero_win'],'零杀获胜')
    if secondary:
        saved=max(summary['paired'],key=lambda e:e['raw_retired']-e['retired'])
        prior=max([c for c in clips if c['key']==saved['key'] and c['mode']=='control'],key=lambda c:c['game']['late'])
        improved=next(c for c in clips if c['key']==saved['key'] and c['seq']==prior['seq']+1)
        select(prior,'同一开局');select(improved,'同一开局')
    cmd=[sys.executable,'-B','-X','utf8',str(ROOT/'viewer/build.py'),'-o',str(out/'精选回放.html')]
    with tempfile.TemporaryDirectory() as td:
        for i,c in enumerate(featured):
            r=c['game'];root=secondary if c['mode']=='control' else base
            txt=Path(td)/f'{i}.txt'
            with zipfile.ZipFile(root/r['zip']) as z:txt.write_bytes(z.read(r['member']))
            require(sha(txt)==c['replay_sha256'],'精选场次哈希不符')
            cmd+=['--match',c['title'],str(txt)]
        subprocess.run(cmd,check=True,stdout=subprocess.DEVNULL)
    return featured

def bundle(out,key,base,main,rows,secondary=None,raw=None,control=None):
    entry=identity(key)
    samples=[]
    extras=[]
    for index,field in enumerate(FIELDS,1):
        info=main[key][field]
        selected=[r for r in rows[key] if r['field']==FIELDS_ZH[field]]
        champion=best(selected)
        require(champion['kills']==info['results']['best'],'最高局')
        samples.append((base,champion,'最高击杀'))
        uri=f'replays/{key}.html#'
        entry[field]={**minimal(info),'replay':uri+str(index)}
        if control:
            info_before=raw[key][field]
            for attr in ('enemy','map','arena'):
                require(info_before['hashes'][attr]==info['hashes'][attr],'对照环境不相同')
            require(info_before['hashes']['solo']!=info['hashes']['solo'],'修复版和原版相同')
            original=[r for r in control[key] if r['field']==FIELDS_ZH[field]]
            old,new=pair(original,selected)
            extras.extend([(secondary,old,'对照·修前'),(base,new,'对照·修后')])
            entry[field]['control']={**minimal(info_before),'replay':uri+str(2*index+1)}
            entry[field]['paired_replay']=uri+str(2*index+2)
    highlights=artwork(out,key,samples+extras)
    return entry,highlights

def build(out,base,secondary=None,strict=True):
    canonical()
    out.mkdir(exist_ok=True,parents=True)
    main,fixed,checked=scan(base,False,strict)
    raw,control,records=None,None,None
    if secondary:
        raw,control,records=scan(secondary,True,strict)
        for field in FIELDS:
            require(raw[PLAYERS[0]][field]['opening_hashes']==main[PLAYERS[0]][field]['opening_hashes'],
                    f'{field} 修复前后初始状态不同')
    board,comparison=leaderboard(fixed,control)
    allrows=[r for item in board for r in fixed[item['key']]]
    require(len(allrows)==2944,'正赛局数')
    require(sum(s['kills'] for s in board)==sum(r['kills'] for r in allrows),'排名与逐局分数')
    summary=dict(ref=REF,formula='sum of native credited solo kills across both arenas, ties share rank',
        fixed=map_totals(allrows),diagnostics=diagnostics(board,fixed),ranking=board,
        opening_state_sha256={field:main[PLAYERS[0]][field]['opening_hashes'] for field in FIELDS},
        zero_win=zero_win(out,base,fixed),
        telemetry=[profile(base,field,key) for key in PLAYERS for field in FIELDS],idle=idle_control(main),
        stages=checked,source_hashes={p.relative_to(ROOT).as_posix():sha(p) for p in (
            ROOT/'league/limit.hpp',EP/'engine/arena.cpp',SDK/'dart.hpp',EP/'clone-bots/doubao-seed-evolving/player.cpp',
            EP.parent/'boomerang/bots/doubao-seed-evolving/player.cpp',ROOT/'maps/rim.txt',SDK/'maps/caldera.txt')},
        deployment=read(ROOT/'maps/rim-check.json'))
    if control:
        allraw=[r for item in board for r in control[item['key']]]
        require(len(allraw)==2944,'对照局数')
        summary.update(control=map_totals(allraw),control_stages=records,
                       paired=[e for e in comparison if e['sample']=='双图'])
        require(all((r['key'],r['n'],r['gid'])==(q['key'],q['n'],q['gid']) for r,q in zip(allraw,allrows)),'配对顺序')
        export_csv(out/'未修对照逐局.csv',COLUMNS,allraw)
        export_csv(out/'修复前后.csv',PAIRED_FIELDS,comparison)
    export_csv(out/'击杀榜.csv',RANK_FIELDS,board)
    export_csv(out/'正式逐局.csv',COLUMNS,allrows)
    entries=[];highlights=[]
    for key in PLAYERS:
        entry,clips=bundle(out,key,base,main,fixed,secondary,raw,control)
        entries.append(entry)
        highlights.extend(clips)
    summary['featured']=feature_reel(out,base,secondary,highlights,summary)
    write_json(out/'audit.json',summary)
    write_json(out/'highlights.json',highlights)
    write_json(out/'data.json',dict(entries=entries))
    subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'viewer/board.py'),'--data',str(out/'data.json'),
                    '--out',str(out/'index.html')],check=True)
    writeup(out)
    print('Finished',len(entries),'entries,',len(highlights),'replays.',out)
    print([(r['rank'],r['key'],r['kills'],r['wins'],r['late'],r['retired']) for r in board])
    return summary

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--base',type=Path,default=DEFAULT)
    ap.add_argument('--control',type=Path,default=CONTROL)
    ap.add_argument('--fixed-only',action='store_true',help='仅生成正赛榜及两图最高击杀局')
    ap.add_argument('--local-build',action='store_true',help='允许使用同一上游源代码在本机重编的二进制')
    ap.add_argument('--out',type=Path,default=ROOT/'delivery')
    a=ap.parse_args()
    build(a.out.resolve(),a.base.resolve(),None if a.fixed_only else a.control.resolve(),not a.local_build)

if __name__=='__main__':main()
