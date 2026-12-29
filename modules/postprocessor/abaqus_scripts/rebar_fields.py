"""Instance-qualified field reads for the longitudinal T3D2 calculation."""

import math


def _data(value):
    if str(getattr(value, "precision", "")) == "DOUBLE_PRECISION":
        return value.dataDouble
    return value.data


def _s11_blocks(subset, position, elements):
    """Read the scoped field only. Do not assume one integration point per label."""
    import numpy as np

    groups = {}
    count = 0
    for block in subset.bulkDataBlocks:
        owner = block.instance.name
        labels = np.asarray(block.elementLabels)
        components = tuple(block.componentLabels)
        data = np.asarray(block.data)
        if (
            not owner
            or block.position != position
            or not components
            or components[0] != "S11"
            or labels.ndim != 1
            or labels.dtype.kind not in "iu"
            or data.shape != (len(labels), len(components))
            or data.dtype.kind != "f"
        ):
            raise ValueError("Unexpected longitudinal stress block")
        count += len(labels)
        for label, stress in zip(labels.tolist(), data[:, 0].tolist()):
            key = (owner, label)
            if key in elements:
                groups.setdefault(key, []).append(stress)
    if count != len(subset.values) or len(groups) != len(elements):
        raise ValueError("Incomplete longitudinal stress blocks")
    return groups


def longitudinal_stresses(subset, position, elements):
    """Keep original field order, signed S11 and the mean over integration points."""
    try:
        groups = _s11_blocks(subset, position, elements)
    except Exception:  # noqa: BLE001 - some ODBs only expose individual FieldValues.
        groups = {}
        for value in subset.values:
            key = (value.instance.name, value.elementLabel)
            if key not in elements:
                continue
            data = _data(value)
            try:
                stress = float(data[0])
            except (IndexError, TypeError):
                stress = float(data)
            groups.setdefault(key, []).append(stress)
    result = {}
    for key, points in groups.items():
        mean = sum(points) / len(points)
        if not math.isfinite(mean):
            raise ValueError("Non-finite longitudinal S11 for {}:{}".format(*key))
        result[key] = mean
    return result


def _vector_blocks(subset, owner, position, components, wanted):
    import numpy as np

    count = 0
    vectors = {}
    for block in subset.bulkDataBlocks:
        labels = np.asarray(block.nodeLabels)
        data = np.asarray(block.data)
        if (
            block.instance.name != owner
            or block.position != position
            or tuple(block.componentLabels) != components
            or labels.ndim != 1
            or labels.dtype.kind not in "iu"
            or data.dtype.kind != "f"
            or data.shape != (len(labels), 3)
        ):
            raise ValueError("Unexpected nodal block")
        count += len(labels)
        # A shared instance may include many more nodes than the longitudinal bars.
        keep = np.isin(labels, wanted)
        for label, xyz in zip(labels[keep].tolist(), data[keep].tolist()):
            vectors[(owner, label)] = tuple(xyz)
    if count != len(subset.values) or len(vectors) != len(wanted):
        raise ValueError("Incomplete nodal blocks")
    return vectors


def nodal_vectors(field, instances, position, variable, nodes):
    """An element set may return no NODAL values. Read by instance, then node ID."""
    by_instance = {}
    for owner, label in nodes:
        by_instance.setdefault(owner, []).append(label)
    components = tuple(variable + str(i) for i in (1, 2, 3))
    result = {}
    for owner, wanted in by_instance.items():
        subset = field.getSubset(
            region=instances[owner], position=position, readOnly=True
        )
        try:
            vectors = _vector_blocks(subset, owner, position, components, wanted)
        except Exception:  # noqa: BLE001 - partial nodal coverage is resolved per node.
            vectors = {}
            for value in subset.values:
                key = (owner, value.nodeLabel)
                if key in nodes and value.instance.name == owner:
                    vectors[key] = tuple(map(float, _data(value)))
        for key, vector in vectors.items():
            if len(vector) != 3 or not all(map(math.isfinite, vector)):
                raise ValueError("Invalid {} for node {}:{}".format(variable, *key))
        result.update(vectors)
    return result
