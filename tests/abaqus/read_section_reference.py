"""Independent check of horizontal cuts in unrotated C3D8R results.

Run with Abaqus Python and an existing solid_section request. This reference
uses the geometry and one raw stress tensor per cell, never a CAE view cut.
Integrate each crossed bilinear face, rejecting ambiguous intersections.
"""

import json
import math
import os
import sys
from pathlib import Path

# C3D8R faces in perimeter order. Each bilinear face has linear edges.
FACES = ((0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5),
         (2, 3, 7, 6), (3, 0, 4, 7))


def _arc(points, start, end, panels):
    # At fixed u, height varies linearly with v. Solve z(u,v)=0
    # analytically, then integrate over u. Exchange u and v if needed.
    if abs(end[0] - start[0]) < abs(end[1] - start[1]):
        points = points[0], points[3], points[2], points[1]
        start, end = start[::-1], end[::-1]
    a, b, c, d = points
    bottom = tuple(hi - lo for lo, hi in zip(a, b))
    top = tuple(hi - lo for lo, hi in zip(d, c))
    h = (end[0] - start[0]) / panels
    # Four-point Gauss quadrature of Green's theorem along each arc.
    area = mx = my = 0.0
    for panel in range(panels):
        for delta, weight in ((0.0694318442029737, 0.1739274225687269),
                              (0.330009478207572, 0.3260725774312731),
                              (0.669990521792428, 0.3260725774312731),
                              (0.930568155797026, 0.1739274225687269)):
            u = start[0] + h * (panel + delta)
            x, y, z = (v + u * slope for v, slope in zip(a, bottom))
            sx, sy, sz = (v + u * slope - lo for v, slope, lo in zip(d, top, (x, y, z)))
            if not sz or not 0 < -z / sz < 1:
                raise ValueError("Ambiguous bilinear face")
            v = -z / sz
            dv = -(bottom[2] + v * (top[2] - bottom[2])) / sz
            x += v * sx
            y += v * sy
            dx = (bottom[0] + v * (top[0] - bottom[0]) + dv * sx) * weight * h
            dy = (bottom[1] + v * (top[1] - bottom[1]) + dv * sy) * weight * h
            area += x * dy
            mx += x * x * dy / 2
            my -= y * y * dx / 2
    return area, mx, my


def _contour(cell):
    uv = ((0, 0), (1, 0), (1, 1), (0, 1))
    links = {}
    for face in FACES:
        hits = []
        for k, j in enumerate(face):
            i = face[k - 1]
            h, t = cell[i][2], cell[j][2]
            if h * t < 0:
                coord = tuple(a + (b - a) * h / (h - t) for a, b in zip(uv[k - 1], uv[k]))
                hits.append((tuple(sorted((i, j))), coord))
        if not hits:
            continue
        if len(hits) != 2:
            raise ValueError("Ambiguous face crossing")
        for (edge, start), (other, end) in (hits, hits[::-1]):
            links.setdefault(edge, []).append((other, face, start, end))
    if len(links) < 3 or any(len(v) != 2 for v in links.values()):
        raise ValueError("Not a closed contour")
    first = current = next(iter(links))
    last = None
    while current in links:
        choices = links.pop(current)
        target, face, start, end = next(v for v in choices if v[0] != last)
        yield tuple(cell[i] for i in face), start, end
        last, current = current, target
    if links or current != first:
        raise ValueError("Disconnected cell section")


def cross_section(nodes, z):
    if not min(p[2] for p in nodes) <= z <= max(p[2] for p in nodes):
        return None
    if any(p[2] == z for p in nodes):
        raise ValueError("Choose a cut away from mesh nodes")
    x0, y0, _ = nodes[0]
    arcs = list(_contour([(x - x0, y - y0, level - z) for x, y, level in nodes]))
    previous = None
    for panels in (1, 2, 4, 8, 16, 32, 64):
        area, mx, my = (math.fsum(col) for col in zip(*(_arc(*arc, panels) for arc in arcs)))
        if not area:
            raise ValueError("Degenerate section polygon")
        result = abs(area), mx / area + x0, my / area + y0
        if previous and all(math.isclose(a, b, abs_tol=1e-9, rel_tol=1e-11)
                            for a, b in zip(result, previous)):
            return result
        previous = result
    raise ValueError("Section quadrature did not converge")


