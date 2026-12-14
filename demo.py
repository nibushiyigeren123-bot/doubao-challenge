"""One short local match on each map, both sides, followed by a standalone HTML replay."""
from pathlib import Path
from datetime import datetime
import argparse
import json
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "league"))
from make import FIELDS, PLAYERS
from match import run_one
from audit import FIELDS_ZH, verify_replay, describe
from report import title


def main():
    cli = argparse.ArgumentParser(description="挑战原版豆包。每图一组种子，左右各打一局，生成离线回放。")
    cli.add_argument("key", nargs="?", choices=PLAYERS, default="11_doubao")
    cli.add_argument("--seed", type=int, default=1)
    cli.add_argument("--raw", action="store_true", help="单人席也使用修复前的程序")
    cli.add_argument("--out", type=Path, help="新建的输出目录")
    args = cli.parse_args()
    if not 1 <= args.seed <= 2147483647:
        cli.error("种子取 1 到 2147483647 之间的整数")
    if sys.platform != "win32":
        cli.error("上游裁判使用 Windows API，复赛请在 Windows 下运行。离线榜单和 verify.py 可单独使用。")
    out = (args.out or ROOT / "results" / datetime.now().strftime("demo-%Y%m%d-%H%M%S-%f")).resolve()
    if out.exists():
        cli.error(f"输出目录已存在，请换一个新目录或省略 --out。{out}")
    subprocess.run([sys.executable, "-B", "-X", "utf8", ROOT / "provenance/retrieve.py", "--offline"], check=True)
    out.mkdir(parents=True)
    print(f"本次结果将写入 {out}", flush=True)
    output = out / "index.html"
    cmd = [sys.executable, "-B", "-X", "utf8", ROOT / "viewer/build.py", "-o", output]
    clips = []
    with tempfile.TemporaryDirectory() as scratch:
        for field in FIELDS:
            print(f"{FIELDS_ZH[field]}，1 对 {FIELDS[field][1]}", flush=True)
            info = run_one(args.key, field, out, count=2, seed=args.seed, raw=args.raw)
            folder = out / field / args.key
            games = [json.loads(line) for line in (folder / "games.jsonl").read_bytes().splitlines()]
            with zipfile.ZipFile(folder / "replays.zip") as z:
                for game in sorted(games, key=lambda x: x["id"]):
                    name = f"g{game['id']}.txt"
                    replay = z.read(name)
                    row = describe(game, info, {}, verify_replay(replay, game))
                    clip = Path(scratch) / (field + name)
                    clip.write_bytes(replay)
                    cmd.extend(["--match", title(row, "单人修前" if args.raw else "单人修后"), clip])
                    clips.append(row)
        subprocess.run(cmd, check=True)
    print(f"四局已核对，裁判归属击杀合计 {sum(r['kills'] for r in clips)}。")
    print(f"双击查看回放  {output}")


if __name__ == "__main__":
    main()
