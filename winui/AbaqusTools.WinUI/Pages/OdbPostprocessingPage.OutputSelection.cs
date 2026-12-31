using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using AbaqusTools.WinUI.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private OdbOutputSelection? _outputSelection;
    private bool _allFramesForCurves;
    private double? _soilSectionCoordinate;
    private bool HasAnimations => _outputSelection is null || _outputSelection.AnimationFields.Length > 0;
    private bool HasStaticImages => _outputSelection is null || _outputSelection.StaticFields.Length > 0;
    private bool HasImages => HasAnimations || HasStaticImages;

    private static string OutputSummary(OdbOutputSelection? value, double? coordinate) =>
        (value is null ? "完整输出" : OutputSelectionDialog.Describe(value)) +
        (coordinate is double y && value?.RequestsSoilSection != false ? FormattableString.Invariant($" · 土体 Y = {y}") : "");

    private void SetOutputSelection(OdbOutputSelection? value, bool allFramesForCurves, double? coordinate)
    {
        _outputSelection = value;
        _soilSectionCoordinate = value?.RequestsSoilSection == false ? null : coordinate;
        _allFramesForCurves = allFramesForCurves && value?.SupportsFullCurve == true;
        foreach (var row in _odbItems) row.SetOutputSelection(value);
        OutputSelectionSummary.Text = OutputSummary(value, _soilSectionCoordinate) + (_allFramesForCurves ? " · 全程曲线" : "");
        OutputSelectionDialog.SetDetails(OutputSelectionSummary, value, _soilSectionCoordinate);
    }

    private async void OnOutputSelectionClicked(object sender, RoutedEventArgs e)
    {
        var dialog = OutputSelectionDialog.Create(XamlRoot, _outputSelection, _allFramesForCurves, _soilSectionCoordinate, SaveOutputSelection);
        await dialog.ShowAsync();
    }

    private bool SaveOutputSelection(OdbOutputSelection? next, bool allFramesForCurves, double? coordinate, Action<string> showError)
    {
        if (!TrySaveWorkspaceChange(workspace =>
        {
            workspace.Output.OutputSelection = next;
            workspace.Output.AllFramesForCurves = allFramesForCurves;
            workspace.Output.SoilSectionCoordinate = coordinate;
        }, showError))
            return false;
        SetOutputSelection(next, allFramesForCurves, coordinate);
        RefreshInteractionState();
        return true;
    }
}
