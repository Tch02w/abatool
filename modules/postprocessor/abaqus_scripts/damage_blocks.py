"""Read scalar concrete damage at integration points without mixing data sources.

No dependency on a CAE session. The region-filtered field defines the point
count. Original blocks can bypass region materialization only if all their
points belong to the requested concrete instances, elements and position.
"""

import math


def _blocks(field, expected, position, region_labels):
    import numpy as np

    if region_labels is not None and len(field.values) != expected:
        raise ValueError("Original damage field includes other regions")
    count = 0
    for block in field.bulkDataBlocks:
        owner = block.instance.name
        if region_labels is not None and (block.position != position or owner not in region_labels):
            raise ValueError("Wrong damage block location")
        # Match Python's float(FieldValue.data) at exact threshold boundaries.
        data = np.asarray(block.data, dtype=np.float64).reshape(-1)
        labels = np.asarray(block.elementLabels)
        if labels.shape != data.shape or not np.isfinite(data).all():
            raise ValueError("Invalid damage block")
        if region_labels is not None and not np.isin(labels, region_labels[owner]).all():
            raise ValueError("Damage block contains elements outside concrete")
        count += len(data)
        if len(data):
            yield owner, labels, data
    if count != expected:
        raise ValueError("Incomplete damage blocks")


def _scalar(value):
    raw = value.dataDouble if str(getattr(value, "precision", "")) == "DOUBLE_PRECISION" else value.data
    try:
        damage = float(raw)
    except (TypeError, ValueError):
        damage = float(raw[0])
    if not math.isfinite(damage):
        raise ValueError("Non-finite damage at concrete integration point")
    return damage


def _read(field, source, region_labels, position, threshold):
    values = field.values
    expected = len(values)
    if not expected:
        raise ValueError("No concrete DAMAGET integration points for angular coverage")

    # A failed stream must be discarded in its entirety. Recreate the
    # accumulator even when the error came from the last block's count.
    candidates = [(field, None)]
    if source is not None and source is not field and region_labels:
        candidates.insert(0, (source, region_labels))
    for candidate, labels_by_instance in candidates:
        try:
            blocks = _blocks(candidate, expected, position, labels_by_instance)
            if threshold is None:
                return max(float(data.max()) for _, _, data in blocks)
            import numpy as np

            matched = set()
            for owner, labels, data in blocks:
                matched.update((owner, int(label)) for label in np.unique(labels[data >= threshold]))
            return matched
        except Exception:  # noqa: BLE001, S112 - try the full subset if the ODB rejects bulk access.
            continue

    if threshold is None:
        return max(_scalar(value) for value in values)
    return {
        (value.instance.name, int(value.elementLabel))
        for value in values
        if _scalar(value) >= threshold
    }


def damaged_elements(field, threshold, source, region_labels, position):
    """Find qualifying elements, keeping instance identity and all integration points."""
    return _read(field, source, region_labels, position, threshold)


def damage_peak(field, source, region_labels, position):
    """Compute the maximum on a nonempty, region-filtered scalar field."""
    return _read(field, source, region_labels, position, None)
