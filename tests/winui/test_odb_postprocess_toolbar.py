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
