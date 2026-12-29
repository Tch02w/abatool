"""Fast contour-limit and damage-candidate scan using Abaqus' own legend engine."""

from __future__ import print_function

from abaqus import session
from abaqusConstants import (
    COMPONENT, CONTOURS_ON_DEF, INTEGRATION_POINT, INVARIANT, NODAL, OFF, ON, PLANE,
)
import argparse
import builtins
import json
import math
import os
import re
import sys
import time
import visualization  # noqa: F401 - registers CAE viewport and ODB display services
import displayGroupOdbToolset as dgo


VIEWPORT = "Legend Limit Scanner"

SPECS = (
    ("PILE_U_MAG", "U", "pile", (INVARIANT, "Magnitude"), NODAL, False),
    ("PILE_CON_S_MISES", "S", "concrete", (INVARIANT, "Mises"), INTEGRATION_POINT, False),
    ("PILE_STEEL_S_MISES", "S", "steel", (INVARIANT, "Mises"), INTEGRATION_POINT, False),
    ("PILE_CON_DAMAGET", "DAMAGET", "concrete", None, INTEGRATION_POINT, False),
    ("PILE_CON_DAMAGEC", "DAMAGEC", "concrete", None, INTEGRATION_POINT, False),
    ("SOIL_PEEQ_XZ", "PEEQ", "soil", None, INTEGRATION_POINT, True),
    ("SOIL_PEMAG_XZ", "PEMAG", "soil", None, INTEGRATION_POINT, True),
    ("SOIL_S33_XZ", "S", "soil", (COMPONENT, "S33"), INTEGRATION_POINT, True),
    ("SOIL_S_MISES_XZ", "S", "soil", (INVARIANT, "Mises"), INTEGRATION_POINT, True),
    ("REBAR_LONG_S_MISES_UNDEFORMED", "S", "rebar", (INVARIANT, "Mises"), INTEGRATION_POINT, False),
    ("REBAR_LONG_S11_UNDEFORMED", "S", "rebar", (COMPONENT, "S11"), INTEGRATION_POINT, False),
)


def flatten(groups):
    for group in groups:
        try:
            for item in group: yield item
        except TypeError: yield group


def region_elements(assembly, region):
    names = list(getattr(region, "instanceNames", ()))
    if names and len(names) == len(region.elements):
        for index, group in enumerate(region.elements):
            for element in group: yield names[index], element
        return
    for element in flatten(region.elements):
        name = getattr(element, "instanceName", "")
        if not name:
            for candidate, instance in assembly.instances.items():
                try: instance.getElementFromLabel(element.label); name = candidate; break
                except Exception: pass
        yield name, element


def element_data(assembly, region, material=None, direction_limit=None):
    node_maps, labels, centroids = {}, {}, {}
    for instance_name, element in region_elements(assembly, region):
        if not instance_name: continue
        if material is not None:
            category = str(getattr(getattr(element, "sectionCategory", None), "name", ""))
            if material.upper() not in category.upper() or not element.type.upper().startswith("T3D2"): continue
        if instance_name not in node_maps:
            node_maps[instance_name] = dict((node.label, tuple(float(x) for x in node.coordinates))
                                            for node in assembly.instances[instance_name].nodes)
        points = [node_maps[instance_name][label] for label in element.connectivity]
        if direction_limit is not None:
            first, last = points[0], points[-1]
            dx, dy, dz = last[0]-first[0], last[1]-first[1], last[2]-first[2]
            length = math.sqrt(dx*dx + dy*dy + dz*dz)
            if not length or abs(dz)/length < direction_limit: continue
        key = (instance_name, int(element.label))
        labels.setdefault(instance_name, []).append(int(element.label))
        centroids[key] = tuple(builtins.sum(point[axis] for point in points)/len(points) for axis in range(3))
    return labels, centroids


