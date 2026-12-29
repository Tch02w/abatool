"""Frame policies and noGUI dispatch, independent of Abaqus session imports."""

import os
import runpy
import sys


def processing_frames(full_timeline, requested):
    """Keep physical order, even for repeated or unordered manual choices."""
    if requested is None:
        selected = full_timeline
    else:
        wanted = {int(index) for index in requested}
        selected = [row for row in full_timeline if row["SequenceIndex"] in wanted]
        if len(selected) != len(wanted):
            raise ValueError("Frame selection contains unknown sequence indices")
    if not selected:
        raise RuntimeError("Frame selection produced no timeline points")
    return selected


def section_targets(selected, mode, full_freebody, prefracture_index):
    """FreeBody targets use canonical sequence IDs, never filtered row offsets."""
    if mode in ("auto", "manual") or full_freebody:
        return [("SEQ{:04d}".format(row["SequenceIndex"]), row) for row in selected]
    targets = [("LAST", selected[-1])]
    for row in selected[:-1]:
        if row["SequenceIndex"] == prefracture_index:
            targets.append(("PRE_FRACTURE", row))
            break
    return targets


def run(script):
    """Normalize CAE arguments and execute the adjacent, unmodified worker."""
    configs = [arg for arg in sys.argv[1:] if arg.lower().endswith(".json")]
    if not configs:
        raise RuntimeError("Missing extraction job JSON")
    directory = os.path.dirname(os.path.abspath(script))
    worker = os.path.join(directory, "extract_job.py")
    previous = sys.argv
    sys.argv = [worker, os.path.abspath(configs[-1])]
    try:
        runpy.run_path(worker, init_globals={"worker_entry": os.path.basename(script).lower()})
    finally:
        sys.argv = previous
