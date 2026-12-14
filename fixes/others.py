"""Checked edits against the author's prepared qualifier / original team bots."""


def patch(name: str, ep: int, source: str) -> str:
    def edit(old, new, count=1):
        nonlocal source
        if source.count(old) != count:
            raise ValueError(f"{name} ep{ep}: expected {count} occurrences of {old!r}")
        source = source.replace(old, new)

    if ep not in (11, 12):
        raise ValueError(ep)

    if name == "grok":
        # Preserve the policy's heuristic if even the first rollout is interrupted.
        edit("i64 now = thread_cpu_100ns();\n        if (cpu0 < 0 || now < 0) return false;\n"
             "        return now - cpu0 >= budget;", "return league::expired();")
        edit("if (time_up() && i > 0)", "if (time_up())")
        loop = "for (int s = 0; s < horizon; ++s) {"
        edit(loop, loop + "\n            if (time_up()) return LLONG_MIN;")
        for depth in (1, 2):
            call = f"i64 sc = rollout(now, cands[i], H{depth}, r);"
            edit(call, call + "\n" + " " * (8 + depth * 4) + "if (sc == LLONG_MIN) break;")
        edit("if (sc2 < sc) sc = sc2;", "if (sc2 == LLONG_MIN) break; else if (sc2 < sc) sc = sc2;", 2)

    elif name == "glm":
        # Unbuilt maps already have a Euclidean fallback in pos_score. Never
        # reuse a previous tick's map. Leave time for both prediction modes.
        edit("dmap[k] = grid_dist(", "if (league::expired(1600)) { dmap[k].clear(); continue; }\n"
             "            dmap[k] = grid_dist(")
        edit("const i64 now = thread_cpu_100ns();\n        if (cpu0 < 0 || now < 0) return false;\n"
             "        return now - cpu0 >= budget;", "return league::expired(int(imin(4600, budget / 10)));")
        edit("if ((int)i > 3 && time_up(budget))", "if (time_up(budget))")
        loop = "for (int s = 0; s < c.horizon && s < 40; ++s) {"
        # Rollout takes min across modes, and only scores above -2^62
        # replace the incumbent. An unfinished candidate cannot win.
        edit(loop, loop + "\n            if (league::expired()) return -(1LL << 62);")

    elif name == "deepseek":
        if ep == 12:
            edit("if (cpuStart <= 0) return false;\n        const i64 now = thread_cpu_100ns();\n"
                 "        if (now < 0) return false;\n        return now - cpuStart > 48000;   // 4.8 ms",
                 "return league::expired();")
            edit("predictPaths(base, paths);", "if (!timeUp()) predictPaths(base, paths);")
            path_loop = "for (int s = 1; s <= 18; ++s) {"
        else:
            path_loop = "for (int s = 1; s <= HH && s < 20; ++s) {"
        edit(path_loop, path_loop + "\n            if (league::expired()) break;")
        loop = "for (int s = 0; s < HH; ++s) {"
        edit(loop, loop + "\n            if (league::expired()) return -1e100;")
        # No partial scores, no dash penalty on a previously scored move.
        signature = "auto evalPush = [&](const Action& a, int kind" + (", double add = 0" if ep == 12 else "") + ") {"
        edit(signature, signature + "\n            if (league::expired()) return;")
        edit("push(a, sc, kind);", "if (sc > -1e99) push(a, sc, kind);")
        edit("evalPush(a, 3);", "const int before = nc;\n                evalPush(a, 3);\n"
             "                if (nc == before) break;")
        edit("int bi = 0;", "if (!nc) { myA[o.t] = res; return res; }\n        int bi = 0;")
    else:
        raise ValueError(name)
    return source

