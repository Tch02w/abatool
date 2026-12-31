using System.Globalization;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AbaqusTools.WinUI.Controls;

internal static class OutputSelectionDialog
{
    internal static string Describe(OdbOutputSelection value) =>
        $"{(value.Data.Contains("FULL") ? "完整数据" : $"数据 {value.Data.Length}")} · 静图 {value.StaticFields.Length} · GIF {value.AnimationFields.Length}";

    internal static void SetDetails(TextBlock summary, OdbOutputSelection? selection, double? coordinate = null)
    {
        var lines = new List<string>();
        var data = selection?.Data;
        void Add(string label, IEnumerable<string> names)
        {
            var text = string.Join("、", names);
            if (text.Length > 0) lines.Add($"{label} · {text}");
        }
        void AddFields(string label, string[]? keys)
        {
            var fields = OdbOutputSelection.Fields;
            if (keys is null || fields.All(field => keys.Contains(field.Field)))
                lines.Add($"{label} · 全部 {fields.Length} 项");
            else
                Add(label, fields.Where(field => keys.Contains(field.Field)).Select(field => field.Label));
        }
        if (data is null || data.Contains("FULL"))
            lines.Add("完整数据（含工程计算）");
        else
        {
            Add("加载点", OdbOutputSelection.Vectors.SelectMany(vector =>
                "123".Select(axis => vector.Key + axis)).Where(data.Contains));
            Add("接触历程", data.Where(key => key.StartsWith("H_", StringComparison.Ordinal)).Select(key => key[2..]));
            Add("工程计算", OdbOutputSelection.Engineering.Where(item => data.Contains(item.Key)).Select(item => item.Label));
            AddFields("逐帧极值", data);
        }
        AddFields("静图", selection?.StaticFields);
        AddFields("GIF", selection?.AnimationFields);
        if (coordinate is double y && selection?.RequestsSoilSection != false)
            lines.Add(FormattableString.Invariant($"土体 XZ 切面 · Y = {y}（模型长度单位）"));
        var details = string.Join(Environment.NewLine, lines);
        AutomationProperties.SetHelpText(summary, details);
        ToolTipService.SetToolTip(summary, details.Length == 0 ? null : details);
    }

    // The original headings remain in the tab order. Clip only the covered part of
    // the field rows so their checkboxes cannot show through or take the click.
    private static void TrackFieldHeading(ScrollViewer scroll, StackPanel content, Grid heading, StackPanel fields)
    {
        var shift = new TranslateTransform();
        var clip = new RectangleGeometry();
        heading.RenderTransform = shift;

        void Update()
        {
            if (fields.ActualHeight <= 0 || heading.ActualHeight <= 0) return;
            var top = fields.TransformToVisual(content).TransformPoint(default).Y;
            var start = top - content.Spacing - heading.ActualHeight;
            var offset = Math.Clamp(scroll.VerticalOffset - start, 0, fields.ActualHeight + content.Spacing);
            if (shift.Y == 0 && offset == 0) return;
            shift.Y = offset;
            if (offset <= 0)
            {
                fields.Clip = null;
                return;
            }
            var hidden = Math.Min(fields.ActualHeight, offset);
            clip.Rect = new Windows.Foundation.Rect(0, hidden, fields.ActualWidth, fields.ActualHeight - hidden);
            if (fields.Clip is null) fields.Clip = clip;
        }

        scroll.ViewChanged += (_, _) => Update();
        content.SizeChanged += (_, _) => Update();
        fields.SizeChanged += (_, _) => Update();
        // Include the pinned header in WinUI's own keyboard focus scroll.
        fields.BringIntoViewRequested += (_, args) =>
        {
            if (args.TargetElement is not CheckBox { FocusState: FocusState.Keyboard }) return;
            var margin = heading.ActualHeight + content.Spacing;
            var target = args.TargetRect;
            args.TargetRect = new Windows.Foundation.Rect(
                target.X, target.Y - margin, target.Width, target.Height + margin);
        };
    }

