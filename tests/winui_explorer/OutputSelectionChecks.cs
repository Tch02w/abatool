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
        foreach (var theme in new[] { ElementTheme.Light, ElementTheme.Dark })
        {
            // AppWindow dimensions are physical pixels, XAML viewport dimensions are DIP.
            var scale = _root.XamlRoot.RasterizationScale;
            int Pixels(int dip) => (int)Math.Round(dip * scale);
            _window!.AppWindow.Resize(theme == ElementTheme.Light
                ? new Windows.Graphics.SizeInt32(Pixels(1100), Pixels(770))
                : new Windows.Graphics.SizeInt32(Pixels(970), Pixels(640)));
            await DispatchAsync();
            var initial = new OdbOutputSelection
            {
                Data = ["U1", "RF1", "H_CFN3", "LOAD_SHARING", "PILE_U_MAG"],
                StaticFields = ["PILE_U_MAG"], AnimationFields = ["PILE_CON_S_MISES"],
            };
            var cancel = theme == ElementTheme.Dark;
            var calls = 0;
            OdbOutputSelection? saved = initial;
            bool savedCurve = false;
            var dialog = OutputSelectionDialog.Create(_root.XamlRoot, initial, false, null, (next, curve, y, error) =>
            {
                if (++calls == 1) { error("写入失败，保留原选择"); return false; }
                Check(y is null, "curves do not submit a soil coordinate");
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
                void CheckDetails(params string[] lines)
                {
                    var expected = string.Join(Environment.NewLine, lines);
                    var tip = ToolTipService.GetToolTip(summary);
                    Check(AutomationProperties.GetHelpText(summary) == expected
                        && (lines.Length == 0 ? tip is null : tip as string == expected),
                        prefix + $"tooltip and accessible help match {lines.Length} categories");
                }
                var sectionY = Named<TextBox>(body, "SoilSectionCoordinate");
                Check(!sectionY.IsEnabled && sectionY.Text == "", prefix + "no coordinate needed without soil");
                var curve = Named<CheckBox>(body, "AllFramesForCurves");
                Check(curve.Visibility == Visibility.Collapsed && curve.IsChecked == false,
                    prefix + "full curve hidden for mixed images");
                Check(summary.Text == "数据 5 · 静图 1 · GIF 1" && keep.IsEnabled, prefix + "mixed draft loaded");
                CheckDetails("加载点 · U1、RF1", "接触历程 · CFN3", "工程计算 · 荷载分担",
                    "逐帧极值 · 桩身位移大小", "静图 · 桩身位移大小", "GIF · 桩身混凝土 Mises 应力");
                var pair = Named<SplitButton>(body, "LoadPointDirectionPreset");
                var extremaHeader = ButtonFor("逐帧极值");
                var toolbar = (StackPanel)pair.Parent;
                var right = ButtonFor("清空");
                var shortcuts = toolbar.Children.OfType<FrameworkElement>().ToList();
                var dimensions = string.Join(", ", shortcuts.Select(b => $"{b.ActualWidth}×{b.ActualHeight}"));
                Check(right.TransformToVisual(body).TransformPoint(new(right.ActualWidth, 0)).X
                        <= body.ActualWidth + 1 && pair.ActualWidth > 0 && toolbar.Children.Count == 4,
                    prefix + $"four shortcuts fit within {body.ActualWidth} DIP");
                Check(shortcuts.All(b => Math.Abs(b.ActualHeight - right.ActualHeight) <= 1
                        && Math.Abs(b.TransformToVisual(toolbar).TransformPoint(new(0, 0)).Y) <= 1),
                    prefix + $"shortcut alignment and height {dimensions}");
                var headerBoxes = new[] { (extremaHeader, "逐帧极值"), (ButtonFor("静图"), "静图"), (ButtonFor("GIF"), "GIF") };
                double Center(FrameworkElement el) => el.TransformToVisual(body).TransformPoint(new(el.ActualWidth / 2, 0)).X;
                foreach (var (header, label) in headerBoxes)
                {
                    var boxes = Descendants<CheckBox>(body)
                        .Where(b => AutomationProperties.GetName(b).EndsWith(" " + label)).ToList();
                    var text = Descendants<TextBlock>(header).Single(t => t.Text == label);
                    Check(text.ActualWidth > 0 && !text.IsTextTrimmed && header.ActualHeight == extremaHeader.ActualHeight,
                        prefix + $"{label} heading fits in {header.ActualWidth}×{header.ActualHeight}");
                    Check(boxes.Count == OdbOutputSelection.Fields.Length && header.ActualWidth > 0
                        && boxes.All(b => b.ActualWidth > 0 && Math.Abs(Center(b) - Center(header)) <= 1),
                        prefix + label + " heading centered over all fields");
                }
                var fieldScroll = Named<ScrollViewer>(body, "OutputVariableList");
                double Top(FrameworkElement element) => element.TransformToVisual(fieldScroll).TransformPoint(new(0, 0)).Y;
                async Task ScrollTo(double offset)
                {
                    fieldScroll.ChangeView(null, offset, null, disableAnimation: true);
                    await DispatchAsync();
                    await DispatchAsync();
                    body.UpdateLayout();
                }
                var firstHeading = Top(extremaHeader);
                var lastField = Descendants<CheckBox>(body).Last(b => AutomationProperties.GetName(b).EndsWith(" GIF"));
                var lastOffset = Top(lastField);
                await ScrollTo(lastOffset - 90);
                var scrolled = fieldScroll.VerticalOffset;
                Check(scrolled > firstHeading + extremaHeader.ActualHeight && Top(lastField) >= extremaHeader.ActualHeight
                    && Top(lastField) + lastField.ActualHeight <= fieldScroll.ViewportHeight,
                    prefix + $"last field in view after scrolling {scrolled} DIP");
                Check(headerBoxes.All(h => Top(h.Item1) >= -1 && Top(h.Item1) <= 1),
                    prefix + $"column headings pinned at last field, top={Top(extremaHeader)}, field={Top(lastField)}");
                var oldHeight = fieldScroll.ViewportHeight;
                var originalSize = _window.AppWindow.Size;
                var delta = theme == ElementTheme.Light ? -100 : 115;
                async Task ResizeList(Windows.Graphics.SizeInt32 size)
                {
                    _window.AppWindow.Resize(size);
                    for (var frame = 0; frame < 40; frame++)
                    {
                        await Task.Delay(15);
                        body.UpdateLayout();
                        if (Math.Abs(fieldScroll.ViewportHeight - oldHeight - (size.Height - originalSize.Height) / scale) < 2)
                            break;
                    }
                    await DispatchAsync();
                }
                await ResizeList(new Windows.Graphics.SizeInt32(originalSize.Width, originalSize.Height + Pixels(delta)));
                Check(Math.Abs(fieldScroll.ViewportHeight - oldHeight - delta) < 2
                    && Math.Abs(Top(extremaHeader)) <= 1 && Top(lastField) > extremaHeader.ActualHeight,
                    prefix + $"resize while pinned {oldHeight} to {fieldScroll.ViewportHeight}, heading {Top(extremaHeader)}");
                await ResizeList(originalSize);
                Check(Math.Abs(fieldScroll.ViewportHeight - oldHeight) < 2,
                    prefix + "restoring window also restores list height");
                foreach (var (header, label) in headerBoxes)
                {
                    var point = header.TransformToVisual(null).TransformPoint(new(header.ActualWidth / 2, header.ActualHeight / 2));
                    var hit = VisualTreeHelper.FindElementsInHostCoordinates(point, fieldScroll).ToList();
                    Check(hit.Contains(header) && !hit.OfType<CheckBox>().Any(),
                        prefix + $"pointer hit test for {label} excludes the row behind it");
                }
                await Click("静图");
                Check(summary.Text == $"数据 5 · 静图 {OdbOutputSelection.Fields.Length} · GIF 1" && calls == 0,
                    prefix + "pinned still toggle keeps draft data and animation");
                await Click("静图");
                Descendants<CheckBox>(body).Single(b =>
                    AutomationProperties.GetName(b) == "桩身位移大小 静图").IsChecked = true;
                Check(summary.Text == "数据 5 · 静图 1 · GIF 1" && Math.Abs(fieldScroll.VerticalOffset - scrolled) <= 1,
                    prefix + "column change preserves scroll position");
                var keyboardBox = Descendants<CheckBox>(body).First(b =>
                    AutomationProperties.GetName(b).EndsWith(" GIF") && Top(b) >= 0 && Top(b) < extremaHeader.ActualHeight);
                var focused = keyboardBox.Focus(FocusState.Keyboard);
                for (var frame = 0; frame < 20 && Top(keyboardBox) < extremaHeader.ActualHeight - 1; frame++)
                {
                    await Task.Delay(16);
                    body.UpdateLayout();
                }
                Check(focused && keyboardBox.FocusState == FocusState.Keyboard
                    && Top(keyboardBox) >= extremaHeader.ActualHeight - 1
                    && Top(keyboardBox) + keyboardBox.ActualHeight <= fieldScroll.ViewportHeight + 1,
                    prefix + $"keyboard focus clears the heading, top={Top(keyboardBox)}");
                var finalFieldBottom = lastOffset + lastField.ActualHeight;
                await ScrollTo(finalFieldBottom + 8);
                Check(Top(extremaHeader) + extremaHeader.ActualHeight <= 1,
                    prefix + "field headings leave the viewport before load point data");
                var components = Descendants<CheckBox>(body).Where(box =>
                    box.Content is string key && key.Length is 2 or 3 or 4
                    && (key.StartsWith("U") || key.StartsWith("R") || key.StartsWith("CF"))).ToArray();
                Check(components.Length == 24, prefix + "12 load components and 12 history components");
                var area = Descendants<CheckBox>(body).Single(box => AutomationProperties.GetName(box) == "接触面积 CAREA");
                var areaLabel = Descendants<TextBlock>(area).Single(text => text.Text == "CAREA");
                var axisOne = components.First(box => box.Content as string == "CFN1");
                Check(area.IsChecked == false && areaLabel.ActualWidth > 0 && !areaLabel.IsTextTrimmed
                    && areaLabel.TransformToVisual(area).TransformPoint(new(0, 0)).X + areaLabel.ActualWidth <= area.ActualWidth + 1
                    && Math.Abs(area.TransformToVisual(body).TransformPoint(new(0, 0)).X
                        - axisOne.TransformToVisual(body).TransformPoint(new(0, 0)).X) <= 1,
                    prefix + "CAREA is visible, starts unchecked and aligns with CFN1");
                foreach (var column in components.GroupBy(box => ((string)box.Content)[^1]))
                {
                    double Left(FrameworkElement el) => el.TransformToVisual(body).TransformPoint(new(0, 0)).X;
                    Check(column.Max(Left) - column.Min(Left) <= 1,
                        prefix + $"aligned checkbox column {column.Key}");
                    foreach (var box in column)
                    {
                        var label = Descendants<TextBlock>(box).Single(text => text.Text == (string)box.Content);
                        var start = label.TransformToVisual(box).TransformPoint(new(0, 0));
                        Check(start.X >= 24 && !label.IsTextTrimmed && label.ActualWidth > 0
                            && start.X + label.ActualWidth <= box.ActualWidth + 1
                            && Math.Abs(start.Y + label.ActualHeight / 2 - box.ActualHeight / 2) <= 2,
                            prefix + $"{box.Content} spaced and centered at {start.X},{start.Y} in {box.ActualWidth}x{box.ActualHeight}");
                    }
                }
                await ScrollTo(fieldScroll.ScrollableHeight);
                var lastEngineering = Descendants<CheckBox>(body).Single(box =>
                    AutomationProperties.GetName(box) == "荷载分担");
                var bottom = Top(lastEngineering) + lastEngineering.ActualHeight;
                Check(Top(lastEngineering) >= 0 && bottom <= fieldScroll.ViewportHeight + 1
                    && fieldScroll.VerticalOffset >= fieldScroll.ScrollableHeight - 1,
                    prefix + $"last engineering option ends at {bottom} of {fieldScroll.ViewportHeight}");
                var outer = VisualTreeHelper.GetParent(body);
                while (outer is not ScrollViewer && outer is not null) outer = VisualTreeHelper.GetParent(outer);
                var viewport = outer as ScrollViewer
                    ?? throw new InvalidOperationException("Missing ContentDialog viewport");
                _window.AppWindow.Resize(new Windows.Graphics.SizeInt32(Pixels(1330), Pixels(1160)));
                for (var frame = 0; frame < 40 && fieldScroll.ViewportHeight <= oldHeight + 5; frame++)
                    await Task.Delay(16);
                body.UpdateLayout();
                await ScrollTo(fieldScroll.ScrollableHeight);
                var endInDialog = lastEngineering.TransformToVisual(viewport)
                    .TransformPoint(new(0, lastEngineering.ActualHeight)).Y;
                Check(fieldScroll.ViewportHeight > oldHeight + 5 && endInDialog <= viewport.ActualHeight + 1
                    && endInDialog > lastEngineering.ActualHeight && Top(lastEngineering) >= 0,
                    prefix + $"large window last checkbox ends at {endInDialog} of dialog {viewport.ActualHeight}");
                foreach (var name in new[] { "纵筋分层内力", "荷载分担" })
                {
                    var box = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == name);
                    var before = box.IsChecked;
                    var previous = summary.Text;
                    var bounds = box.TransformToVisual(viewport).TransformBounds(new(0, 0, box.ActualWidth, box.ActualHeight));
                    var point = box.TransformToVisual(null).TransformPoint(new(12, box.ActualHeight / 2));
                    Check(box.IsEnabled && bounds.Top >= 0 && bounds.Bottom <= viewport.ActualHeight + 1
                        && VisualTreeHelper.FindElementsInHostCoordinates(point, fieldScroll).Contains(box),
                        prefix + name + " can be hit at the bottom of a large dialog");
                    box.IsChecked = !before;
                    Check(summary.Text != previous && calls == 0, prefix + name + " changes the draft only");
                    box.IsChecked = before;
                    Check(summary.Text == previous, prefix + name + " restores previous summary");
                }
                await ResizeList(originalSize);
                await ScrollTo(0);
                Check(Math.Abs(Top(extremaHeader) - firstHeading) <= 1 && calls == 0,
                    prefix + "returning to the first row restores the original heading position");
                await Click("逐帧极值");
                Check(summary.Text == $"数据 {4 + OdbOutputSelection.Fields.Length} · 静图 1 · GIF 1",
                    prefix + "complete a partially selected extrema column only");
                await Click("逐帧极值");
                Check(summary.Text == "数据 4 · 静图 1 · GIF 1" && calls == 0,
                    prefix + "clearing extrema preserves other data and images");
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
                CheckDetails();
                await Click("静图");
                CheckDetails($"静图 · 全部 {OdbOutputSelection.Fields.Length} 项");
                Check(dialog.IsPrimaryButtonEnabled && summary.Text == $"数据 0 · 静图 {OdbOutputSelection.Fields.Length} · GIF 0"
                    && !keep.IsEnabled, prefix + "image-only draft cannot drop its last output");
                await Click("恢复完整输出");
                CheckDetails("完整数据（含工程计算）", $"静图 · 全部 {OdbOutputSelection.Fields.Length} 项",
                    $"GIF · 全部 {OdbOutputSelection.Fields.Length} 项");
                Check(!extremaHeader.IsEnabled, prefix + "full mode disables individual extrema");
                await Click("仅保留数据");
                Check(summary.Text == "完整数据 · 静图 0 · GIF 0" && !keep.IsEnabled, prefix + "full data without images");
                void CheckPair(int axis)
                {
                    var names = Descendants<CheckBox>(body).Where(b => b.IsChecked == true)
                        .Select(AutomationProperties.GetName).ToHashSet();
                    Check(names.SetEquals([$"位移U{axis}", $"反力RF{axis}"]) && calls == 0
                        && summary.Text == "数据 2 · 静图 0 · GIF 0" && extremaHeader.IsEnabled,
                        prefix + $"axis {axis} selects only the matching pair");
                }
                var menu = (MenuFlyout)pair.Flyout;
                async Task SelectPreset(string label)
                {
                    // Finish the native flyout state transition before clicking
                    // or re-opening it from a continuation.
                    var expanded = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
                    var closed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
                    menu.Opened += (_, _) => expanded.TrySetResult();
                    menu.Closed += (_, _) => closed.TrySetResult();
                    var peer = FrameworkElementAutomationPeer.CreatePeerForElement(pair);
                    ((IExpandCollapseProvider)peer.GetPattern(PatternInterface.ExpandCollapse)).Expand();
                    await expanded.Task.WaitAsync(TimeSpan.FromSeconds(5));
                    await DispatchAsync();
                    var item = menu.Items.OfType<MenuFlyoutItem>().Single(i => i.Text == label);
                    var itemPeer = FrameworkElementAutomationPeer.CreatePeerForElement(item);
                    ((IInvokeProvider)itemPeer.GetPattern(PatternInterface.Invoke)).Invoke();
                    await closed.Task.WaitAsync(TimeSpan.FromSeconds(5));
                    await DispatchAsync();
                }
                foreach (int axis in new[] { 1, 2, 3 })
                {
                    await SelectPreset($"仅 U{axis} + RF{axis}");
                    CheckPair(axis);
                    CheckDetails($"加载点 · U{axis}、RF{axis}");
                }
                await Click("恢复完整输出");
                await SelectPreset("仅 U1 + RF1、U3 + RF3");
                var selected = Descendants<CheckBox>(body).Where(b => b.IsChecked == true)
                    .Select(AutomationProperties.GetName).ToHashSet();
                Check(selected.SetEquals(["位移U1", "反力RF1", "位移U3", "反力RF3"])
                    && summary.Text == "数据 4 · 静图 0 · GIF 0" && !keep.IsEnabled && calls == 0,
                    prefix + "dual direction preset replaces the draft without saving");
                CheckDetails("加载点 · U1、U3、RF1、RF3");
                var equalCount = summary.Text;
                foreach (var name in new[] { "位移U1", "反力RF1", "位移U2", "反力RF2" })
                {
                    var box = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == name);
                    box.IsChecked = !box.IsChecked;
                }
                Check(summary.Text == equalCount && calls == 0, prefix + "same number of different components");
                CheckDetails("加载点 · U2、U3、RF2、RF3");
                await SelectPreset("仅 U1 + RF1、U3 + RF3");
                CheckDetails("加载点 · U1、U3、RF1、RF3");
                await Click("清空");
                await Click("仅 U3 + RF3");
                CheckPair(3);
                var field = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == "桩身位移大小 GIF");
                field.IsChecked = true;
                Check(summary.Text == "数据 2 · 静图 0 · GIF 1" && keep.IsEnabled, prefix + "individual GIF updates counts");
                await Click("清空数据勾选");
                Check(summary.Text == "数据 0 · 静图 0 · GIF 1" && field.IsChecked is true, prefix + "retain only images");
                area.IsChecked = true;
                CheckDetails("接触历程 · CAREA", "GIF · 桩身位移大小");
                foreach (var name in new[] { "位移U1", "反力RF1", "法向力CFN3", "荷载分担", "桩身位移大小 逐帧极值" })
                {
                    var box = Descendants<CheckBox>(body).Single(b => AutomationProperties.GetName(b) == name);
                    if (!box.IsEnabled) throw new InvalidOperationException(name);
                    box.IsChecked = true;
                }
                await Click("静图");
                await Click("仅保留数据");
                Check(summary.Text == "数据 6 · 静图 0 · GIF 0" && !keep.IsEnabled && calls == 0,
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
                    body.UpdateLayout();
                    var heightBeforeError = fieldScroll.ViewportHeight;
                    await Click("保存");
                    body.UpdateLayout();
                    await DispatchAsync();
                    body.UpdateLayout();
                    Check(fieldScroll.ViewportHeight < heightBeforeError && fieldScroll.ViewportHeight >= 140,
                        prefix + "save failure reserves space for the inline error");
                    Check(calls == 1 && !savedCurve && curve.IsChecked == true && ReferenceEquals(saved, initial) && Descendants<TextBlock>(body)
                        .Any(t => t.Text == "写入失败，保留原选择" && t.Visibility == Visibility.Visible),
                        prefix + "failed save leaves the draft open for retry");
                }
                await Click(cancel ? "取消" : "保存");
                var result = await showing.AsTask().WaitAsync(TimeSpan.FromSeconds(10));
                Check(cancel ? result == ContentDialogResult.None && calls == 0 && !savedCurve && ReferenceEquals(saved, initial)
                    : result == ContentDialogResult.Primary && calls == 2 && saved is { StaticFields.Length: 0, AnimationFields.Length: 0 }
                      && savedCurve && saved.Data.SequenceEqual(initial.Data.Where(k => k != "PILE_U_MAG").Append("H_CAREA").Order(StringComparer.Ordinal)),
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
            await CheckSoilSectionAsync(theme);
        }
    }

    private async Task CheckSoilSectionAsync(ElementTheme theme)
    {
        var prefix = $"Soil section {theme}: ";
        var light = theme == ElementTheme.Light;
        var saves = 0;
        double? saved = null;
        OdbOutputSelection? plan = null;
        var dialog = OutputSelectionDialog.Create(_root.XamlRoot, null, false, -12.5, (next, _, y, _) =>
        {
            saves++;
            plan = next;
            saved = y;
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
            var coordinate = Named<TextBox>(body, "SoilSectionCoordinate");
            var scroll = Named<ScrollViewer>(body, "OutputVariableList");
            var summary = Named<TextBlock>(body, "PendingOutputSummary");
            async Task Press(string label)
            {
                for (DependencyObject? owner = body; owner != null; owner = VisualTreeHelper.GetParent(owner))
                    if (Descendants<Button>(owner).FirstOrDefault(b => b.Content as string == label) is { } button)
                    {
                        ((IInvokeProvider)new ButtonAutomationPeer(button)).Invoke();
                        await DispatchAsync();
                        await DispatchAsync();
                        return;
                    }
                throw new InvalidOperationException($"Missing button {label}");
            }
            Check(coordinate.IsEnabled && coordinate.Text == "-12.5"
                && AutomationProperties.GetHelpText(summary).Contains("Y = -12.5"), prefix + "restored signed coordinate");
            await Press("恢复完整输出");
            Check(coordinate.Text == "" && coordinate.IsEnabled, prefix + "restore clears the override");
            coordinate.Text = "1e400";
            await Press("保存");
            await Task.Delay(360);
            body.UpdateLayout();
            var bounds = coordinate.TransformToVisual(scroll).TransformBounds(new(0, 0, coordinate.ActualWidth, coordinate.ActualHeight));
            var visibleError = Descendants<TextBlock>(body).Any(t => t.Visibility == Visibility.Visible
                && t.Text.StartsWith("请填写土体切面"));
            Check(saves == 0 && visibleError && coordinate.FocusState != FocusState.Unfocused,
                prefix + $"invalid coordinate {coordinate.Text}, saves={saves}, error={visibleError}, focus={coordinate.FocusState}, bounds={bounds}");
            Check(bounds.Left >= 0 && bounds.Right <= scroll.ViewportWidth + 1 && bounds.Top >= -1
                && bounds.Bottom <= scroll.ViewportHeight + 1 && coordinate.ActualHeight >= 32,
                prefix + $"visible input {bounds} in {scroll.ViewportWidth} × {scroll.ViewportHeight}");
            if (!light)
            {
                await Press("清空");
                Check(!coordinate.IsEnabled, prefix + "no soil selection");
                var field = Descendants<CheckBox>(body).Single(b =>
                    AutomationProperties.GetName(b) == "土体竖向应力 S33（XZ 切片） 逐帧极值");
                field.IsChecked = true;
                Check(coordinate.IsEnabled, prefix + "soil extrema alone enable the input");
            }
            coordinate.Text = light ? "0" : "-2.75";
            await DispatchAsync();
            await Press("保存");
            var result = await showing.AsTask().WaitAsync(TimeSpan.FromSeconds(10));
            Check(result == ContentDialogResult.Primary && saves == 1 && saved == (light ? 0 : -2.75)
                && (light ? plan is null : plan?.Data is ["SOIL_S33_XZ"]), prefix + "saved full or custom request");
        }
        finally
        {
            if (showing.Status == Windows.Foundation.AsyncStatus.Started) dialog.Hide();
            dialog.Content = null;
            await DispatchAsync();
        }
    }
}
