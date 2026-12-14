"""Time guards for the two archived editions of each policy."""


def patch(name: str, ep: int, source: str) -> str:
    def edit(old, new, count=1):
        nonlocal source
        if source.count(old) != count:
            raise ValueError(f"{name} ep{ep}: expected {count} occurrences of {old!r}")
        source = source.replace(old, new)

    if ep not in (11, 12):
        raise ValueError(ep)
    if name == "fable":
        # Keep the author's workload caps. Check the real deadline even for
        # mandatory candidates and between worlds of one expensive candidate.
        if ep == 11:
            edit("return simSteps * N > cap;", "return league::expired() || simSteps * N > cap;")
        else:
            edit("return elapsedMs() > 4.5;", "return league::expired(4500);")
            edit("if (nEval > 4 && elapsedMs() > 6.0) return;", "")
        edit("for (int j = 1; j <= 15; ++j) {",
             "for (int j = 1; j <= 15; ++j) {\n                    if (league::expired()) return out;")
        edit("double cov = 0", "bool cut = false; double cov = 0", 3)
        edit("rollout(gw[w], pl, w,", "if (league::expired()) { cut = true; break; } rollout(gw[w], pl, w,", 3)
        edit("if (cov > bestCov)", "if (cut) break; if (cov > bestCov)", 3)
        edit("aggrOnly = k;", "if (league::expired()) { aggrOnly = -1; return -1e100; }\n            aggrOnly = k;")
        edit("if (++nEval > 13 && workUp(9500)) return;",
             "if (league::expired() || (++nEval > 13 && workUp(9500))) return;")
    elif name == "opus":
        # Generate candidates only while there is still time to evaluate them.
        # The original first plan is always present, including during recovery.
        edit("""        const i64 c = thread_cpu_100ns();
        if (cpu0 < 0 || c < 0) return false;
        return c - cpu0 >= lim100ns;""",
             "        return league::expired(int(std::min<i64>(4600, lim100ns / 10)));")
        edit("if (scen[k].empty()) continue;",
             "if (league::expired(3000)) break;\n                if (scen[k].empty()) continue;", 2)
        edit("pi > 40 && cpuOver" if ep == 11 else "pi > 17 && cpuOver", "pi > 0 && cpuOver")
    elif name == "kimi":
        # Discard interrupted simulations instead of comparing a partial
        # score to a complete pair. Keep the original 3 ms search allowance.
        edit("""            if ((s&3)==3 && cpu0>=0) {
                auto cn=thread_cpu_100ns();
                if (cn>=0 && cn-cpu0>30000) return score-80000;
            }""", "")
        edit("auto cpu0=thread_cpu_100ns();", "bool cut=false;")
        edit("int horizon, i64 cpu0", "int horizon, bool& cut")
        edit("for (int s=0;s<horizon;s++) {",
             "for (int s=0;s<horizon;s++) {\n            if (league::expired(3000)) { cut=true; return 0; }")
        for weight in ("0.85", "0.15"):
            edit(f"horizon,cpu0)*{weight};", f"horizon,cut)*{weight};\n            if (cut) break;")
        edit("""            auto cpu=thread_cpu_100ns();
            if (cpu0>=0 && cpu>=0 && cpu-cpu0>30000 && i>=5) break;""",
             "            if (league::expired(3000)) break;")
        if ep == 12:
            edit("""                auto cpu=thread_cpu_100ns();
                if (cpu0>=0 && cpu>=0 && cpu-cpu0>50000) break;""",
                 "                if (league::expired()) break;")
    else:
        raise ValueError(name)
    return source
