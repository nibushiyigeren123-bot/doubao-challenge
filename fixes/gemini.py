"""Time guards for the original Gemini policies. No seat filtering or score changes."""


def patch(name: str, ep: int, source: str) -> str:
    if ep not in (11, 12) or name not in ("hydrogen", "carbon"):
        raise ValueError((name, ep))

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"{name} ep{ep}: expected one occurrence of {old!r}")
        source = source.replace(old, new)

    def guard(loop, action):
        edit("\n" + loop, "\n" + loop + "\n" + " " * (len(loop) - len(loop.lstrip()) + 4)
             + "if (::league::expired()) " + action)

    if name == "carbon":
        # Keep each original stage cutoff in 100 ns units, capped at 4.6 ms.
        start = source.index("        const i64 cpu_start = thread_cpu_100ns();")
        end = source.index("        };", source.index("auto out_of_time =", start)) + 10
        edit(source[start:end], """        auto out_of_time = [](i64 budget_100ns) {
            return ::league::expired(int(imin(4600LL, budget_100ns / 10)));
        };""")
        guard("        for (int s = 0; s < horizon; ++s) {", "return false;")
        guard("        for (int st = 0; st < int(cf.throw_pre); ++st) {", "return -1e9;")
        guard("                    for (int j = 0; j < gi.n; ++j) {", "break;")
        if ep == 11:
            guard("        for (int i = 0; i < n_move_cands; ++i) {", "break;")
            # Match the two candidate loops only, leaving observation intact.
            guard("                for (int i = 1; i < gi.n; ++i) {", "break;")
            guard("            for (int i = 1; i < gi.n; ++i) {", "break;")
            edit("if (md.st == D_HAND && cf.block) {",
                 "if (md.st == D_HAND && cf.block && !::league::expired()) {")
        else:
            edit("if (i >= 5 && out_of_time(20000)) break;",
                 "if (i >= 5 ? out_of_time(20000) : ::league::expired()) break;")
            guard("                for (int s = 0; s < move_horizon; ++s) {",
                  "{ ok_roll = false; break; }")
            # These two paths depend on configurable dash duration (3 x 100
            # steps max in dart.hpp), plus initial position and one extra tick.
            edit("i64 px0[16], py0[16];", "i64 px0[302], py0[302];")
            edit("i64 px[20], py[20];", "i64 px[302], py[302];")
        return source

    # Hydrogen uses several models per candidate. Discard interrupted rollouts
    # before combining scores, keeping the last complete best or native fallback.
    if ep == 11:
        edit("        const i64 cpu_start = thread_cpu_100ns();", "")
        start = source.index("            if (idx >= 8) {")
        end = source.index("            const Cand& c = cands[idx];", start)
        edit(source[start:end], "            if (::league::expired()) break;\n")
    else:
        for minimum in ("idx >= 4", "j >= 2"):
            edit(f"if ({minimum} && elapsed_us() >= eff_budget_us) break;",
                 "if (::league::expired() || elapsed_us() >= eff_budget_us) break;")
    guard("        for (int s = 0; s < H; ++s) {",
          "return std::numeric_limits<i64>::min();")
    calls = [(12, "s1"), (16, "s2"), (20, "s3")]
    if ep == 12:
        calls.append((24, "s2"))  # team-only refinement
    for indent, score in calls:
        prefix = " " * indent + f"const i64 {score} = rollout_candidate("
        start = source.index("\n" + prefix) + 1
        line = source[start:source.index("\n", start)]
        edit("\n" + line, "\n" + line + "\n" + " " * indent
             + f"if ({score} == std::numeric_limits<i64>::min()) break;")
    return source
