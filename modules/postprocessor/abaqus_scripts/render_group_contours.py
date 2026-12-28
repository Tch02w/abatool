"""Compatibility entry for full-history and selected-frame contour rendering."""

from __future__ import print_function

import os
import sys


script_candidates = [
    value
    for value in sys.argv
    if value.lower().replace("/", "\\").endswith("render_group_contours.py")
]
if not script_candidates:
    raise RuntimeError("Cannot locate render_group_contours.py in argv")
script_path = os.path.abspath(script_candidates[-1])
base_path = os.path.join(os.path.dirname(script_path), "render_group_contours_core.py")
with open(base_path, "r", encoding="utf-8") as stream:
    source = stream.read()

try:
    exec(compile(source, base_path, "exec"), globals(), globals())
except Exception as error:
    if globals().get("config", {}).get("render_request_id"):
        # The member directory remains marked incomplete by the control plane.
        import json
        with open(os.path.join(config["output_dir"], "metadata.json"), "w", encoding="utf-8") as stream:
            json.dump({"group_render_receipt": {
                "request_id": config["render_request_id"], "status": "failed", "error": str(error),
            }}, stream, ensure_ascii=False)
    raise
