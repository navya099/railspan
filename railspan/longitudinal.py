"""Develop bridge members along chainage before applying site placement."""

import math


def crossings(axis, lo, hi):
    """Clip successive plan chords to an obstacle and merge contiguous runs."""
    runs = []
    for (s, a), (t, b) in zip(axis, axis[1:]):
        left, right = s, t
        for i in (0, 1):
            delta = b[i] - a[i]
            if not delta:
                if not lo[i] <= a[i] <= hi[i]:
                    right = left
                    break
                continue
            u, v = sorted((bound[i] - a[i]) / delta for bound in (lo, hi))
            if u > 0:
                left = max(left, s + u * (t - s))
            if v < 1:
                right = min(right, s + v * (t - s))
        if left < right:
            if runs and runs[-1][1] == left:
                runs[-1][1] = right
            else:
                runs.append([left, right])
    return runs


def build_profile(objects, alignment, terrain, supports, tower_ids):
    stations = [support["station"] for support in supports]
    start, end = stations[0], stations[-1]
    count = math.ceil(end - start)
    samples = sorted(set(stations).union(
        (start + i * (end - start) / count for i in range(1, count)),
        (s for s in (*alignment.plan_breaks, *alignment.profile.breakpoints, *terrain.stations)
         if start < s < end)))
    axis = [(s, alignment.point([s, 0, 0], follow_profile=False)) for s in samples]
    lines = {("GROUND", tuple((s, terrain.at(s)) for s in samples), False): None}
    labels = [("STATIONS", (s, alignment.elevation_at(s) + 1),
               f'{support["label"]} STA {s:.3f} EL {alignment.elevation_at(s):.3f}')
              for s, support in zip(stations, supports)]

    for item in objects:
        group = item["group"]
        lo, hi = item["min"], item["max"]
        if item["role"] == "obstacle":
            for a, b in crossings(axis, lo, hi):
                points = ((a, lo[2]), (b, lo[2]), (b, hi[2]), (a, hi[2]))
                lines["OBSTACLES", points, True] = None
                labels.append(("OBSTACLES", (a, hi[2]), " ".join(item["name"].splitlines())))
        elif group in ("deck", "girder", "special", "foundation", "pier", "bearing"):
            follows = group in ("deck", "girder", "special") and item["id"] not in tower_ids

            def project(s, z):
                return s, z + (alignment.elevation_at(s) - alignment.deck if follows else 0)

            if "axis" in item:
                points = tuple(project(s, z) for s, _, z in item["axis"])
                lines[group.upper(), points, False] = None
            else:
                cuts = [lo[0], hi[0]]
                if follows:
                    cuts[1:1] = [s for s in samples if lo[0] < s < hi[0]]
                points = tuple(project(s, lo[2]) for s in cuts) + tuple(
                    project(s, hi[2]) for s in reversed(cuts))
                lines[group.upper(), points, True] = None
    return lines, labels
