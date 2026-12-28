using System.Collections.ObjectModel;
using AbaqusTools.WinUI.Explorer;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;
using Windows.Storage.Pickers;
using Line = Microsoft.UI.Xaml.Shapes.Line;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class RestartChainPage : Page, IWorkbenchExplorerPage
{
    private readonly ObservableCollection<RestartChainNode> _nodes = [];
    private bool _refreshBusy;
    private RestartChainNode? _selectedNode;
    private Button? _selectedGraphButton;
    private bool _planPending;
    private readonly RestartChainExplorerAdapter _explorerAdapter;

    public RestartChainPage()
    {
        InitializeComponent();
        _explorerAdapter = new RestartChainExplorerAdapter(() => RefreshAsync("依赖链已刷新"), SelectExplorerNode);
        App.Current.Session.Register(this, "restart-chain", []);
        Loaded += OnPageLoaded;
    }

    public IWorkbenchExplorerAdapter ExplorerAdapter => _explorerAdapter;

    private async void OnPageLoaded(object sender, RoutedEventArgs e)
    {
        await RefreshAsync();
    }

    private async void OnRefreshClicked(object sender, RoutedEventArgs e)
    {
        await RefreshAsync("重启动依赖校验完成");
    }

    private async Task RefreshAsync(string? feedbackTitle = null)
    {
        if (_refreshBusy)
        {
            return;
        }

        _refreshBusy = true;
        RefreshButton.IsEnabled = false;
        try
        {
            var snapshot = await App.Current.ControlPlane.GetRestartChainsAsync();
            var selectedItemId = _selectedNode?.ItemId;
            _nodes.Clear();
            foreach (var node in snapshot.GraphNodes.Count > 0
                         ? snapshot.GraphNodes
                         : snapshot.Nodes)
            {
                _nodes.Add(node);
            }
            _selectedNode = _nodes.FirstOrDefault(node => string.Equals(
                node.ItemId,
                selectedItemId,
                StringComparison.Ordinal));
            RenderRestartGraph();
            UpdateExplorer(snapshot);

            EmptyChainPanel.Visibility = snapshot.NodeCount == 0
                ? Visibility.Visible
                : Visibility.Collapsed;
            ChainSummaryText.Text = $"{snapshot.ChainCount} 条链 · {_nodes.Count} 个节点 · {snapshot.NodeCount} 个重启动作业";
            CycleCheckText.Text = CheckText(snapshot.Checks.CycleCount);
            MissingCheckText.Text = CheckText(snapshot.Checks.MissingParentCount);
            PathCheckText.Text = CheckText(snapshot.Checks.IncompatiblePathCount);
            OrderCheckText.Text = snapshot.HasIssues
                ? $"{snapshot.NodeCount} 个重启动作业中 {snapshot.Checks.ValidCount} 个依赖有效，{snapshot.Checks.UpstreamInvalidCount} 个受上游影响"
                : $"依赖有效 · {snapshot.Checks.ValidCount} 个重启动作业";
            if (feedbackTitle is not null)
                App.Current.MainWindow.ShowFeedback(feedbackTitle, snapshot.NodeCount == 0
                    ? "正式队列中尚无重启动作业。"
                    : $"循环 {snapshot.Checks.CycleCount} · 缺失 {snapshot.Checks.MissingParentCount} · 路径不兼容 {snapshot.Checks.IncompatiblePathCount} · 受上游影响 {snapshot.Checks.UpstreamInvalidCount}",
                    snapshot.HasIssues ? InfoBarSeverity.Warning :
                        snapshot.NodeCount == 0 ? InfoBarSeverity.Informational : InfoBarSeverity.Success);
            App.Current.MainWindow.ReportPageStatus(
                snapshot.HasIssues ? "重启动依赖需要修正" : "重启动依赖校验完成");
        }
        catch (ControlPlaneException exception)
        {
            ShowError(exception.ToDisplayMessage());
        }
        catch (Exception exception)
        {
            ShowError(exception.Message);
        }
        finally
        {
            _refreshBusy = false;
            RefreshButton.IsEnabled = true;
        }
    }

    private void RenderRestartGraph()
    {
        RestartGraphCanvas.Children.Clear();
        _selectedGraphButton = null;
        if (_selectedNode is null)
        {
            ApplySelectedNode(null, null);
        }
        if (_nodes.Count == 0)
        {
            RestartGraphCanvas.ClearValue(WidthProperty);
            RestartGraphCanvas.ClearValue(HeightProperty);
            return;
        }

        const double nodeWidth = 230;
        const double nodeHeight = 116;
        const double horizontalGap = 92;
        const double verticalGap = 28;
        var positions = new Dictionary<string, (double X, double Y)>();
        foreach (var stageGroup in _nodes.GroupBy(node => Math.Max(1, node.Stage)))
        {
            var stageNodes = stageGroup.OrderBy(node => node.JobName, StringComparer.OrdinalIgnoreCase).ToArray();
            for (var index = 0; index < stageNodes.Length; index++)
            {
                positions[stageNodes[index].JobId] = (
                    36 + (stageGroup.Key - 1) * (nodeWidth + horizontalGap),
                    36 + index * (nodeHeight + verticalGap));
            }
        }

        foreach (var node in _nodes)
        {
            if (string.IsNullOrWhiteSpace(node.ParentJobId)
                || !positions.TryGetValue(node.ParentJobId, out var parentPosition)
                || !positions.TryGetValue(node.JobId, out var childPosition))
            {
                continue;
            }
            RestartGraphCanvas.Children.Add(new Line
            {
                X1 = parentPosition.X + nodeWidth,
                Y1 = parentPosition.Y + nodeHeight / 2,
                X2 = childPosition.X,
                Y2 = childPosition.Y + nodeHeight / 2,
                Stroke = ResourceBrush("ControlStrokeColorDefaultBrush"),
                StrokeThickness = 2,
            });
        }

        foreach (var node in _nodes)
        {
            var button = CreateGraphNode(node, nodeWidth, nodeHeight);
            var position = positions[node.JobId];
            Canvas.SetLeft(button, position.X);
            Canvas.SetTop(button, position.Y);
            RestartGraphCanvas.Children.Add(button);
            if (_selectedNode is not null
                && string.Equals(_selectedNode.ItemId, node.ItemId, StringComparison.Ordinal))
            {
                ApplySelectedNode(node, button);
            }
        }

        var maxStage = _nodes.Max(node => Math.Max(1, node.Stage));
        var maxRows = _nodes.GroupBy(node => Math.Max(1, node.Stage)).Max(group => group.Count());
        RestartGraphCanvas.Width = Math.Max(860, 72 + maxStage * (nodeWidth + horizontalGap));
        RestartGraphCanvas.Height = Math.Max(520, 72 + maxRows * (nodeHeight + verticalGap));
    }

    private void UpdateExplorer(RestartChainSnapshot snapshot)
    {
        var groups = _nodes
            .GroupBy(node => node.Stage)
            .OrderBy(group => group.Key)
            .Select(group => WorkbenchExplorerAdapterBase.Group(
                $"restart:stage:{group.Key}",
                group.Key == 0 ? "阶段未定" : $"阶段 {group.Key}",
                group.Select(node => new ExplorerItem
                {
                    StableId = $"restart:job:{node.JobId}",
                    Kind = ExplorerItemKind.RestartChain,
                    EntityId = node.ItemId,
                    Title = node.JobName,
                    Subtitle = node.IsRestart
                        ? $"前置：{node.ParentJobName} · {node.JobStatus}"
                        : $"基础计算 · {node.JobStatus}",
                    Path = node.OutputOdb,
                    Status = node.ValidationStatus,
                    Badge = node.ValidationStatusDisplay,
                    IconGlyph = node.IsRestart ? "\uE895" : "\uE9D5",
                }),
                group.Count().ToString()))
            .ToArray();
        _explorerAdapter.Update(
            "计算依赖与结果生成保持分离",
            $"{snapshot.ChainCount} 条链 · {_nodes.Count} 个图谱节点",
            groups);
    }

    private void SelectExplorerNode(ExplorerItem item)
    {
        var node = _nodes.FirstOrDefault(candidate => string.Equals(
            candidate.ItemId,
            item.EntityId,
            StringComparison.Ordinal));
        var button = RestartGraphCanvas.Children
            .OfType<Button>()
            .FirstOrDefault(candidate => candidate.Tag == node);
        ApplySelectedNode(node, button);
    }

    private Button CreateGraphNode(RestartChainNode node, double width, double height)
    {
        var panel = new StackPanel { Spacing = 5 };
        panel.Children.Add(new TextBlock
        {
            Text = node.JobName,
            FontWeight = Microsoft.UI.Text.FontWeights.SemiBold,
            TextTrimming = TextTrimming.CharacterEllipsis,
        });
        panel.Children.Add(new TextBlock
        {
            Text = node.IsRestart ? (node.Stage > 0 ? $"Restart · 阶段 {node.Stage}" : "Restart · 阶段未定") : "基础计算",
            Foreground = ResourceBrush("TextFillColorSecondaryBrush"),
        });
        panel.Children.Add(new TextBlock
        {
            Text = string.IsNullOrWhiteSpace(node.JobStatus) ? "未运行" : node.JobStatus,
            Foreground = ResourceBrush("TextFillColorSecondaryBrush"),
        });
        panel.Children.Add(new TextBlock
        {
            Text = string.IsNullOrWhiteSpace(node.OutputOdb)
                ? Path.GetFileName(node.InpPath)
                : Path.GetFileName(node.OutputOdb),
            Foreground = ResourceBrush("TextFillColorSecondaryBrush"),
            TextTrimming = TextTrimming.CharacterEllipsis,
        });
        var button = new Button
        {
            Width = width,
            Height = height,
            Padding = new Thickness(14, 10, 14, 10),
            HorizontalContentAlignment = HorizontalAlignment.Stretch,
            VerticalContentAlignment = VerticalAlignment.Center,
            Content = panel,
            Tag = node,
            BorderThickness = new Thickness(1),
            BorderBrush = NodeBorderBrush(node),
            Background = ResourceBrush("LayerFillColorDefaultBrush"),
        };
        button.Click += OnGraphNodeClicked;
        return button;
    }

    private void OnGraphNodeClicked(object sender, RoutedEventArgs e)
    {
        if (sender is Button { Tag: RestartChainNode node } button)
        {
            ApplySelectedNode(node, button);
        }
    }

    private void ApplySelectedNode(RestartChainNode? node, Button? button)
    {
        if (_selectedGraphButton is not null
            && _selectedGraphButton.Tag is RestartChainNode previous)
        {
            _selectedGraphButton.BorderThickness = new Thickness(1);
            _selectedGraphButton.BorderBrush = NodeBorderBrush(previous);
        }
        _selectedNode = node;
        _selectedGraphButton = button;
        if (node is null)
        {
            SelectedStageText.Text = "选择计算节点后显示作业、输入文件、预期 ODB 与重启动依赖。";
            GenerateFullResultButton.IsEnabled = false;
            EditDependencyButton.IsEnabled = false;
            LocateInQueueButton.IsEnabled = false;
            return;
        }
        if (button is not null)
        {
            button.BorderThickness = new Thickness(3);
            button.BorderBrush = ResourceBrush("AccentFillColorDefaultBrush");
        }

        GenerateFullResultButton.IsEnabled = !_planPending && node.IsRestart
            && string.Equals(node.ValidationStatus, "valid", StringComparison.Ordinal);
        EditDependencyButton.IsEnabled = node.IsRestart;
        LocateInQueueButton.IsEnabled = !string.IsNullOrWhiteSpace(node.ItemId);
        SelectedStageText.Text =
            $"作业：{node.JobName}\n前置作业：{node.ParentJobName}\n作业状态：{node.JobStatus}\n"
            + $"校验：{node.ValidationMessage}\n输入：{node.InpPath}\n依赖 ODB：{node.OldjobPath}\n"
            + $"阶段结果：{node.OutputOdb}";
    }

    private async void OnGenerateFullResultClicked(object sender, RoutedEventArgs e)
    {
        var node = _selectedNode;
        if (node is null || !node.IsRestart || string.IsNullOrWhiteSpace(node.ItemId))
        {
            return;
        }
        _planPending = true;
        GenerateFullResultButton.IsEnabled = false;
        try
        {
            var plan = await App.Current.ControlPlane.CreateRestartResultPlanAsync(node.ItemId);
            if (!IsLoaded || _selectedNode?.ItemId != node.ItemId)
                return;
            if (!plan.Valid)
            {
                ShowError(plan.Issues.Count > 0
                    ? string.Join(Environment.NewLine, plan.Issues)
                    : "当前节点尚不能生成完整结果。");
                return;
            }
            App.Current.MainWindow.NavigateToOdbMergePlan(plan);
        }
        catch (ControlPlaneException exception)
        {
            ShowError(exception.ToDisplayMessage());
        }
        catch (Exception exception)
        {
            ShowError(exception.Message);
        }
        finally
        {
            _planPending = false;
            ApplySelectedNode(_selectedNode, _selectedGraphButton);
        }
    }

    private void OnZoomOutClicked(object sender, RoutedEventArgs e)
    {
        ChangeZoom(-0.1f);
    }

    private void OnZoomInClicked(object sender, RoutedEventArgs e)
    {
        ChangeZoom(0.1f);
    }

    private void ChangeZoom(float delta)
    {
        var viewer = RestartGraphScrollViewer;
        var factor = Math.Clamp(viewer.ZoomFactor + delta, viewer.MinZoomFactor, viewer.MaxZoomFactor);
        viewer.ChangeView(null, null, factor, disableAnimation: true);
    }

    private static Brush ResourceBrush(string key) =>
        (Brush)Application.Current.Resources[key];

    private static Brush NodeBorderBrush(RestartChainNode node) =>
        ResourceBrush(string.Equals(node.ValidationStatus, "valid", StringComparison.Ordinal)
            ? "ControlStrokeColorDefaultBrush"
            : "SystemFillColorCriticalBrush");

    private async void OnEditDependencyClicked(object sender, RoutedEventArgs e)
    {
        if (_selectedNode is not RestartChainNode node
            || string.IsNullOrWhiteSpace(node.ItemId))
        {
            return;
        }

        try
        {
            var oldjobBox = new TextBox
            {
                Header = "前置作业 ODB",
                Text = node.OldjobPath,
                PlaceholderText = "输入或选择前置作业的 .odb 路径",
            };
            var chooseButton = new Button
            {
                Content = "选择 ODB…",
                HorizontalAlignment = HorizontalAlignment.Left,
            };
            chooseButton.Click += async (_, _) =>
            {
                var selectedPath = await PickOdbAsync();
                if (selectedPath is not null)
                {
                    oldjobBox.Text = selectedPath;
                }
            };
            var error = new TextBlock
            {
                Visibility = Visibility.Collapsed,
                TextWrapping = TextWrapping.Wrap,
                Foreground = ResourceBrush("SystemFillColorCriticalBrush"),
                IsTextSelectionEnabled = true,
            };
            string? rejectedPath = null;
            oldjobBox.TextChanged += (_, _) =>
            {
                if (oldjobBox.Text.Trim() != rejectedPath)
                    error.Visibility = Visibility.Collapsed;
            };
            var panel = new StackPanel { Spacing = 10 };
            panel.Children.Add(new TextBlock
            {
                Text = $"作业：{node.JobName}",
            });
            panel.Children.Add(oldjobBox);
            panel.Children.Add(error);
            panel.Children.Add(chooseButton);
            panel.Children.Add(new TextBlock
            {
                Text = "保存前会检查循环和前置作业。前置作业尚在队列中时可填写预期 ODB 路径；留空后，含 Restart 指令的作业会等待指定前置。",
                Foreground = (Microsoft.UI.Xaml.Media.Brush)Application.Current.Resources[
                    "TextFillColorSecondaryBrush"],
                TextWrapping = TextWrapping.Wrap,
            });
            var dialog = new ContentDialog
            {
                XamlRoot = XamlRoot,
                Title = "编辑重启动依赖",
                Content = Controls.ServerDialogLayout.Content(panel),
                PrimaryButtonText = "保存并重新校验",
                CloseButtonText = "取消",
                DefaultButton = ContentDialogButton.Primary,
            };
            Controls.ServerDialogLayout.KeepExistingWidth(dialog);
            dialog.PrimaryButtonClick += async (_, args) =>
            {
                var deferral = args.GetDeferral();
                args.Cancel = true;
                var requestedPath = oldjobBox.Text.Trim();
                oldjobBox.IsReadOnly = true;
                chooseButton.IsEnabled = false;
                try
                {
                    await App.Current.ControlPlane.UpdateRestartDependencyAsync(
                        node.ItemId, requestedPath, expectedEditRevision: node.EditRevision);
                    args.Cancel = false;
                }
                catch (Exception exception)
                {
                    rejectedPath = requestedPath;
                    error.Text = exception is ControlPlaneException api ? api.ToDisplayMessage() : exception.Message;
                    error.Visibility = Visibility.Visible;
                    oldjobBox.Focus(FocusState.Programmatic);
                }
                finally
                {
                    oldjobBox.IsReadOnly = false;
                    chooseButton.IsEnabled = true;
                    deferral.Complete();
                }
            };

            if (await dialog.ShowAsync() == ContentDialogResult.Primary)
                await RefreshAsync("重启动依赖已保存");
        }
        catch (ControlPlaneException exception)
        {
            ShowError(exception.ToDisplayMessage(), "重启动依赖未保存");
        }
        catch (Exception exception)
        {
            ShowError(exception.Message, "重启动依赖未保存");
        }
    }

    private void OnLocateInQueueClicked(object sender, RoutedEventArgs e)
    {
        if (_selectedNode is RestartChainNode node
            && !string.IsNullOrWhiteSpace(node.ItemId))
        {
            App.Current.MainWindow.NavigateToQueueItem(node.ItemId);
        }
    }

    private static async Task<string?> PickOdbAsync()
    {
        var picker = new FileOpenPicker
        {
            SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            CommitButtonText = "设为前置作业",
        };
        picker.FileTypeFilter.Add(".odb");
        var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
        return (await picker.PickSingleFileAsync())?.Path;
    }

    private void ShowError(string message, string title = "依赖链读取失败")
    {
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Error);
    }

    private static string CheckText(int count)
    {
        return count == 0 ? "通过" : $"发现 {count} 项";
    }
}