    internal static ContentDialog Create(XamlRoot root, OdbOutputSelection? initial, bool allFramesForCurves,
        double? initialCoordinate, Func<OdbOutputSelection?, bool, double?, Action<string>, bool> save)
    {
        bool applyingPreset = false;
        var data = new Dictionary<string, CheckBox>();
        var extrema = new Dictionary<string, CheckBox>();
        var still = new Dictionary<string, CheckBox>();
        var gifs = new Dictionary<string, CheckBox>();
        var full = new CheckBox { Content = "完整数据（含工程计算）" };
        var content = new StackPanel { Spacing = 6, Padding = new Thickness(0, 0, 16, 0) };
        var controls = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6 };
        var error = new TextBlock { TextWrapping = TextWrapping.Wrap, Visibility = Visibility.Collapsed };
        var scroll = new ScrollViewer
        {
            Content = content, VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
            HorizontalScrollMode = ScrollMode.Disabled, HorizontalScrollBarVisibility = ScrollBarVisibility.Disabled,
        };
        AutomationProperties.SetAutomationId(scroll, "OutputVariableList");
        var summary = Label("");
        AutomationProperties.SetAutomationId(summary, "PendingOutputSummary");
        var status = new Grid { ColumnSpacing = 8 };
        status.ColumnDefinitions.Add(new ColumnDefinition());
        status.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        var fullCurve = new CheckBox
        {
            Content = "全程曲线 · 跳过自动损伤选帧",
            IsChecked = allFramesForCurves, Visibility = Visibility.Collapsed,
        };
        AutomationProperties.SetAutomationId(fullCurve, "AllFramesForCurves");
        ToolTipService.SetToolTip(fullCurve, "自动选帧的模型改用全部帧，省去损伤扫描。保留手动帧和指定的破坏前帧。模型原参数不变。");
        // The dialog template caps its own height even when the workbench is maximized.
        // Give only the list the remaining space below the measured controls and errors.
        var body = new Grid { RowSpacing = 8 };
        body.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        body.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
        body.Children.Add(new StackPanel { Spacing = 8, Children = { controls, status, fullCurve, error } });
        Grid.SetRow(scroll, 1);
        body.Children.Add(scroll);
        var dialog = new ContentDialog
        {
            XamlRoot = root, Title = "选择输出变量", Content = body,
            PrimaryButtonText = "保存", CloseButtonText = "取消", DefaultButton = ContentDialogButton.Primary,
        };

        var coordinate = new TextBox
        {
            PlaceholderText = "留空沿用默认值", MinWidth = 0, Width = 200,
            Text = initialCoordinate?.ToString(CultureInfo.InvariantCulture) ?? "",
        };
        AutomationProperties.SetAutomationId(coordinate, "SoilSectionCoordinate");
        AutomationProperties.SetName(coordinate, "土体 XZ 切面 Y 坐标");
        const string sectionHint = "按模型长度单位填写，可为负数。仅用于勾选的土体极值、静图和 GIF。";
        AutomationProperties.SetHelpText(coordinate, sectionHint);

        var keepData = new Button { Content = "仅保留数据" };
        keepData.Click += (_, _) => ApplyPreset(() =>
        {
            foreach (var box in still.Values.Concat(gifs.Values)) box.IsChecked = false;
        });
        ToolTipService.SetToolTip(keepData, "保留当前数据项，取消全部静图和 GIF 勾选。已有结果文件不受影响。");
        Grid.SetColumn(keepData, 1);
        status.Children.Add(summary);
        status.Children.Add(keepData);

