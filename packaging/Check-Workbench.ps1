#requires -Version 5.1
# Run with Windows PowerShell -NoProfile -STA -File from a trusted, complete release.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$WorkDirectory,
    [switch]$FilesOnly
)

$ErrorActionPreference = 'Stop'
$bundle = [IO.DirectoryInfo]::new($PSScriptRoot)
$parent = Get-Item -LiteralPath $WorkDirectory -Force
if ($parent -isnot [IO.DirectoryInfo] -or $parent.FullName -notmatch '^[A-Za-z]:\\' -or
    ($parent.FullName + '\').StartsWith($bundle.FullName + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw '请指定程序目录以外的本地工作文件夹。'
}
for ($dir = $parent; $dir; $dir = $dir.Parent) {
    if ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '工作路径不能经过目录联接或符号链接。' }
}
$run = $parent.CreateSubdirectory('workbench-check-' + [guid]::NewGuid().ToString('N')).FullName
$receipt = Join-Path $run 'report.json'
Write-Host "检查报告 $receipt"
$report = [ordered]@{
    schemaVersion = 1
    startedUtc = [datetime]::UtcNow.ToString('o')
    scope = if ($FilesOnly) { 'files' } else { 'files-and-startup' }
    status = 'running'
    stage = 'environment'
    windowsBuild = [Environment]::OSVersion.Version.ToString()
    powershell = $PSVersionTable.PSVersion.ToString()
    is64Bit = [Environment]::Is64BitProcess
    cleanMachine = 'not-assessed'
    filesVerified = 0
    checks = @()
    pages = @()
}
$front = 'AbaqusTools.WinUI.exe'
$back = 'control-plane/AbaqusTools.ControlPlane.exe'
$verifiedModules = @{}
$cases = @(
    @('新建作业', 'NewJob', 'JobNameTextBox', 'InputPathTextBox'),
    @('作业队列', 'JobQueue', 'AddCandidateFilesButton', 'CandidateSummaryText'),
    @('作业概览', 'JobOverview', 'StatusSummaryText', 'ElapsedSummaryText'),
    @('计算资源', 'ComputeResources', 'LocalStatusText', 'RemoteSummaryText'),
    @('重启动链', 'RestartChain', 'ChainSummaryText', 'RefreshButton'),
    @('ODB 合并', 'OdbMerge', 'MergeModeComboBox', 'GraphSummaryText'),
    @('ODB 后处理', 'OdbPostprocessing', 'DiscoverButton', 'OdbList'),
    @('结果浏览', 'ResultBrowser', 'RefreshScopesButton', 'ResultList')
)

function Save-Report {
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $receipt -Encoding UTF8
}

function Get-PackageHash([string]$File) {
    $hash = [Security.Cryptography.SHA256]::Create()
    $stream = [IO.File]::OpenRead($File)
    try {
        return [BitConverter]::ToString($hash.ComputeHash($stream)).Replace('-', '').ToLowerInvariant()
    } finally {
        $stream.Dispose()
        $hash.Dispose()
    }
}

