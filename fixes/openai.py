"""Time guards for the original Astra and Sol bots, episodes 11 and 12.

All players stay in the original observation and simulation. No new actions,
target scores or opponent-specific choices. league::expired is supplied by the runner.
"""
from textwrap import indent


def patch(name, ep, source):
    if name not in ("astra", "sol") or ep not in (11, 12):
        raise ValueError((name, ep))

    def edit(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"{name}-{ep}: expected one match for {old!r}, got {source.count(old)}")
        source = source.replace(old, new)

    if name == "astra":
        _astra(ep, edit)
    else:
        _sol(ep, edit)
    return source


def _astra(ep, edit):
    edit("        const i64 cpuStart=thread_cpu_100ns();\n", "")
    edit("        threats.reserve(140);", "        threats.reserve(140+10*n); rushes.reserve(12*n);")
    # Do not drop a known projectile when reducing optional alternative paths.
    edit("            if(multi) {", "            if(multi && !league::expired(1900)) {")
    edit("imagined(k); prepareRush(k);", "if(!league::expired(2150)) imagined(k); prepareRush(k);")
    edit("        trackPeople();", """        auto outOfTime=[&]() {
            result.mx=ir(previousMove.x*1000); result.my=ir(previousMove.y*1000);
            history[now%HIST].action=result; return result;
        };
        trackPeople();
        if(league::expired(3950)) return outOfTime();""")
    edit("        updateStrategy();", """        if(league::expired(3950)) return outOfTime();
        updateStrategy();
        if(league::expired(4250)) return outOfTime();""")
    # Never score against a mixture of freshly prepared and stale evasion tracks.
    condition = "people[k].active && " + ("people[k].enemy && " if ep == 12 else "") + "people[k].dist<c->range+3500"
    edit(f"            for(int k=0;k<n;++k) if({condition}) prepareEvasion(k);",
         f"""            bool readyToAim=true;
            for(int k=0;k<n;++k) if({condition}) {{
                if(league::expired(2850)) {{ readyToAim=false; break; }}
                prepareEvasion(k);
            }}""")
    edit("            shot=aimShot(", "            if(readyToAim) shot=aimShot(")
    edit("    Shot aimShot(Vec origin) const {", "    Shot aimShot(Vec origin,int deadline=3100) const {")
    edit("                Vec aim=dirs[i],end=origin+aim*double(c->range);",
         """                if(league::expired(deadline)) return result;
                Vec aim=dirs[i],end=origin+aim*double(c->range);""")
    edit("            Shot corrected=aimShot(release);", "            Shot corrected=aimShot(release,4600);")
    edit("        int evaluated=0;\n", "")
    if ep == 11:
        edit("        const auto started=std::chrono::steady_clock::now();\n", "")
        timer = """            if(++evaluated%12==0 && cpuStart>=0) {
                i64 used=thread_cpu_100ns()-cpuStart;
                // Some systems report thread time in coarse ticks. A single thread cannot
                // spend six milliseconds of CPU in less than five milliseconds of real time.
                if(used>=62000 && std::chrono::steady_clock::now()-started>=std::chrono::milliseconds(5)) {
                    budgetSpent=true; return;
                }
            }"""
    else:
        timer = """            if(++evaluated%5==0) {
                auto elapsed=std::chrono::steady_clock::now()-started;
                i64 used=cpuStart>=0?thread_cpu_100ns()-cpuStart:0;
                if(elapsed>=std::chrono::microseconds(5750) ||
                   (used>=53000 && elapsed>=std::chrono::microseconds(3600))) {
                    budgetSpent=true; return;
                }
            }"""
        edit("if(steady_clock::now()-started>microseconds(6650)) return;", "if(league::expired()) return;")
        edit("           std::chrono::steady_clock::now()-started<std::chrono::microseconds(3900) &&\n"
             "           (cpuStart<0 || thread_cpu_100ns()-cpuStart<45000)) {", "           !league::expired(3900)) {")
    edit(timer, "            if(league::expired()) { budgetSpent=true; return; }")
    edit("        for(size_t i=0;i<dirs.size();++i) {", "        for(size_t i=0;i<dirs.size() && !budgetSpent;++i) {")
    edit("        for(const Threat& h:threats) {", """        if(league::expired()) return -1e20;
        for(const Threat& h:threats) {""")
    edit("        for(const Rush& x:rushes) {", """        if(league::expired()) return -1e20;
        for(const Rush& x:rushes) {""")
    edit("        if(best.action!=A_RECALL) {", """        if(best.value<-1e19) return outOfTime();
        if(best.action!=A_RECALL) {""")


