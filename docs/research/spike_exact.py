# THROWAWAY SPIKE 2: heuristic (guillotine / five-block) vs CP-SAT exact on random small instances.
import random, time, sys
sys.path.insert(0, ".")
from spike_layer import solve, raster
from ortools.sat.python import cp_model

def exact(L, W, l, w, tl=20.0):
    Rx, Ry = raster(L, l, w), raster(W, l, w)
    m = cp_model.CpModel(); xs_iv = []; ys_iv = []; lits = []
    for (a, b) in {(l, w), (w, l)}:
        for x in Rx:
            if x + a > L: continue
            for y in Ry:
                if y + b > W: continue
                p = m.NewBoolVar("")
                xs_iv.append(m.NewOptionalFixedSizeIntervalVar(x, a, p, ""))
                ys_iv.append(m.NewOptionalFixedSizeIntervalVar(y, b, p, ""))
                lits.append(p)
    m.AddNoOverlap2D(xs_iv, ys_iv)
    m.Add(sum(lits) <= (Rx[-1] * Ry[-1]) // (l * w))
    m.Maximize(sum(lits))
    s = cp_model.CpSolver(); s.parameters.max_time_in_seconds = tl; s.parameters.num_workers = 8
    st = s.Solve(m)
    return int(s.ObjectiveValue()), s.StatusName(st)

random.seed(7)
rows = []
t0 = time.perf_counter()
while len(rows) < 60 and time.perf_counter() - t0 < 420:
    w = random.randint(2, 9); l = random.randint(w + 1, 14)
    L = random.randint(3 * l, 45); W = random.randint(2 * l, L)
    if (L * W) // (l * w) > 70: continue
    h = solve(L, W, l, w); e, st = exact(L, W, l, w)
    rows.append((L, W, l, w, h["guill"], h["five"], e, st, h["ub"]))
n = len(rows)
opt = [r for r in rows if r[7] == "OPTIMAL"]
g_hit = sum(r[4] == r[6] for r in opt); f_hit = sum(max(r[4], r[5]) == r[6] for r in opt)
five_better = [r for r in rows if r[5] > r[4]]
over = [r for r in rows if max(r[4], r[5]) > r[6]]
print(f"instances={n} proven_optimal={len(opt)} guill_hits={g_hit} best_hits={f_hit} five>guill={len(five_better)} heuristic>exact(BUG)={len(over)}")
for r in five_better[:8]: print("five beat guill:", r)
for r in [r for r in opt if max(r[4], r[5]) < r[6]][:8]: print("gap:", r)
