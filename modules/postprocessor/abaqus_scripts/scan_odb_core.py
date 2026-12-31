import argparse
import json
import os
import sys

from odbAccess import openOdb


def _mesh_arrays(items):
    """A flat mesh array, or one mesh array per instance in an assembly set."""
    if isinstance(items, (tuple, list)) and items:
        try:
            len(items[0])
        except TypeError:
            pass  # Flat sequence of nodes or elements.
        else:
            return items
    return (items,)


def count_groups(groups):
    return sum(len(group) for group in _mesh_arrays(groups))


def bounding_box(nodes):
    limits = None
    for group in _mesh_arrays(nodes):
        for node in group:
            coordinates = node.coordinates
            if len(coordinates) < 3:
                coordinates = tuple(coordinates) + (0.0,) * (3 - len(coordinates))
            if limits is None:
                limits = [[float(value), float(value)] for value in coordinates[:3]]
                continue
            for index in range(3):
                value = float(coordinates[index])
                axis = limits[index]
                if value < axis[0]:
                    axis[0] = value
                elif value > axis[1]:
                    axis[1] = value
    if limits is None:
        return None
    return dict(zip(("x", "y", "z"), limits))


def _element_types(elements):
    types = {}
    for element in elements:
        key = str(element.type)
        types[key] = types.get(key, 0) + 1
    return types


def _set_element_types(region, instance_name, instance_types):
    """Only a fully counted single-type instance proves the type of its subsets."""
    arrays = _mesh_arrays(region.elements)
    names = (instance_name,) if instance_name else getattr(region, "instanceNames", None)
    types = {}
    for index, group in enumerate(arrays):
        size = len(group)
        if not size:
            continue
        name = names[index] if names and len(names) == len(arrays) else None
        known = instance_types.get(name, {})
        if (len(known) == 1 and size <= next(iter(known.values()))
                and (instance_name or getattr(group[0], "instanceName", None) == name)):
            key = next(iter(known))
            types[key] = types.get(key, 0) + size
        else:
            for key, count in _element_types(group).items():
                types[key] = types.get(key, 0) + count
    return types


def structure_catalog(odb, *, parameters_only=False, counts_only=False, assembly_only=False):
    """Metadata only: scoped region identities, without materializing field values.

    An ODB exposes assembly instances, not the CAE part repository. Never combine
    node/element sets with equal names or labels from different instances.
    Field availability is per frame and does not guarantee data in a given set.
    """
    if counts_only and not parameters_only:
        raise ValueError("Frame counts require a parameter scan")
    if assembly_only and not counts_only:
        raise ValueError("Assembly preflight requires frame counts")
    regions = []
    assembly = odb.rootAssembly
    instances = [] if assembly_only else [
        (name, assembly.instances[name]) for name in sorted(assembly.instances.keys())
    ]
    instance_types = {name: _element_types(instance.elements) for name, instance in instances}

    def append_region(scope, instance_name, kind, name, region):
        element_types = {}
        if kind == "instance":
            element_types = instance_types[instance_name]
        elif kind == "element_set" and not assembly_only:
            element_types = _set_element_types(region, instance_name, instance_types)
        regions.append({
            "id": json.dumps([scope, instance_name, kind, name], ensure_ascii=False),
            "scope": scope,
            "instance": instance_name,
            "kind": kind,
            "name": name,
            "nodeCount": count_groups(region.nodes) if kind != "element_set" else 0,
            "elementCount": (count_groups(region.elements) if assembly_only and kind == "element_set"
                             else sum(element_types.values())),
            **({} if assembly_only else {"elementTypes": element_types}),
        })

    for scope, instance_name, owner in [("assembly", "", assembly)] + [
        ("instance", name, instance) for name, instance in instances
    ]:
        if scope == "instance":
            append_region(scope, instance_name, "instance", instance_name, owner)
        for kind, repository in (("node_set", owner.nodeSets), ("element_set", owner.elementSets)):
            for name in sorted(repository.keys()):
                append_region(scope, instance_name, kind, name, repository[name])

    steps = []
    for name in odb.steps.keys():  # noqa: SIM118 - Abaqus repositories expose keys explicitly.
        if counts_only:
            # Even frame.frameValue can load a large ODB block. No frame or
            # timestamp is needed to validate manual indices in the editor.
            steps.append({"name": name, "frameCount": len(odb.steps[name].frames)})
            continue
        frames = []
        for index, frame in enumerate(odb.steps[name].frames):
            if parameters_only:
                frames.append({"index": index, "value": float(frame.frameValue)})
                continue
            fields = []
            # Getting the repository through Abaqus is expensive even for the same frame.
            outputs = frame.fieldOutputs
            for field_name in sorted(outputs.keys()):
                field = outputs[field_name]
                fields.append({
                    "name": field_name,
                    "components": list(field.componentLabels),
                    "type": str(field.type),
                    "positions": sorted({str(location.position) for location in field.locations}),
                })
            frames.append({"index": index, "value": float(frame.frameValue), "fields": fields})
        steps.append({"name": name, "frames": frames})

    if parameters_only:
        # The editor needs real frame counts, set sizes and element types. An
        # unvisited field repository must not look like a frame with no output.
        return {"schemaVersion": 1, "scope": "assembly" if assembly_only else "parameters",
                "regions": regions, "steps": steps,
                **({"frameAvailability": "counts_only"} if counts_only else {}),
                "units": "model_defined", "fieldAvailability": "not_scanned"}
    sections = []
    for name in sorted(odb.sections.keys()):
        section = odb.sections[name]
        item = {"name": name, "type": type(section).__name__, "material": str(getattr(section, "material", ""))}
        area = getattr(section, "area", None)
        if area is not None:
            item["area"] = float(area)
        sections.append(item)
    assignments = []
    for name, instance in instances:
        for assignment in instance.sectionAssignments:
            assignments.append({"instance": name, "region": assignment.region.name,
                                "section": assignment.sectionName})
    return {"schemaVersion": 1, "regions": regions, "steps": steps,
            "sections": sections, "sectionAssignments": assignments,
            "units": "model_defined", "fieldAvailability": "frame_only_not_region_validated"}