def _sol(ep, edit):
    if ep == 11:
        edit("dangerRange > 3100 && roots[0].d[primary]", "dangerRange > 3100 && primary >= 0 && roots[0].d[primary]")
    # Preserve complete forecasts. When behind, reuse model zero for extra guesses.
    copy_actions = "                    forecastActions[m] = forecastActions[0];\n" if ep == 12 else ""
    edit("                reconstruct(o, delayed, m);", """                if (m && league::expired(1550)) {
                    roots[m] = roots[0];
                    outlook[m] = outlook[0];
""" + copy_actions + """                    continue;
                }
                reconstruct(o, delayed, m);""")
    edit("            const V center = outlook[0][0].p[k];\n            if ((center - here).sq() > 7600 * 7600) continue;",
         """            if (league::expired(2080)) break;
            const V center = outlook[0][0].p[k];
            if ((center - here).sq() > 7600 * 7600) continue;""")
    edit("            Local l = dashProbe(u, -1);", """            if (league::expired(2300)) break;
            Local l = dashProbe(u, -1);""")
    edit("            V move = ms[i];", """            if (league::expired(2750)) break;
            V move = ms[i];""")
    edit("                double val = preThrow(origin, dir);", """                if (league::expired(2750)) break;
                double val = preThrow(origin, dir);""")
    edit("        for (int j = 0; j < h; ++j) {\n            Action a[MAXP]{};",
         """        for (int j = 0; j < h; ++j) {
            if (league::expired()) return -1e20;
            Action a[MAXP]{};""")
    # First visit one of each original action type so the timeout cannot starve
    # every later category. Restore original order before the stable merit sort.
    space = " " * (12 if ep == 11 else 8)
    edit(indent("""for (Plan& p : plans) {
    p.seed = evaluate(p, 0, &p.risk);
    if (p.a.act == A_THROW) p.seed += 14.0 * p.quick;
}""", space), indent("""if (plans.empty()) plans.emplace_back();
const Action unscored = plans.front().a;
std::vector<size_t> order;
std::array<bool, 6> seen{};
std::vector<bool> done(plans.size());
for (size_t i = 0; i < plans.size(); ++i) {
    const int group = plans[i].switchAt >= 0 ? 5 : int(plans[i].a.act);
    if (!seen[group]) { order.push_back(i); seen[group] = true; }
}
for (size_t i = 0; i < plans.size(); ++i) order.push_back(i);
for (size_t i : order) {
    if (done[i]) continue;
    if (league::expired(4100)) break;
    Plan& p = plans[i];
    p.seed = evaluate(p, 0, &p.risk);
    if (p.seed <= -1e19) break;
    if (p.a.act == A_THROW) p.seed += 14.0 * p.quick;
    done[i] = true;
}
size_t kept = 0;
for (size_t i = 0; i < plans.size(); ++i)
    if (done[i]) plans[kept++] = plans[i];
plans.resize(kept);""", space))
    if ep == 11:
        edit("            double value = -1e10;\n            int used = 0;",
             """            response = plans.empty() ? unscored : plans.front().a;
            double value = -1e10;
            int used = 0;""")
    else:
        edit("        Action response = plans.front().a;", "        Action response = plans.empty() ? unscored : plans.front().a;")
    edit("            const int group = p.switchAt >= 0 ? 5 : int(p.a.act);",
         "            if (league::expired()) break;\n" + space + "    const int group = p.switchAt >= 0 ? 5 : int(p.a.act);")
    edit("double v1 = evaluate(p, 1), v2 = evaluate(p, 2), v3 = evaluate(p, 3);",
         "double v1 = evaluate(p, 1), v2 = evaluate(p, 2), v3 = evaluate(p, 3);\n" +
         space + "        if (std::min({v1, v2, v3}) <= -1e19) break;")
