"""Offline pixel edits scored by the exact vertical-run decoder used in-game."""

import numpy as np
from numba import njit


@njit(cache=True)
def starts_on_row(plane, y):
    if y < 0 or y >= plane.shape[0]:
        return 0
    count = 0
    width = plane.shape[1]
    x = 0
    while x < width:
        left = x
        color = plane[y, x]
        x += 1
        while x < width and plane[y, x] == color:
            x += 1
        if color == 0:
            continue
        continued = y > 0
        if continued:
            if (left > 0 and plane[y - 1, left - 1] == color) or (
                x < width and plane[y - 1, x] == color
            ):
                continued = False
            else:
                for k in range(left, x):
                    if plane[y - 1, k] != color:
                        continued = False
                        break
        count += not continued
    return count


@njit(cache=True)
def improve_runs(original, shipped, start, lock, distance, max_delta, reserve):
    grid = start.copy()
    h, w = grid.shape
    count = sum([starts_on_row(grid, y) for y in range(h)])
    n = np.sum(original > 0)
    tail = np.zeros(grid.shape, np.bool_)
    for y in range(h):
        for x in range(w):
            c = grid[y, x]
            if (
                c
                and max(distance[original[y, x], c], distance[shipped[y, x], c]) > 8.99
            ):
                tail[y, x] = True
    tail_count = np.sum(tail)
    key_offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
    for bound in (2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 8.99, max_delta):
        for sweep in range(4):
            changed = False
            for row in range(h):
                y = row if sweep % 2 == 0 else h - 1 - row
                before = starts_on_row(grid, y) + starts_on_row(grid, y + 1)
                for col in range(w):
                    x = col if sweep % 2 == 0 else w - 1 - col
                    old = grid[y, x]
                    if not old or lock[y, x]:
                        continue
                    winner, best_gain, best_error, best_end = old, 0, 1e9, x + 1
                    for end in range(x + 1, min(x + 5, w) + 1):
                        if grid[y, end - 1] != old or lock[y, end - 1]:
                            break
                        for dy, dx in key_offsets:
                            yy = y + dy
                            xx = end if dx == 1 else x + dx
                            if yy < 0 or yy >= h or xx < 0 or xx >= w:
                                continue
                            c = grid[yy, xx]
                            if c == 0 or c == old:
                                continue
                            err = 0.0
                            new_tail = 0
                            for k in range(x, end):
                                e = max(
                                    distance[original[y, k], c],
                                    distance[shipped[y, k], c],
                                )
                                err = max(err, e)
                                new_tail += int(e > 8.99) - int(tail[y, k])
                            if err > bound or (
                                new_tail > 0 and tail_count + new_tail > reserve * n
                            ):
                                continue
                            grid[y, x:end] = c
                            gain = (
                                before
                                - starts_on_row(grid, y)
                                - starts_on_row(grid, y + 1)
                            )
                            grid[y, x:end] = old
                            if gain > 0 and (
                                gain > best_gain
                                or (gain == best_gain and err < best_error)
                            ):
                                best_gain, best_error, winner, best_end = (
                                    gain,
                                    err,
                                    c,
                                    end,
                                )
                    if best_gain:
                        grid[y, x:best_end] = winner
                        for k in range(x, best_end):
                            now = (
                                max(
                                    distance[original[y, k], winner],
                                    distance[shipped[y, k], winner],
                                )
                                > 8.99
                            )
                            tail_count += int(now) - int(tail[y, k])
                            tail[y, k] = now
                        count -= best_gain
                        before -= best_gain
                        changed = True
                        if count <= 1200:
                            return grid
            if not changed:
                break
    return grid
