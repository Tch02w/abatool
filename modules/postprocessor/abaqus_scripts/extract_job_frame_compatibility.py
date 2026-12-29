"""Legacy noGUI entry sharing the formal extraction engine."""

import os
import sys

script = next((arg for arg in reversed(sys.argv) if os.path.basename(arg).lower() == "extract_job_frame_compatibility.py"), None)
if not script:
    raise RuntimeError("Cannot locate extract_job_frame_compatibility.py in argv")
sys.path.insert(0, os.path.dirname(os.path.abspath(script)))
try:
    from extract_job_worker_base import run

    run(script)
finally:
    sys.path.pop(0)
