using AbaqusTools.WinUI.Controls;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private async Task CheckReportPreviewAsync()
    {
        var box = new TextBox { Width = 290, Height = 130, IsReadOnly = true, AcceptsReturn = true };
        var button = new Button();
        var panel = new StackPanel { Children = { button, box } };
        _root.Children.Add(panel);
        var preview = new ResultTextPreview(box, button);
        try
        {
            await DispatchAsync();
            async Task Toggle()
            {
                var peer = new ButtonAutomationPeer(button);
                ((IInvokeProvider)peer.GetPattern(PatternInterface.Invoke)).Invoke();
                await DispatchAsync();
                await DispatchAsync();
            }
            var lines = string.Join("\r\n", Enumerable.Range(0, 300).Select(i => $"  INCREMENT   {i}"));
            preview.Show("首行\r\n" + lines, true, lines + "\r\n终态");
            await DispatchAsync();
            var scroll = ResultTextPreview.FindScroll(box)!;
            Check(button.Visibility == Visibility.Visible && Equals(button.Content, "查看末尾")
                && box.Text.StartsWith("首行") && scroll.VerticalOffset == 0, "long report starts at top");
            await Toggle();
            Check(box.Text.EndsWith("终态") && !box.Text.Contains("首行") && Equals(button.Content, "返回开头")
                && scroll.ScrollableHeight > 0 && scroll.ScrollableHeight - scroll.VerticalOffset < 1,
                $"report last line visible: {scroll.VerticalOffset} / {scroll.ScrollableHeight}");
            await Toggle();
            Check(box.Text.StartsWith("首行") && scroll.VerticalOffset == 0, "report returns to first line");
            await Toggle();
            preview.Clear();
            Check(button.Visibility == Visibility.Collapsed, "no report button during file change");
            preview.Show("其他文件", false, null);
            await DispatchAsync();
            Check(box.Text == "其他文件" && button.Visibility == Visibility.Collapsed, "short report replaces both excerpts");
            preview.Show("旧后台", true, null);
            Check(button.Visibility == Visibility.Collapsed && box.Text.Contains("已按大小截断"), "old preview has no tail");
        }
        finally
        {
            _root.Children.Remove(panel);
        }
    }
}