def set_group(viewport, spec_region, rebar_labels):
    viewport.odbDisplay.setValues(viewCut=OFF)
    if spec_region != "rebar":
        viewport.odbDisplay.displayGroup.replace(leaf=dgo.LeafFromElementSets(elementSets=(spec_region,)))
        return
    first = True
    for instance_name, values in sorted(rebar_labels.items()):
        leaf = dgo.LeafFromElementLabels(partInstanceName=instance_name,
                                         elementLabels=tuple(str(value) for value in sorted(values)))
        if first: viewport.odbDisplay.displayGroup.replace(leaf=leaf); first = False
        else: viewport.odbDisplay.displayGroup.add(leaf=leaf)


def primary(viewport, variable, refinement, position):
    if refinement is None:
        viewport.odbDisplay.setPrimaryVariable(variableLabel=variable, outputPosition=position)
    else:
        viewport.odbDisplay.setPrimaryVariable(variableLabel=variable, outputPosition=position, refinement=refinement)


def _bulk_damage(field, threshold, expected, region_labels=None):
    """Read one complete set of IPs or return None, never a partial match."""
    import numpy as np

    matched = set()
    count = 0
    try:
        # A region/position filter only removes points from an IP-only field.
        # Materializing its bulk blocks can be much slower than reading the
        # native blocks. Keep the subset count authoritative on every frame.
        if region_labels is not None and len(field.values) != expected:
            return None
        for block in field.bulkDataBlocks:
            owner = block.instance.name
            if region_labels is not None:
                if block.position != INTEGRATION_POINT or owner not in region_labels:
                    return None
            # Compare the stored single-precision values as Python floats. In
            # particular float32(0.9) is slightly below a threshold of 0.9.
            data = np.asarray(block.data, dtype=np.float64).reshape(-1)
            labels = np.asarray(block.elementLabels)
            if labels.shape != data.shape or not np.isfinite(data).all():
                return None
            if region_labels is not None and not np.isin(labels, region_labels[owner]).all():
                return None
            count += len(data)
            matched.update((owner, int(label)) for label in np.unique(labels[data >= threshold]))
    except Exception:  # noqa: BLE001 - some ODBs reject bulk or double-precision access.
        return None
    return matched if count == expected else None


def damaged_elements(field, threshold, source=None, region_labels=None):
    """Return each element with at least one qualifying IP, keeping instance identity."""
    values = field.values
    expected = len(values)
    if not expected:
        raise ValueError("No concrete DAMAGET integration points for angular coverage")
    if source is not None and region_labels and source is not field:
        matched = _bulk_damage(source, threshold, expected, region_labels)
        if matched is not None:
            return matched
    matched = _bulk_damage(field, threshold, expected)
    if matched is not None:
        return matched

    # Never mix a partial block read with FieldValue data.
    matched = set()
    for value in values:
        raw = value.dataDouble if str(getattr(value, "precision", "")) == "DOUBLE_PRECISION" else value.data
        try:
            damage = float(raw)
        except (TypeError, ValueError):
            damage = float(raw[0])
        if not math.isfinite(damage):
            raise ValueError("Non-finite DAMAGET at concrete integration point")
        if damage >= threshold:
            matched.add((value.instance.name, int(value.elementLabel)))
    return matched


def ring_coverage(keys, centroids, z_min, z_max, z_bins=100, angle_bins=36):
    occupied, height = {}, max(z_max-z_min, 1.0)
    for key in keys:
        if key not in centroids: continue
        x, y, z = centroids[key]
        depth_bin = min(z_bins-1, max(0, int((z-z_min)/height*z_bins)))
        angle = (math.atan2(y, x)+math.pi)/(2.0*math.pi)
        occupied.setdefault(depth_bin, set()).add(min(angle_bins-1, int(angle*angle_bins)))
    return max([len(items)/float(angle_bins) for items in occupied.values()] or [0.0])


def longitudinal_data(config, assembly):
    """Absence is explicit; a missing configured reinforcement set is an error."""
    mode = config.get("reinforcement_mode", "required")
    if mode not in ("required", "none"):
        raise RuntimeError("Unsupported reinforcement_mode: {0}".format(mode))
    if mode == "none":
        return {}, {}
    material = str(config.get("longitudinal_material", "HRB400")).strip()
    threshold = float(config["settings"]["longitudinal_orientation_threshold"])
    labels, centroids = element_data(
        assembly, assembly.elementSets[config["rebar_set"]], material, threshold
    )
    if not centroids:
        raise RuntimeError("No filtered longitudinal reinforcement found")
    return labels, centroids


