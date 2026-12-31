using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Windows.Storage;
using Windows.System;

namespace AbaqusTools.WinUI;

public sealed partial class MainWindow
{
    private bool _openingHelp;

    private void OnPageHelpInvoked(KeyboardAccelerator sender, KeyboardAcceleratorInvokedEventArgs args)
    {
        args.Handled = true;
        OpenPageHelp();
    }

    private void OnPageHelpClicked(object sender, RoutedEventArgs args) => OpenPageHelp();

    private void OnManualClicked(object sender, RoutedEventArgs args) => OpenHelp("index.html");

    private void OnHandoffClicked(object sender, RoutedEventArgs args) =>
        OpenHelp(Path.Combine("docs", "INDEX.html"));

    private void OpenPageHelp()
    {
        var route = (ShellNavigation.SelectedItem as NavigationViewItem)?.Tag as string;
        var known = route is "odb-postprocessing" or "result-browser"
            || (route is not null && WorkbenchPages.ContainsKey(route));
        OpenHelp(known ? route + ".html" : "index.html");
    }

    private async void OpenHelp(string relativePath)
    {
        if (_shutdownStarted || _openingHelp) return;
        _openingHelp = true;
        var path = Path.Combine(AppContext.BaseDirectory, "Help", relativePath);
        try
        {
            if (!File.Exists(path))
            {
                ShowFeedback("离线手册缺失", $"请检查程序的 Help 目录是否完整。\n{path}", InfoBarSeverity.Warning);
                return;
            }
            var file = await StorageFile.GetFileFromPathAsync(path);
            if (_shutdownStarted) return;
            var opened = await Launcher.LaunchFileAsync(file);
            if (!opened && !_shutdownStarted)
                ShowFeedback("无法打开手册", $"请使用浏览器打开\n{path}", InfoBarSeverity.Warning);
        }
        catch (Exception ex)
        {
            if (!_shutdownStarted)
                ShowFeedback("无法打开手册", $"{ex.Message}\n{path}", InfoBarSeverity.Error);
        }
        finally
        {
            _openingHelp = false;
        }
    }
}
