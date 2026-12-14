"""作者火山口克隆挑战。--bot 使用本地无隔离执行，仅运行可信源码。"""
import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / "upstream" / "boomerang-team"))
import clone_challenge as author
from clone_challenge import build

# WinLibs 默认是 Win7 API，作者裁判使用 Win10 进程属性。只补裁判的 SDK 声明。
if "-D_WIN32_WINNT=0x0A00" not in build.ARENA_FLAGS:
    build.ARENA_FLAGS.append("-D_WIN32_WINNT=0x0A00")
ORIGINAL = author.MAP
CALDERA_SHA = "b3b2e326deddea0150089e10a4b266c14ea071bb615069a1c18d72410e77e634"
EXITS = {"crash": "crash", "lost": "lost", "timeout_limit": "killed", "output_limit": "flood"}


def custom_bot(source, cxx, seats):
    flags = [*build.BOT_FLAGS, "-I", str(build.WS)]
    if seats > author.STANDARD_SEATS:
        flags.append(f"-DDART_MAX_PLAYERS={seats}")
    cache = build.WS / "build" / "clone-challenge"
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        work = Path(tmp)
        # 预处理后散列，避免改了本地头文件仍复用旧选手。
        build.run_compile(cxx, [*flags, "-E", str(source), "-o", "player.ii"], work, "solo")
        key = hashlib.sha256(repr((cxx, flags, build.sha(work / "player.ii"))).encode()).hexdigest()
        binary = cache / f"solo-{key[:20]}.exe"
        if not binary.exists():
            build.run_compile(cxx, [*flags, str(source), "-o", "program.exe"], work, "solo")
            try:
                (work / "program.exe").rename(binary)
            except FileExistsError:
                pass
    return binary


@contextmanager
def schedule(games, seed_base):
    # CLI 仅在主线程生成赛程和结算，子进程由原裁判并行管理。
    original = author.GAMES, author.SEED_BASE
    author.GAMES, author.SEED_BASE = games, seed_base
    try:
        yield
    finally:
        author.GAMES, author.SEED_BASE = original


def stats():
    return dict(timeouts=0, invalid=0, faults=0, fault_games=0, abnormal_exits=0,
                statuses=Counter(), max_ms=0, first_max_ms=0, direct_kills=0)


def validate_player(p, path, n):
    if Path(p["path"]) != path or p["sandbox"] is not False:
        raise ValueError("选手程序路径或运行模式不符")
    if p["status"] not in {"ok", *EXITS}:
        raise ValueError("选手启动失败或状态不明")
    for key in ("timeouts", "invalid", "faults_total", "kills", "k_team"):
        if type(p[key]) is not int or p[key] < 0:
            raise ValueError(f"非法计数 {key}")
    for key in ("first_ms", "max_ms", "cpu_total_ms"):
        if type(p[key]) not in (int, float) or not math.isfinite(p[key]) or p[key] < 0:
            raise ValueError(f"非法耗时 {key}")
    if not -1 <= p["killer"] < n or (p["alive"] and p["killer"] != -1):
        raise ValueError("击杀来源不符")
    # 裁判至多写出前 20 条故障，cleanup 出现时保留在末尾。
    kinds = Counter(kind for _, kind, _ in p["faults"])
    expected = Counter(timeout=p["timeouts"], invalid=p["invalid"], cleanup=int("cleanup" in kinds))
    if p["status"] != "ok":
        expected[EXITS[p["status"]]] += 1
    if (expected.total() != p["faults_total"] or kinds.total() != min(20, p["faults_total"])
            or not kinds <= expected):
        raise ValueError("故障明细与计数不符")


