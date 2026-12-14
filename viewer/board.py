"""Build the offline two-arena leaderboard. Never invokes the referee."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
MAPS = {
    "caldera": (38, HERE.parent / "upstream/boomerang-team/workspace/maps/caldera.txt"),
    "rim": (62, HERE.parent / "maps/rim.txt"),
}


def silhouette(source):
    """Draw a monochrome plan of the actual walkable footprint, with wall marks."""
    lines = source.read_text(encoding="utf-8-sig").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("GRID "))
    w, h = map(int, lines[start].split()[1:])
    rows = lines[start + 1:start + 1 + h]

    def runs(pattern):
        return "".join(f"M{m.start()} {y}h{len(m[0])}v1H{m.start()}Z"
                       for y, row in enumerate(rows) for m in re.finditer(pattern, row))

    return (f'<svg aria-hidden="true" class="outline" viewBox="0 0 {w} {h}" fill="currentColor">'
            f'<path opacity=".33" d="{runs("[^~]+")}"/><path d="{runs("#+")}"/></svg>')


def link(value, scope):
    replay = str(value or "").replace("\\", "/")
    if replay and (urlsplit(replay).scheme or replay.startswith("/") or
                   not urlsplit(replay).path.lower().endswith(".html")):
        raise ValueError(f"{scope} 请使用相对 HTML 路径")
    return replay


def stage(info, key, field, control=False):
    scope = f"{key}/{field}" + ("/control" if control else "")
    out = {k: info[k] for k in ("games", "seed", "clones", "limited", "telemetry_games", "results")}
    r = out["results"]
    if info["clones"] != MAPS[field][0]:
        raise ValueError(f"{scope} 克隆队人数不符")
    if out["games"] <= 0 or r["wins"] + r["losses"] + r["draws"] != out["games"]:
        raise ValueError(f"{scope} 胜平负与总局数不符")
    if sum(r[k] for k in ("friendly", "falls", "alive")) + r["solo"]["kills"] != out["games"] * out["clones"]:
        raise ValueError(f"{scope} 击杀、友伤、跌落和存活人数不符")
    out["replay"] = link(info.get("replay"), scope)
    if not control and info.get("control") is not None:
        before = stage(info["control"], key, field, control=True)
        if any(out[k] != before[k] for k in ("seed", "games", "clones")):
            raise ValueError(f"{scope} 修前和修后赛程不一致")
        out["control"] = before
        out["paired_replay"] = link(info.get("paired_replay"), scope)
    return out


def prepare(raw):
    board = []
    seen = set()
    for row in raw["entries"]:
        key, name, ep = row["key"], row["name"], int(row["ep"])
        if not name or key in seen or ep not in (11, 12):
            raise ValueError(f"选手版本或标识异常 {key}")
        seen.add(key)
        board.append(dict(key=key, name=name, ep=ep, **{f: stage(row[f], key, f) for f in MAPS}))
    if not board:
        raise ValueError("缺少参赛数据")
    complete = (Counter(r["ep"] for r in board) == {11: 13, 12: 10}
                and all(e[m]["games"] == 64 and e[m]["seed"] == 1 for e in board for m in MAPS))
    return {"entries": board, "preview": bool(raw.get("preview")) or not complete}


def main():
    p = argparse.ArgumentParser(description="把两图赛果和代表局相对链接写入单文件离线榜")
    p.add_argument("--data", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    if args.out.suffix.lower() != ".html":
        p.error("--out 必须是 HTML 文件")
    data = prepare(json.loads(args.data.read_text(encoding="utf-8-sig")))
    read = lambda file: (HERE / file).read_text(encoding="utf-8")
    html = read("board.html").replace("/* STYLE */", read("board.css")).replace("/* JS */", read("board.js"))
    for field, (_, path) in MAPS.items():
        html = html.replace("<!-- " + field + " -->", silhouette(path))
    html = html.replace("/* DATA */", json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c"))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(html, encoding="utf-8")
    print(args.out, "entries", len(data["entries"]), "preview", data["preview"])


if __name__ == "__main__":
    main()