def inspect_odb(path, *, parameters_only=False, counts_only=False, assembly_only=False):
    result = {"path": path, "error": ""}
    odb = None
    try:
        odb = openOdb(path, readOnly=True)
        assembly = odb.rootAssembly
        catalog = structure_catalog(
            odb, parameters_only=parameters_only, counts_only=counts_only, assembly_only=assembly_only
        )
        # Diagnostic metadata can be absent on imported or programmatically created ODBs.
        # A final step name or last available frame cannot establish solver completion.
        try:
            catalog["jobStatus"] = str(odb.diagnosticData.jobStatus)
        except Exception:  # noqa: BLE001 - optional diagnostics can raise vendor-specific exceptions.
            catalog["jobStatus"] = "JOB_STATUS_UNKNOWN"
        step_names = [entry["name"] for entry in catalog["steps"]]
        field_outputs = set()
        step_details = []
        history_output_details = []
        for entry in catalog["steps"]:
            step_name = entry["name"]
            if counts_only:
                step_details.append({"name": step_name, "frame_count": entry["frameCount"]})
                continue
            frames = entry["frames"]
            step_details.append(
                {
                    "name": step_name,
                    "frame_count": len(frames),
                    "end_time": frames[-1]["value"] if frames else 0.0,
                }
            )
            if parameters_only:
                continue
            step = odb.steps[step_name]
            for frame in frames:
                field_outputs.update(field["name"] for field in frame["fields"])
            history_regions = []
            for region_name, region in step.historyRegions.items():
                outputs = region.historyOutputs
                output_names = sorted(outputs.keys())
                if not output_names:
                    continue
                output_previews = {}
                for output_name in output_names:
                    data = outputs[output_name].data
                    if data is None:
                        data = ()
                    output_previews[output_name] = {
                        "point_count": len(data),
                        "first": list(data[0]) if data else None,
                        "last": list(data[-1]) if data else None,
                    }
                history_regions.append(
                    {
                        "name": region_name,
                        "description": str(getattr(region, "description", "")),
                        "position": str(getattr(region, "position", "")),
                        "outputs": output_names,
                        "output_previews": output_previews,
                    }
                )
            history_output_details.append(
                {
                    "step": step_name,
                    "regions": history_regions,
                }
            )

        node_names = sorted(assembly.nodeSets.keys())
        element_names = sorted(assembly.elementSets.keys())
        details = {name: {"node_count": 0, "element_count": 0, "bbox": None}
                   for name in sorted(set(node_names + element_names))}
        instance_details = {}
        for region in catalog["regions"]:
            name = region["name"]
            if region["kind"] == "instance":
                instance_details[name] = {
                    "nodes": region["nodeCount"],
                    "elements": region["elementCount"],
                    "element_types": region["elementTypes"],
                }
            elif region["scope"] == "assembly":
                if region["kind"] == "node_set":
                    details[name]["node_count"] = region["nodeCount"]
                    if not parameters_only:
                        details[name]["bbox"] = bounding_box(assembly.nodeSets[name].nodes)
                else:
                    details[name]["element_count"] = region["elementCount"]

        result.update(
            {
                "steps": step_names,
                "step_details": step_details,
                "history_output_details": history_output_details,
                "field_outputs": sorted(field_outputs),
                "assembly_node_sets": node_names,
                "assembly_element_sets": element_names,
                "set_details": details,
                "instances": instance_details,
                "structure_catalog": catalog,
                "size_bytes": os.path.getsize(path),
            }
        )
    except Exception as exc:  # noqa: BLE001 - report vendor failures per ODB, then close the handle.
        result["error"] = repr(exc)
    finally:
        if odb is not None:
            odb.close()
    return result


def parse_args():
    arguments = sys.argv[1:]
    if "--" in arguments:
        arguments = arguments[arguments.index("--") + 1 :]
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", required=True)
    parser.add_argument("--output", required=True)
    return parser.parse_args(arguments)


def main():
    args = parse_args()
    folder = os.path.abspath(args.folder)
    paths = [
        os.path.join(folder, name)
        for name in sorted(os.listdir(folder))
        if name.lower().endswith(".odb")
    ]
    report = {
        "folder": folder,
        "odb_count": len(paths),
        "odbs": [inspect_odb(path) for path in paths],
    }
    output = os.path.abspath(args.output)
    directory = os.path.dirname(output)
    if directory and not os.path.isdir(directory):
        os.makedirs(directory)
    with open(output, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(json.dumps({"output": output, "odb_count": len(paths)}))


if __name__ == "__main__":
    main()
