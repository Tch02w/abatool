using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private readonly OdbModelFilter _modelFilter = new();
    private IReadOnlyList<OdbFileRow> VisibleOdbRows() => _modelFilter.Visible;
    private OdbFileRow[] SelectedOdbRows() =>
        _modelFilter.EntireSelection(_odbItems, OdbList.SelectedItems.OfType<OdbFileRow>());

    private OdbFileRow[] ContextRowsFor(OdbFileRow clicked) =>
        OdbList.SelectedItems.Contains(clicked) ? OdbList.SelectedItems.OfType<OdbFileRow>().ToArray() : [clicked];

    private void OnModelFilterChanged(object sender, TextChangedEventArgs args)
    {
        if (_explorerAdapter is null || OdbList is null || ModelFilterTextBox is null || _updatingSelection || _discoveryBusy) return;
        RefreshFilteredRows();
        RefreshInteractionState();
    }

    private void RefreshFilteredRows()
    {
        if (_modelFilter.Update(_odbItems, ModelFilterTextBox.Text))
        {
            // At this point WinUI still has the preceding list's selection.
            var selected = SelectedOdbRows();
            var wasUpdating = _updatingSelection;
            _updatingSelection = true;
            try
            {
                OdbList.ItemsSource = VisibleOdbRows();
                _modelFilter.RememberHidden(selected);
                foreach (var range in VisibleSelectionRanges(selected)) OdbList.SelectRange(range);
            }
            finally { _updatingSelection = wasUpdating; }
        }
        EmptyStateDescription.Text = _odbItems.Count == 0 ? "选择目录并运行发现。" : "更换或清除关键词以查看其他模型。";
        if (_odbItems.Count == 0) return;
        var noMatches = VisibleOdbRows().Count == 0;
        EmptyState.Visibility = noMatches ? Visibility.Visible : Visibility.Collapsed;
        if (noMatches) EmptyStateTitle.Text = "没有匹配的 ODB";
    }

    private void SelectOnlyOdbRow(OdbFileRow row)
    {
        _updatingSelection = true;
        try
        {
            if (!VisibleOdbRows().Contains(row))
            {
                ModelFilterTextBox.Text = string.Empty;
                RefreshFilteredRows();
            }
            _modelFilter.RememberHidden([]);
            OdbList.SelectedItems.Clear();
            OdbList.SelectedItem = row;
            OdbList.ScrollIntoView(row);
        }
        finally { _updatingSelection = false; }
        RefreshInteractionState();
        SaveWorkspace();
    }
}
