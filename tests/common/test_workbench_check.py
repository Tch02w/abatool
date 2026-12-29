"""Real Windows PowerShell file checks on inert payloads. No app or solver is needed."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[2]
pytestmark = pytest.mark.skipif(os.name != "nt", reason="Windows PowerShell 5.1 is required")


@pytest.fixture
def package(tmp_path):
    folder = tmp_path / "移动后的 工作台"
    folder.mkdir()
    script = ROOT / "packaging/Check-Workbench.ps1"
    assert script.read_bytes().startswith(b"\xef\xbb\xbf"), "Windows PowerShell needs UTF-8 BOM"
    shutil.copy2(script, folder)
    for name in ("AbaqusTools.WinUI.exe", "control-plane/AbaqusTools.ControlPlane.exe", "AbaqusTools.WinUI.pri",
                 "coreclr.dll", "hostfxr.dll", "Microsoft.UI.Xaml.dll", "docs/本机[说明].md"):
        path = folder / name
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(b"inert")
    project = ROOT / "winui/AbaqusTools.WinUI"
    for directory in (project, project / "Pages", project / "Controls"):
        for source in directory.glob("*.xaml"):
            path = folder / source.relative_to(project).with_suffix(".xbf")
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"resource")
    entries = {
        path.relative_to(folder).as_posix(): {
            "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        } for path in folder.rglob("*") if path.is_file()
    }
    payload = {"sourceCommit": "a" * 40, "sourceDirty": False, "architecture": "win-x64",
               "schemaVersion": 1, "files": entries}
    return folder, payload


def run_check(folder, manifest, work, *, files_only):
    (folder / "release-manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    args = [str(shell), "-NoProfile", "-STA", "-NonInteractive", "-File", str(folder / "Check-Workbench.ps1"),
            "-WorkDirectory", str(work)]
    if files_only:
        args.append("-FilesOnly")
    result = subprocess.run(args, cwd=work, capture_output=True, timeout=45, check=False)
    return result.returncode, result.stdout + result.stderr


def test_files_only_is_repeatable_and_does_not_enter_runtime(package, tmp_path):
    folder, manifest = package
    for _ in range(2):
        code, output = run_check(folder, manifest, tmp_path, files_only=True)
        assert code == 0, output
    reports = list(tmp_path.glob("workbench-check-*/report.json"))
    assert len(reports) == 2
    for path in reports:
        report = json.loads(path.read_text(encoding="utf-8-sig"))
        assert report["status"] == "passed" and report["scope"] == "files"
        assert report["cleanMachine"] == "not-assessed" and report["pages"] == report["checks"] == []
        assert report["filesVerified"] == len(manifest["files"])
        assert report["sourceCommit"] == manifest["sourceCommit"]
        assert report["manifestSha256"] == hashlib.sha256((folder / "release-manifest.json").read_bytes()).hexdigest()
        assert list(path.parent.iterdir()) == [path]
        assert str(tmp_path) not in json.dumps(report, ensure_ascii=False)
        assert "clientPid" not in report and "probePid" not in report
        assert "runtimeOrigins" not in report


@pytest.mark.parametrize("fault", ["dirty", "empty-page", "missing", "extra", "same-size", "traversal", "bad-hash"])
def test_bad_release_stops_before_startup(package, tmp_path, fault):
    folder, manifest = package
    if fault == "dirty":
        manifest["sourceDirty"] = True
    elif fault == "empty-page":
        page = "Pages/JobQueuePage.xbf"
        (folder / page).write_bytes(b"")
        manifest["files"][page] = {"bytes": 0, "sha256": hashlib.sha256(b"").hexdigest()}
    elif fault == "missing":
        (folder / "docs/本机[说明].md").unlink()
    elif fault == "extra":
        (folder / "unlisted.dll").write_bytes(b"extra")
    elif fault == "same-size":
        (folder / "AbaqusTools.WinUI.exe").write_bytes(b"wrong")
    elif fault == "traversal":
        (tmp_path / "other.dll").write_bytes(b"inert")
        manifest["files"]["../other.dll"] = manifest["files"]["coreclr.dll"]
    elif fault == "bad-hash":
        manifest["files"]["coreclr.dll"]["sha256"] = []
    code, output = run_check(folder, manifest, tmp_path, files_only=False)
    assert code != 0
    reports = list(tmp_path.glob("workbench-check-*/report.json"))
    assert len(reports) == 1, output
    report = json.loads(reports[0].read_text(encoding="utf-8-sig"))
    assert report["status"] == "failed" and report["stage"] in {"files", "manifest"}
    assert "clientPid" not in report and "probePid" not in report


def test_report_directory_cannot_pollute_installation(package):
    folder, manifest = package
    code, _ = run_check(folder, manifest, folder / "docs", files_only=True)
    assert code != 0
    assert not list(folder.rglob("workbench-check-*"))


def test_runtime_origins_require_exact_verified_modules(tmp_path):
    # Exercise the shipping PowerShell function without starting a process from the mock package.
    source = (ROOT / "packaging/Check-Workbench.ps1").read_text(encoding="utf-8-sig")
    start = source.index("function Test-RuntimeOrigins(")
    helper = source[start:source.index("\nfunction ", start + 1)]
    script = tmp_path / "origins.ps1"
    script.write_text("$ErrorActionPreference = 'Stop'\n" + helper + r"""
