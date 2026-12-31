"""Real restartjoin publication checks on an existing, isolated ODB pair.

Run with project Python from the repository root. Only accepts fixtures below
GPTWork, writes to a fresh sibling directory and never submits solver jobs.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

from modules.submitter.odb_merge_core import (
    MergeConflictPolicy,
    OdbMergeError,
    OdbMergeRequest,
)
from modules.submitter.odb_merge_execution import execute_odb_merge
from modules.submitter.odb_merge_publication import (
    PREPARED_RECEIPT,
    PREVIOUS_TARGET,
    recover_publication,
)

CASES = (
    "normal",
    "rollback_changed",
    "receipt_changed",
    "before_replace",
    "before_receipt",
    "after_receipt",
)
INTERRUPTED = 83
REPO = Path(__file__).resolve().parents[2]
WORK = REPO / "GPTWork"
TEMP_KEYS = ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fixture(path):
    actual = path.resolve(strict=True)
    if (
        actual.suffix.lower() != ".odb"
        or not actual.is_relative_to(WORK)
        or not actual.is_file()
    ):
        raise ValueError("Use existing ODB test fixtures inside GPTWork")
    return actual


def child(request, case):
    target = request.output_odb
    stage = target.parent / (".abasub-odb-merge-" + request.attempt_id)
    receipt = target.with_suffix(f".{request.attempt_id}.merge-validation.json")
    replace, link = os.replace, os.link

    # These hooks run only in the private test process, after the actual
    # utility and read-only verification worker have both returned.
    def on_replace(source, dest):
        if dest == target and case == "before_replace":
            os._exit(INTERRUPTED)
        replace(source, dest)
        if dest == target and case == "before_receipt":
            os._exit(INTERRUPTED)

    def on_link(source, dest):
        link(source, dest)
        if dest == receipt:
            if case == "after_receipt":
                os._exit(INTERRUPTED)
            if case == "receipt_changed":
                dest.write_bytes(b"{}")

    def on_progress(percent, text):
        print(percent, text, flush=True)
        if percent == 92 and case == "rollback_changed":
            saved = stage / PREVIOUS_TARGET
            saved.unlink()
            with saved.open("xb") as f:
                f.write(b"unrelated")

    with patch.object(os, "replace", on_replace), patch.object(os, "link", on_link):
        try:
            execute_odb_merge(
                request, on_progress, log=lambda line: print(line, flush=True)
            )
        except OdbMergeError as exc:
            expected = {
                "rollback_changed": "回滚副本",
                "receipt_changed": "回执发生变化",
            }.get(case)
            if not expected or expected not in str(exc):
                raise
            print(str(exc), flush=True)
            return
    if case != "normal":
        raise AssertionError(f"Unexpected publication for {case}")


def run_checks(original, restart, abaqus):
    root = Path(tempfile.mkdtemp(dir=WORK, prefix="merge-boundary-")).resolve(
        strict=True
    )
    assert root.parent == WORK
    print(root, flush=True)
    source_hashes = {str(path): digest(path) for path in (original, restart)}
    results = []
    for case in CASES:
        folder = root / case
        folder.mkdir()
        assert folder.resolve() == folder
        env = dict(os.environ)
        for name in TEMP_KEYS:
            env[name] = str(folder)
        attempt = uuid.uuid4().hex
        target = folder / "test_joined.odb"
        receipt = target.with_suffix(f".{attempt}.merge-validation.json")
        stage = folder / (".abasub-odb-merge-" + attempt)
        shutil.copyfile(original, target)
        request = OdbMergeRequest(
            original,
            restart,
            target,
            abaqus_command=abaqus,
            conflict_policy=MergeConflictPolicy.OVERWRITE,
            attempt_id=attempt,
        )
        with (folder / "worker.log").open("xb") as log:
            result = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-X",
                    "utf8",
                    "-m",
                    "tests.abaqus.verify_merge_publication",
                    str(original),
                    str(restart),
                    "--abaqus",
                    abaqus,
                    "--case",
                    case,
                    "--attempt",
                    attempt,
                ],
                cwd=REPO,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=False,
            )
        interrupted = case in ("before_replace", "before_receipt", "after_receipt")
        assert result.returncode == (INTERRUPTED if interrupted else 0), (
            f"Check {folder / 'worker.log'}"
        )
        assert stage.exists() == interrupted
        assert receipt.exists() == (case in ("after_receipt", "normal"))
        assert {str(p): digest(p) for p in (original, restart)} == source_hashes
        before = digest(target)
        message = recover_publication(request, attempt)
        assert recover_publication(request, attempt) == message
        assert digest(target) == before
        committed = case in ("before_receipt", "after_receipt", "normal")
        assert receipt.exists() == committed
        assert ("已确认目标" in message) == committed
        if case == "before_replace":
            assert "替换前" in message
        if not committed:
            assert before == source_hashes[str(original)]
        if not interrupted and not committed:
            assert not list(folder.glob("*_original*.odb"))
        steps = []
        if committed or interrupted:
            doc = json.loads(
                (receipt if committed else stage / PREPARED_RECEIPT).read_bytes()
            )
            assert doc["attemptId"] == attempt
            steps = [(s["name"], s["frames"]) for s in doc["steps"]]
            assert (
                steps
                and "ABASUB_ODB_VALIDATION_OK"
                in (folder / "worker.log").read_text("utf8").splitlines()
            )
            for prefix, src in (("original", original), ("restart", restart)):
                assert digest(Path(doc[prefix + "Backup"])) == source_hashes[str(src)]
        if committed:
            assert before != source_hashes[str(original)]
        results.append(
            {
                "case": case,
                "sha256": before,
                "returnCode": result.returncode,
                "receipt": committed,
                "message": message,
                "steps": steps,
            }
        )
        print(case, "verified", flush=True)
    (root / "verified.json").write_text(
        json.dumps(
            {"inputs": source_hashes, "cases": results}, ensure_ascii=False, indent=2
        ),
        encoding="utf8",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("restart", type=Path)
    parser.add_argument("--abaqus", required=True)
    parser.add_argument("--case", choices=CASES, help=argparse.SUPPRESS)
    parser.add_argument("--attempt", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (
        not __debug__
        or WORK.resolve(strict=True) != WORK
        or WORK.drive.upper().endswith("C:")
    ):
        raise ValueError("Use a non-C project and an assertion-enabled Python")
    original, restart = fixture(args.original), fixture(args.restart)
    if args.case:
        folder = Path(os.environ["TEMP"]).resolve(strict=True)
        if (
            folder.parent.parent != WORK
            or not folder.parent.name.startswith("merge-boundary-")
            or folder.name != args.case
            or not args.attempt
            or uuid.UUID(hex=args.attempt).hex != args.attempt
            or any(
                Path(os.environ[k]).resolve(strict=True) != folder for k in TEMP_KEYS
            )
        ):
            raise ValueError("Expected a dedicated test directory")
        target = folder / "test_joined.odb"
        if target.resolve(strict=True) != target or digest(target) != digest(original):
            raise ValueError("Initial fixture mismatch")
        child(
            OdbMergeRequest(
                original,
                restart,
                target,
                abaqus_command=args.abaqus,
                conflict_policy=MergeConflictPolicy.OVERWRITE,
                attempt_id=args.attempt,
            ),
            args.case,
        )
    else:
        run_checks(original, restart, args.abaqus)


if __name__ == "__main__":
    main()
