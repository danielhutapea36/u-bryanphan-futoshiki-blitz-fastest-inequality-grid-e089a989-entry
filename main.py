"""Futoshiki Blitz: fastest inequality-grid solver.

Reads a batch of Futoshiki puzzles from /input/<id>.in (or
$MAKEFUN_INPUT_DIR, falling back to stdin when run by hand) and writes
the solved grids to /output/<id>.out (or $MAKEFUN_OUTPUT_DIR, stdout
when run by hand).

Solver: bitmask domains + queue-driven constraint propagation
(singleton row/column elimination and inequality bound tightening)
with MRV branching. Standard library only, deterministic.
"""

import os
import sys
from collections import deque


def solve_puzzle(n, givens, ineq):
    """Solve one puzzle. givens: flat list of n*n ints (0 = empty).
    ineq: list of (lo_cell, hi_cell) meaning grid[lo] < grid[hi].
    Returns a flat list of n*n solved values, or None."""
    ncells = n * n
    full = (1 << n) - 1

    # masks: values < v  and values > v, for v in 1..n
    lt_mask = [0] * (n + 2)
    gt_mask = [0] * (n + 2)
    for v in range(1, n + 1):
        lt_mask[v] = (1 << (v - 1)) - 1
        gt_mask[v] = full ^ ((1 << v) - 1)

    # peers: same row or column (excluding self)
    peers = []
    for c in range(ncells):
        r, col = divmod(c, n)
        ps = []
        for k in range(n):
            if k != col:
                ps.append(r * n + k)
            if k != r:
                ps.append(k * n + col)
        peers.append(ps)

    # inequality adjacency: lo_of[c] = cells that must be greater than c,
    # hi_of[c] = cells that must be smaller than c
    lo_of = [[] for _ in range(ncells)]
    hi_of = [[] for _ in range(ncells)]
    for lo, hi in ineq:
        lo_of[lo].append(hi)
        hi_of[hi].append(lo)

    dom = [full] * ncells
    for c, g in enumerate(givens):
        if g:
            dom[c] = 1 << (g - 1)

    def propagate(dom, stack):
        """Queue-driven propagation. stack holds cells whose domain
        shrank. Returns False on contradiction."""
        while stack:
            c = stack.pop()
            d = dom[c]
            if d == 0:
                return False
            # singleton: remove its value from peers
            if d & (d - 1) == 0:
                for p in peers[c]:
                    dp = dom[p]
                    if dp & d:
                        dp &= ~d
                        if dp == 0:
                            return False
                        dom[p] = dp
                        stack.append(p)
            # inequalities: c < h  ->  c below h's max, h above c's min
            if lo_of[c]:
                cmin = (d & -d).bit_length()  # smallest value in c
                for h in lo_of[c]:
                    dh = dom[h]
                    nd = dh & gt_mask[cmin]
                    if nd != dh:
                        if nd == 0:
                            return False
                        dom[h] = nd
                        stack.append(h)
            if hi_of[c]:
                cmax = d.bit_length()  # largest value in c
                for l in hi_of[c]:
                    dl = dom[l]
                    nd = dl & lt_mask[cmax]
                    if nd != dl:
                        if nd == 0:
                            return False
                        dom[l] = nd
                        stack.append(l)
            # c itself may have shrunk via a peer's singleton handled
            # above only for peers; re-check c against its own bounds:
            # (bounds for c are pushed when its neighbours are processed)
        return True

    # The initial queue must include every cell: givens propagate to
    # peers and inequality endpoints tighten each other. Inequality
    # bounds for a cell are only re-checked when a neighbour is
    # processed, so seed with all cells and let the queue drain.
    # At a branch node the parent is already at a fixpoint, so only
    # the branched cell seeds the queue: re-seeding every cell at
    # every node was the v1 hot spot on hard 8x8 puzzles.
    def search(dom, stack):
        if not propagate(dom, stack):
            return None
        # MRV: unassigned cell with fewest candidates
        best = -1
        best_count = n + 1
        for i in range(ncells):
            d = dom[i]
            if d & (d - 1):
                cnt = d.bit_count()
                if cnt < best_count:
                    best_count = cnt
                    best = i
                    if cnt == 2:
                        break
        if best == -1:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            nd = dom[:]
            nd[best] = bit
            r = search(nd, [best])
            if r is not None:
                return r
        return None

    solved = search(dom, list(range(ncells)))
    if solved is None:
        return None
    return [d.bit_length() for d in solved]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    in_files = []
    if os.path.isdir(in_dir):
        in_files = sorted(f for f in os.listdir(in_dir) if f.endswith(".in"))
    if in_files:
        name = in_files[0]
        with open(os.path.join(in_dir, name), "r") as fh:
            data = fh.read()
        out_path = os.path.join(out_dir, name[:-3] + ".out")
        write_out = True
    else:
        data = sys.stdin.read()
        out_path = None
        write_out = False

    nums = list(map(int, data.split()))
    pos = 0
    t = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        ineq = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineq.append((r1 * n + c1, r2 * n + c2))
        solved = solve_puzzle(n, givens, ineq)
        if solved is None:
            raise SystemExit("no solution for a puzzle")
        for r in range(n):
            out_lines.append(" ".join(str(solved[r * n + c]) for c in range(n)))
    text = "\n".join(out_lines) + "\n"
    if write_out:
        os.makedirs(out_dir, exist_ok=True)
        with open(out_path, "w") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