def section_terms(geometry, traction, z, point):
    area, x, y = geometry
    fx, fy, fz = (area * v for v in traction)
    dx, dy, dz = x - point[0], y - point[1], z - point[2]
    return fx, fy, fz, dy * fz - dz * fy, dz * fx - dx * fz, dx * fy - dy * fx


def integrate(odb, request):
    region = request["region"]
    section = request["section"]
    if (request["method"] != "solid_section" or region["scope"] != "assembly"
            or region["kind"] != "element_set" or section["normal"] != [0, 0, 1]
            or section["momentReference"] != "point"):
        raise ValueError("Expected an assembly solid set, +Z normal and fixed reference")
    group = odb.rootAssembly.elementSets[region["name"]]
    levels = [section["origin"][2] + h for h in section["offsets"]]
    point = section["momentPoint"]
    cuts = [{} for _ in levels]
    if len(group.instanceNames) != len(group.elements):
        raise ValueError("Unexpected assembly membership")
    for name, elements in zip(group.instanceNames, group.elements):
        nodes = {n.label: tuple(map(float, n.coordinates)) for n in odb.rootAssembly.instances[name].nodes}
        for element in elements:
            if element.type != "C3D8R" or len(element.connectivity) != 8:
                raise ValueError("Only one-point C3D8R cells are applicable")
            cell = [nodes[label] for label in element.connectivity]
            for z, cut in zip(levels, cuts):
                try:
                    geometry = cross_section(cell, z)
                except ValueError as error:
                    raise ValueError(str((name, element.label, z, cell))) from error
                if geometry is not None:
                    key = (name, element.label)
                    if key in cut:
                        raise ValueError("Repeated element")
                    cut[key] = geometry
    if not all(cuts):
        raise ValueError("Empty section")
    included = set().union(*cuts)
    rows = []
    for row in request["frames"]:
        frame = odb.steps[row["step"]].frames[row["index"]]
        tensor = frame.fieldOutputs["S"]
        if tensor.isComplex:
            raise ValueError("Complex stresses not supported")
        columns = [list(tensor.componentLabels).index(comp) for comp in ("S13", "S23", "S33")]
        traction = {}
        # Iterate the source field independently of CAE's selection and averaging.
        for value in tensor.values:
            key = (value.instance.name, value.elementLabel)
            if key not in included:
                continue
            if (key in traction or str(value.position) != "INTEGRATION_POINT" or value.integrationPoint != 1
                    or value.localCoordSystem is not None):
                raise ValueError("Expected one global integration point per solid")
            raw = value.data
            traction[key] = tuple(float(raw[i]) for i in columns)
        if set(traction) != included:
            raise ValueError("Missing stress")
        for i, (z, cut) in enumerate(zip(levels, cuts)):
            terms = [section_terms(g, traction[k], z, point) for k, g in cut.items()]
            totals = [math.fsum(s) for s in zip(*terms)]
            absolute = [math.fsum(map(abs, s)) for s in zip(*terms)]
            rows.append(dict(row, cut_index=i, z=z, area=math.fsum(g[0] for g in cut.values()),
                             elements=len(cut), instances=len({k[0] for k in cut}),
                             totals=totals, absolute=absolute))
    return rows


def main(request_file, destination):
    from odbAccess import openOdb

    request = json.loads(Path(request_file).read_text("utf-8-sig"))
    source = Path(request["path"]).resolve(strict=True)
    output = Path(destination).resolve()
    if output.exists() or output.suffix != ".json" or output.drive.upper().endswith("C:") or source.drive.upper().endswith("C:"):
        raise ValueError("Expected a new JSON output and non-system-drive ODB")
    if any(Path(os.environ[k]).resolve() != output.parent for k in ("TMP", "TEMP", "TMPDIR", "ABQ_TMPDIR")):
        raise ValueError("Isolate temporary files in the output directory")
    odb = openOdb(str(source), readOnly=True)
    try:
        rows = integrate(odb, request)
    finally:
        odb.close()
    with output.open("x", encoding="utf-8") as stream:
        json.dump(rows, stream, indent=2, allow_nan=False)


if __name__ == "__main__":
    main(*sys.argv[1:])
