"""Transverse section looking toward increasing chainage."""

import math


def cut_cell(vertices):
    """Intersect a binary-indexed hexahedron with the local x=0 plane."""
    hits = set()
    for i, (x, y, z) in enumerate(vertices):
        if abs(x) < 1e-8:
            hits.add((y, z))
            continue
        for bit in (1, 2, 4):
            if i & bit:
                continue
            u, v, w = vertices[i | bit]
            if x * u < 0 and abs(u) >= 1e-8:
                t = x / (x - u)
                hits.add((y + t * (v - y), z + t * (w - z)))
    if len(hits) < 3:
        return ()
    cy, cz = (sum(values) / len(hits) for values in zip(*hits))
    return tuple(sorted(hits, key=lambda p: math.atan2(p[1] - cz, p[0] - cy)))


def build_section(objects, alignment, terrain, station, half, track_centers, tower_ids, *, preview=False):
    origin = alignment.point([station, 0, 0])
    left = alignment.point([station, 1, 0])
    nx, ny = left[0] - origin[0], left[1] - origin[1]

    def local(point):
        dx, dy = point[0] - origin[0], point[1] - origin[1]
        return dx * ny - dy * nx, -dx * nx - dy * ny, point[2]

    ground = terrain.at(station)
    extent = half + 3
    lines = {("GROUND", ((-extent, ground), (extent, ground)), False): []}
    labels = []
    for item in objects:
        lo, hi = item["min"], item["max"]
        layer = item["group"].upper()
        if item["role"] == "obstacle":
            points = cut_cell([local((x, y, z)) for x in (lo[0], hi[0])
                               for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            if points and min(p[0] for p in points) <= extent and max(p[0] for p in points) >= -extent:
                lines.setdefault(("OBSTACLES", points, True), []).append(item["id"])
                labels.append(("OBSTACLES", (min(points)[0], hi[2]), " ".join(item["name"].splitlines())))
            continue
        if not lo[0] - 1e-8 <= station <= hi[0] + 1e-8:
            continue
        if "axis" in item:
            for _, _, vertices in alignment.cells(item, None, follow_profile=True):
                points = cut_cell([local(p) for p in vertices])
                if points:
                    lines.setdefault((layer, points, True), []).append(item["id"])
            continue
        follows = layer not in ("FOUNDATION", "PIER", "BEARING") and item["id"] not in tower_ids
        center = track_centers.get(item["id"])
        if center is not None:
            layer = "VEHICLE" if item["name"].endswith("차량한계") else "STRUCTURE"
        points = tuple(local(alignment.point([station, y, z], center, follow_profile=follows))[1:]
                       for y, z in ((hi[1], lo[2]), (lo[1], lo[2]), (lo[1], hi[2]), (hi[1], hi[2])))
        lines.setdefault((layer, points, True), []).append(item["id"])

    top = max(z for _, points, _ in lines for _, z in points)
    labels.append(("STATIONS", (-extent, top + 1),
                   f"STA {station:.3f}  EL {alignment.elevation_at(station):.3f} m"))
    if not preview:
        return lines, labels

    # Limit the locator to the bridge vicinity even for wide or deep obstacles.
    members = [(x, z) for layer, points, _ in lines if layer != "OBSTACLES" for x, z in points]
    width = max(abs(x) for x, _ in members)
    low = min(z for _, z in members) - .5
    high = max(z for _, z in members) + .5
    corners = [[origin[0] + offset * nx, origin[1] + offset * ny, z]
               for offset, z in ((width, low), (-width, low), (-width, high), (width, high))]
    return {"lines": list(lines), "object_ids": list(lines.values()), "labels": labels,
            "plane": {"station": station, "corners": corners}}