def summarize(records, opponent, clones, games, seed_base, solo, enemy):
    full = (games, seed_base) == (64, 1)
    custom = author.MAP != ORIGINAL or build.sha(author.MAP) != CALDERA_SHA
    with schedule(games, seed_base):
        stage = author.score_stage(records, opponent, clones)
    if not full:
        stage["passed"] = None
    clean = dict(games=0, wins=0, draws=0, losses=0)
    sides = [stats(), stats()]
    for game in records:
        gid = game["id"]
        if (any(type(game[k]) is not int for k in ("id", "seed", "mode", "n", "winner"))
                or game["formation_errors"] != ["", ""]):
            raise ValueError(f"第 {gid} 局赛程字段无效")
        team = gid % 2
        players = sorted(game["players"], key=lambda x: x["seat"])
        kills, friendly = Counter(), Counter()
        failed = [False, False]
        for p in players:
            if any(type(p[k]) is not int for k in ("seat", "team", "killer", "alive")):
                raise ValueError(f"第 {gid} 局选手字段无效")
            side = int(p["team"] != team)
            validate_player(p, enemy if side else solo, len(players))
            s = sides[side]
            for k in ("timeouts", "invalid"):
                s[k] += p[k]
            s["faults"] += p["faults_total"]
            failed[side] |= bool(p["faults_total"])
            s["statuses"][p["status"]] += 1
            s["abnormal_exits"] += p["status"] != "ok"
            s["max_ms"] = max(s["max_ms"], p["max_ms"])
            s["first_max_ms"] = max(s["first_max_ms"], p["first_ms"])
            killer = p["killer"]
            if killer >= 0 and killer != p["seat"]:
                kills[killer] += 1
                if players[killer]["team"] == p["team"]:
                    friendly[killer] += 1
                else:
                    sides[1 - side]["direct_kills"] += 1
        for p in players:
            if (kills[p["seat"]], friendly[p["seat"]]) != (p["kills"], p["k_team"]):
                raise ValueError(f"第 {gid} 局击杀与 killer 记录不符")
        for side in range(2):
            sides[side]["fault_games"] += failed[side]
        if not any(failed):
            clean["games"] += 1
            clean["draws" if game["winner"] == -1 else "wins" if game["winner"] == team else "losses"] += 1
    stage.update(games=games, seed_base=seed_base, official=full and not custom, opponent=opponent,
                 map=author.MAP.stem, custom_map=custom, full_schedule=full,
                 clean=clean, solo=sides[0], clones_team=sides[1])
    return stage


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def play(args, n, arena, solo, enemy):
    folder = args.out / args.opponent / f"1v{n}"
    folder.mkdir(parents=True)
    cmd = [arena, "batch", "--sandbox", "none", "--workers", str(args.workers)]
    if args.replays:
        (folder / "replays").mkdir()
        cmd += ["--replay-dir", folder / "replays"]
    with schedule(args.games, args.seed_base):
        batch = [f"BOT 0 astra {solo}", f"BOT 1 {args.opponent} {enemy}", *author.stage_schedule(n)]
    raw = folder / "games.jsonl"
    env = os.environ.copy()
    env.pop("DART_CYCLES_PER_MS", None)
    with raw.open("xb") as output:
        subprocess.run(cmd, input=("\n".join(batch) + "\n").encode(), stdout=output, env=env, check=True)
    with raw.open(encoding="utf-8") as f:
        stage = summarize([json.loads(line) for line in f], args.opponent, n, args.games,
                          args.seed_base, solo, enemy)
    stage["sha256"] = {k: build.sha(p) for k, p in
                       dict(arena=arena, solo=solo, opponent=enemy, games=raw, map=author.MAP).items()}
    save(folder / "summary.json", stage)
    return stage

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bot", default="astra", help="astra 或本地 .cpp 路径")
    ap.add_argument("--opponent", choices=author.OPPONENTS, default="doubao")
    ap.add_argument("--map", type=Path, default=ORIGINAL, help="地图文件，NAME 必须等于文件名去掉扩展名")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--clones", type=int, help="只跑此档")
    mode.add_argument("--ladder", action="store_true", help="从 1 起逐档，满赛程遇未通过即停")
    ap.add_argument("--through", type=int, help="逐档的最后一档，默认地图上限")
    ap.add_argument("--games", type=int, default=64, help="正偶数，默认 64")
    ap.add_argument("--seed-base", type=int, default=1)
    ap.add_argument("--workers", type=int, choices=range(1, 9), default=1)
    ap.add_argument("--out", type=Path, default=ROOT / "results" / datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    ap.add_argument("--replays", action="store_true")
    args = ap.parse_args()
    if os.name != "nt":
        ap.error("作者裁判需要 Windows")
    if args.clones is not None and args.through is not None:
        ap.error("--clones 与 --through 只能选一个")
    if args.clones is None and not args.ladder and args.through is None:
        ap.error("请指定 --clones N、--ladder 或 --through N")
    if args.games < 2 or args.games % 2 or not 0 <= args.seed_base <= 2**64 - args.games // 2:
        ap.error("每档局数须为正偶数，种子须在无符号 64 位范围内")
    source = None if args.bot == "astra" else Path(args.bot).resolve(strict=True)
    if source and source.suffix.lower() != ".cpp":
        ap.error("--bot 需要 astra 或 .cpp 源文件")
    author.MAP = args.map.resolve(strict=True)
    names = [line.split()[1:2] for line in author.MAP.read_text(encoding="utf-8-sig").splitlines()
             if line.split()[:1] == ["NAME"]]
    if names != [[author.MAP.stem]]:
        ap.error("地图文件名与 NAME 不符")
    if author.MAP == ORIGINAL and build.sha(ORIGINAL) != CALDERA_SHA:
        ap.error("原版地图文件已变更")
    cxx = build.find_cxx()
    capacity = author.map_capacity(author.compile_program("arena", cxx))
    limit = min(capacity, 62)
    last = args.clones if args.clones is not None else args.through
    last = limit if last is None else last
    if not 1 <= last <= limit:
        ap.error(f"该地图可用范围为 1 至 {limit}")
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    if any(args.out.iterdir()):
        ap.error("请使用空的或新的输出目录")
    report = dict(bot=str(source or "astra"), opponent=args.opponent, workers=args.workers,
                  map=str(author.MAP), custom_map=author.MAP != ORIGINAL, capacity=capacity,
                  ladder=args.clones is None, through=last, games=args.games, seed_base=args.seed_base,
                  compiler=cxx, stages=[])
    print(f"{args.out} · {author.MAP.stem} · 可用上限 1v{limit} · {args.opponent}", flush=True)
    seats = 0
    for n in range(args.clones or 1, last + 1):
        if n >= seats:
            seats = author.STANDARD_SEATS if n < author.STANDARD_SEATS else limit + 1
            arena = author.compile_program("arena", cxx, seats)
            enemy = author.compile_program(args.opponent, cxx, seats)
            solo = custom_bot(source, cxx, seats) if source else author.compile_program("astra", cxx, seats)
        stage = play(args, n, arena, solo, enemy)
        report["stages"].append(stage)
        save(args.out / "summary.json", report)
        label = {None: "抽测/其他种子", True: "通过", False: "未通过"}[stage["passed"]]
        if stage["custom_map"]:
            label = "自定义地图 " + label
        print(f"1v{n} {stage['wins']}胜 {stage['draws']}平 {stage['losses']}负 · {label} · "
              f"单人击杀 {stage['solo']['direct_kills']} · 双方故障 "
              f"{stage['solo']['faults']}/{stage['clones_team']['faults']}", flush=True)
        if stage["passed"] is False:
            break


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))

