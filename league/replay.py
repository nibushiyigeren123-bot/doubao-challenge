"""从正式记录按程序、地图、种子、左右侧，提取一局或修复前后相同开局的两局。"""
from pathlib import Path
import argparse
import json
import subprocess
import sys
import tempfile
import zipfile

from audit import DEFAULT, CONTROL, FIELDS, ROOT, PLAYERS, read, verify_replay, describe, require, sha
from report import title

def pick(folder,key,field,gid):
    here=folder/field/key
    info=read(here/'summary.json')
    require(info['games']==64 and info['seed']==1 and info['key']==key and info['map']==field,'仅适用于本榜赛程')
    require(sha(here/'games.jsonl')==info['records_sha256'] and sha(here/'replays.zip')==info['replays_sha256'],'赛后记录哈希不符')
    rows=[json.loads(line) for line in (here/'games.jsonl').read_bytes().splitlines()]
    g,=[item for item in rows if item['id']==gid]
    with zipfile.ZipFile(here/'replays.zip') as archive: data=archive.read(f'g{gid}.txt')
    rec=describe(g,info,{},verify_replay(data,g))
    require(rec['seed']==gid//2+1 and rec['seat']==(gid%2)*FIELDS[field][1],'局号与种子不符')
    return data,rec,info

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('key',choices=PLAYERS)
    parser.add_argument('field',choices=tuple(FIELDS))
    parser.add_argument('seed',type=int)
    parser.add_argument('side',choices=('左','右','left','right'))
    parser.add_argument('--pair',action='store_true',help='同时嵌入修复前后的两局，先修前再修后')
    parser.add_argument('--base',type=Path,default=DEFAULT)
    parser.add_argument('--control',type=Path,default=CONTROL)
    parser.add_argument('--out',type=Path,help='输出 HTML 文件名，默认在 results/selected 下生成')
    args=parser.parse_args()
    if not 1<=args.seed<=32:parser.error('种子范围是 1–32')
    right=args.side in ('右','right')
    gid=2*(args.seed-1)+int(right)
    stem=f"{args.key}-{args.field}-{args.seed}-{'R' if right else 'L'}"+('-pair' if args.pair else '')
    target=args.out or ROOT/'results/selected'/f'{stem}.html'
    if target.suffix.lower()!='.html':parser.error('请指定 .html 文件')
    cmd=[sys.executable,'-B','-X','utf8',str(ROOT/'viewer/build.py'),'-o',str(target)]
    hashes=None
    with tempfile.TemporaryDirectory() as temp:
        for raw in ([True,False] if args.pair else [False]):
            data,rec,info=pick(args.control if raw else args.base,args.key,args.field,gid)
            env=[info['hashes'][k] for k in ('arena','enemy','map')]
            require(raw==info['raw'] and (hashes is None or hashes==env),'两组裁判、地图或敌队不同')
            hashes=env
            path=Path(temp)/f'g{gid}-{int(raw)}.txt'
            path.write_bytes(data)
            role=('对照·修前' if raw else '对照·修后') if args.pair else '正赛'
            caption=title(rec,role)
            print(caption,rec['digest'])
            cmd.extend(['--match',caption,str(path)])
        subprocess.run(cmd,check=True)

if __name__=='__main__':main()
