using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using AbaqusTools.WinUI.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private OdbOutputSelection? _outputSelection;
    private bool _allFramesForCurves;
    private bool HasAnimations => _outputSelection is null || _outputSelection.AnimationFields.Length > 0;
    private bool HasStaticImages => _outputSelection is null || _outputSelection.StaticFields.Length > 0;
    private bool HasImages => HasAnimations || HasStaticImages;

    private static string OutputSummary(OdbOutputSelection? value) => value is null ? "完整输出" : OutputSelectionDialog.Describe(value);

    private void SetOutputSelection(OdbOutputSelection? value, bool allFramesForCurves)
    {
        _outputSelection = value;
        _allFramesForCurves = allFramesForCurves && value?.SupportsFullCurve == true;
        foreach (var row in _odbItems) row.SetOutputSelection(value);
        OutputSelectionSummary.Text = OutputSummary(value) + (_allFramesForCurves ? " · 全程曲线" : "");
    }

    private async void OnOutputSelectionClicked(object sender, RoutedEventArgs e)
    {
        var dialog = OutputSelectionDialog.Create(XamlRoot, _outputSelection, _allFramesForCurves, SaveOutputSelection);
        await dialog.ShowAsync();
    }

    private bool SaveOutputSelection(OdbOutputSelection? next, bool allFramesForCurves, Action<string> showError)
    {
        if (!TrySaveWorkspaceChange(workspace =>
        {
            workspace.Output.OutputSelection = next;
            workspace.Output.AllFramesForCurves = allFramesForCurves;
        }, showError))
            return false;
        SetOutputSelection(next, allFramesForCurves);
        RefreshInteractionState();
        return true;
    }
}