function Test-Package {
    $report.stage = 'manifest'
    $manifestFile = Join-Path $bundle.FullName 'release-manifest.json'
    if ((Get-Item -LiteralPath $manifestFile).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw '清单为链接。' }
    $m = Get-Content -LiteralPath $manifestFile -Raw -Encoding UTF8 | ConvertFrom-Json
    if (($m.schemaVersion -isnot [int] -and $m.schemaVersion -isnot [long]) -or $m.schemaVersion -ne 1 -or
        $m.architecture -isnot [string] -or $m.architecture -cne 'win-x64' -or
        $m.sourceDirty -isnot [bool] -or $m.sourceDirty -or
        $m.sourceCommit -isnot [string] -or $m.sourceCommit -cnotmatch '^[a-f0-9]{40}$') {
        throw '需要正式的 Windows x64 源码清单。'
    }
    $report.sourceCommit = $m.sourceCommit
    $report.manifestSha256 = Get-PackageHash $manifestFile
    $expected = @{}
    foreach ($entry in $m.files.PSObject.Properties) {
        if (($entry.Value.bytes -isnot [int] -and $entry.Value.bytes -isnot [long]) -or
            $entry.Value.sha256 -isnot [string] -or $entry.Value.sha256 -cnotmatch '^[a-f0-9]{64}$') {
            throw '清单文件大小或摘要格式错误。'
        }
        $expected.Add($entry.Name, $entry.Value)
    }
    $required = @($front, $back, 'Check-Workbench.ps1', 'AbaqusTools.WinUI.pri', 'App.xbf', 'MainWindow.xbf',
        'coreclr.dll', 'hostfxr.dll', 'Microsoft.UI.Xaml.dll',
        'Help/index.html', 'Help/docs/INDEX.html', 'Help/docs/repowiki/postprocessor.html',
        'Help/manual.css', 'Help/manual.js', 'Help/search.js')
    foreach ($route in 'new-job','job-queue','job-overview','compute-resources','restart-chain',
                        'odb-merge','odb-postprocessing','result-browser') {
        $required += "Help/$route.html"
    }
    foreach ($case in $cases) { $required += "Pages/$($case[1])Page.xbf" }
    foreach ($name in $required) {
        if ($expected[$name].bytes -le 0) { throw "清单缺少必要文件 $name" }
    }
    # Enumerate actual children. Never open a path supplied by the manifest.
    $report.stage = 'files'
    $pending = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $pending.Push($bundle)
    while ($pending.Count) {
        foreach ($item in $pending.Pop().EnumerateFileSystemInfos()) {
            $name = $item.FullName.Substring($bundle.FullName.Length + 1).Replace('\', '/')
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "程序目录中有链接 $name" }
            if ($item -is [IO.DirectoryInfo]) { $pending.Push($item); continue }
            if ($name -eq 'release-manifest.json') { continue }
            $entry = $expected[$name]
            if (!$entry) { throw "发现未列入清单的文件 $name" }
            if ($entry.bytes -ne $item.Length -or $entry.sha256 -ne (Get-PackageHash $item.FullName)) {
                throw "文件校验失败 $name"
            }
            if ($item.Extension -in '.dll', '.pyd') { $verifiedModules.Add($item.FullName, $name) }
            $expected.Remove($name)
            $report.filesVerified++
        }
    }
    if ($expected.Count) { throw "缺少文件，共 $($expected.Count) 项。" }
    Write-Host "已核对 $($report.filesVerified) 份文件。"
}

function Start-CheckProcess([string]$Relative, [string]$Arguments) {
    $info = [Diagnostics.ProcessStartInfo]::new((Join-Path $bundle.FullName $Relative), $Arguments)
    $info.WorkingDirectory = $run
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $envs = $info.EnvironmentVariables
    foreach ($key in @($envs.Keys)) {
        if ($key -match '^(ABAQUS_TOOLS_|PYTHON|DOTNET_|VIRTUAL_ENV|CONDA_)') { $envs.Remove($key) }
    }
    $envs['PATH'] = "$env:SystemRoot\System32;$env:SystemRoot;$env:SystemRoot\System32\Wbem"
    foreach ($key in 'TEMP','TMP','TMPDIR','ABQ_TMPDIR') { $envs[$key] = $run }
    $envs['MPLCONFIGDIR'] = "$run\mpl"
    $envs['ABAQUS_TOOLS_PROFILE_DIR'] = "$run\profile"
    $envs['ABAQUS_SUBMITTER_DATA_DIR'] = "$run\profile\submitter"
    $envs['ABAQUS_POSTPROCESSOR_DATA_DIR'] = "$run\profile\postprocessor"
    return [Diagnostics.Process]::Start($info)
}

