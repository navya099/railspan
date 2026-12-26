"""Export a 2D bridge arrangement in the generated model's XY coordinates."""

from io import StringIO

LAYERS = {
    "BRIDGE_AXIS": 3,
    "DECK_OUTLINE": 7,
    "SUPPORTS": 1,
    "OBSTACLES": 4,
}


def rectangle(lo, hi):
    return [(lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])]


def deck_outline(deck):
    mesh = deck.get("mesh")
    if not mesh:
        return rectangle(deck["min"], deck["max"])
    sections = [mesh[0][:4], *(segment[4:] for segment in mesh)]
    return [section[0][:2] for section in sections] + [
        section[2][:2] for section in reversed(sections)
    ]


def export_plan(model, ezdxf):
    doc = ezdxf.new("R2010", units=6)
    for name, color in LAYERS.items():
        doc.layers.new(name, dxfattribs={"color": color})
    plan = doc.modelspace()
    plan.add_lwpolyline([point[:2] for point in model["ground_line"]],
                        dxfattribs={"layer": "BRIDGE_AXIS"})
    deck = next(item for item in model["objects"] if item["group"] == "deck")
    plan.add_lwpolyline(deck_outline(deck), close=True, dxfattribs={"layer": "DECK_OUTLINE"})
    for support in model["support_plan"]:
        a, b = support["ends"]
        plan.add_line(a, b, dxfattribs={"layer": "SUPPORTS"})
        station = f'{support["station"]:.3f}'.rstrip("0").rstrip(".")
        plan.add_text(f'{support["label"]} STA {station}',
                      dxfattribs={"layer": "SUPPORTS", "insert": b, "height": 1.0})
    for item in model["objects"]:
        if item["role"] != "obstacle":
            continue
        plan.add_lwpolyline(rectangle(item["min"], item["max"]), close=True,
                            dxfattribs={"layer": "OBSTACLES"})
        name = " ".join(item["name"].splitlines())
        plan.add_text(name, dxfattribs={"layer": "OBSTACLES", "height": 1.0,
                                       "insert": (item["min"][0], item["max"][1])})
    return serialize(doc)


def serialize(doc):
    output = StringIO()
    doc.write(output)
    return output.getvalue().encode("utf-8")


def export_profile(profile, ezdxf):
    lines, labels = profile
    doc = ezdxf.new("R2010", units=6)
    colors = {"GROUND": 3, "DECK": 7, "GIRDER": 2, "SPECIAL": 6, "PIER": 1,
              "FOUNDATION": 1, "BEARING": 5, "STATIONS": 7, "OBSTACLES": 4}
    if any(layer == "VEHICLE" for layer, _, _ in lines):
        colors.update(ACCESSORY=30, VEHICLE=5, STRUCTURE=6)
    for name, color in colors.items():
        doc.layers.new(name, dxfattribs={"color": color})
    space = doc.modelspace()
    for layer, points, closed in lines:
        space.add_lwpolyline(points, close=closed, dxfattribs={"layer": layer})
    for layer, position, label in labels:
        space.add_text(label, dxfattribs={"layer": layer, "height": .6, "insert": position})
    return serialize(doc)
