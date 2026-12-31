"""Exercise test-identity installers only, under a fresh GPTWork directory."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from uuid import uuid4

import psutil
from build_installer import APP_ID, ROOT, digest, verified_bundle


def registered(app_id):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            "Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + app_id + "_is1",
                            access=winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, "InstallLocation")[0]
    except FileNotFoundError:
        return None


def shortcut_path(app_id):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders") as key:
        programs = Path(winreg.QueryValueEx(key, "Programs")[0])
    return programs / f"Abaqus Workbench Test {app_id.rsplit('.', 1)[1]}.lnk"


class OwnedProcesses:
    def __init__(self):
        self.known = {}

    def observe(self, process):
        try:
            parent = psutil.Process(process.pid)
            for item in [parent, *parent.children(recursive=True)]:
                self.known[item.pid] = item.create_time()
        except psutil.NoSuchProcess:
            pass

    def live(self):
        result = []
        for pid, created in self.known.items():
            try:
                item = psutil.Process(pid)
                if abs(item.create_time() - created) < .001:
                    result.append(item)
            except psutil.NoSuchProcess:
                pass
        return result

    def stop_owned(self):
        _, unfinished = psutil.wait_procs(self.live(), timeout=10)
        forced = [item.pid for item in unfinished]
        for item in reversed(unfinished):
            try:
                item.terminate()
            except psutil.NoSuchProcess:
                pass
        _, alive = psutil.wait_procs(self.live(), timeout=10)
        return forced, [item.pid for item in alive]


def run(arguments, log_path, owners, *, environment=None, timeout=180):
    with log_path.open("wb") as stream:
        process = subprocess.Popen([str(a) for a in arguments], stdout=stream, stderr=subprocess.STDOUT,
                                   env=environment, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + timeout
        while process.poll() is None:
            owners.observe(process)
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Owned command exceeded {timeout}s: {log_path}")
            time.sleep(.1)
        return process.returncode


def installed_hashes(target, report, *, require_ui_resources=True):
    payload = target / "versions" / report["payloadId"]
    manifest, entries = verified_bundle(payload, require_ui_resources=require_ui_resources)
    assert manifest["sourceCommit"] == report["bundleSourceCommit"]
    assert entries["release-manifest.json"]["sha256"] == report["bundleManifestSha256"]


def user_data_hashes(work):
    """Inventory isolated application data after its owning backend has stopped."""
    result = {}
    for name in ("data", "post-data", "installed-host", "upgrade-profile"):
        for path in sorted((work / name).rglob("*")):
            if path.is_file():
                assert path.resolve().is_relative_to(work.resolve()), "Data escaped the isolated test directory"
                result[path.relative_to(work).as_posix()] = digest(path)
    return result


def check_saved_session(profile: Path, job: str, directory: Path):
    """Check what the installed application saved, independently of the UI observations."""
    session = profile / "workbench-session.json"
    if session.resolve() != session or (profile / "runtime/control-plane.json").exists():
        raise ValueError("Unexpected session location or backend still active")
    state = json.loads(session.read_text(encoding="utf-8-sig"))
    pages = state.get("Pages") if isinstance(state, dict) else None
    fields = {"new-job": {"JobNameTextBox": job},
              "result-browser": {"RootTextBox": str(directory), "ShowInternalCheckBox": "true"}}
    if not isinstance(pages, dict) or state.get("LastRoute") != "result-browser":
        raise ValueError("Missing pages or incorrect startup page")
    for page, expected in fields.items():
        values = pages.get(page)
        if not isinstance(values, dict) or not expected.items() <= values.items():
            raise ValueError(f"Unexpected saved fields on {page}")
    return digest(session)


def exercise_upgrade_session(work, payload, owners, *, restore):
    profile = work / "upgrade-profile"
    directory = work / "验收 结果"
    job = "Upgrade_" + work.name.rsplit("-", 1)[-1]
    phase = "restore" if restore else "save"
    if not restore:
        profile.mkdir()
        directory.mkdir()
    if any(path.resolve() != path or not path.is_dir() for path in (profile, directory, payload)):
        raise ValueError("Expected isolated upgrade paths")
    if restore:
        check_saved_session(profile, job, directory)
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith(("ABAQUS_TOOLS_", "PYTHON", "DOTNET_"))}
    environment.update(ABAQUS_TOOLS_PROFILE_DIR=str(profile),
                       ABAQUS_SUBMITTER_DATA_DIR=str(profile / "submitter"),
                       ABAQUS_POSTPROCESSOR_DATA_DIR=str(profile / "postprocessor"))
    for key in ("TEMP", "TMP", "TMPDIR", "ABQ_TMPDIR"):
        environment[key] = str(work)
    log = work / f"session-{phase}.log"
    script = Path(__file__).with_name("verify_upgrade_session.ps1")
    powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    code = run([powershell, "-NoProfile", "-STA", "-NonInteractive", "-File", script,
                "-Payload", payload, "-Phase", phase, "-Job", job, "-Directory", directory],
               log, owners, environment=environment, timeout=240)
    if code != 0 or b"SESSION_OK " + phase.encode() not in log.read_bytes().splitlines():
        raise RuntimeError(f"Desktop session {phase} failed, see {log}")
    return check_saved_session(profile, job, directory)


def check_install_log(path, *, historical=False):
    log = path.read_text(encoding="utf-8-sig")
    if "Installation process succeeded." not in log:
        raise ValueError(f"Installer did not log completion: {path}")
    errors = log.count("Exception message:")
    suppressed = log.count("for suppressed message box")
    if (errors or suppressed) and not historical:
        raise ValueError(f"Installer reported {errors} exceptions and {suppressed} suppressed dialogs: {path}")
    return {"exceptions": errors, "suppressedDialogs": suppressed}


def check_desktop_receipt(receipt, build, manifest):
    # The installer also ships release-manifest.json. The desktop checker
    # hashes it separately and counts only the files listed inside it.
    entries = manifest["files"]
    expected_pages = ["新建作业", "作业队列", "作业概览", "计算资源", "重启动链", "ODB 合并", "ODB 后处理", "结果浏览"]
    expected_checks = ["defaults", "worker-assets", "gif", "agg-plot", "xlsx-preview", "ssh-crypto", "qt-free"]
    extensions = sum(path.lower().startswith("control-plane/_internal/") and path.lower().endswith(".pyd")
                     for path in entries)

    def complete_launch(attempt):
        origins = attempt.get("runtimeOrigins")
        return (isinstance(origins, dict)
                and all(origins.get(key) is True for key in ("coreClr", "winUI", "python"))
                and type(origins.get("pythonExtensions")) is int and 0 < origins["pythonExtensions"] <= extensions
                and all(attempt.get(key) is True for key in ("clientExited", "backendExited", "descriptorRemoved")))

    reopen = receipt.get("reopen")
    if (type(receipt.get("schemaVersion")) is not int or receipt["schemaVersion"] != 1
            or receipt.get("scope") != "files-and-startup" or receipt.get("is64Bit") is not True
            or type(receipt.get("filesVerified")) is not int or receipt["filesVerified"] != len(entries)
            or not complete_launch(receipt)
            or not isinstance(reopen, dict) or reopen.get("restoredPage") != expected_pages[-1]
            or not complete_launch(reopen)
            or receipt.get("status") != "passed" or receipt.get("stage") != "complete"
            or receipt.get("sourceCommit") != build["bundleSourceCommit"]
            or receipt.get("manifestSha256") != build["bundleManifestSha256"]
            or receipt.get("pages") != expected_pages or receipt.get("checks") != expected_checks):
        raise ValueError("Incomplete or mismatched installed desktop check")


def verify(old_report, new_report, host, *, legacy_old=False, check_desktop=False):
    if not __debug__:
        raise RuntimeError("Installer acceptance requires Python assertions")
    reports = [json.loads(path.read_text(encoding="utf-8")) for path in (old_report, new_report)]
    old, new = reports
    # Old test installers predate the XAML publishing fix. Only their exact
    # historical inventory may be accepted; new payloads always use the full gate.
    verified_bundle(Path(old["bundle"]), require_ui_resources=not legacy_old)
    new_manifest, _ = verified_bundle(Path(new["bundle"]))
    if check_desktop and "Check-Workbench.ps1" not in new_manifest["files"]:
        raise ValueError("New payload does not include the desktop check")
    for report in reports:
        assert report["testOnly"] and report["status"] == "compiled"
        assert report["appId"].startswith(APP_ID + ".Test.")
        assert digest(Path(report["installer"])) == report["sha256"]
    assert old["appId"] == new["appId"] and old["payloadId"] != new["payloadId"]
    assert registered(new["appId"]) is None, "Test identity is already installed; do not overwrite it"
    shortcut = shortcut_path(new["appId"])
    assert not shortcut.exists(), "Test shortcut already exists; do not overwrite it"
    # A pytest-created directory can be private to another Windows build account.
    # Fail before installing anything if the selected production client cannot run.
    host_check = subprocess.run([str(host), "--command-state-checks"], cwd=ROOT, capture_output=True,
                                timeout=60, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    work = ROOT / "GPTWork" / f"installer-lifecycle-{uuid4().hex[:12]}"
    work.mkdir()
    target = work / "中文 安装目录"
    foreign = work / "foreign"
    foreign.mkdir()
    (foreign / "keep.txt").write_bytes(b"unrelated directory")
    owners = OwnedProcesses()
    report = {"status": "running", "work": str(work), "target": str(target), "appId": new["appId"],
              "oldInstaller": str(old_report), "newInstaller": str(new_report), "steps": [],
              "hostExecutable": str(host), "hostSha256": digest(host),
              "hostPreflight": host_check.stdout.decode("utf-8", errors="replace").strip(),
              "solverStarted": False, "nativeWindowOpened": False, "legacyOldInventoryOnly": legacy_old}
    print(f"VERIFICATION_DIRECTORY={work}", flush=True)

    def step(name):
        report["steps"].append(name)
        (work / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(name, flush=True)

    def install(build, path, label):
        return run([build["installer"], "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-",
                    f"/DIR={path}", f"/LOG={work / (label + '.log')}"], work / (label + "-process.log"), owners)

    def check_shortcut(build, label):
        assert shortcut.is_file()
        log = work / (label + "-shortcut.log")
        command = ("[Console]::OutputEncoding=[Text.UTF8Encoding]::new(); "
                   "$link=(New-Object -ComObject WScript.Shell).CreateShortcut($env:ABAQUS_TEST_SHORTCUT); "
                   "[Console]::WriteLine($link.TargetPath)")
        assert run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], log, owners,
                   environment=dict(os.environ, ABAQUS_TEST_SHORTCUT=str(shortcut))) == 0
        assert Path(log.read_text(encoding="utf-8-sig").strip()).resolve() == (
            target / "versions" / build["payloadId"] / "AbaqusTools.WinUI.exe").resolve()

    def uninstall(label):
        # The uninstaller removes registered files. Verify ownership and absolute scope first.
        resolved = target.resolve()
        assert resolved.is_relative_to(work.resolve()) and resolved != work.resolve()
        assert (resolved / ".abatool-installation").read_text() == new["appId"]
        uninstaller = resolved / "unins000.exe"
        assert uninstaller.is_file() and uninstaller.resolve().parent == resolved
        assert Path(registered(new["appId"])).resolve() == resolved
        return run([uninstaller, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                    f"/LOG={work / (label + '.log')}"], work / (label + "-process.log"), owners)

    try:
        assert install(old, foreign, "foreign-rejected") != 0
        assert (foreign / "keep.txt").read_bytes() == b"unrelated directory"
        assert not (foreign / ".abatool-installation").exists() and registered(new["appId"]) is None
        assert not shortcut.exists()
        step("foreign directory refused without registration")
        junction_target = work / "junction-target"
        junction_target.mkdir()
        link = work / "linked-directory"
        assert run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                    "New-Item -ItemType Junction -Path $env:ABAQUS_TEST_LINK -Target $env:ABAQUS_TEST_TARGET | Out-Null"],
                   work / "junction-create.log", owners,
                   environment=dict(os.environ, ABAQUS_TEST_LINK=str(link), ABAQUS_TEST_TARGET=str(junction_target))) == 0
        assert link.is_junction()
        assert install(old, link / "child", "junction-rejected") != 0
        assert list(junction_target.iterdir()) == [] and registered(new["appId"]) is None
        assert not shortcut.exists()
        step("junction ancestor refused without writing its target")
        assert install(old, target, "install-old") == 0
        assert Path(registered(new["appId"])).resolve() == target.resolve()
        installed_hashes(target, old, require_ui_resources=not legacy_old)
        check_shortcut(old, "old")
        keep = target / "用户保留数据.txt"
        keep.write_bytes(b"user content is not an installer payload")
        step("first installation and every payload digest verified")
        if check_desktop and not legacy_old:
            report["sessionBeforeUpgrade"] = exercise_upgrade_session(
                work, target / "versions" / old["payloadId"], owners, restore=False)
            step("old desktop saved a job draft and result browser settings in an isolated profile")
        descriptor = work / "runtime" / "control-plane.json"
        environment = dict(os.environ, ABAQUS_TOOLS_PROFILE_DIR=str(work),
                           ABAQUS_SUBMITTER_DATA_DIR=str(work / "data"),
                           ABAQUS_POSTPROCESSOR_DATA_DIR=str(work / "post-data"))
        executable = target / "versions" / old["payloadId"] / "control-plane" / "AbaqusTools.ControlPlane.exe"
        with (work / "backend.log").open("wb") as stream:
            backend = subprocess.Popen([str(executable), "--descriptor", str(descriptor)], env=environment,
                                       stdout=stream, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW)
            deadline = time.monotonic() + 30
            while not descriptor.exists():
                owners.observe(backend)
                assert backend.poll() is None and time.monotonic() < deadline
                time.sleep(.1)
            owners.observe(backend)
            assert install(new, target, "upgrade-busy") != 0
            assert uninstall("uninstall-busy") != 0
            assert backend.poll() is None and keep.read_bytes() == b"user content is not an installer payload"
            installed_hashes(target, old, require_ui_resources=not legacy_old)
            assert not (target / "versions" / new["payloadId"]).exists()
            step("live owned backend blocks upgrade and uninstall without termination")
            assert run([host, "--close-api", descriptor, "idle"], work / "backend-close.log", owners) == 0
            assert backend.wait(timeout=20) == 0
        before_upgrade = user_data_hashes(work)
        assert "data/scheduler_state.db" in before_upgrade, "No real application database to preserve"
        assert install(new, target, "upgrade-new") == 0
        installed_hashes(target, old, require_ui_resources=not legacy_old)
        installed_hashes(target, new)
        check_shortcut(new, "new")
        assert keep.read_bytes() == b"user content is not an installer payload"
        assert user_data_hashes(work) == before_upgrade, "Upgrade changed isolated application data"
        report["userDataBeforeUpgrade"] = before_upgrade
        step("upgrade verifies new payload and preserves previous version and user file")
        payload = target / "versions" / new["payloadId"]
        if check_desktop and not legacy_old:
            report["sessionAfterReopen"] = exercise_upgrade_session(work, payload, owners, restore=True)
            step("new desktop restored the page, job draft, result directory and internal-files option")
        profile = work / "installed-host"
        environment = dict(os.environ, ABAQUS_TOOLS_PROFILE_DIR=str(profile),
                           ABAQUS_SUBMITTER_DATA_DIR=str(profile / "submitter"),
                           ABAQUS_POSTPROCESSOR_DATA_DIR=str(profile / "postprocessor"))
        assert run([host, "--launch-bundle", payload, profile], work / "installed-host.log", owners,
                   environment=environment) == 0
        step("installed production host startup APIs and shutdown passed")
        if check_desktop:
            powershell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
            log = work / "installed-desktop.log"
            code = run([powershell, "-NoProfile", "-STA", "-NonInteractive", "-File", payload / "Check-Workbench.ps1",
                        "-WorkDirectory", work], log, owners, timeout=600)
            receipts = list(work.glob("workbench-check-*/report.json"))
            if code != 0 or len(receipts) != 1:
                raise RuntimeError(f"Installed desktop check failed, see {log}")
            evidence = json.loads(receipts[0].read_text(encoding="utf-8-sig"))
            check_desktop_receipt(evidence, new, new_manifest)
            installed_hashes(target, new)
            report.update(nativeWindowOpened=True, desktopReceipt=str(receipts[0]))
            step("installed desktop, frozen dependencies, eight pages, session restore and both shutdowns verified")
        before_uninstall = user_data_hashes(work)
        assert "installed-host/submitter/scheduler_state.db" in before_uninstall
        assert "installed-host/job-notifications.sqlite3" in before_uninstall
        assert uninstall("uninstall-final") == 0
        assert registered(new["appId"]) is None
        assert not shortcut.exists()
        assert keep.read_bytes() == b"user content is not an installer payload"
        assert not (target / "versions").exists()
        assert user_data_hashes(work) == before_uninstall, "Uninstall changed isolated application data"
        report["userDataBeforeUninstall"] = before_uninstall
        step("uninstall removes registered versions and registration while retaining user file")
        step("upgrade and uninstall retain every isolated application data file and SHA256")
        # Inspect logs after uninstall so an apparent success with hidden error dialogs
        # fails acceptance without leaving the test identity installed.
        report["oldInstallLog"] = check_install_log(work / "install-old.log", historical=legacy_old)
        report["newUpgradeLog"] = check_install_log(work / "upgrade-new.log")
        verified_bundle(Path(old["bundle"]), require_ui_resources=not legacy_old)
        verified_bundle(Path(new["bundle"]))
        report["status"] = "verified"
    except Exception as error:
        report.update(status="failed", error=f"{type(error).__name__}: {error}")
        raise
    finally:
        report["forcedCleanupPids"], report["remainingOwnedPids"] = owners.stop_owned()
        if report["status"] == "verified" and (report["forcedCleanupPids"] or report["remainingOwnedPids"]):
            report.update(status="failed", error="Successful workflow left live owned processes")
        report["ownedPids"] = list(owners.known)
        report["registrationRemaining"] = registered(new["appId"])
        (work / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    assert report["status"] == "verified" and report["registrationRemaining"] is None
    print(json.dumps(report), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("old_report", type=Path)
    parser.add_argument("new_report", type=Path)
    parser.add_argument("host", type=Path)
    parser.add_argument("--check-desktop", action="store_true",
                        help="Verify cross-version session restore (except --legacy-old), then run the installed desktop check")
    parser.add_argument("--legacy-old", action="store_true",
                        help="Verify historical old test payload inventory without claiming complete UI resources; new payload stays strict")
    args = parser.parse_args()
    verify(args.old_report, args.new_report, args.host.resolve(), legacy_old=args.legacy_old,
           check_desktop=args.check_desktop)
