using AbaqusTools.WinUI.Controls;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.Graphics.Imaging;
using Windows.Storage.Streams;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private async Task CheckFeedbackHostAsync()
    {
        var surface = new Grid();
        var page = new Button { Content = "页面操作", VerticalAlignment = VerticalAlignment.Top };
        var host = new WorkbenchFeedbackHost { Margin = new Thickness(12),
            HorizontalAlignment = HorizontalAlignment.Right, VerticalAlignment = VerticalAlignment.Bottom };
        surface.Children.Add(page);
        surface.Children.Add(host);
        var loaded = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        host.Loaded += (_, _) => loaded.TrySetResult();
        _root.Children.Add(surface);
        await loaded.Task.WaitAsync(TimeSpan.FromSeconds(5));
        await DispatchAsync();
        // The dispatcher may run before the first measure/arrange pass.
        surface.UpdateLayout();
        var bar = (InfoBar)host.FindName("FeedbackBar");
        var pending = (TextBlock)host.FindName("PendingCount");
        var card = (Border)host.FindName("Card");
        var initial = page.TransformToVisual(surface).TransformPoint(default);
        var success = new OdbPostprocessGroupQueueSnapshot
        {
            Phase = "全部分组已完成", Result = new OdbPostprocessResult { OutputCount = 2 },
        };
        Check(success.OutcomeMessage(0) == "全部分组已完成 · 已发布 2 个结果目录"
            && success.OutcomeMessage(1).Contains("1 组荷载分担缺少接触力分量")
            && success.OutcomeMessage(1).Contains("ContactHistoryDetail"),
            "Short group outcomes and load sharing warnings retain their original text");
        foreach (var theme in new[] { ElementTheme.Light, ElementTheme.Dark })
        {
            host.RequestedTheme = theme;
            host.Show("保存失败", "请核对目录", InfoBarSeverity.Error);
            await DispatchAsync();
            surface.UpdateLayout();
            var end = host.TransformToVisual(surface).TransformPoint(new(host.ActualWidth, host.ActualHeight));
            var current = page.TransformToVisual(surface).TransformPoint(default);
            Check(bar.IsOpen && bar.Severity == InfoBarSeverity.Error && card.ActualTheme == theme
                && current == initial && Math.Abs(surface.ActualHeight - end.Y - 12) < 1
                && Math.Abs(surface.ActualWidth - end.X - 12) < 1,
                $"Shell feedback is bottom-right in {theme} with unchanged page bounds "
                + $"({initial} to {current}, right {surface.ActualWidth - end.X}, bottom {surface.ActualHeight - end.Y}, "
                + $"theme {card.ActualTheme}, open {bar.IsOpen}, severity {bar.Severity})");
            var bitmap = new RenderTargetBitmap();
            await bitmap.RenderAsync(card);
            using var pixels = DataReader.FromBuffer(await bitmap.GetPixelsAsync());
            var bgra = new byte[checked((int)pixels.UnconsumedBufferLength)];
            pixels.ReadBytes(bgra);
            var corner = 4 * (bitmap.PixelWidth * 7 + 7);
            var red = bgra[corner + 2];
            var green = bgra[corner + 1];
            Check(red > green && (theme == ElementTheme.Light ? green > 150 : green < 130)
                && bgra[corner + 3] == 255, $"{theme} error card renders an opaque severity color RGB({red},{green},{bgra[corner]})");
            host.Show("保存失败", "请核对目录", InfoBarSeverity.Error);
            Check(pending.Visibility == Visibility.Collapsed, "Duplicate visible feedback is coalesced");
            CloseNativeInfoBar(bar);
            await DispatchAsync();
            Check(!bar.IsOpen && card.Visibility == Visibility.Collapsed, "Native close immediately dismisses the only card");
            await CheckHistoryFeedbackAsync(surface, host, bar, card, theme);
        }
        host.Show("成功", "已保存", InfoBarSeverity.Success);
        host.Show("消息", "已应用", InfoBarSeverity.Informational);
        host.Show("错误一", "详情", InfoBarSeverity.Error);
        host.Show("错误二", "第二条详情", InfoBarSeverity.Error);
        host.Show("错误一", "详情", InfoBarSeverity.Error);
        await DispatchAsync();
        Check(pending.Text.Contains('3'), "Different waiting notifications are retained and repeated errors coalesce");
        await Task.Delay(1600);
        Check(FindClose(bar).Focus(FocusState.Keyboard), "Keyboard can focus the native close button");
        await Task.Delay(2700);
        Check(bar.Title == "成功", "Keyboard focus pauses an active success notification");
        Check(page.Focus(FocusState.Keyboard), "Focus can return to the underlying page");
        await Task.Delay(2900);
        Check(bar.IsOpen && bar.Title == "错误一", "Focus departure resumes the remaining time and queues errors first");
        await Task.Delay(4300);
        Check(bar.Title == "错误一", "Errors remain until explicitly dismissed");
        CloseNativeInfoBar(bar);
        await DispatchAsync();
        Check(bar.IsOpen && bar.Title == "错误二", "The second pending error is presented");
        CloseNativeInfoBar(bar);
        await DispatchAsync();
        Check(bar.Title == "消息", "The normal notification survives both errors");
        await Task.Delay(4350);
        Check(!bar.IsOpen, "An informational notification expires after four seconds");

        var dialog = new ContentDialog { Title = "模态确认", CloseButtonText = "关闭", XamlRoot = surface.XamlRoot };
        var dialogTask = dialog.ShowAsync().AsTask();
        await Task.Delay(300);
        host.Show("警告", "请检查", InfoBarSeverity.Warning);
        await Task.Delay(250);
        Check(!bar.IsOpen, "A modal dialog defers new feedback");
        dialog.Hide();
        await dialogTask;
        await Task.Delay(350);
        Check(bar.IsOpen && bar.Title == "警告", "Feedback is presented after the modal closes");
        await Task.Delay(4100);
        Check(bar.IsOpen, "A warning is still visible after four seconds");
        await Task.Delay(4050);
        Check(!bar.IsOpen, "A warning expires after eight seconds");
        host.Stop();
        host.Show("已关闭", "不再显示", InfoBarSeverity.Error);
        Check(!bar.IsOpen, "A stopped host no longer displays messages");
        _root.Children.Remove(surface);
        await DispatchAsync();
    }

    private async Task CheckHistoryFeedbackAsync(Grid surface, WorkbenchFeedbackHost host, InfoBar bar,
        Border card, ElementTheme theme)
    {
        foreach (var (title, phase, variable, count, severity) in new[]
        {
            ("分组队列失败", "队列结束，没有可确认的结果", "CFT1", 0, InfoBarSeverity.Error),
            ("分组队列失败", "队列结束，没有可确认的结果",
                "CAREA、CFN1、CFN2、CFN3、CFNM、CFS1、CFS2、CFS3、CFSM、CFT1、CFT2、CFT3、CFTM", 0, InfoBarSeverity.Error),
            ("分组队列部分完成", "部分结果已发布，请查看各组状态", "CFN1", 1, InfoBarSeverity.Warning),
        })
        {
            var queue = new OdbPostprocessGroupQueueSnapshot
            {
                Phase = $"{phase}。所选分析步缺少 {variable} 接触历程。请核对分析步，或在「选择输出变量」中取消{(variable.Contains('、') ? "缺失项" : "该项")}。",
                Result = new OdbPostprocessResult { OutputCount = count },
            };
            var message = queue.OutcomeMessage(0);
            Check(message == $"{queue.Phase}{Environment.NewLine}已发布 {count} 个结果目录",
                $"{theme} {variable}: result count follows advice on a separate line");
            host.Show(title, message, severity);
            await DispatchAsync();
            surface.UpdateLayout();
            var details = Descendants<TextBlock>(bar).Single(block => block.Text == message);
            var close = FindClose(bar);
            var textEnd = details.TransformToVisual(card).TransformPoint(new(details.ActualWidth, details.ActualHeight));
            var closeEnd = close.TransformToVisual(card).TransformPoint(new(close.ActualWidth, close.ActualHeight));
            Check(bar.IsOpen && bar.Severity == severity && !details.IsTextTrimmed
                && details.ActualHeight > 30 && textEnd.Y <= card.ActualHeight + 1 && textEnd.X <= card.ActualWidth + 1
                && close.IsEnabled && close.ActualWidth > 0 && closeEnd.X <= card.ActualWidth + 1
                && closeEnd.Y <= card.ActualHeight + 1 && card.ActualWidth <= surface.ActualWidth - 23,
                $"{theme} {variable}: complete wrapped notification and close button fit {card.ActualWidth} x {card.ActualHeight}");
            if (Environment.GetEnvironmentVariable("ABAQUS_TOOLS_TEST_CAPTURE_NOTICES") == "1")
            {
                // Capture only the test card. No desktop, user files or live backend are involved.
                var bitmap = new RenderTargetBitmap();
                await bitmap.RenderAsync(card);
                using var pixels = DataReader.FromBuffer(await bitmap.GetPixelsAsync());
                var data = new byte[checked((int)pixels.UnconsumedBufferLength)];
                pixels.ReadBytes(data);
                var sample = variable.Contains('、') ? "all" : variable;
                var path = Path.ChangeExtension(_receipt, $"{theme}.{sample}.png");
                using var file = File.Open(path, FileMode.CreateNew, FileAccess.ReadWrite);
                using var stream = file.AsRandomAccessStream();
                var encoder = await BitmapEncoder.CreateAsync(BitmapEncoder.PngEncoderId, stream);
                encoder.SetPixelData(BitmapPixelFormat.Bgra8, BitmapAlphaMode.Premultiplied,
                    (uint)bitmap.PixelWidth, (uint)bitmap.PixelHeight, 96, 96, data);
                await encoder.FlushAsync();
            }
            CloseNativeInfoBar(bar);
            await DispatchAsync();
            Check(!bar.IsOpen && card.Visibility == Visibility.Collapsed, $"{theme} {variable}: close dismisses the notice");
        }
    }

    private static Button FindClose(InfoBar bar)
    {
        bar.ApplyTemplate();
        return FindCloseDescendant(bar) ?? throw new InvalidOperationException("InfoBar has no native close button");
    }

    private static Button? FindCloseDescendant(DependencyObject element)
    {
        if (element is Button { Name: "CloseButton" } close) return close;
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(element); i++)
            if (FindCloseDescendant(VisualTreeHelper.GetChild(element, i)) is { } button) return button;
        return null;
    }

    private static void CloseNativeInfoBar(InfoBar bar)
    {
        var peer = new ButtonAutomationPeer(FindClose(bar));
        ((IInvokeProvider)peer.GetPattern(PatternInterface.Invoke)).Invoke();
    }
}