def active_specs(config):
    return tuple(spec for spec in SPECS
                 if ("scan_fields" not in config or spec[0] in config["scan_fields"])
                 and (config.get("reinforcement_mode", "required") != "none" or spec[2] != "rebar"))


def available_field(outputs, field_names, variable, concrete_region):
    if variable not in field_names:
        return "field_absent", None, None
    if variable in ("DAMAGET", "DAMAGEC"):
        source = outputs[variable]
        field = source.getSubset(
            region=concrete_region, position=INTEGRATION_POINT, readOnly=True
        )
        if not len(field.values):
            return "no_concrete_integration_points", None, None
        return None, field, source
    return None, None, None


def view_confirms_fields(display, row, variables):
    """Use positive matches only. Contact aliases and damage need raw outputs."""
    step, frame = row["StepIndex"], row["FrameIndex"]
    try:
        display.setFrame(step=step, frame=frame)
        current = tuple(display.fieldFrame)
        if current != (step, frame) or not all(type(i) is int for i in current):
            return False
        entries = display.fieldVariables.variableList
        return variables.issubset(entry[0] for entry in entries if isinstance(entry, (tuple, list)))
    except (AttributeError, IndexError, KeyError, RuntimeError, TypeError):
        return False


def report(message):
    # CAE redirects Python stdout. The control plane decodes UTF-8 from fd 1.
    try:
        os.write(1, ("预扫描 · " + message + "\n").encode("utf-8"))
    except OSError:
        pass


def scan(config, reader, log=report):
    odb = session.openOdb(name=os.path.abspath(config["odb_path"]), readOnly=True)
    try:
        return scan_open_odb(odb, config, reader, log)
    finally:
        odb.close()


