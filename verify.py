"""核对发布源码、正赛和对照成绩、离线回放。全程离线，不编译或启动选手。"""
from collections import Counter
from pathlib import Path
import base64
import csv
import gzip
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parent
D = ROOT / 'delivery'
sys.path[:0] = [str(ROOT / 'league'), str(ROOT)]
from provenance import retrieve
from make import FIELDS, PLAYERS, REF, assemble
from audit import FIELDS_ZH, require


def digest(data):
    return hashlib.sha256(data).hexdigest()


def data(name):
    return json.loads((D / name).read_text('utf-8-sig'))


def table(name):
    with (D / name).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def sources(report):
    require(report['ref'] == REF == retrieve.ref, '上游版本')
    for item in retrieve.files:
        retrieve.one(item, True)
    for name, expected in report['source_hashes'].items():
        require(digest((ROOT / name).read_bytes()) == expected, name)
    for raw, label in [(False, 'stages'), (True, 'control_stages')]:
        manifests = {(r['key'], r['map']): r for r in report[label]}
        require(len(manifests) == 46, label)
        for key in PLAYERS:
            cpp, diff = assemble(key, not raw)
            if not raw:
                require((ROOT / f'entrants/{key}.cpp').read_bytes() == cpp.encode(), key)
                require((ROOT / f'changes/{key}.diff').read_bytes() == diff.encode(), key)
            for field in FIELDS:
                meta = manifests[key, field]
                require(meta['raw'] == raw and meta['source_sha256'] == digest(cpp.encode()), key)
                require(meta['games'] == 64 and meta['seed'] == 1 and meta['workers'] == 1, key)
    for field in FIELDS:
        stages = [s for s in report['stages'] + report['control_stages'] if s['map'] == field]
        for k in ['enemy', 'map', 'arena']:
            require(len({s['hashes'][k] for s in stages}) == 1, f'{field} {k}')
    print(f'上游 {len(retrieve.files)} 个文件，23 份参赛源码和补丁，92 组参赛程序散列与两图敌方一致性通过。')


def records(report):
    indices = {}
    for mode, filename in [('fixed', '正式逐局.csv'), ('control', '未修对照逐局.csv')]:
        ix = {}
        sums = Counter()
        counts = Counter()
        for r in table(filename):
            key, field, gid = r['程序编号'], r['地图'], int(r['局号'])
            k = key, field, gid
            require(k not in ix and key in PLAYERS and 0 <= gid < 64, str(k))
            n = {'火山口': 38, '环火台': 62}[field]
            require((int(r['敌方人数']), int(r['种子']), r['选手位置'], int(r['选手席位'])) ==
                    (n, 1 + gid // 2, '左右'[gid % 2], n * (gid % 2)), str(k))
            score = int(r['选手击杀'])
            require(score == sum(int(r[c]) for c in ('飞镖', '挥砍', '踢落')), str(k))
            require(n == score + sum(int(r[c]) for c in ('敌方误伤出局', '无归属跌落', '敌方存活')), str(k))
            ix[k] = r
            counts[key, field] += score
            sums.update(kills=score, late=int(r['选手超时']), retired=int(r['选手进程'] != 'ok'))
        require(len(ix) == len(PLAYERS) * 128 == 2944, filename)
        require(all(report[mode]['both'][f] == v for f, v in sums.items()), filename)
        indices[mode] = ix
        if mode == 'fixed':
            rank = table('击杀榜.csv')
            require(len(rank) == 23 and {r['程序编号'] for r in rank} == set(PLAYERS), '名单')
            for row in rank:
                key = row['程序编号']
                score = int(row['总击杀'])
                require(all(counts[key, f] == int(row[f+'击杀']) for f in FIELDS_ZH.values()), key)
                require(score == sum(counts[key, f] for f in FIELDS_ZH.values()), key)
                require(int(row['总名次']) == 1 + sum(int(q['总击杀']) > score for q in rank), key)
        print(f"{filename}  {len(ix):,} 局，{sums['kills']:,} 杀，选手超时 {sums['late']:,} 次，异常停机 {sums['retired']} 次。")
    require(indices['fixed'].keys() == indices['control'].keys(), '相同开局')
    return indices


def replays(report, indices):
    pages = {}
    for c in data('highlights.json'):
        pages.setdefault(c['url'].split('#')[0], []).append(c)
    require(len(pages) == 23 and all(len(v) == 6 for v in pages.values()), '代表局')
    pages['精选回放.html'] = report['featured']
    pages['零杀获胜.html'] = [report['zero_win']]
    count = 0
    for path, clips in pages.items():
        encoded = re.findall(br'"gzip":"([A-Za-z0-9+/=]+)"', (D / path).read_bytes())
        require(len(encoded) == len(clips), path)
        for blob, clip in zip(encoded, clips):
            row = clip['game']
            r = indices[clip.get('mode', 'fixed')][row['key'], row['field'], row['gid']]
            content = gzip.decompress(base64.b64decode(blob, validate=True))
            require(digest(content) == clip['replay_sha256'], path)
            require(row['digest'] == r['原裁判指纹'] and row['kills'] == int(r['选手击杀']), path)
            end = content.rpartition(b'\nEND ')[2].splitlines()[0].split()
            require(end[2].decode() == r['原裁判指纹'][2:] and int(end[0]) == int(r['局长_步']), path)
            count += 1
    print(f'离线回放 {len(pages)} 个页面、{count} 个嵌入片段的散列和终局指纹通过。')


if __name__ == '__main__':
    audit = data('audit.json')
    sources(audit)
    replays(audit, records(audit))
