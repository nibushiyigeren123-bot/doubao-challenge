"""Bundle standalone DART-REPLAY 2 files for the clone challenge viewer."""
import argparse
import base64
import gzip
import json
from pathlib import Path

SRC = Path(__file__).resolve().parent


def main():
    p = argparse.ArgumentParser(description="打包离线回放，无需启动服务器。")
    p.add_argument("-o", "--output", type=Path, required=True, help="输出单文件 HTML")
    p.add_argument("--match", nargs=2, action="append", metavar=("标题", "回放.txt"), default=[],
                   help="按指定顺序嵌入，允许多次使用")
    p.add_argument("replays", type=Path, nargs="*", help="追加场次，以文件名为标题")
    args = p.parse_args()
    if args.output.suffix.lower() != ".html":
        p.error("请指定后缀为 .html 的输出文件")
    games = []
    for title, filename in args.match + [(file.stem, file) for file in args.replays]:
        path = Path(filename)
        data = path.read_bytes()
        if not data.startswith((b"DART-REPLAY 2", b"\xef\xbb\xbfDART-REPLAY 2")) or b"\nEND " not in data:
            p.error(f"{path} 缺少 DART-REPLAY 2 标头或 END 终局记录")
        packed = gzip.compress(data, compresslevel=5, mtime=0)
        games.append(dict(title=title or path.stem, gzip=base64.b64encode(packed).decode("ascii")))
    read = lambda name: (SRC / name).read_text(encoding="utf-8")
    html = read("layout.html").replace("/* STYLE */", read("viewer.css"))
    html = html.replace("/* JAVASCRIPT */", "\n".join(map(read, ("replay.js", "arena.js", "player.js"))))
    html = html.replace("/* GAMES */", json.dumps(games, separators=(",", ":")).replace("<", "\\u003c"))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"{args.output}  {len(games)} 场  {args.output.stat().st_size:,} B")


if __name__ == "__main__":
    main()

