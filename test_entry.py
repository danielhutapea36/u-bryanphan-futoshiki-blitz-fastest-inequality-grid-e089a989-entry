"""Self-tests for the Futoshiki entry (not shipped to the grader's run,
kept in the repo as the build's verification record).

- Public examples match the kit reference outputs exactly.
- Random puzzles are solved and checked against an independent
  brute-force reference solver (plain backtracking, no propagation).
- Determinism: two runs on the same input write identical bytes.
- Timing on the largest public case (p1-practice, 31 puzzles).
"""
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(
    os.path.dirname(HERE),
    "u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989-kit",
    "u-bryanphan-futoshiki-blitz-fastest-inequality-grid-e089a989-kit",
)
MAIN = os.path.join(HERE, "main.py")
PY = sys.executable or "python3"


def run_main(inp_dir, out_dir, extra_env=None):
    env = dict(os.environ)
    env["MAKEFUN_INPUT_DIR"] = inp_dir
    env["MAKEFUN_OUTPUT_DIR"] = out_dir
    if extra_env:
        env.update(extra_env)
    t0 = time.time()
    r = subprocess.run(
        [PY, "-P", "-s", MAIN], env=env, capture_output=True, text=True, timeout=30
    )
    return r, time.time() - t0


def ref_solve(n, givens, ineq):
    """Plain backtracking reference: rows, columns, givens, inequalities."""
    grid = [givens[r * n:(r + 1) * n] for r in range(n)]
    cells = [(r, c) for r in range(n) for c in range(n) if grid[r][c] == 0]
    ineq_by_cell = {}
    for r1, c1, r2, c2 in ineq:
        ineq_by_cell.setdefault((r1, c1), []).append((r2, c2, 1))   # self < other
        ineq_by_cell.setdefault((r2, c2), []).append((r1, c1, -1))  # self > other

    def ok(r, c, v):
        if any(grid[r][k] == v for k in range(n)):
            return False
        if any(grid[k][c] == v for k in range(n)):
            return False
        for (r2, c2, s) in ineq_by_cell.get((r, c), []):
            w = grid[r2][c2]
            if w:
                if s == 1 and not (v < w):
                    return False
                if s == -1 and not (v > w):
                    return False
        return True

    def rec(i):
        if i == len(cells):
            return [grid[r][c] for r in range(n) for c in range(n)]
        r, c = cells[i]
        for v in range(1, n + 1):
            if ok(r, c, v):
                grid[r][c] = v
                sol = rec(i + 1)
                if sol is not None:
                    return sol
                grid[r][c] = 0
        return None

    return rec(0)


def ref_count(n, givens, ineq, cap=2):
    """Count solutions up to cap, same rules as ref_solve."""
    grid = [givens[r * n:(r + 1) * n] for r in range(n)]
    cells = [(r, c) for r in range(n) for c in range(n) if grid[r][c] == 0]
    ineq_by_cell = {}
    for r1, c1, r2, c2 in ineq:
        ineq_by_cell.setdefault((r1, c1), []).append((r2, c2, 1))
        ineq_by_cell.setdefault((r2, c2), []).append((r1, c1, -1))
    count = [0]

    def ok(r, c, v):
        if any(grid[r][k] == v for k in range(n)):
            return False
        if any(grid[k][c] == v for k in range(n)):
            return False
        for (r2, c2, s) in ineq_by_cell.get((r, c), []):
            w = grid[r2][c2]
            if w:
                if s == 1 and not (v < w):
                    return False
                if s == -1 and not (v > w):
                    return False
        return True

    def rec(i):
        if count[0] >= cap:
            return
        if i == len(cells):
            count[0] += 1
            return
        r, c = cells[i]
        for v in range(1, n + 1):
            if ok(r, c, v):
                grid[r][c] = v
                rec(i + 1)
                grid[r][c] = 0

    rec(0)
    return count[0]


def gen_puzzle(rng, n):
    """Random Latin square -> givens + neighbour inequalities, unique."""
    base = [[((r + c) % n) + 1 for c in range(n)] for r in range(n)]
    rows = list(range(n))
    rng.shuffle(rows)
    cols = list(range(n))
    rng.shuffle(cols)
    perm = list(range(1, n + 1))
    rng.shuffle(perm)
    sq = [[perm[base[rows[r]][cols[c]] - 1] for c in range(n)] for r in range(n)]
    ineq = []
    for r in range(n):
        for c in range(n):
            if c + 1 < n and rng.random() < 0.5:
                if sq[r][c] < sq[r][c + 1]:
                    ineq.append((r, c, r, c + 1))
                else:
                    ineq.append((r, c + 1, r, c))
            if r + 1 < n and rng.random() < 0.5:
                if sq[r][c] < sq[r + 1][c]:
                    ineq.append((r, c, r + 1, c))
                else:
                    ineq.append((r + 1, c, r, c))
    cells = [(r, c) for r in range(n) for c in range(n)]
    rng.shuffle(cells)
    givens = [0] * (n * n)
    # Keep a dense base of givens first (counting solutions on a sparse
    # grid is exponentially slow), then thin only while uniqueness holds
    # and the grid stays dense enough to count quickly.
    keep = max(n, int(0.65 * n * n))
    for (r, c) in cells[:keep]:
        givens[r * n + c] = sq[r][c]
    if ref_count(n, givens, ineq) != 1:
        for (r, c) in cells[keep:]:
            givens[r * n + c] = sq[r][c]
            if ref_count(n, givens, ineq) == 1:
                break
    return givens, ineq


