using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using AbaqusTools.WinUI.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private OdbOutputSelection? _outputSelection;
    private bool HasAnimations => _outputSelection is null || _outputSelection.AnimationFields.Length > 0;
    private bool HasStaticImages => _outputSelection is null || _outputSelection.StaticFields.Length > 0;
    private bool HasImages => HasAnimations || HasStaticImages;

    private static string OutputSummary(OdbOutputSelection? value) => value is null ? "完整输出" : OutputSelectionDialog.Describe(value);

    private void SetOutputSelection(OdbOutputSelection? value)
    {
        _outputSelection = value;
        foreach (var row in _odbItems) row.SetOutputSelection(value);
        OutputSelectionSummary.Text = OutputSummary(value);
    }

    private async void OnOutputSelectionClicked(object sender, RoutedEventArgs e)
    {
        var dialog = OutputSelectionDialog.Create(XamlRoot, _outputSelection, SaveOutputSelection);
        await dialog.ShowAsync();
    }

    private bool SaveOutputSelection(OdbOutputSelection? next, Action<string> showError)
    {
        if (!TrySaveWorkspaceChange(workspace => workspace.Output.OutputSelection = next, showError))
            return false;
        SetOutputSelection(next);
        RefreshInteractionState();
        return true;
    }
}
