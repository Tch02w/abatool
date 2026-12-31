from pathlib import Path
from xml.etree import ElementTree as ET


def test_all_actions_and_filter_share_one_row_above_full_width_progress():
    page = ET.parse(
        Path(__file__).resolve().parents[2] / "winui/AbaqusTools.WinUI/Pages/OdbPostprocessingPage.xaml"
    )
    name = "{http://schemas.microsoft.com/winfx/2006/xaml}Name"
    nodes = {n.get(name): n for n in page.iter() if n.get(name)}
    parents = {child: node for node in page.iter() for child in node}
    toolbar = nodes["OdbToolbar"]
    buttons = (
        "SelectAllButton", "SelectNoneButton", "InvertSelectionButton", "ForceRescanCheckBox",
        "CompatibilityCheckButton", "AnalyzeButton", "UpgradeButton", "RecoverUpgradeButton", "CancelUpgradeButton",
    )
    for key in buttons:
        assert nodes[key] in toolbar.iter()
    field = nodes["ModelFilterTextBox"]
    assert field in toolbar
    assert field.get("PlaceholderText") == "通过关键词筛选"
    assert toolbar.get("ColumnDefinitions").split(",")[int(field.get("Grid.Column"))] == "*"
    panel = nodes["CompatibilityProgressPanel"]
    assert list(parents[toolbar])[list(parents[toolbar]).index(toolbar) + 1] is panel
    assert nodes["CompatibilityStatusText"] in panel[0]
    assert nodes["CompatibilityProgressText"] in panel[0]
    assert panel[1] is nodes["CompatibilityProgress"]
    assert nodes["OdbList"].get("IsMultiSelectCheckBoxEnabled") == "True"
    assert nodes["OdbList"].get("ContextRequested") == "OnOdbContextRequested"


def test_pending_odb_directory_uses_existing_header_space_and_preserves_discovery():
    pages = Path(__file__).resolve().parents[2] / "winui/AbaqusTools.WinUI/Pages"
    page = ET.parse(pages / "OdbPostprocessingPage.xaml")
    key = "{http://schemas.microsoft.com/winfx/2006/xaml}Name"
    nodes = {n.get(key): n for n in page.iter() if n.get(key)}
    parents = {child: node for node in page.iter() for child in node}
    notice = nodes["PendingRootPanel"]
    choices = nodes["OutputChoicePanel"]
    directory_row = parents[nodes["RecursiveCheckBox"]]
    settings_row = parents[notice]
    assert directory_row is parents[nodes["RootTextBox"]]
    assert parents[settings_row] is parents[directory_row]
    assert directory_row.get("Grid.Row", "0") == "0"
    assert settings_row.get("Grid.Row") == "1"
    assert settings_row is parents[choices]
    for position in ("Grid.Column", "Grid.Row"):
        assert notice.get(position, "0") == choices.get(position, "0")
    assert notice.get("Visibility") == "Collapsed"
    assert nodes["PendingRootText"].get("TextTrimming") == "CharacterEllipsis"
    assert nodes["RestoreRootButton"].get("Click") == "OnRestoreRootClicked"

    source = (pages / "OdbPostprocessingPage.xaml.cs").read_text(encoding="utf-8")
    assert "PendingRootPanel.Visibility = showPendingRoot ? Visibility.Visible : Visibility.Collapsed;" in source
    assert "OutputChoicePanel.Visibility = showPendingRoot ? Visibility.Collapsed : Visibility.Visible;" in source
    assert "var idle = canEditRoot && !pending;" in source
    assert "DiscoverButton.IsEnabled = BrowseButton.IsEnabled;" in source
    for file in ("xaml.cs", "StructureBrowser.cs", "Upgrade.cs"):
        body = (pages / ("OdbPostprocessingPage." + file)).read_text(encoding="utf-8")
        assert "CurrentSourceRoot is not { } root" in body
    assert "BuildRequest(RootTextBox.Text" not in source
    assert source.index("DiscoverOdbsAsync(") < source.index("ResetRootInputs(result.Root);") < source.index("ReplaceOdbRows(refreshed.Rows)")
    queue = (pages / "OdbPostprocessingPage.GroupQueue.cs").read_text(encoding="utf-8")
    callback = queue.split("_groupLogs.ReadAsync(queue,", 1)[1].split("(group, child) =>", 1)[0]
    assert "IsVisibleQueue(queue)" in callback


def test_force_rescan_is_consumed_only_when_request_is_recognized():
    pages = Path(__file__).resolve().parents[2] / "winui/AbaqusTools.WinUI/Pages"
    page = (pages / "OdbPostprocessingPage.xaml.cs").read_text(encoding="utf-8-sig")
    assert "ForceRescanCheckBox.IsChecked = request.ForceRescan" not in page
    reset = "ForceRescanCheckBox.IsChecked = false;"
    compatibility = page.split("private async Task ObserveCompatibilityAsync(", 1)[1].split(
        "private void CompatibilityUnconfirmed(", 1
    )[0]
    assert compatibility.index("throw new InvalidDataException") < compatibility.index(reset)
    assert compatibility.index(reset) < compatibility.index("ApplyOperationSnapshot(initial)")
    scan = page.split("OdbPostprocessOperationSnapshot snapshot, bool recovered)", 1)[1]
    assert scan.index("_postprocessTracking.Observe(snapshot, recovered)") < scan.index(reset)
    assert 'snapshot.Kind == "odb.postprocess.scan"' in scan.split(reset, 1)[0]
    editor = (pages / "OdbPostprocessingPage.GroupEditor.cs").read_text(encoding="utf-8-sig")
    assert "syncedForceRescan = updated.ForceRescan;" in editor
    assert editor.index("PostprocessGroupQueueAction.UpdatePending") < editor.index(reset)
    queue = (pages / "OdbPostprocessingPage.GroupQueue.cs").read_text(encoding="utf-8-sig")
    assert f"if (added > 0) {reset}" in queue


def test_log_follow_control_does_not_resize_log_or_toggle_expander():
    pages = Path(__file__).resolve().parents[2] / "winui/AbaqusTools.WinUI/Pages"
    page = ET.parse(pages / "OdbPostprocessingPage.xaml")
    key = "{http://schemas.microsoft.com/winfx/2006/xaml}Name"
    nodes = {n.get(key): n for n in page.iter() if n.get(key)}
    parents = {child: node for node in page.iter() for child in node}
    expander = nodes["PostprocessLogExpander"]
    button = nodes["ShowLatestPostprocessLogButton"]
    assert parents[button] is parents[expander]
    assert button.get("Grid.Row") == expander.get("Grid.Row")
    assert button.get("Visibility") == "Collapsed"
    assert button.get("Click") == "OnShowLatestPostprocessLog"
    assert nodes["PostprocessLogTextBox"].get("IsReadOnly") == "True"
    for name in ("xaml", "GroupQueue", "StructureBrowser", "Recovery"):
        code = (pages / f"OdbPostprocessingPage.{name}.cs").read_text(encoding="utf-8-sig")
        assert "PostprocessLogTextBox.Text" not in code
