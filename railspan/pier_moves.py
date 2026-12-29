"""Screen individual pier moves against the same checks as the viewer."""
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
