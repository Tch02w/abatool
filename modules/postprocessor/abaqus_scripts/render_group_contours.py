"""Compatibility entry for full-history and selected-frame contour rendering."""


import importlib.util
import json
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
spec = importlib.util.spec_from_file_location("render_group_contours_core", base_path)
core = importlib.util.module_from_spec(spec)
try:
    spec.loader.exec_module(core)
except Exception as error:
    # Only a job whose JSON was loaded has an identity for a failure receipt.
    config = getattr(core, "config", None)
    if isinstance(config, dict) and config.get("render_request_id") and config.get("output_dir"):
        receipt = {"request_id": config["render_request_id"], "status": "failed", "error": str(error)}
        try:
            with open(os.path.join(config["output_dir"], "metadata.json"), "w", encoding="utf-8") as stream:
                json.dump({"group_render_receipt": receipt}, stream, ensure_ascii=False)
        except OSError as write_error:
            print(f"Cannot record render failure: {write_error}", file=sys.stderr)
    raise