$base = Join-Path $PSScriptRoot '测试 [A+B]'
$internal = 'control-plane/_internal'
$inventory = @{}
function New-ModuleRecord([string]$Relative, [string]$Root = $base) {
    $path = [IO.Path]::GetFullPath((Join-Path $Root $Relative))
    if ($Root -eq $base) { $inventory[$path] = $Relative }
    return [pscustomobject]@{ ModuleName = [IO.Path]::GetFileName($path); FileName = $path }
}
$core = New-ModuleRecord 'coreclr.dll'
$xaml = New-ModuleRecord 'Microsoft.UI.Xaml.dll'
$stub = New-ModuleRecord "$internal/python3.dll"
$python = New-ModuleRecord "$internal/python314.dll"
$extension = New-ModuleRecord "$internal/PIL/_imaging.pyd"
$system = New-ModuleRecord 'kernel32.dll' "$base-other"
$client = @($core, $xaml, $system)
$server = @($python, $stub, $extension, $system)
$core.FileName = $core.FileName.ToUpperInvariant()
$result = Test-RuntimeOrigins $client $server $inventory
if (!$result.coreClr -or !$result.winUI -or !$result.python -or $result.pythonExtensions -ne 1) { throw 'invalid origins' }
function Assert-Rejected($Front, $Back) {
    try { $null = Test-RuntimeOrigins $Front $Back $inventory } catch { return }
    throw 'Unexpected acceptance'
}
Assert-Rejected @($core) $server
Assert-Rejected @($xaml) $server
Assert-Rejected $client @($stub, $extension)
Assert-Rejected $client @($python)
Assert-Rejected $client @($python, (New-ModuleRecord 'unrelated/extra.pyd'))
foreach ($name in 'coreclr.dll','hostfxr.dll','Microsoft.UI.Xaml.dll','Microsoft.WindowsAppRuntime.dll') {
    Assert-Rejected ($client + (New-ModuleRecord $name "$base-other")) $server
}
foreach ($name in 'python3.dll','python313.dll','_imaging.pyd') {
    Assert-Rejected $client ($server + (New-ModuleRecord $name "$base-other"))
}
""", encoding="utf-8-sig")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(script)], cwd=tmp_path,
                   timeout=30, check=True)


def test_installed_desktop_check_requires_matching_complete_receipt(monkeypatch, package):
    monkeypatch.syspath_prepend(str(ROOT / "packaging"))
    from verify_installer import check_desktop_receipt, digest, verified_bundle

    folder, payload = package
    name = "control-plane/_internal/pkg/module.pyd"
    extension = folder / name
    extension.parent.mkdir(parents=True)
    extension.write_bytes(b"inert")
    payload["files"][name] = {"bytes": extension.stat().st_size, "sha256": digest(extension)}
    path = folder / "release-manifest.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    manifest, installed = verified_bundle(folder, require_ui_resources=False)
    assert set(installed) == set(manifest["files"]) | {"release-manifest.json"}
    build = {"bundleSourceCommit": payload["sourceCommit"], "bundleManifestSha256": digest(path)}
    origins = {"coreClr": True, "winUI": True, "python": True, "pythonExtensions": 1}
    receipt = {
        "schemaVersion": 1, "scope": "files-and-startup", "status": "passed", "stage": "complete",
        "filesVerified": len(payload["files"]), "is64Bit": True, "runtimeOrigins": origins,
        "sourceCommit": build["bundleSourceCommit"], "manifestSha256": build["bundleManifestSha256"],
        "checks": ["defaults", "worker-assets", "gif", "agg-plot", "xlsx-preview", "ssh-crypto", "qt-free"],
        "pages": ["新建作业", "作业队列", "作业概览", "计算资源", "重启动链", "ODB 合并", "ODB 后处理", "结果浏览"],
        "clientExited": True, "backendExited": True, "descriptorRemoved": True,
    }
    check_desktop_receipt(receipt, build, manifest)
    for key, invalid in (("scope", "files"), ("status", "failed"), ("stage", "shutdown"), ("sourceCommit", "f" * 40),
                         ("schemaVersion", True), ("is64Bit", 1), ("filesVerified", 1), ("filesVerified", len(installed)),
                         ("runtimeOrigins", None),
                         ("runtimeOrigins", dict(origins, coreClr=False)), ("runtimeOrigins", dict(origins, winUI=1)),
                         ("runtimeOrigins", dict(origins, python=False)), ("runtimeOrigins", dict(origins, pythonExtensions=0)),
                         ("runtimeOrigins", dict(origins, pythonExtensions=2)), ("runtimeOrigins", dict(origins, pythonExtensions=True)),
                         ("manifestSha256", "a" * 64), ("checks", receipt["checks"][1:]), ("pages", receipt["pages"][:-1]),
                         ("clientExited", False), ("backendExited", False), ("descriptorRemoved", False)):
        with pytest.raises(ValueError, match="Incomplete or mismatched"):
            check_desktop_receipt(dict(receipt, **{key: invalid}), build, manifest)