        static TextBlock Label(string text) => new()
        {
            Text = text, VerticalAlignment = VerticalAlignment.Center, TextWrapping = TextWrapping.Wrap,
        };
        static CheckBox Option(Dictionary<string, CheckBox> target, string key, string name, string? text = null)
        {
            var box = new CheckBox
            {
                Content = text, MinWidth = 0, HorizontalAlignment = HorizontalAlignment.Center,
            };
            // Keep native label spacing on named options. Only the field matrix uses bare boxes.
            if (text is null) box.Padding = new Thickness(0);
            AutomationProperties.SetName(box, name);
            target.Add(key, box);
            return box;
        }
        Grid Row(string title, FrameworkElement[] cells, int[]? widths = null, Panel? parent = null)
        {
            var row = new Grid { ColumnSpacing = 4 };
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            row.Children.Add(Label(title));
            foreach (var cell in cells)
            {
                var width = widths?[row.ColumnDefinitions.Count - 1] ?? 82;
                row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(width) });
                cell.HorizontalAlignment = cell is CheckBox { Content: not null }
                    ? HorizontalAlignment.Left : HorizontalAlignment.Center;
                Grid.SetColumn(cell, row.ColumnDefinitions.Count - 1);
                row.Children.Add(cell);
            }
            (parent ?? content).Children.Add(row);
            return row;
        }
        void Section(string title) => content.Children.Add(new TextBlock
        {
            Text = title, FontWeight = Microsoft.UI.Text.FontWeights.SemiBold, Margin = new Thickness(0, 6, 0, 0),
        });
        void Hint(string text) => content.Children.Add(new TextBlock
        {
            Text = text, TextWrapping = TextWrapping.Wrap, Opacity = 0.75, FontSize = 12,
        });
        void ApplyPreset(Action action)
        {
            applyingPreset = true;
            try { action(); }
            finally { applyingPreset = false; }
            Refresh();
        }
        Button ActionButton(string text, Action action)
        {
            var button = new Button { Content = text };
            button.Click += (_, _) => ApplyPreset(action);
            return button;
        }
        Button ToggleAll(string title, Dictionary<string, CheckBox> boxes)
        {
            var button = ActionButton(title, () =>
            {
                var select = boxes.Values.Any(box => box.IsChecked != true);
                foreach (var box in boxes.Values) box.IsChecked = select;
            });
            button.Padding = new Thickness(6, 4, 6, 4);
            ToolTipService.SetToolTip(button, $"全选或取消全部{title}");
            return button;
        }

        content.Children.Add(full);
        Hint("取消「完整数据」后可自选数据。点列标题可全选或取消该列。只改数据时，符合条件的图像可复用。");
        int[] fieldWidths = [84, 54, 54];
        var toggleExtrema = ToggleAll("逐帧极值", extrema);
        var heading = Row("场变量", [toggleExtrema, ToggleAll("静图", still), ToggleAll("GIF", gifs)], fieldWidths);
        var fields = new StackPanel { Spacing = content.Spacing };
        content.Children.Add(fields);
        foreach (var (key, name) in OdbOutputSelection.Fields)
        {
            var value = Option(data, key, name + " 逐帧极值");
            extrema.Add(key, value);
            Row(name, [value, Option(still, key, name + " 静图"), Option(gifs, key, name + " GIF")], fieldWidths, fields);
        }
        TrackFieldHeading(scroll, content, heading, fields);
        Hint("极值取自每帧视口的原始范围，未套用分组色标。完整数据沿用原工作簿，不含自选极值表。自选 GIF 只保留动画。");
        Row("土体 XZ 切面 Y 坐标", [coordinate], [200]);
        Hint(sectionHint);
        Section("加载点数据");
        Hint("只选加载点或接触历程时，先保存再读取结构，可快速获取参数。浏览可用输出时再补全目录。");
        foreach (var (key, name) in OdbOutputSelection.Vectors)
            Row(name, [.. "123".Select(axis => Option(data, key + axis, name + key + axis, key + axis)),
                new Border()]); // Align axes with the history rows below. Only histories have a magnitude column.
        Section("接触历程");
        Hint("保留各区域的原始采样时间。1、2、3 为方向分量，M 为大小。");
        foreach (var (key, name) in OdbOutputSelection.Histories)
            Row(name, "123M".Select(axis => Option(data, "H_" + key + axis, name + key + axis, key + axis)).ToArray());
        var area = Option(data, "H_CAREA", "接触面积 CAREA", "CAREA");
        ToolTipService.SetToolTip(area, "按接触区域保留原始面积和采样时间。面积不参与荷载分担计算。");
        Row("接触面积", [area, new Border(), new Border(), new Border()]);
        Section("工程计算");
        Hint("轴力和弯矩需要截面力。只选纵筋或荷载分担可跳过截面切割。纵筋按选帧汇总，荷载分担保留全程。缺方向分量时相关值留空，幅值另列。");
        foreach (var (key, name) in OdbOutputSelection.Engineering)
        {
            var box = Option(data, key, name, name);
            box.HorizontalAlignment = HorizontalAlignment.Left;
            content.Children.Add(box);
        }

        static string[] Chosen(Dictionary<string, CheckBox> boxes) =>
            [.. boxes.Where(pair => pair.Value.IsChecked is true).Select(pair => pair.Key).Order(StringComparer.Ordinal)];
        OdbOutputSelection Current() => new()
        {
            Data = full.IsChecked is true ? ["FULL"] : Chosen(data),
            StaticFields = Chosen(still), AnimationFields = Chosen(gifs),
        };

        void Refresh()
        {
            var plan = Current();
            var images = plan.StaticFields.Length + plan.AnimationFields.Length;
            var hasData = plan.Data.Length > 0;
            var eligible = plan.SupportsFullCurve;
            fullCurve.Visibility = eligible ? Visibility.Visible : Visibility.Collapsed;
            if (!eligible) fullCurve.IsChecked = false;
            dialog.IsPrimaryButtonEnabled = hasData || images > 0;
            summary.Text = dialog.IsPrimaryButtonEnabled ? Describe(plan) : "请至少选择一项数据、静图或动画。";
            coordinate.IsEnabled = plan.RequestsSoilSection;
            OdbPostprocessOutputOptions.TryParseSectionCoordinate(coordinate.Text, out var y);
            SetDetails(summary, plan, y);
            keepData.IsEnabled = hasData && images > 0;
            error.Visibility = Visibility.Collapsed;
        }

        // A delayed TextChanged could hide the validation error after a rapid Save.
        coordinate.TextChanging += (_, _) => Refresh();
        void OnChanged(object sender, RoutedEventArgs args)
        {
            if (ReferenceEquals(sender, full))
            {
                toggleExtrema.IsEnabled = full.IsChecked != true;
                foreach (var box in data.Values) box.IsEnabled = full.IsChecked != true;
            }
            if (!applyingPreset) Refresh();
        }
        foreach (var box in data.Values.Concat(still.Values).Concat(gifs.Values).Append(full))
        {
            box.Checked += OnChanged;
            box.Unchecked += OnChanged;
        }
        void SetChecks(OdbOutputSelection? plan)
        {
            full.IsChecked = plan is null || plan.Data.Contains("FULL");
            foreach (var (key, box) in data) box.IsChecked = plan?.Data.Contains(key) == true;
            foreach (var (key, box) in still) box.IsChecked = plan is null || plan.StaticFields.Contains(key);
            foreach (var (key, box) in gifs) box.IsChecked = plan is null || plan.AnimationFields.Contains(key);
        }
        void OnlyData(params string[] keys) => SetChecks(new OdbOutputSelection
            { Data = keys, StaticFields = [], AnimationFields = [] });
        controls.Children.Add(ActionButton("恢复完整输出", () =>
        {
            SetChecks(null);
            coordinate.Text = "";
        }));
        void LoadPairs(params int[] axes) => ApplyPreset(() =>
            OnlyData([.. axes.SelectMany(axis => new[] { $"U{axis}", $"RF{axis}" })]));
        var directions = new MenuFlyout();
        int[][] presets = [[1], [2], [3], [1, 3]];
        foreach (var axes in presets)
        {
            var item = new MenuFlyoutItem { Text = "仅 " + string.Join("、", axes.Select(axis => $"U{axis} + RF{axis}")) };
            item.Click += (_, _) => LoadPairs(axes);
            directions.Items.Add(item);
        }
        var pair = new SplitButton { Content = "仅 U3 + RF3", Flyout = directions };
        AutomationProperties.SetAutomationId(pair, "LoadPointDirectionPreset");
        ToolTipService.SetToolTip(pair, "仅保留加载点的位移和反力。点箭头可选单个方向或同时选 1 和 3，所有模型使用相同分量。模型加载方向不变。");
        pair.Click += (_, _) => LoadPairs(3);
        controls.Children.Add(pair);
        var clearData = ActionButton("清空数据勾选", () =>
        {
            full.IsChecked = false;
            foreach (var box in data.Values) box.IsChecked = false;
        });
        ToolTipService.SetToolTip(clearData, "取消所有数据项，保留静图和 GIF 的勾选。已有结果文件不受影响。");
        controls.Children.Add(clearData);
        controls.Children.Add(ActionButton("清空", () => OnlyData()));
        ApplyPreset(() => SetChecks(initial));

        void ShowError(string message)
        {
            error.Text = message;
            error.Visibility = Visibility.Visible;
        }
        dialog.PrimaryButtonClick += (_, args) =>
        {
            var plan = Current();
            try { plan.Validate(); }
            catch (InvalidDataException ex)
            {
                ShowError(ex.Message);
                args.Cancel = true;
                return;
            }
            var useDefault = full.IsChecked is true && plan.StaticFields.Length == still.Count
                && plan.AnimationFields.Length == gifs.Count;
            double? y = null;
            if (plan.RequestsSoilSection && !OdbPostprocessOutputOptions.TryParseSectionCoordinate(coordinate.Text, out y))
            {
                args.Cancel = true;
                ShowError("请填写土体切面的 Y 坐标（如 -12.5 或 0），或留空沿用默认值。");
                coordinate.Focus(FocusState.Programmatic);
                coordinate.DispatcherQueue.TryEnqueue(() =>
                {
                    if (!coordinate.IsLoaded || error.Visibility != Visibility.Visible) return;
                    body.UpdateLayout();
                    coordinate.StartBringIntoView(new BringIntoViewOptions
                    {
                        AnimationDesired = false, VerticalAlignmentRatio = 0.5,
                    });
                });
                return;
            }
            args.Cancel = !save(useDefault ? null : plan, plan.SupportsFullCurve && fullCurve.IsChecked is true, y, ShowError);
        };
        return dialog;
    }
}
