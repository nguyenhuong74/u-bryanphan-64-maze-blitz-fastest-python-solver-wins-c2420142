#!/usr/bin/env python3
"""64-Maze Blitz: fast exact shortest-path solver for batches of grid mazes.

Reads one test batch from /input/<id>.in (the only file in /input) and
writes one answer per maze to /output/<id>.out. When /input holds no test
file, it reads the batch from standard input and prints the answers, so
the listing's sample check (`python3 main.py < sample.txt`) works too.

Algorithm
---------
Breadth-first search over a flat grid padded with one ring of walls, so
the four neighbours of any cell are always valid indexes (u-1, u+1, u-W,
u+W) and no bounds check is needed inside the search. Walls are
pre-marked in a `vis` bytearray built with a C-speed bytes.translate, so
the inner loop only ever reads that one array.

Two searches, picked per maze by wall density:
* open mazes (few walls): bidirectional BFS, expanding the smaller
  frontier one layer at a time. The far side's distances live in a single
  signed int list (positive from S, negative from E); every meeting of
  the frontiers yields a candidate length, and the search stops once
  depth_S + depth_E >= best, which provably equals the shortest path.
* dense / corridor mazes (many walls): plain BFS from S, because the
  frontiers there stay about one cell wide and a second search only adds
  work per cell. The same plain search runs when S and E sit near
  opposite ends of an open maze (Manhattan distance over 3/4 of the
  grid's largest), where both search discs would cover most of the grid.

Both searches are layer-by-layer with plain lists as queues and the four
neighbours unrolled, keeping the per-cell work to a couple of bytearray
reads and comparisons. No per-cell tuples, dicts or sets.
"""

import os
import sys

WALL = 35    # '#'
START = 83   # 'S'
EXIT = 69    # 'E'

VIS_S = 1    # visited from the start side
VIS_E = 2    # visited from the exit side (also marks the E cell itself)
VIS_WALL = 3

# bytes.translate table: '#' -> 3 (wall), everything else -> 0 (open).
_TRANS = bytes(VIS_WALL if i == WALL else 0 for i in range(256))

# A maze counts as wall-dense (corridor-like) when more than 45% of its
# cells are walls; those run the plain search, the rest the bidirectional
# one. 45% sits between dense random walls near the percolation point
# (~41% walls, still open enough to benefit) and perfect mazes (~50%).
_DENSE_NUM = 9    # walls * 20 > cells * 9  <=>  walls/cells > 0.45
_DENSE_DEN = 20

_INF = 1 << 30


def _bfs_plain(vis, s, w):
    """Shortest S->E distance, or -1. `vis` is a bytearray with walls
    pre-marked VIS_WALL and the E cell pre-marked VIS_E; `w` is the padded
    row width. Expands layer by layer from S until E is stepped on."""
    cur = [s]
    vis[s] = VIS_S
    d = 0
    while cur:
        d += 1
        nxt = []
        ap = nxt.append
        for u in cur:
            v = u - 1
            c = vis[v]
            if c == 0:
                vis[v] = VIS_S
                ap(v)
            elif c == VIS_E:
                return d
            v = u + 1
            c = vis[v]
            if c == 0:
                vis[v] = VIS_S
                ap(v)
            elif c == VIS_E:
                return d
            v = u - w
            c = vis[v]
            if c == 0:
                vis[v] = VIS_S
                ap(v)
            elif c == VIS_E:
                return d
            v = u + w
            c = vis[v]
            if c == 0:
                vis[v] = VIS_S
                ap(v)
            elif c == VIS_E:
                return d
        cur = nxt
    return -1