function Test-Dependencies {
    $report.stage = 'dependencies'
    Save-Report
    $probe = Start-CheckProcess $back ('--check-bundle "' + $run + '"')
    $report.probePid = $probe.Id
    Save-Report
    if (!$probe.WaitForExit(120000) -or $probe.ExitCode -ne 0) { throw '随包后台依赖检查未正常结束。' }
    $evidence = @(Get-ChildItem -LiteralPath $run -Directory -Filter 'bundle-probe-*')
    if ($evidence.Count -ne 1) { throw '未找到本次唯一的依赖检查结果。' }
    $summary = Get-Content -LiteralPath "$($evidence[0].FullName)\verification.json" -Encoding UTF8 -Raw | ConvertFrom-Json
    if (!$summary.frozen -or $summary.executable -ne (Join-Path $bundle.FullName $back) -or
        $summary.worker_script_count -lt 1) { throw '无法确认随包后台来源。' }
    foreach ($name in 'defaults','worker-assets','gif','agg-plot','xlsx-preview','ssh-crypto','qt-free') {
        if ($summary.checks -notcontains $name) { throw "缺少依赖检查 $name" }
        $report.checks += $name
    }
    Write-Host '随包后台依赖检查通过。'
}

function Wait-Check([scriptblock]$Condition, [int]$Seconds = 25) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    do {
        if ($client.HasExited) { throw '工作台提前退出。' }
        $value = & $Condition
        if ($value) { return $value }
        Start-Sleep -Milliseconds 200
    } while ($clock.Elapsed.TotalSeconds -lt $Seconds)
    throw "等待超时 $($report.stage)"
}

function Get-Component([string]$Id) {
    $condition = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::AutomationIdProperty, $Id)
    return $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $condition)
}

function Test-RuntimeOrigins($ClientModules, $BackendModules, $Verified) {
    # Match the actual full paths recorded during the inventory check, not just a
    # filename or directory prefix. Ignore unrelated OS, driver and shell modules.
    $origins = [ordered]@{ coreClr = $false; winUI = $false; python = $false; pythonExtensions = 0 }
    foreach ($module in $ClientModules) {
        $name = $module.ModuleName
        if ($name -notin 'coreclr.dll','Microsoft.UI.Xaml.dll','Microsoft.WindowsAppRuntime.dll','hostfxr.dll','hostpolicy.dll') {
            continue
        }
        if ($Verified[$module.FileName] -ne $name) { throw "前台未使用随包组件 $name" }
        if ($name -eq 'coreclr.dll') { $origins.coreClr = $true }
        if ($name -eq 'Microsoft.UI.Xaml.dll') { $origins.winUI = $true }
    }
    foreach ($module in $BackendModules) {
        $name = $module.ModuleName
        $extension = $name -like '*.pyd'
        if (!$extension -and $name -notmatch '^python3\d*t?(_d)?\.dll$') { continue }
        $relative = $Verified[$module.FileName]
        if ($relative -notlike 'control-plane/_internal/*' -or [IO.Path]::GetFileName($relative) -ne $name) {
            throw '后台加载了未通过随包校验的 Python 组件。'
        }
        if ($extension) { $origins.pythonExtensions++ }
        elseif ($name -match '^python3\d+t?\.dll$') { $origins.python = $true }
    }
    if (!$origins.coreClr -or !$origins.winUI -or !$origins.python -or !$origins.pythonExtensions) {
        throw '无法确认随包 .NET、WinUI、Python 及扩展的加载来源。'
    }
    return $origins
}

