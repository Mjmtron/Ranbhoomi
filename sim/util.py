"""Math helpers, grid line-of-sight and A* path-finding."""
import heapq
import math


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def wrap_angle(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


def grid_los(blocked, x0, y0, x1, y1):
    """Sampled line of sight; `blocked(ix, iy)` returns True for opaque cells."""
    dx, dy = x1 - x0, y1 - y0
    n = int(math.hypot(dx, dy) * 4) + 1
    sx, sy = dx / n, dy / n
    x, y = x0, y0
    for _ in range(n - 1):
        x += sx
        y += sy
        if blocked(int(x), int(y)):
            return False
    return True


def count_walls(solid, x0, y0, x1, y1):
    """Number of distinct blocked cells crossed (used for sound occlusion)."""
    dx, dy = x1 - x0, y1 - y0
    n = int(math.hypot(dx, dy) * 3) + 1
    sx, sy = dx / n, dy / n
    x, y = x0, y0
    last = None
    cnt = 0
    for _ in range(n):
        x += sx
        y += sy
        c = (int(x), int(y))
        if c != last and solid(c[0], c[1]):
            cnt += 1
        last = c
    return cnt


_DIRS = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414))


def astar(passable, start, goal, max_nodes=2500):
    """8-way A*. Returns list of cell-centre waypoints (without start) or None."""
    if start == goal:
        return []
    if not passable(goal[0], goal[1]):
        return None
    gx, gy = goal
    openh = [(0.0, 0, start)]
    g = {start: 0.0}
    came = {}
    closed = set()
    cnt = 0
    tie = 0
    while openh and cnt < max_nodes:
        _, _, cur = heapq.heappop(openh)
        if cur in closed:
            continue
        closed.add(cur)
        cnt += 1
        if cur == goal:
            path = []
            while cur != start:
                path.append((cur[0] + 0.5, cur[1] + 0.5))
                cur = came[cur]
            path.reverse()
            return path
        cx, cy = cur
        gc = g[cur]
        for dx, dy, c in _DIRS:
            nx, ny = cx + dx, cy + dy
            if not passable(nx, ny):
                continue
            if dx and dy and not (passable(cx + dx, cy) and passable(cx, cy + dy)):
                continue
            ng = gc + c
            nk = (nx, ny)
            if ng < g.get(nk, 1e9):
                g[nk] = ng
                came[nk] = cur
                ax, ay = abs(nx - gx), abs(ny - gy)
                h = max(ax, ay) + 0.414 * min(ax, ay)
                tie += 1
                heapq.heappush(openh, (ng + h, tie, nk))
    return None
