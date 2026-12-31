"""Incremental Assembly-level scanner with an optional explicit ODB selection."""

from __future__ import print_function

import argparse
import importlib.util
import json
import os
import sys

script_candidates = [
    value
    for value in sys.argv
    if value.lower().replace("/", "\\").endswith("scan_odb.py")
]
if not script_candidates:
    raise RuntimeError("Cannot locate scan_odb.py in argv: {0}".format(repr(sys.argv)))
script_path = os.path.abspath(script_candidates[-1])
base_path = os.path.join(os.path.dirname(script_path), "scan_odb_core.py")
spec = importlib.util.spec_from_file_location("scan_odb_core", base_path)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

arguments = sys.argv[1:]
if "--" in arguments:
    arguments = arguments[arguments.index("--") + 1:]
parser = argparse.ArgumentParser()
parser.add_argument("--folder", required=True)
destination = parser.add_mutually_exclusive_group(required=True)
destination.add_argument("--output")
destination.add_argument("--session")
parser.add_argument("--selection")
parser.add_argument("--parameters-only", action="store_true")
parser.add_argument("--frame-counts", action="store_true")
parser.add_argument("--assembly-only", action="store_true")
args = parser.parse_args(arguments)
if args.assembly_only and not (args.parameters_only and args.frame_counts and (args.session or args.selection)):
    parser.error("Assembly preflight requires explicit frame-count requests")

folder = os.path.abspath(args.folder)


def selected_paths(selection):
    with open(os.path.abspath(selection), "r", encoding="utf-8") as stream:
        requested = json.load(stream).get("paths", [])
    paths = []
    for value in requested:
        path = os.path.abspath(value)
        try:
            relative = os.path.relpath(path, folder)
            inside_folder = (
                relative != os.pardir
                and not relative.startswith(os.pardir + os.sep)
            )
        except ValueError:
            inside_folder = False
        if (
            inside_folder
            and path.lower().endswith(".odb")
            and os.path.isfile(path)
            and path not in paths
        ):
            paths.append(path)
    return paths


def serve(directory):
    """Accept one admitted job number at a time, never prefetch another ODB."""
    for line in sys.stdin:
        ticket = line.strip()
        if not ticket.isascii() or not ticket.isdecimal():
            raise ValueError("Invalid scan ticket")
        job = os.path.join(directory, ticket)
        path, = selected_paths(os.path.join(job, "scan_selection.json"))
        item = core.inspect_odb(path, parameters_only=True, counts_only=True, assembly_only=args.assembly_only)
        # inspect_odb closes the handle before returning, even on a model error.
        result = os.path.join(job, "scan_report.json")
        with open(result + ".tmp", "x", encoding="utf-8") as stream:
            json.dump({"odbs": [item]}, stream, ensure_ascii=False)
        os.replace(result + ".tmp", result)
        print("SCAN_RESULT|" + ticket, flush=True)


if args.session:
    if args.selection or not (args.parameters_only and args.frame_counts):
        parser.error("Sessions require independent frame-count requests")
    serve(os.path.abspath(args.session))
    sys.exit(0)

output = os.path.abspath(args.output)
all_paths = [
    os.path.join(folder, name)
    for name in sorted(os.listdir(folder))
    if name.lower().endswith(".odb") and os.path.isfile(os.path.join(folder, name))
]
paths = selected_paths(args.selection) if args.selection else all_paths

report = {
    "folder": folder,
    "discovered_count": len(all_paths),
    "odb_count": len(paths),
    "completed_count": 0,
    "cancelled": False,
    "selected_paths": paths,
    "odbs": [],
}


def publish(message):
    print(message)
    sys.stdout.flush()


def save_partial():
    directory = os.path.dirname(output)
    if directory and not os.path.isdir(directory):
        os.makedirs(directory)
    temporary = output + ".tmp"
    with open(temporary, "w", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    if os.path.isfile(output):
        os.remove(output)
    os.rename(temporary, output)


publish("SCAN_DISCOVERED|{0}".format(len(paths)))
save_partial()
for index, path in enumerate(paths, 1):
    publish("SCAN_START|{0}|{1}|{2}".format(index, len(paths), os.path.basename(path)))
    report["odbs"].append(core.inspect_odb(
        path, parameters_only=args.parameters_only, counts_only=args.frame_counts, assembly_only=args.assembly_only
    ))
    report["completed_count"] = index
    save_partial()
    publish("SCAN_DONE|{0}|{1}|{2}".format(index, len(paths), os.path.basename(path)))

publish("SCAN_FINISHED|{0}|{1}".format(len(paths), len(paths)))
print(json.dumps({"output": output, "odb_count": len(paths)}, ensure_ascii=False))

