using AbaqusTools.WinUI.Controls;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private async Task CheckOutputSelectionAsync()
    {
        _window!.AppWindow.Resize(new Windows.Graphics.SizeInt32(1100, 770));
        foreach (var theme in new[] { ElementTheme.Light, ElementTheme.Dark })
        {
            var initial = new OdbOutputSelection
            {
                Data = ["U1", "RF1", "H_CFN3", "LOAD_SHARING", "PILE_U_MAG"],
                StaticFields = ["PILE_U_MAG"], AnimationFields = ["PILE_CON_S_MISES"],
            };
            var cancel = theme == ElementTheme.Dark;
            var calls = 0;
            OdbOutputSelection? saved = initial;
            bool savedCurve = false;
            var dialog = OutputSelectionDialog.Create(_root.XamlRoot, initial, false, (next, curve, error) =>
            {
                if (++calls == 1) { error("写入失败，保留原选择"); return false; }
                saved = next;
                savedCurve = curve;
                return true;
            });
            dialog.RequestedTheme = theme;
            var opened = new TaskCompletionSource();
            dialog.Opened += (_, _) => opened.SetResult();
            var showing = dialog.ShowAsync();
            try
            {
                await opened.Task.WaitAsync(TimeSpan.FromSeconds(10));
                await DispatchAsync();
                var body = (FrameworkElement)dialog.Content;
                body.UpdateLayout();
                var summary = Named<TextBlock>(body, "PendingOutputSummary");
                Button ButtonFor(string label)
                {
                    for (DependencyObject? parent = body; parent != null; parent = VisualTreeHelper.GetParent(parent))
                        if (Descendants<Button>(parent).FirstOrDefault(b => b.Content as string == label) is { } button)
                            return button;
                    throw new InvalidOperationException($"Missing output button {label}");
                }
                async Task Click(string label)
                {
                    var button = ButtonFor(label);
                    if (!button.IsEnabled) throw new InvalidOperationException($"Disabled output button {label}");
                    ((IInvokeProvider)new ButtonAutomationPeer(button)).Invoke();
                    await DispatchAsync();
                    await DispatchAsync();
                }
                var keep = ButtonFor("仅保留数据");
                var prefix = $"Output selection {theme}: ";
                var curve = Named<CheckBox>(body, "AllFramesForCurves");
                Check(curve.Visibility == Visibility.Collapsed && curve.IsChecked == false,
                    prefix + "full curve hidden for mixed images");
                Check(summary.Text == "数据 5 · 静图 1 · GIF 1" && keep.IsEnabled, prefix + "mixed draft loaded");
                var row = (Grid)keep.Parent;
                var pos = keep.TransformToVisual(row).TransformPoint(new(0, 0));
                var left = summary.TransformToVisual(row).TransformPoint(new(0, 0));
                var sizes = $"summary {left.X},{left.Y} {summary.ActualWidth}×{summary.ActualHeight}, "
                    + $"button {pos.X},{pos.Y} {keep.ActualWidth}×{keep.ActualHeight}, row {row.ActualWidth}, body {body.ActualWidth}";
                Check(keep.ActualWidth > 0 && summary.ActualWidth > 0 && pos.X >= left.X + summary.ActualWidth
                    && pos.X + keep.ActualWidth <= row.ActualWidth + 1 && row.ActualWidth <= body.ActualWidth + 1
                    && summary.ActualHeight <= keep.ActualHeight, prefix + "counts and action fit side by side, " + sizes);
                await Click("清空");
                Check(!dialog.IsPrimaryButtonEnabled && !keep.IsEnabled && summary.Text.Contains("至少选择"),
                    prefix + "empty draft cannot be submitted");
                await Click("静图");
                Check(dialog.IsPrimaryButtonEnabled && summary.Text == $"数据 0 · 静图 {OdbOutputSelection.Fields.Length} · GIF 0"
                    && !keep.IsEnabled, prefix + "image-only draft cannot drop its last output");
                await Click("恢复完整输出");
                await Click("仅保留数据");
                Check(summary.Text == "完整数据 · 静图 0 · GIF 0" && !keep.IsEnabled, prefix + "full data without images");
                await Click("仅 U3 + RF3");
                var field = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == "桩身位移大小 GIF");
                field.IsChecked = true;
                Check(summary.Text == "数据 2 · 静图 0 · GIF 1" && keep.IsEnabled, prefix + "individual GIF updates counts");
                await Click("清空数据勾选");
                Check(summary.Text == "数据 0 · 静图 0 · GIF 1" && field.IsChecked is true, prefix + "retain only images");
                foreach (var name in new[] { "位移U1", "反力RF1", "法向力CFN3", "荷载分担", "桩身位移大小 逐帧极值" })
                {
                    var box = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == name);
                    if (!box.IsEnabled) throw new InvalidOperationException(name);
                    box.IsChecked = true;
                }
                await Click("静图");
                await Click("仅保留数据");
                Check(summary.Text == "数据 5 · 静图 0 · GIF 0" && !keep.IsEnabled && calls == 0,
                    prefix + "data-only action has no immediate persistence");
                Check(curve.Visibility == Visibility.Collapsed, prefix + "extrema still need fields");
                var extrema = Descendants<CheckBox>(body).Single(b =>
                    AutomationProperties.GetName(b) == "桩身位移大小 逐帧极值");
                extrema.IsChecked = false;
                await DispatchAsync();
                body.UpdateLayout();
                var curvePosition = curve.TransformToVisual(body).TransformPoint(new(0, 0));
                Check(curve.Visibility == Visibility.Visible && curve.ActualWidth > 0 && curve.ActualHeight > 0
                    && curvePosition.X + curve.ActualWidth <= body.ActualWidth + 1
                    && curvePosition.Y + curve.ActualHeight <= body.ActualHeight + 1
                    && curve.IsChecked == false, prefix + "full curve fits and defaults off");
                curve.IsChecked = true;
                field.IsChecked = true;
                Check(curve.Visibility == Visibility.Collapsed && curve.IsChecked == false,
                    prefix + "adding an animation clears full curve");
                await Click("仅保留数据");
                curve.IsChecked = true;
                if (!cancel)
                {
                    await Click("保存");
                    Check(calls == 1 && !savedCurve && curve.IsChecked == true && ReferenceEquals(saved, initial) && Descendants<TextBlock>(body)
                        .Any(t => t.Text == "写入失败，保留原选择" && t.Visibility == Visibility.Visible),
                        prefix + "failed save leaves the draft open for retry");
                }
                await Click(cancel ? "取消" : "保存");
                var result = await showing.AsTask().WaitAsync(TimeSpan.FromSeconds(10));
                Check(cancel ? result == ContentDialogResult.None && calls == 0 && !savedCurve && ReferenceEquals(saved, initial)
                    : result == ContentDialogResult.Primary && calls == 2 && saved is { StaticFields.Length: 0, AnimationFields.Length: 0 }
                      && savedCurve && saved.Data.SequenceEqual(initial.Data.Where(k => k != "PILE_U_MAG").Order(StringComparer.Ordinal)),
                    prefix + "cancel or retry");
                Check(initial.StaticFields.Length == 1 && initial.AnimationFields.Length == 1 && initial.Data.Length == 5,
                    prefix + "original selection has not been mutated");
            }
            finally
            {
                if (showing.Status == Windows.Foundation.AsyncStatus.Started) dialog.Hide();
                dialog.Content = null;
                await DispatchAsync();
            }
        }
    }
}