function Test-Desktop([switch]$Reopen) {
    $prefix = ''
    $attempt = $report
    if ($Reopen) {
        $prefix = 'reopen/'
        $report.stage = 'reopen/session'
        $report.reopen = [ordered]@{}
        $attempt = $report.reopen
        Save-Report
        $session = Get-Content -LiteralPath "$run\profile\workbench-session.json" -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($session.LastRoute -isnot [string] -or $session.LastRoute -cne 'result-browser') {
            throw '关窗后未保存结果浏览页。'
        }
    }
    $report.stage = $prefix + 'window'
    Save-Report
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $window = $server = $null
    $descriptor = "$run\profile\runtime\control-plane.json"
    $client = Start-CheckProcess $front ''
    $attempt.clientPid = $client.Id
    try {
        Save-Report
        $match = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ProcessIdProperty, $client.Id)
        $window = Wait-Check {
            [Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children, $match) |
                Where-Object { $_.Current.ClassName -eq 'WinUIDesktopWin32WindowClass' -and $_.Current.Name -like '*Abaqus*' } |
                Select-Object -First 1
        } 120
        if ($client.Path -ne (Join-Path $bundle.FullName $front)) { throw '工作台路径不一致。' }
        $report.stage = $prefix + 'connection'
        Save-Report
        $null = Wait-Check { (Get-Component ControlPlaneStatusText).Current.Name -like '*已连接*' } 60
        $connection = Get-Content -LiteralPath $descriptor -Raw -Encoding UTF8 | ConvertFrom-Json
        $process = Get-Process -Id $connection.pid
        if ($connection.host -ne '127.0.0.1' -or $process.Path -ne (Join-Path $bundle.FullName $back) -or
            $process.StartTime -lt $client.StartTime) { throw '无法确认本次随包后台。' }
        $server = $process
        $attempt.backendPid = $server.Id
        $report.stage = $prefix + 'navigation'
        Save-Report
        $nav = Wait-Check { Get-Component TopNavMenuItemsHost }
        $tabType = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,
            [Windows.Automation.ControlType]::TabItem)
        $tabs = $nav.FindAll([Windows.Automation.TreeScope]::Descendants, $tabType)
        if ($tabs.Count -ne $cases.Count) { throw '页面数量不一致。请确认屏幕可容纳完整工作台。' }
        $start = if ($Reopen) { $cases.Count - 1 } else { 0 }
        for ($index = $start; $index -lt $cases.Count; $index++) {
            $title, $page, $first, $second = $cases[$index]
            $report.stage = $prefix + "page/$page"
            Save-Report
            $tab = $tabs[$index]
            if ($tab.Current.Name -ne $title) { throw "缺少预期页面 $title" }
            $choice = $tab.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern)
            # On the second launch the workbench must restore this tab itself.
            if (!$Reopen) { $choice.Select() }
            $null = Wait-Check {
                $choice.Current.IsSelected -and (Get-Component WindowTitleText).Current.Name -eq "Abaqus Workbench — $title" -and
                (Get-Component $first) -and (Get-Component $second)
            }
            if ($Reopen) {
                $attempt.restoredPage = $title
                Write-Host "已重新打开并自动恢复 $title"
            } else {
                $report.pages += $title
                Write-Host "已打开 $title"
            }
        }
        if ($server.HasExited -or (Get-Component ControlPlaneStatusText).Current.Name -notlike '*已连接*') {
            throw '检查页面时后台连接已丢失。'
        }
        $report.stage = $prefix + 'runtime-origins'
        Save-Report
        $client.Refresh()
        $server.Refresh()
        $attempt.runtimeOrigins = Test-RuntimeOrigins $client.Modules $server.Modules $verifiedModules
        Write-Host "已确认随包 .NET、WinUI、Python 和 $($attempt.runtimeOrigins.pythonExtensions) 个 Python 扩展。"
        $report.stage = $prefix + 'shutdown'
        Save-Report
    } finally {
        if ($window -and !$client.HasExited -and $window.Current.ProcessId -eq $client.Id) {
            $window.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close()
        }
        $attempt.clientExited = $client.WaitForExit(30000)
        if ($server) { $attempt.backendExited = $server.WaitForExit(30000) }
        $attempt.descriptorRemoved = !(Test-Path -LiteralPath $descriptor)
    }
    if (!$attempt.clientExited -or !$attempt.backendExited -or !$attempt.descriptorRemoved -or $client.ExitCode -ne 0) {
        throw '前台或后台未正常关闭。请先检查测试进程，勿重复启动。'
    }
}

try {
    if (!$report.is64Bit) { throw '请使用 64 位 Windows PowerShell。' }
    Test-Package
    if (!$FilesOnly) {
        Test-Dependencies
        Test-Desktop
        Test-Desktop -Reopen
    }
    $report.stage = 'complete'
    $report.status = 'passed'
} catch {
    # Leave exception details in the console. Do not copy paths or descriptors into the shareable receipt.
    $report.status = 'failed'
    $report.errorType = $_.Exception.GetType().Name
    Write-Warning $_.Exception.Message
} finally {
    $report.endedUtc = [datetime]::UtcNow.ToString('o')
    Save-Report
}
if ($report.status -ne 'passed') { exit 1 }
Write-Host "检查完成 $($report.scope)"
exit 0
