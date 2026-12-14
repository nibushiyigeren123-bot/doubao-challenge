"""Make the Chinese debrief from the signed-off table, with no hard-coded final scores."""
from pathlib import Path
import argparse
import csv
from audit import FIELDS_ZH, ROOT, read

def fmt(x): return f'{x:,}'
def short(row):
    return row['name']+('（个人版）' if row['ep']==11 else '（团队版）')
def link(row,index=1):
    return f"[{short(row)}](replays/{row['key']}.html#{index})"
def list_best(table,k,index=1):
    hi=max(x[k] for x in table)
    return '、'.join(link(x,index) for x in table if x[k]==hi)
def signed(x):return f'{x:+,}' if x else '0'
def doubao_example(out):
    """Select the biggest score swing without an early exit or a solo timeout."""
    def rows(name):
        with (out/name).open(encoding='utf-8-sig',newline='') as f:
            return {(r['地图'],int(r['局号'])):r for r in csv.DictReader(f) if r['程序编号']=='11_doubao'}
    before=rows('未修对照逐局.csv')
    after=rows('正式逐局.csv')
    choices=[]
    assert len(before)==128 and before.keys()==after.keys()
    for k,a in before.items():
        b=after[k]
        assert a['选手位置']==b['选手位置'] and a['种子']==b['种子']
        if any(int(x['选手总故障']) for x in (a,b)) or int(b['选手触发保护步数']):continue
        diff=int(b['选手击杀'])-int(a['选手击杀'])
        if diff:choices.append((abs(diff),k,a,b))
    if not choices:return None
    _,(m,g),a,b=max(choices,key=lambda t:t[0])
    return (f"在两次单人都无故障、修后未触发保护的豆包对局中，分差最大的一对是{m}局号 {g:02d}，种子 {a['种子']}，单人在{a['选手位置']}侧。"
            f"单人修前 {a['选手击杀']} 杀，修后 {b['选手击杀']} 杀。原版敌队分别超时 {a['敌方超时']} 和 {b['敌方超时']} 次。"
            "开局相同，后续动作仍可能分岔。这些分差不能全部归功于限时保护。")
