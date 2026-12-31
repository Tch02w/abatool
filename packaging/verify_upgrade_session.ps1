#requires -Version 5.1
# Installer QA only. The Python driver provides a fresh, disposable profile.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Payload,
    [Parameter(Mandatory)][ValidateSet('save', 'restore')][string]$Phase,
    [Parameter(Mandatory)][string]$Job,
    [Parameter(Mandatory)][string]$Directory
)
$ErrorActionPreference = 'Stop'
$profilePath = $env:ABAQUS_TOOLS_PROFILE_DIR
$work = Split-Path -Parent $profilePath
if ($profilePath -ne "$work\upgrade-profile" -or $work -ne $env:TEMP -or
    $Directory -ne "$work\验收 结果" -or !$Payload.StartsWith("$work\中文 安装目录\versions\", [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Expected an isolated installer verification directory.'
}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
function Wait-SessionControl([scriptblock]$Test, [string]$What) {
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while (!$client.HasExited -and $timer.Elapsed.TotalSeconds -lt 40) {
        try {
            $value = & $Test
            if ($value) { return $value }
        } catch [Windows.Automation.ElementNotAvailableException] {}
        Start-Sleep -Milliseconds 100
    }
    throw "Unavailable in $Phase phase: $What"
}
function Get-SessionControl([string]$Id) {
    $filter = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::AutomationIdProperty, $Id)
    return $window.FindFirst([Windows.Automation.TreeScope]::Descendants, $filter)
}
function Show-SessionPage([string]$Title, [switch]$AlreadySelected) {
    $filter = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, $Title)
    $tab = Wait-SessionControl {
        $nav = Get-SessionControl TopNavMenuItemsHost
        if ($nav) { $nav.FindFirst([Windows.Automation.TreeScope]::Descendants, $filter) }
    } $Title
    $choice = $tab.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern)
    if (!$AlreadySelected) { $choice.Select() }
    $null = Wait-SessionControl {
        $choice.Current.IsSelected -and (Get-SessionControl WindowTitleText).Current.Name -eq "Abaqus Workbench — $Title"
    } "selected $Title"
}
function Test-SessionText([string]$Id, [string]$Expected) {
    $box = Wait-SessionControl {
        $control = Get-SessionControl $Id
        if ($control -and $control.Current.IsEnabled) { $control }
    } $Id
    $pattern = $box.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern)
    if ($Phase -eq 'save') { $pattern.SetValue($Expected) }
    $null = Wait-SessionControl { $pattern.Current.Value -ceq $Expected } "value of $Id"
}
function Test-BrowserSettings {
    $internal = Wait-SessionControl {
        $control = Get-SessionControl ShowInternalCheckBox
        if ($control -and $control.Current.IsEnabled) { $control }
    } 'internal files'
    $toggle = $internal.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if ($Phase -eq 'save') {
        if ($toggle.Current.ToggleState -ne 'Off') { throw 'Expected a fresh browser profile.' }
        $toggle.Toggle()
    }
    $null = Wait-SessionControl { $toggle.Current.ToggleState -eq 'On' } 'internal files enabled'
    Test-SessionText RootTextBox $Directory
}

$front = Join-Path $Payload 'AbaqusTools.WinUI.exe'
$descriptor = Join-Path $profilePath 'runtime\control-plane.json'
if (Test-Path -LiteralPath $descriptor) { throw 'A backend is already using the test profile.' }
$window = $server = $null
$client = Start-Process -FilePath $front -WorkingDirectory $work -WindowStyle Hidden -PassThru
try {
    $match = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ProcessIdProperty, $client.Id)
    $window = Wait-SessionControl {
        [Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children, $match) |
            Where-Object { $_.Current.ClassName -eq 'WinUIDesktopWin32WindowClass' } | Select-Object -First 1
    } 'main window'
    if ($client.Path -ne $front) { throw 'Unexpected client.' }
    $null = Wait-SessionControl { (Get-SessionControl ControlPlaneStatusText).Current.Name -like '*已连接*' } 'backend'
    $connection = Get-Content -LiteralPath $descriptor -Raw -Encoding UTF8 | ConvertFrom-Json
    $process = Get-Process -Id $connection.pid
    if ($connection.host -ne '127.0.0.1' -or $process.Path -ne "$Payload\control-plane\AbaqusTools.ControlPlane.exe" -or
        $process.StartTime -lt $client.StartTime) { throw 'Unexpected backend.' }
    $server = $process
    if ($Phase -eq 'restore') {
        # Confirm the startup page before selecting any tab or writing any values.
        Show-SessionPage '结果浏览' -AlreadySelected
        Test-BrowserSettings
    }
    Show-SessionPage '新建作业'
    Test-SessionText JobNameTextBox $Job
    Show-SessionPage '结果浏览'
    if ($Phase -eq 'save') { Test-BrowserSettings }
    if ($server.HasExited) { throw 'Backend exited during verification.' }
} finally {
    if ($window -and !$client.HasExited -and $window.Current.ProcessId -eq $client.Id) {
        $window.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close()
    }
    if (!$client.WaitForExit(30000) -or $client.ExitCode -ne 0 -or !$server -or
        !$server.WaitForExit(30000) -or (Test-Path -LiteralPath $descriptor)) {
        throw 'The installed application did not shut down normally.'
    }
}
Write-Output "SESSION_OK $Phase"