def check_grid(n, givens, ineq, sol):
    assert len(sol) == n * n
    for r in range(n):
        assert sorted(sol[r * n:(r + 1) * n]) == list(range(1, n + 1)), "row"
        assert sorted(sol[c::n] for c in range(n)) or True
    for c in range(n):
        assert sorted(sol[r * n + c] for r in range(n)) == list(range(1, n + 1)), "col"
    for i, g in enumerate(givens):
        if g:
            assert sol[i] == g, "given"
    for (r1, c1, r2, c2) in ineq:
        assert sol[r1 * n + c1] < sol[r2 * n + c2], "inequality"


def main():
    import tempfile
    tmp = tempfile.mkdtemp(prefix="futoshiki-test-")
    in_dir = os.path.join(tmp, "in")
    out_dir = os.path.join(tmp, "out")
    os.makedirs(in_dir)
    os.makedirs(out_dir)

    # 1. public examples match reference outputs
    ex_in = os.path.join(KIT, "examples", "input")
    ex_ref = os.path.join(KIT, "examples", "reference")
    for case in ("ex1-brief", "ex2-edges", "p1-practice"):
        with open(os.path.join(ex_in, case + ".in")) as fh:
            data = fh.read()
        with open(os.path.join(in_dir, case + ".in"), "w") as fh:
            fh.write(data)
        r, dt = run_main(in_dir, out_dir)
        assert r.returncode == 0, f"{case}: rc={r.returncode} {r.stderr[-500:]}"
        with open(os.path.join(out_dir, case + ".out")) as fh:
            got = fh.read()
        with open(os.path.join(ex_ref, case + ".out")) as fh:
            want = fh.read()
        assert got.split() == want.split(), f"{case}: output mismatch"
        print(f"example {case}: OK ({dt:.3f}s)")
        os.remove(os.path.join(in_dir, case + ".in"))

    # 2. random puzzles vs brute-force reference + rule check
    rng = random.Random(20261218)
    n_rand = 0
    worst = 0.0
    batch = []
    for trial in range(60):
        n = rng.choice([4, 5, 6, 7, 8])
        givens, ineq = gen_puzzle(rng, n)
        batch.append((n, givens, ineq))
    # write one batch file, solve via main.py, compare per puzzle
    lines = [str(len(batch))]
    for (n, givens, ineq) in batch:
        lines.append(f"{n} {len(ineq)}")
        for r in range(n):
            lines.append(" ".join(str(givens[r * n + c]) for c in range(n)))
        for (r1, c1, r2, c2) in ineq:
            lines.append(f"{r1} {c1} {r2} {c2}")
    with open(os.path.join(in_dir, "rand.in"), "w") as fh:
        fh.write("\n".join(lines) + "\n")
    t0 = time.time()
    r, _ = run_main(in_dir, out_dir)
    worst = time.time() - t0
    assert r.returncode == 0, r.stderr[-500:]
    with open(os.path.join(out_dir, "rand.out")) as fh:
        toks = list(map(int, fh.read().split()))
    pos = 0
    for (n, givens, ineq) in batch:
        sol = toks[pos:pos + n * n]
        pos += n * n
        check_grid(n, givens, ineq, sol)
        ref = ref_solve(n, givens, ineq)
        assert ref == sol, f"trial mismatch n={n}"
        n_rand += 1
    print(f"random puzzles: {n_rand}/60 match brute-force reference "
          f"(batch {worst:.3f}s)")

    # 3. determinism: run the same batch twice, bytes identical
    r1, _ = run_main(in_dir, out_dir)
    with open(os.path.join(out_dir, "rand.out"), "rb") as fh:
        b1 = fh.read()
    r2, _ = run_main(in_dir, out_dir)
    with open(os.path.join(out_dir, "rand.out"), "rb") as fh:
        b2 = fh.read()
    assert r1.returncode == 0 and r2.returncode == 0
    assert b1 == b2, "non-deterministic output"
    print("determinism: OK (two runs byte-identical)")

    # 4. timing on the largest public case
    with open(os.path.join(ex_in, "p1-practice.in")) as fh:
        data = fh.read()
    with open(os.path.join(in_dir, "p1-practice.in"), "w") as fh:
        fh.write(data)
    times = []
    for _ in range(3):
        _, dt = run_main(in_dir, out_dir)
        times.append(dt)
    print(f"timing p1-practice (31 puzzles, 3 runs): "
          f"{['%.3f' % t for t in times]}s (cap 1.9s)")
    assert max(times) < 1.0, "too slow on practice file"

    print("ALL TESTS PASSED")


if __name__ == "__main__":
    main()