def writeup(out):
    report=read(out/'audit.json')
    clips=read(out/'highlights.json')
    ranks=report['ranking']; ref=report['ref']
    fixed=report['fixed']['both']
    byid={r['key']:r for r in ranks}
    top=ranks[0]; nextone=ranks[1]
    details=report['diagnostics']; stats=details['paired_seeds']
    old=report.get('control',{}).get('both')
    n=report['deployment']
    lines=[]
    add=lines.append
    add('# 谁击杀的豆包最多？')
    add(f"**{list_best(ranks,'kills')}以 {fmt(top['kills'])} 次归属击杀排在第一。** "
        f"共 {len(ranks)} 份程序，每份 {top['games']} 局。对面每个席位都运行作者原版豆包。")
    add('[查看交互榜](index.html)　[看精选回放](精选回放.html)　[下载表格](击杀榜.csv)　[查看逐局记录](正式逐局.csv)　[赛程及校验](audit.json)')
    if old:add('[修复前后分图表](修复前后.csv)　[原程序对照逐局](未修对照逐局.csv)')
    add('## 一场胜利里，到底有多少击杀')
    for field,idx in [('caldera',1),('rim',2)]:
        winners=[r for r in ranks if r[field+'_rank']==1]
        candidates=[c for c in clips if c['seq']==idx]
        clip=max(candidates,key=lambda c:(c['game']['kills'],c['game']['result']=='胜',-c['game']['faults']))
        r=clip['game']; mode=FIELDS_ZH[field]
        add(f"**{mode} 1 对 {r['n']}**　{list_best(ranks,field,idx)}领跑，累计 {fmt(winners[0][field])} 杀。"
            f"该图单局纪录为 [**{r['kills']} 杀**]({clip['url']})。这场由 {short(byid[r['key']])} 打出，种子 {r['seed']}，单人位于{r['side']}侧。"
            f"选手击杀 {r['kills']} 只，敌方友伤出局 {r['friendly']} 只，无归属跌落 {r['falls']} 只，终局还活着 {r['alive']} 只。"
            f"裁判判{r['result']}，单人侧超时 {r['late']} 次。")
    add(f"两图合计，{list_best(ranks,'wins')}赢得最多，共 {max(x['wins'] for x in ranks)} 胜。"
        f"在全部 {fmt(fixed['n'])} 个敌席中，裁判归给选手 {fmt(fixed['kills'])} 个，豆包队友伤 {fmt(fixed['friendly'])} 个，"
        f"无人获分的跌落 {fmt(fixed['falls'])} 个，终局存活 {fmt(fixed['alive'])} 个。")
    if report.get('zero_win'):
        z=report['zero_win'];ex=z['game']
        add(f"**[一只都没杀，照样赢了]({z['url']})。** 团队版 Claude Fable 在火山口 64 局里赢了 {z['group_wins']} 局，"
            f"一共 {z['group_kills']} 杀，其中 {z['zero_wins']} 场是零杀获胜。"
            f"点开种子 {ex['seed']}、选手在{ex['side']}侧的这场，双方都没有故障，38 只敌方豆包全部被判无归属跌落。")
    add('原作者的[逐档统计](../upstream/boomerang-team/results/克隆挑战/逐档统计.csv)中，团队版 Astra 在 1 对 37 时取得 33 胜，在 1 对 38 时取得 23 胜，每档 64 局。这里的 37 和 38 指敌队人数。本榜另查每一次出局时裁判把击杀判给谁。')
    add('## 正式击杀榜')
    add('个人版来自第 11 集，团队版来自第 12 集。两种程序都独自迎战。每张图用相同的 32 个种子左右换边各打一次。名次按两张图的击杀总数排列，同分并列。胜场和超时单列。')
    table=['| 名次 | 程序 | 版本 | 总击杀 | 1 对 38 | 1 对 62 | 场均 | 单局最高 | 胜 / 平 / 负 | 选手超时 | 选手停机 |',
        '|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for row in ranks:
        version='11 个人' if row['ep']==11 else '12 团队'
        table.append(f"| {row['rank']} | {row['name']} | {version} | **{fmt(row['kills'])}** | "
            f"[{fmt(row['caldera'])}](replays/{row['key']}.html#1) | [{fmt(row['rim'])}](replays/{row['key']}.html#2) | "
            f"{row['mean']:.2f} | {row['best']} | {row['wins']} / {row['draws']} / {row['losses']} | {row['late']} | {row['retired']} |")
    add('\n'.join(table))
    add('点击任一选手的分图击杀数，打开那张图上该选手的最高击杀局。')
    add(f"第一行的 {short(top)} 在 {top['wins']} 场胜局里拿到 {fmt(top['win_kills'])} 杀，"
        f"{top['losses']} 场负局里拿到 {fmt(top['loss_kills'])} 杀，平局贡献 {top['draw_kills']} 杀。"
        "即使最终落败，当局此前已经获得的击杀仍然计入总分。")
    db=byid['11_doubao']
    add('## 豆包打豆包')
    add(f"单人豆包排名第 {db['rank']}，共 {db['kills']} 杀。"
        f"[原图](replays/11_doubao.html#1) {db['caldera']} 杀、[扩图](replays/11_doubao.html#2) {db['rim']} 杀。"
        f"修复版出战的 {db['games']} 局中，选手超时 {db['late']} 次，停机 {db['retired']} 次，"
        f"保护触发 {db['guard']} 步。对面的 6,400 个原版豆包席位一共超时 {fmt(db['foe_late'])} 次，停机 {db['foe_retired']} 次。"
        "双方都叫 doubao，记录按席号、队伍和执行文件区分。两侧程序实例数不同，不能用总超时次数直接比较单个程序的稳定性。")
    if old:
        paired=report['paired']
        change_db=next(x for x in paired if x['key']=='11_doubao')
        add(f"单人侧同样使用未修版时，豆包在对应的 128 局中击杀 {change_db['raw_kills']} 只、超时 {change_db['raw_late']} 次、停机 {change_db['raw_retired']} 次。")
        example=doubao_example(out)
        if example:add(example)
        add('## 限时补丁改变了什么')
        add(f"正赛和对照各 {fmt(fixed['games'])} 局。相同地图、种子和单人侧的第 0 步全场状态均逐份比对，"
            "两组敌军使用逐图相同的原始二进制。所有裁判判罚保留。")
        tbl=['| 单人选手 | 归属击杀 | 超时次数 | 出现超时的局 | 累计超时被终止 | 其他异常停机 | 非法输出 |',
             '|---|---:|---:|---:|---:|---:|---:|']
        for title,s in [('未修原程序',old),('限时修复版',fixed)]:
            killed=s['status'].get('timeout_limit',0)
            tbl.append(f"| {title} | {fmt(s['kills'])} | {fmt(s['late'])} | {fmt(s['late_games'])} | {killed} | {s['retired']-killed} | {s['invalid']} |")
        add('\n'.join(tbl))
        gain=max(paired,key=lambda x:x['diff_kills'])
        worse=min(paired,key=lambda x:x['diff_kills'])
        saved=max(paired,key=lambda x:x['raw_retired']-x['retired'])
        add(f"修复后击杀上升的有 {sum(e['diff_kills']>0 for e in paired)} 份，持平 {sum(e['diff_kills']==0 for e in paired)} 份，下降 {sum(e['diff_kills']<0 for e in paired)} 份。"
            f"击杀变动最高的是 {short(byid[gain['key']])}（{signed(gain['diff_kills'])}），最低的是 {short(byid[worse['key']])}（{signed(worse['diff_kills'])}）。"
            "限时保护会改变能试完的动作数，两次运行也有系统计时波动，不能把每局差值都归结为同一个原因。")
        r=byid[saved['key']]
        choice=max([c for c in clips if c['key']==r['key'] and c['mode']=='control'],key=lambda c:c['game']['late'])
        trial=next(c for c in clips if c['key']==r['key'] and c['seq']==choice['seq']+1)
        add(f"例如 {short(r)} 的 128 局里，异常停机从 {saved['raw_retired']} 局变为 {saved['retired']} 局。"
            f"可看 {choice['game']['field']}种子 {choice['game']['seed']}{choice['game']['side']}侧的[修前]({choice['url']})和[修后]({trial['url']})，"
            f"分别超时 {choice['game']['late']} 和 {trial['game']['late']} 次。样例取修前超时最多的局，属于极端情况。")
        add(f"原版豆包敌队在正赛中超时 {fmt(fixed['foe_late'])} 次、停机 {fixed['foe_retired']} 次，在对照中超时 {fmt(old['foe_late'])} 次、停机 {old['foe_retired']} 次。"
            "两轮的敌人程序没有变化，交手过程、对局时长和机器负载仍会变。")
    add('## 为什么仍然保留超时记录')
    add(f"原裁判普通步预算 10 毫秒，首步 1,000 毫秒。单次超时会让当步动作作废，累计 20 次会强制停止该局的程序。"
        f"修后最多一局被判 {fixed['max_late']} 次超时。共 {fmt(fixed['late'])} 次判罚，其中 {fmt(fixed['simultaneous'])} 次有对手在同一步也被判超时。")
    add(f"单人程序另有 {fmt(fixed['telemetry'])} 局决策墙钟日志。"
        f"在有日志的 {fmt(fixed['late_monitored'])} 次超时中，有 {fmt(fixed['late_in_games_without_slow_decisions'])} 次发生在整局普通步决策函数都未超过 7 毫秒的对局。"
        "决策计时不含输入输出，测量范围和裁判的 CPU 周期口径不同，不能据此撤销判罚。")
    if report.get('idle'):
        idle=report['idle']
        add(f"额外对照只用原 SDK 读状态、回空动作，在 {sum(t['games'] for t in idle)} 局 {fmt(sum(t['steps'] for t in idle))} 个普通步里也被判超时 {sum(t['timeouts'] for t in idle)} 次。"
            "这说明只压缩决策计算仍无法承诺绝对零超时。")
    add('## 排名对地图和开局的敏感度')
    norm='、'.join(short(byid[k]) for k in details['normalized_leaders'])
    add(f"每个程序面对 6,400 个敌席，环火台占 62%。按两图各自击杀占比取等权平均，最高的是 {norm}。这项检查不改正式名次。")
    lo,hi=stats['resampling']['central95']
    add(f"本榜前两行分别是 {short(top)} 和 {short(nextone)}，相差 {stats['gap']} 杀。把相同种子的两张图、左右侧共 4 局合成一组，前者在 {stats['seeds_ahead']} 组领先、{stats['seeds_equal']} 组相同、{stats['seeds_behind']} 组落后。"
        f"从 32 组中有放回抽取 32 组，重复 20,000 次，重采样总差中间 95% 的范围为 {signed(lo)} 至 {signed(hi)}。"
        "这只描述这批开局内的波动。前两名由同一批结果选出，该区间不支持对全部地图或其他硬件的强弱断言。")
    versions=details['versions']
    add(f"同时有个人版和团队版的 10 个模型里，团队版击杀更多的有 {sum(v['delta']>0 for v in versions)} 个，个人版更多的有 {sum(v['delta']<0 for v in versions)} 个。"
        "这里比较的是单人表现，团队配合能力没有在本轮测试。")
    add(f"环火台容纳 63 名角色，开局用 {n['seeds']} 个种子双侧检验，{fmt(n['spawns'])} 个出生点无重叠，静止 {n['idle_ticks']} 步死亡 {n['idle_deaths']} 个。"
        f"正赛在该图前 8 步实际出局的对手合计 {report['fixed']['rim']['start']} 只。开局站位与主动移动后的推挤应分别判断。")
    add(f"[作者固定版本](https://github.com/kijinseija114/meow-ai-arena/tree/{ref}/boomerang-team)　[本机复赛与核验说明](../README.md)　[原始授权](../upstream/LICENSE)")
    (out/'赛后报告.md').write_text('\n\n'.join(lines)+'\n',encoding='utf-8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'delivery')
    writeup(p.parse_args().out)
