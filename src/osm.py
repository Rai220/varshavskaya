"""Geometric notes from OpenStreetMap contributors, ODbL. Local site coordinates."""

import xml.etree.ElementTree as ET
from math import *

x = ET.parse("assets/measurements/site.osm")
nodes = {
    n.get("id"): ((float(n.get("lon")) - 37.6286) * 62940, (float(n.get("lat")) - 55.6525) * 111325)
    for n in x.iter("node")
}


def line(el):
    return [nodes[n.get("ref")] for n in el.findall("nd")]


def tags(el):
    return {t.get("k"): t.get("v") for t in el.findall("tag")}


ways = {n.get("id"): line(n) for n in x.iter("way")}
rels = {
    n.get("id"): [
        ways[t.get("ref")]
        for t in n.findall("member")
        if t.get("role") == "outer" and t.get("ref") in ways
    ]
    for n in x.iter("relation")
}


def show(l):
    return " ".join("%.2f,%.2f" % p for p in l)


if __name__ == "__main__":
    for n in x.iter("relation"):
        id = n.get("id")
        r = rels[id]
        if not r or not set(tags(n)) & {"building", "building:part"}:
            continue
        p = sum(r, [])
        if min(max(abs(a) for a in v) for v in p) < 145:
            print(
                id,
                tags(n).get("building:levels"),
                tags(n).get("addr:housenumber"),
                "//".join(map(show, r))[:295],
            )
    print(show(ways["1252762252"]))
midx = (-25.88 - 11.77) / 2
midy = (-19.56 - 9.60) / 2
a = atan2(-19.56 + 9.60, -25.88 + 11.77)
a = radians(213.79)


def site(p):
    x, y = p[0] - midx, p[1] - midy
    return cos(a) * x + sin(a) * y, -sin(a) * x + cos(a) * y


def coord(r):
    return list(map(site, r))


if __name__ == "__main__":
    for el in x.iter("node"):
        t = tags(el)
        p = site(nodes[el.get("id")])
        if t.get("name") and max(map(abs, p)) < 90:
            print(t.get("name"), show([p]))
    for n in [
        "14207695",
        "14207694",
        "14207697",
        "14207698",
        "14208893",
        "14207174",
        "17683094",
        "17683095",
    ]:
        print(n, "//".join(show(coord(r)) for r in rels[n])[:400])
    print(show(coord(ways["1252762252"])))
    for w in x.iter("way"):
        if tags(w).get("highway") and min([max(map(abs, p)) for p in coord(line(w))] or [100]) < 50:
            print(w.get("id"), tags(w).get("highway"), show(coord(line(w)))[:180])
