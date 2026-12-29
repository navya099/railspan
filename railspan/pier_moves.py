"""Screen individual pier moves against the same checks as the viewer."""
from heapq import nsmallest

from .engine import generate, number


def conflicts(model):
    # Use occurrence within a named group since arch tessellation can change IDs.
    keys, counts = {}, {}
    for item in model["objects"]:
        key = (item["role"], item["group"], item["name"])
        counts[key] = counts.get(key, 0) + 1
        keys[item["id"]] = (*key, counts[key])
    return {(keys[h["part"]], keys[h["target"]]): h["distance"] for h in model["findings"]}


def suggest(data):
    if not isinstance(data, dict):
        raise ValueError("교각 이동 조건을 확인하세요.")
    minimum = number(data.get("minimum"), 5, 500)
    maximum = number(data.get("maximum"), minimum, 500)
    step = number(data.get("step"), .1, 100)
    limit = number(data.get("limit"), step, 100)
    if limit / step > 50 + 1e-8:
        raise ValueError("한 방향당 50단계 이하가 되도록 이동 간격을 늘리세요.")
    project = data.get("project")
    original = generate(project)
    stations = original["stations"]
    if data.get("layout") is True:
        return layouts(project, original, minimum, maximum, step, limit)
    i = data.get("pier")
    if type(i) is not int or not 0 < i < len(stations)-1:
        raise ValueError("이동할 중간 교각을 선택하세요.")

    def affected(model):
        return any(model["objects"][hit["part"]-1].get("support_index") == i
                   and hit["category"] != "gauge" for hit in model["findings"])

    if not affected(original):
        raise ValueError("선택한 교각에 외부 지장물 간섭이 없습니다.")
    baseline = conflicts(original)
    options = []
    for sign in (-1, 1):
        for n in range(1, int(limit / step + 1e-8) + 1):
            candidate = stations.copy()
            candidate[i] += sign * n * step
            spans = [b-a for a, b in zip(candidate, candidate[1:])]
            if not all(minimum-1e-8 <= span <= maximum+1e-8 for span in spans):
                continue
            try:
                model = generate(dict(project, spans=[], support_stations=candidate))
            except ValueError:
                continue
            if affected(model):
                continue
            remaining = conflicts(model)
            if any(pair not in baseline or gap < baseline[pair] for pair, gap in remaining.items()):
                continue
            options.append({"station": candidate[i], "move": sign * n * step,
                            "adjacent": spans[i-1:i+1], "remaining": len(remaining)})
            break
    return sorted(options, key=lambda opt: (opt["remaining"], abs(opt["move"])))


def layouts(project, original, minimum, maximum, step, limit):
    """Keep several paths per station, then recheck shortlisted complete models."""
    stations = original["stations"]
    if len(stations) < 3:
        raise ValueError("중간 교각이 없는 단경간 교량입니다.")
    mean = (stations[-1] - stations[0]) / (len(stations) - 1)
    if not minimum - 1e-8 <= mean <= maximum + 1e-8:
        return []
    count = int(limit / step + 1e-8)
    grid = [[s + n * step for n in range(-count, count+1)
             if stations[0] < s + n * step < stations[-1]] for s in stations[1:-1]]
    probes = sorted({s for row in grid for s in row})
    hits = generate(project, support_probes=probes)
    hits[stations[-1]] = 0
    grid.append([stations[-1]])

    def shortlist(rank):
        paths = {stations[0]: [(0, 0, 0, (stations[0],))]}
        for origin, row in zip(stations[1:], grid):
            following = {}
            for s in row:
                if s not in hits:
                    continue
                candidates = (
                    (total + hits[s], variance + (s-prev-mean)**2,
                     shift + abs(s-origin), path + (s,))
                    for prev, states in paths.items()
                    if minimum-1e-8 <= s-prev <= maximum+1e-8
                    for total, variance, shift, path in states)
                best = nsmallest(6, candidates, key=rank)
                if best:
                    following[s] = best
            paths = following
        return paths.get(stations[-1], [])

    # Include low-displacement solutions even when balancing would move many piers.
    pool = shortlist(lambda p: p[:3]) + shortlist(lambda p: (p[0], p[2], p[1]))
    baseline = conflicts(original)
    old_spans = [b-a for a, b in zip(stations, stations[1:])]
    old_cost = sum((span-mean)**2 for span in old_spans)
    valid = all(minimum-1e-8 <= span <= maximum+1e-8 for span in old_spans)
    options = []
    for _, cost, shift, path in dict.fromkeys(pool):
        if not shift:
            continue
        try:
            model = generate(dict(project, spans=[], support_stations=list(path)))
        except ValueError:
            continue
        remaining = conflicts(model)
        if any(pair not in baseline or gap < baseline[pair] for pair, gap in remaining.items()):
            continue
        if valid and len(remaining) == len(baseline) and cost >= old_cost - 1e-8:
            continue
        options.append({"stations": path, "remaining": len(remaining), "movement": shift,
                        "spread": (cost / len(old_spans))**.5,
                        "spans": [b-a for a, b in zip(path, path[1:])]})
    options.sort(key=lambda o: (o["remaining"], round(o["spread"], 8), o["movement"]))
    if len(options) > 3:
        nearest = min(options, key=lambda o: (o["remaining"], o["movement"]))
        if nearest not in options[:3]:
            return options[:2] + [nearest]
    return options[:3]
