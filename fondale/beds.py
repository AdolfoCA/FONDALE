"""The seabeds offered in the app, the same recipes as in web/app.js. a: how much, 0 to 1."""
BEDS = {
    "Harbour": lambda a: [("sediment", [-26, 8, .8, 2.2, 3]), ("scours", [8, 30, 10]), ("weed", [.1 + .3 * a, 25, -15, 1.6], [54, 37, 13]), ("rocks", [.2 + a, 5, 35, -14], [22, 20, 11]), ("mussels", [.1 + .3 * a, 6, -13, 2.2], [36, 33, 10]), ("specks", [.5, 6, -14])],
    "Mud": lambda a: [("sediment", [-32, 5, .4, .4 + 3 * a, 4]), ("specks", [.05 + .3 * a, 5, -20])],
    "Sand": lambda a: [("sediment", [-25, 8, .8, 1 + 4 * a, 3]), ("specks", [.1 + a, 6, -14])],
    "Ripples": lambda a: [("sediment", [-25, 8, .8, 2, 3]), ("ripples", [.2 + .4 * a, 3 + 5 * a, 25])],
    "Rocks": lambda a: [("sediment", [-26, 8, .8, 1.2, 3]), ("rocks", [.08 + 1.6 * a * a + .3 * a, 5, 42, -14])],
    "Seaweed": lambda a: [("sediment", [-27, 8, .7, 2, 3]), ("weed", [.05 + .45 * a, 30, -15, 1.7])],
    "Mussel bank": lambda a: [("sediment", [-29, 7, .6, 1.5, 3]), ("mussels", [.05 + .4 * a, 7, -13, 2.4])],
}
LEARNED = {"Quarry, learned": lambda a: [("sediment", [-27, 5, .5, .8, 3]), ("learned", [.5 + a, .6 + .8 * a, 3.5])]}   # needs the network painter.bin
SIZE = (76, 56)


def mission(bed, a=.4, seed=1, path=None, objects=(), **kw):
    from .worlds import lawnmower
    la = [dict(type=t[0], p=t[1], **({"at": t[2]} if len(t) > 2 else {})) for t in {**BEDS, **LEARNED}[bed](a)]
    return dict(size=list(SIZE), seed=seed, bed=bed, layers=la, objects=list(objects), path=[list(map(float, p)) for p in (lawnmower(14, 14, 46, 7, 5) if path is None else path)], depth=4.0, waves=.1, err=1, speed=.8, drift=[.27, .31], sonar="blueview900", **kw)