def _bfs_bidir(vis, dist, s, e, w):
    """Shortest S->E distance, or -1, by bidirectional BFS.

    `vis` marks walls (VIS_WALL); `dist` holds signed depths, positive
    from S and negative from E, 0 for both starts and for unvisited cells
    (their `vis` is 0, so `dist` is never read for them). Each round
    expands one layer of the smaller frontier. A step onto a cell the far
    side reached gives a candidate path length; the best candidate so far
    is kept, and the search ends as soon as depth_S + depth_E >= best:
    any undiscovered path would have to cross both frontiers, so it could
    not be shorter than that sum, and every shortest path is detected at
    the moment its middle cell is reached by the second side (breadth
    first order discovers each cell at its true distance, so the recorded
    candidate for that cell is exactly the path length).
    """
    vis[s] = VIS_S
    vis[e] = VIS_E
    dist[s] = 0
    dist[e] = 0
    fs = [s]
    fe = [e]
    ds = 0
    de = 0
    best = _INF
    while fs and fe:
        if len(fs) <= len(fe):
            ds += 1
            nd = ds
            nxt = []
            ap = nxt.append
            for u in fs:
                v = u - 1
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_S
                    dist[v] = nd
                    ap(v)
                elif c == VIS_E:
                    cand = nd - dist[v]
                    if cand < best:
                        best = cand
                v = u + 1
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_S
                    dist[v] = nd
                    ap(v)
                elif c == VIS_E:
                    cand = nd - dist[v]
                    if cand < best:
                        best = cand
                v = u - w
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_S
                    dist[v] = nd
                    ap(v)
                elif c == VIS_E:
                    cand = nd - dist[v]
                    if cand < best:
                        best = cand
                v = u + w
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_S
                    dist[v] = nd
                    ap(v)
                elif c == VIS_E:
                    cand = nd - dist[v]
                    if cand < best:
                        best = cand
            fs = nxt
            if best <= ds + de:
                return best
        else:
            de += 1
            nd = de
            nxt = []
            ap = nxt.append
            for u in fe:
                v = u - 1
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_E
                    dist[v] = -nd
                    ap(v)
                elif c == VIS_S:
                    cand = nd + dist[v]
                    if cand < best:
                        best = cand
                v = u + 1
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_E
                    dist[v] = -nd
                    ap(v)
                elif c == VIS_S:
                    cand = nd + dist[v]
                    if cand < best:
                        best = cand
                v = u - w
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_E
                    dist[v] = -nd
                    ap(v)
                elif c == VIS_S:
                    cand = nd + dist[v]
                    if cand < best:
                        best = cand
                v = u + w
                c = vis[v]
                if c == 0:
                    vis[v] = VIS_E
                    dist[v] = -nd
                    ap(v)
                elif c == VIS_S:
                    cand = nd + dist[v]
                    if cand < best:
                        best = cand
            fe = nxt
            if best <= ds + de:
                return best
    return -1 if best == _INF else best


def _solve_maze(rows, r, c):
    """Shortest S->E distance for one maze given as R row byte-strings."""
    w = c + 2
    wall = b'#' * w
    grid = b''.join([wall] + [b'#' + row + b'#' for row in rows] + [wall])
    vis = bytearray(grid.translate(_TRANS))
    s = grid.find(b'S')
    e = grid.find(b'E')
    # Walls inside the maze (the padded ring excluded) decide the search.
    walls = grid.count(WALL) - 2 * (w + r)
    if walls * _DENSE_DEN > r * c * _DENSE_NUM:
        vis[e] = VIS_E
        return _bfs_plain(vis, s, w)
    # In an open maze the two search discs only stay small while S and E
    # are not near opposite ends of the grid; past ~3/4 of the largest
    # possible Manhattan distance both discs cover most of the grid, so
    # the plain search (which visits each cell once) wins instead.
    sr, sc = divmod(s, w)
    er, ec = divmod(e, w)
    if (abs(sr - er) + abs(sc - ec)) * 4 > 3 * (r + c - 2):
        vis[e] = VIS_E
        return _bfs_plain(vis, s, w)
    dist = [0] * ((r + 2) * w)
    return _bfs_bidir(vis, dist, s, e, w)


def _solve_all(data):
    """Solve a whole batch; `data` is the raw input bytes. Returns the
    output bytes: one answer line per maze, in input order."""
    lines = data.split(b'\n')
    t = int(lines[0])
    idx = 1
    out = []
    ap = out.append
    for _ in range(t):
        line = lines[idx]
        sp = line.index(b' ')
        r = int(line[:sp])
        c = int(line[sp + 1:])
        idx += 1
        ap(str(_solve_maze(lines[idx:idx + r], r, c)))
        idx += r
    return ('\n'.join(out) + '\n').encode()


def main():
    in_path = None
    out_path = None
    try:
        names = os.listdir('/input')
    except OSError:
        names = []
    for name in names:
        if name.endswith('.in'):
            in_path = os.path.join('/input', name)
            out_path = os.path.join('/output', name[:-3] + '.out')
            break
    if in_path is not None:
        with open(in_path, 'rb') as f:
            data = f.read()
        result = _solve_all(data)
        os.makedirs('/output', exist_ok=True)
        with open(out_path, 'wb') as f:
            f.write(result)
    else:
        # No test file mounted: batch on stdin, answers on stdout (the
        # listing's sample check runs this way).
        data = sys.stdin.buffer.read()
        if data.strip():
            sys.stdout.buffer.write(_solve_all(data))


if __name__ == '__main__':
    main()
