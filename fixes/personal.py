"""Guard only the solo entries of the three EP11 models without an EP12 submission."""

def patch(name, ep, source):
    assert ep == 11
    def edit(before, after):
        nonlocal source
        if source.count(before) != 1:
            raise ValueError((name,before))
        source=source.replace(before,after)
    if name=='doubao':
        # A complete coast and threat pass is cheap. Never drop the only legal escape.
        edit('for (const Action& c : cands) {\n            const i64 sc = eval_evade',
             'for (const Action& c : cands) {\n            if (&c != &cands.front() && league::expired(4300)) break;\n            const i64 sc = eval_evade')
    elif name=='qwen':
        edit('        const i64 cpu0 = thread_cpu_100ns();','')
        # Don't solve up to 62 shortest path problems before a single goal
        # is queried. Preserve the original field key and its original time tf.
        edit('        std::vector<int> f;\n        int gx = -1, gy = -1;','''        mutable std::vector<int> f;
        i64 fieldTick=0;
        int gx = -1, gy = -1;''')
        edit('        F.f = grid_dist(gi, F.gx, F.gy, t);',
             '        F.f.clear(); F.fieldTick=t;')
        edit('        const int cur = F.f[size_t(cy) * nx + cx];',
             '''        if (F.f.empty()) F.f=grid_dist(info(), F.gx, F.gy, F.fieldTick);
        const int cur = F.f[size_t(cy) * nx + cx];''')
        # Preserve Qwen's own base policy if a rollout cannot be finished.
        edit('        for (int s = 0; s < H; ++s) {\n            Action acts[MAXP];',
             '''        for (int s = 0; s < H; ++s) {
            if (league::expired()) return -(1LL<<60);
            Action acts[MAXP];''')
        edit('            i64 s = rollout(gg, a, cx.horizon);',
             '            i64 s = rollout(gg, a, cx.horizon);\n            if (s==-(1LL<<60)) return s;')
        edit('                i64 sh = rollout(gh, a, cx.horizon);',
             '                i64 sh = rollout(gh, a, cx.horizon);\n                if (sh==-(1LL<<60)) return sh;')
        edit('            i64 s = eval(a);','            i64 s = eval(a);\n            if (s==-(1LL<<60)) break;')
        i = source.index('        const i64 budget = cf.mode == M_DUEL')
        j = source.index('            const Action& a = cands[i].a;',i)
        source=source[:i]+'''        for (int i = 0; i < nc; ++i) {
            if (league::expired(4300)) break;
'''+source[j:]
    elif name=='mimo':
        edit('for (int i = 0; i <= 32; ++i) {\n            Cand c;',
             'for (int i = 0; i <= 32; ++i) {\n            if (i && league::expired(3600)) break;\n            Cand c;')
        edit('for (int i = 0; i < 8; ++i) {\n                Cand c;',
             'for (int i = 0; i < 8; ++i) {\n                if (league::expired(4000)) break;\n                Cand c;')
        i=source.index('i64 best_sc = 0, bax = 0, bay = 0;')
        j=source.index('for (int i = 0; i < ne; ++i) {',i)
        source=source[:j]+source[j:].replace('for (int i = 0; i < ne; ++i) {','for (int i = 0; i < ne && !league::expired(4600); ++i) {',1)
    else:
        raise KeyError(name)
    return source