def scan_open_odb(odb, config, reader, log):
    start = time.perf_counter()
    log("正在读取帧目录和场输出")
    viewport = session.Viewport(name=VIEWPORT, origin=(0, 0), width=160, height=110)
    viewport.setValues(displayedObject=odb)
    assembly = odb.rootAssembly
    concrete_name = config["pile_concrete_set"]
    concrete_region = assembly.elementSets[concrete_name]
    region_names = {
        "pile": config["pile_display_set"], "concrete": concrete_name,
        "steel": config.get("pile_steel_set", ""), "soil": config["soil_set"], "rebar": "rebar",
    }
    specs = [spec for spec in active_specs(config) if region_names[spec[2]]]
    variables = tuple(dict.fromkeys(spec[1] for spec in specs))
    needs_concrete = any(spec[5] for spec in specs) or "DAMAGET" in variables
    if needs_concrete and not any(owner for owner, _ in region_elements(assembly, concrete_region)):
        raise RuntimeError("No concrete elements found in " + concrete_name)
    material = str(config.get("longitudinal_material", "HRB400")).strip()
    rebar_labels, rebar_centroids = {}, {}
    if "scan_fields" not in config or any(spec[2] == "rebar" for spec in specs):
        rebar_labels, rebar_centroids = longitudinal_data(config, assembly)

    # Each ODB frame/repository lookup is expensive. Inspect all target variables
    # while reading the timeline. Keep only missing entries, never ODB objects.
    missing = {}
    requested = frozenset(variables)
    use_view = bool(requested) and requested.issubset({"U", "S", "PEEQ", "PEMAG"})
    view_hits = 0
    last_update = time.perf_counter()

    damage_threshold = float(config["settings"]["damage_threshold"])
    damage_spec = next((s for s in specs if s[1] == "DAMAGET"), None)
    if damage_spec:
        set_group(viewport, concrete_name, rebar_labels)
    damage_step = None
    geometry = None
    damage_seconds = 0.0

    def measure(item, definition, active_step):
        spec, variable, _, refinement, position, _ = definition
        viewport.odbDisplay.setFrame(step=item["StepIndex"], frame=item["FrameIndex"])
        if active_step != item["StepIndex"]:
            primary(viewport, variable, refinement, position)
            viewport.odbDisplay.display.setValues(plotState=(CONTOURS_ON_DEF,))
            viewport.odbDisplay.contourOptions.setValues(minAutoCompute=ON, maxAutoCompute=ON)
            active_step = item["StepIndex"]
        viewport.forceRefresh()
        item["ranges"][spec] = {"min": float(viewport.odbDisplay.contourOptions.autoMinValue),
                                 "max": float(viewport.odbDisplay.contourOptions.autoMaxValue)}
        return active_step

    def inspect_damage(row, field, source):
        # Inspect the already filtered subset while the frame is open. Keep
        # only a scalar, never an ODB object or a per-frame set of labels.
        nonlocal geometry, damage_seconds, damage_step
        damage_step = measure(row, damage_spec, damage_step)
        if row["ranges"]["PILE_CON_DAMAGET"]["max"] < damage_threshold:
            return
        started = time.perf_counter()
        if geometry is None:
            log("正在核对损伤环向覆盖率")
            labels, centroids = element_data(assembly, concrete_region)
            z = [p[2] for p in centroids.values()]
            geometry = labels, centroids, min(z), max(z)
        labels, centroids, z_min, z_max = geometry
        keys = damaged_elements(field, damage_threshold, source, labels)
        row["DamageAngularCoverage"] = ring_coverage(keys, centroids, z_min, z_max)
        damage_seconds += time.perf_counter() - started

    def observe(row, frame, outputs):
        nonlocal last_update, view_hits
        index = row["SequenceIndex"]
        if outputs is None and use_view and view_confirms_fields(viewport.odbDisplay, row, requested):
            view_hits += 1
        else:
            if outputs is None:
                if frame is None:
                    # A cached timestamp cannot establish field availability.
                    # Check the actual raw frame whenever the view is inconclusive.
                    frame = odb.steps[row["StepName"]].frames[row["FrameIndex"]]
                    if (float(frame.frameValue) != row["StepTime"]
                            or int(frame.incrementNumber) != row["IncrementNumber"]):
                        raise ValueError("原始帧与缓存时间轴不一致，请勾选“本次强制重扫”重新读取")
                outputs = frame.fieldOutputs
            fields = frozenset(outputs.keys())
            for variable in variables:
                reason, subset, source = available_field(outputs, fields, variable, concrete_region)
                if reason:
                    missing.setdefault(index, {})[variable] = reason
                elif variable == "DAMAGET":
                    inspect_damage(row, subset, source)
        now = time.perf_counter()
        if now - last_update >= 5:
            log("帧目录已检查 {} 帧".format(index + 1))
            last_update = now

    verified = config.get("verified_timeline") if use_view else None
    if verified is not None:
        log(f"复用时间轴 · 逐帧核对 {len(verified)} 帧的场输出")
    siblings = {}
    catalog = reader.timeline(odb, config, observe, verified=verified, siblings=siblings)
    total = len(catalog)
    log("帧目录 {} 帧 · {} 个变量 · 用时 {:.2f} 秒 · 视口确认 {} 帧 · 原始场核对 {} 帧".format(
        total, len(specs), time.perf_counter() - start, view_hits, total - view_hits))
    unavailable = {}
    plan = config.get("static_ranges_v1", {})
    limited = set(plan.get("fields", ()))

    def scan_spec(ordinal, definition, selected=None):
        spec, variable, region_key, _, _, soil_section = definition
        field_start = last_update = time.perf_counter()
        label = "变量 {}/{} · {}".format(ordinal, len(specs), spec)
        skipped = 0
        set_group(viewport, region_names[region_key], rebar_labels)
        if soil_section:
            cut_name = "FAST_XZ_" + spec
            # Match the renderer. Only y determines this plane, independent of pile depth.
            cut = viewport.odbDisplay.ViewCut(name=cut_name, shape=PLANE,
                origin=(0.0, float(config["settings"]["soil_section_coordinate"]), 0.0),
                normal=(0.0, 1.0, 0.0), axis2=(0.0, 0.0, 1.0), followDeformation=OFF)
            cut.setValues(showModelAboveCut=OFF, showModelBelowCut=OFF, showModelOnCut=ON, showFreeBodyCut=OFF)
            viewport.odbDisplay.setValues(viewCut=ON, viewCutNames=(cut_name,))
        active_step = None
        for item in catalog:
            index = item["SequenceIndex"]
            if time.perf_counter() - last_update >= 5:
                log("{} · 已检查 {}/{} 帧 · 缺场 {} 帧".format(label, index, total, skipped))
                last_update = time.perf_counter()
            reason = missing.get(index, {}).get(variable)
            if reason:
                skipped += 1
                unavailable.setdefault(spec, {}).setdefault(reason, []).append(item["SequenceIndex"])
                continue
            # Preserve real absences for the renderer's camera anchor, including
            # unselected frames. Omitted limits are neither absences nor zeroes.
            if selected is not None and index not in selected:
                continue
            active_step = measure(item, definition, active_step)

        log("{} · 已检查 {}/{} 帧 · 缺场 {} 帧 · 用时 {:.2f} 秒".format(
            label, total, total, skipped, time.perf_counter() - field_start))

    # Damage is evaluated during the timeline pass, before still-only ranges.
    if damage_spec:
        skipped = 0
        for index, reasons in missing.items():
            if "DAMAGET" in reasons:
                skipped += 1
                unavailable.setdefault(damage_spec[0], {}).setdefault(reasons["DAMAGET"], []).append(index)
        log("变量 1/{} · {} · 已检查 {}/{} 帧 · 缺场 {} 帧 · 已在帧目录核对".format(
            len(specs), damage_spec[0], total, total, skipped))
    complete = [spec for spec in specs if spec[0] not in limited and spec != damage_spec]
    gaps = config.get("full_range_gaps_v1", {})
    if gaps.keys() - {spec[0] for spec in complete}:
        raise ValueError("待补读的全程变量与预扫描配置不一致")
    offset = 1 if damage_spec else 0
    for ordinal, definition in enumerate(complete, offset + 1):
        name = definition[0]
        needed = None
        if name in gaps:
            indices = gaps[name]
            if not indices or any(type(i) is not int or not 0 <= i < total for i in indices):
                raise ValueError(f"{name} 待补读的帧序号无效")
            needed = set(indices)
            log(f"补齐全程范围 · {name} · 待核对 {len(needed)}/{total} 帧")
        scan_spec(ordinal, definition, needed)

    coverage_threshold = float(config["settings"].get("damage_angular_coverage", 0.9))
    first_observed = None
    missing_damage = []
    damage_frames = 0
    for item in catalog:
        maximum = item["ranges"].get("PILE_CON_DAMAGET", {}).get("max")
        if maximum is None:
            item.update(MaxDAMAGET=None, DamageAngularCoverage=None, FractureCandidate=None)
            missing_damage.append(item["SequenceIndex"])
            continue
        coverage = 0.0
        if maximum >= damage_threshold:
            damage_frames += 1
            coverage = item["DamageAngularCoverage"]
        item["MaxDAMAGET"] = maximum; item["DamageAngularCoverage"] = coverage
        item["FractureCandidate"] = maximum >= damage_threshold and coverage >= coverage_threshold
        if item["FractureCandidate"] and first_observed is None: first_observed = item["SequenceIndex"]
    if damage_frames:
        log("损伤环向覆盖率 · 核对 {} 帧 · 用时 {:.2f} 秒".format(damage_frames, damage_seconds))
    first_fracture = first_observed
    if missing_damage and first_observed is not None and missing_damage[0] < first_observed:
        first_fracture = None
    before = None if first_fracture in (None, 0) else first_fracture-1
    result = {"odb_path": os.path.abspath(config["odb_path"]), "comparison_group": config.get("comparison_group", ""),
        "reinforcement_mode": config.get("reinforcement_mode", "required"),
        "longitudinal_material": material, "longitudinal_element_count": len(rebar_centroids),
        "range_method": "Abaqus contourOptions.autoMinValue/autoMaxValue on active display group",
        "unavailable_fields": unavailable,
        "frame_catalog": catalog, "auto_detection": {"method": "DAMAGET threshold plus angular coverage by depth bin",
        "evaluated_frames": len(catalog)-len(missing_damage), "total_frames": len(catalog),
        "first_observed_candidate_sequence_index": first_observed,
        "damage_threshold": damage_threshold, "coverage_threshold": coverage_threshold,
        "first_fracture_sequence_index": first_fracture, "prefracture_sequence_index": before}}
    if limited:
        selected = reader.static_sequences(result, plan)
        deferred = [spec for spec in specs if spec[0] in limited]
        log(f"仅静图变量 {len(deferred)} 个 · 色标按所选 {len(selected)}/{total} 帧计算")
        for ordinal, definition in enumerate(deferred, len(complete) + offset + 1):
            remaining = plan.get("remaining", {}).get(definition[0])
            needed = selected if remaining is None else selected.intersection(remaining)
            scan_spec(ordinal, definition, needed)
    if "output_selection" in config:
        if siblings:
            result["load_siblings_v1"] = siblings
        reader.add_history(odb, config, result)
        result["longitudinal_labels"] = rebar_labels
    return result


