"""Narrow a verified custom render to the images requested in a later batch."""

from __future__ import annotations

from .render_integrity import FIELD_SETS


def view_prefixes(slots, missing):
    """The preceding camera fits, final frame choices and gaps affect CAE pixels."""
    prior, result = [], {}
    for field in FIELD_SETS:
        still = ("static", field) in slots
        if still or ("animation", field) in slots:
            result[field] = tuple(prior)
            prior.append((field, still, missing.get(field)))
    return result


def _selection_views(selection):
    slots = {("static", name) for name in selection["staticFields"]}
    slots.update(("animation", name) for name in selection["animationFields"])
    return view_prefixes(slots, {})


def projected_config(original, selection):
    """Retain all ordinary inputs, including group and camera, for identity checks."""
    previous = original["output_selection"]
    still = set(selection["staticFields"])
    animated = set(selection["animationFields"])
    if not (still or animated):
        return None
    if not still <= set(previous["staticFields"]) or not animated <= set(
        previous["animationFields"]
    ):
        return None
    if still == set(previous["staticFields"]) and animated == set(
        previous["animationFields"]
    ):
        return None
    # A strict subset can still change the camera of later fields. Leave
    # individually compatible images to the per-field reuse pass.
    prior = _selection_views(previous)
    if any(prior.get(k) != v for k, v in _selection_views(selection).items()):
        return None
    result = dict(original, output_selection=selection)
    for key, fields in (
        ("legend_ranges", still),
        ("animation_legend_ranges", animated),
    ):
        result[key] = {k: v for k, v in original[key].items() if k in fields}
    if not any(name.startswith("REBAR_") for name in still | animated):
        result.pop("longitudinal_labels", None)
    return result


def narrow_output(manifest, metadata, config):
    """Only modify private receipt copies. Never turn a GIF into a PNG or vice versa."""
    selection = config["output_selection"]
    still, animated = selection["staticFields"], selection["animationFields"]
    names = {f"animations/{k}.gif" for k in animated}
    for key, directory in (
        ("white", "contours"),
        ("transparent", "contours_transparent"),
    ):
        flag = f"export_{key}_background_png"
        enabled = bool(still and manifest[flag])
        manifest[flag] = enabled
        manifest[f"{key}_png_count"] = len(still) if enabled else 0
        if enabled:
            names.update(f"{directory}/{k}_LAST.png" for k in still)
    if (
        still
        and not manifest["export_white_background_png"]
        and not manifest["export_transparent_background_png"]
    ):
        raise ValueError("原批次缺少静图")
    manifest["original_pngs_preserved"] = manifest["export_white_background_png"]
    manifest["files"] = {name: manifest["files"][name] for name in sorted(names)}
    for key in ("animations", "gif_layouts"):
        manifest[key] = {k: manifest[key][k] for k in animated}
    playback = manifest["animation_timing"]
    playback["fields"] = {k: playback["fields"][k] for k in animated}
    manifest["outputSelection"] = selection

    applied = metadata["applied_legend_ranges"]
    for kind, fields, key, fixed in (
        (
            "static",
            still,
            "static_contour_legend_mode",
            "comparison_group_fixed_selected_frames",
        ),
        (
            "animation",
            animated,
            "animation_legend_mode",
            "comparison_group_full_timeline_fixed",
        ),
    ):
        applied[kind] = {k: applied[kind][k] for k in fields}
        modes = {v["mode"] for v in applied[kind].values()}
        if not modes:
            metadata[key] = "not_rendered"
        elif modes == {"fixed"}:
            metadata[key] = fixed
        elif modes == {"auto"}:
            metadata[key] = "auto"
        else:
            raise ValueError("原批次包含不兼容的色标模式")
    metadata["legend_ranges"] = config["legend_ranges"]
    metadata["animation_legend_ranges"] = config["animation_legend_ranges"]
    metadata["contour_sequences"] = [
        k for k in metadata["contour_sequences"] if k in animated
    ]
    if set(metadata["contour_sequences"]) != set(animated):
        raise ValueError("原批次动画变量不完整")
