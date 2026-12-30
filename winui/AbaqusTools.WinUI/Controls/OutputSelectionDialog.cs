using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Controls;

internal static class OutputSelectionDialog
{
    internal static string Describe(OdbOutputSelection value) =>
        $"{(value.Data.Contains("FULL") ? "完整数据" : $"数据 {value.Data.Length}")} · 静图 {value.StaticFields.Length} · GIF {value.AnimationFields.Length}";

    internal static ContentDialog Create(XamlRoot root, OdbOutputSelection? initial, bool allFramesForCurves,
        Func<OdbOutputSelection?, bool, Action<string>, bool> save)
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
            MaxHeight = Math.Clamp(root.Size.Height - 350, 180, 580),
        };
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
        var body = new StackPanel { Spacing = 8, Children = { controls, status, fullCurve, error, scroll } };
        var dialog = new ContentDialog
        {
            XamlRoot = root, Title = "选择输出变量", Content = body,
            PrimaryButtonText = "保存", CloseButtonText = "取消", DefaultButton = ContentDialogButton.Primary,
        };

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
                Content = text, MinWidth = 0, Padding = new Thickness(0), HorizontalAlignment = HorizontalAlignment.Center,
            };
            AutomationProperties.SetName(box, name);
            target.Add(key, box);
            return box;
        }
        void Row(string title, FrameworkElement[] cells, int[]? widths = null)
        {
            var row = new Grid { ColumnSpacing = 4 };
            row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
            row.Children.Add(Label(title));
            foreach (var cell in cells)
            {
                var width = widths?[row.ColumnDefinitions.Count - 1] ?? 64;
                row.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(width) });
                cell.HorizontalAlignment = HorizontalAlignment.Center;
                Grid.SetColumn(cell, row.ColumnDefinitions.Count - 1);
                row.Children.Add(cell);
            }
            content.Children.Add(row);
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
        Row("场变量", [toggleExtrema, ToggleAll("静图", still), ToggleAll("GIF", gifs)], fieldWidths);
        foreach (var (key, name) in OdbOutputSelection.Fields)
        {
            var value = Option(data, key, name + " 逐帧极值");
            extrema.Add(key, value);
            Row(name, [value, Option(still, key, name + " 静图"), Option(gifs, key, name + " GIF")], fieldWidths);
        }
        Hint("极值取自每帧视口的原始范围，未套用分组色标。完整数据沿用原工作簿，不含自选极值表。自选 GIF 只保留动画。");
        Section("加载点数据");
        Hint("只选加载点或接触历程时，先保存再读取结构，可快速获取参数。浏览可用输出时再补全目录。");
        foreach (var (key, name) in OdbOutputSelection.Vectors)
            Row(name, "123".Select(axis => Option(data, key + axis, name + key + axis, key + axis)).ToArray());
        Section("接触历程");
        Hint("保留各区域的原始采样时间。1、2、3 为方向分量，M 为大小。");
        foreach (var (key, name) in OdbOutputSelection.Histories)
            Row(name, "123M".Select(axis => Option(data, "H_" + key + axis, name + key + axis, key + axis)).ToArray());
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
            scroll.MaxHeight = Math.Clamp(root.Size.Height - 350, 180, 580) - (eligible ? 40 : 0);
            dialog.IsPrimaryButtonEnabled = hasData || images > 0;
            summary.Text = dialog.IsPrimaryButtonEnabled ? Describe(plan) : "请至少选择一项数据、静图或动画。";
            keepData.IsEnabled = hasData && images > 0;
            error.Visibility = Visibility.Collapsed;
        }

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
        controls.Children.Add(ActionButton("恢复完整输出", () => SetChecks(null)));
        void LoadPair(int axis) => ApplyPreset(() => OnlyData($"U{axis}", $"RF{axis}"));
        var directions = new MenuFlyout();
        foreach (var axis in new[] { 1, 2, 3 })
        {
            var item = new MenuFlyoutItem { Text = $"仅 U{axis} + RF{axis}" };
            item.Click += (_, _) => LoadPair(axis);
            directions.Items.Add(item);
        }
        var pair = new SplitButton { Content = "仅 U3 + RF3", Flyout = directions };
        AutomationProperties.SetAutomationId(pair, "LoadPointDirectionPreset");
        ToolTipService.SetToolTip(pair, "仅保留加载点的位移和反力，点箭头可选方向。不会修改模型的加载方向。");
        pair.Click += (_, _) => LoadPair(3);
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
            args.Cancel = !save(useDefault ? null : plan, plan.SupportsFullCurve && fullCurve.IsChecked is true, ShowError);
        };
        return dialog;
    }
}