def write_scan(reader, config_path, output, reusable=False):
    with open(os.path.abspath(config_path), "r", encoding="utf-8") as stream:
        config = json.load(stream)
    started = time.perf_counter()
    result = scan(config, reader)
    if reusable:
        # scan() has already closed this ODB. Drop display groups, view cuts,
        # selected variables and contour settings before accepting another job.
        del session.viewports[VIEWPORT]
        if len(session.odbs) or VIEWPORT in session.viewports:
            raise RuntimeError("上一个模型的 ODB 或视口没有释放")
    output = os.path.abspath(output)
    os.makedirs(os.path.dirname(output), exist_ok=True)
    with open(output, "w", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, allow_nan=False)
    report("已写出 {} 帧 · 扫描用时 {:.2f} 秒".format(len(result["frame_catalog"]), time.perf_counter() - started))
    if not reusable:
        print(json.dumps({"output": output, "frames": len(result["frame_catalog"]), "method": result["range_method"]}))


def serve(reader, directory):
    root = os.path.realpath(directory)
    # CAE redirects sys.stdin and sys.stdout. Read one line from the launcher
    # pipe only after the previous result has been closed and acknowledged.
    with os.fdopen(os.dup(0), "rb") as commands:
        for line in commands:
            ticket = line.decode("ascii").rstrip("\r\n")
            if not re.fullmatch(r"[0-9]+/\.scan-[a-z0-9_]+", ticket):
                raise ValueError("无效的范围预扫描任务编号")
            ordinal, nonce = ticket.split("/")
            job = os.path.join(root, ordinal, "job_config.json")
            reply = os.path.join(root, ordinal, nonce, "result.json")
            if (os.path.realpath(job) != job or os.path.realpath(reply) != reply
                    or not os.path.isdir(os.path.dirname(reply)) or os.path.exists(reply)):
                raise ValueError("范围预扫描目录无效或已使用")
            write_scan(reader, job, reply, reusable=True)
            os.write(1, ("SCAN_RESULT|" + ticket + "\n").encode("ascii"))


def main(reader):
    arguments = sys.argv[1:]
    if "--" in arguments:
        arguments = arguments[arguments.index("--") + 1:]
    parser = argparse.ArgumentParser()
    parser.add_argument("--session")
    parser.add_argument("--config")
    parser.add_argument("--output")
    args = parser.parse_known_args(arguments)[0]
    if args.session:
        serve(reader, args.session)
    elif args.config and args.output:
        write_scan(reader, args.config, args.output)
    else:
        parser.error("expected --config and --output or --session")


if __name__ == "__main__":
    import selected_values
    main(selected_values)
