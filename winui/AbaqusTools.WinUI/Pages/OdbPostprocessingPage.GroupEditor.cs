using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private async void OnEditQueuedGroupClicked(object sender, RoutedEventArgs e)
    {
        if (_groupQueue is not { } queue || !AcceptsPendingChanges(queue)
            || SelectedQueueGroup is not { Status: "queued", Run: { } initial } entry) return;
        try { await EditQueuedGroupAsync(queue, entry, initial); }
        catch (Exception error) { ShowWarning(QueueError(error), "等待组设置未保存"); }
    }

    private async Task EditQueuedGroupAsync(OdbPostprocessGroupQueueSnapshot queue, OdbPostprocessGroupQueueItem entry,
        OdbPostprocessRunCreateRequest initial)
    {
        var plan = initial;
        var syncedForceRescan = false;
        var sameRoot = _lastDiscoveryRoot is not null && string.Equals(PathKey(queue.Root), PathKey(_lastDiscoveryRoot),
            StringComparison.OrdinalIgnoreCase);
        OdbExecutionGroup? local = null;
        if (sameRoot && !DraftPending)
        {
            if (entry.Standalone)
            {
                if (entry.Members.Count == 1 && FindRow(entry.Members[0]) is { } row)
                    local = new(entry.Name, [row], true);
            }
            else local = OdbComparisonGroups.ForExecution(WorkspaceRowsForRun()).FirstOrDefault(candidate =>
                !candidate.Standalone && string.Equals(candidate.Name, entry.Name, StringComparison.OrdinalIgnoreCase));
        }
        OdbPendingGroupDraft OpenOriginal()
        {
            var candidates = local is null ? [] : OdbComparisonGroups.OrderMembers(local.Members,
                    _groupMemberOrder.TryGetValue(local.Name, out var order) ? order : [])
                .Where(row => row.HasPostprocessConfiguration && row.PostprocessJob is not null)
                .Select(row => row.PostprocessJob!);
            return new(initial, candidates);
        }

        var draft = OpenOriginal();
        var selected = draft.Members[0];
        while (true)
        {
            var group = plan.Groups.Single();
            var panel = new StackPanel { Spacing = 8 };
            panel.Children.Add(new TextBlock { TextWrapping = TextWrapping.Wrap,
                Text = "只修改本次队列。勾选要提取的成员，点击文件名可选中一行。取消全部勾选可跳过该组。" });
            var list = new ListView { MaxHeight = 230, SelectionMode = ListViewSelectionMode.Single,
                ItemTemplate = (DataTemplate)Resources["PendingMemberTemplate"], ItemsSource = draft.Members,
                SelectedItem = selected };
            AutomationProperties.SetName(list, "等待组成员");
            AutomationProperties.SetAutomationId(list, "PendingMemberList");
            var count = new TextBlock { VerticalAlignment = VerticalAlignment.Center, MinWidth = 92 };
            AutomationProperties.SetAutomationId(count, "PendingMemberCount");
            var actions = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6 };
            actions.Children.Add(count);
            Button ActionButton(string text, string id)
            {
                var button = new Button { Content = text };
                AutomationProperties.SetAutomationId(button, id);
                actions.Children.Add(button);
                return button;
            }
            var up = ActionButton("上移", "PendingMemberUp");
            var down = ActionButton("下移", "PendingMemberDown");
            var all = ActionButton("全选", "PendingMemberAll");
            var none = ActionButton("全不选", "PendingMemberNone");
            var restore = ActionButton("还原", "RestorePendingGroup");
            ToolTipService.SetToolTip(restore, "还原到打开编辑窗口时的成员、顺序、参数和输出设置");
            if (draft.Members.Count == 1)
                up.Visibility = down.Visibility = all.Visibility = none.Visibility = Visibility.Collapsed;
            panel.Children.Add(actions);
            panel.Children.Add(list);
            var sync = new Button { Content = "同步本页的成员、顺序、参数、图例及输出", IsEnabled = local is not null };
            AutomationProperties.SetAutomationId(sync, "SyncPendingGroup");
            panel.Children.Add(sync);
            if (local is null)
                panel.Children.Add(new TextBlock { TextWrapping = TextWrapping.Wrap, Opacity = 0.78,
                    Text = "当前工作区没有可同步的对应组。仍可编辑队列中的成员和参数。" });
            var summary = new TextBlock { TextWrapping = TextWrapping.Wrap,
                Text = $"{OutputSummary(plan.OutputSelection)} · {plan.ImageWidth} × {plan.ImageHeight} {plan.ImageSizeUnit}" +
                    $" · {(plan.ForceRescan ? "强制重扫" : "不强制重扫")}" };
            AutomationProperties.SetAutomationId(summary, "PendingGroupSettings");
            panel.Children.Add(summary);
            var ranges = group.LegendOverrides.Select(pair =>
            {
                var label = LegendFields.FirstOrDefault(field => field.Field == pair.Key).Label ?? pair.Key;
                return $"{label}  {pair.Value.Minimum:G} ～ {pair.Value.Maximum:G}";
            });
            var legend = new TextBlock { TextWrapping = TextWrapping.Wrap,
                Text = group.LegendOverrides.Count == 0 ? "图例范围自动计算" : string.Join(Environment.NewLine, ranges) };
            AutomationProperties.SetAutomationId(legend, "PendingGroupLegends");
            panel.Children.Add(legend);
            var dialog = new ContentDialog { XamlRoot = XamlRoot, Title = $"编辑等待组 · {entry.Name}",
                Content = new ScrollViewer { Content = panel, MaxHeight = 560, Padding = new Thickness(0, 0, 12, 0),
                    VerticalScrollBarVisibility = ScrollBarVisibility.Auto },
                PrimaryButtonText = "保存到等待组", SecondaryButtonText = "编辑选中成员参数…",
                CloseButtonText = "取消", IsSecondaryButtonEnabled = list.SelectedItem is not null };
            void RefreshActions()
            {
                var n = draft.IncludedCount;
                count.Text = $"已选 {n} / {draft.Members.Count}";
                up.IsEnabled = draft.CanMove(list.SelectedIndex, -1);
                down.IsEnabled = draft.CanMove(list.SelectedIndex, 1);
                all.IsEnabled = n < draft.Members.Count;
                none.IsEnabled = n > 0;
                dialog.IsSecondaryButtonEnabled = list.SelectedItem is not null;
                dialog.PrimaryButtonText = n > 0 ? "保存到等待组" : "跳过此组…";
            }
            void Move(int delta)
            {
                if (list.SelectedItem is not OdbPendingMember row) return;
                draft.Move(list.SelectedIndex, delta);
                list.SelectedItem = row;
                list.ScrollIntoView(row);
                RefreshActions();
            }
            var updatingAll = false;
            void OnChecked(object? sender, System.ComponentModel.PropertyChangedEventArgs args)
            {
                if (updatingAll) return;
                list.SelectedItem = sender;
                RefreshActions();
            }
            void SetAll(bool value)
            {
                updatingAll = true;
                try { foreach (var member in draft.Members) member.Included = value; }
                finally { updatingAll = false; }
                RefreshActions();
            }
            bool syncPage = false, reset = false;
            restore.Click += (_, _) => { reset = true; dialog.Hide(); };
            sync.Click += (_, _) => { syncPage = true; dialog.Hide(); };
            up.Click += (_, _) => Move(-1);
            down.Click += (_, _) => Move(1);
            all.Click += (_, _) => SetAll(true);
            none.Click += (_, _) => SetAll(false);
            list.SelectionChanged += (_, _) => RefreshActions();
            list.Loaded += (_, _) => list.ScrollIntoView(selected);
            foreach (var member in draft.Members) member.PropertyChanged += OnChecked;
            RefreshActions();
            ContentDialogResult result;
            try { result = await dialog.ShowAsync(); }
            finally { foreach (var member in draft.Members) member.PropertyChanged -= OnChecked; }
            selected = list.SelectedItem as OdbPendingMember ?? selected;
            if (reset)
            {
                plan = initial;
                syncedForceRescan = false;
                draft = OpenOriginal();
                selected = draft.Members[0];
                continue;
            }
            if (syncPage && local is not null)
            {
                var updated = BuildQueueRequest(local.Members.ToArray(), [local]);
                if (updated is null) continue;
                plan = updated;
                syncedForceRescan = updated.ForceRescan;
                draft = new(updated, []);
                selected = draft.Members[0];
                continue;
            }
            if (result == ContentDialogResult.Secondary)
            {
                var row = (sameRoot ? FindRow(selected.FullPath) : null)
                    ?? new OdbFileRow(CreateRecoveryDiscoveryItem(queue.Root, selected.FullPath));
                var edited = await ShowJobConfigurationDialogAsync(row, selected.Job);
                if (edited is not null) selected.ReplaceJob(edited);
                continue;
            }
            if (result != ContentDialogResult.Primary) return;
            var revised = draft.BuildRequest(queue.Root, initial.Groups.Single().Id);
            if (revised is null)
            {
                var skip = new ContentDialog { XamlRoot = XamlRoot, Title = $"跳过等待组 · {entry.Name}？",
                    Content = "该组没有启用成员。其他等待组将继续按队列顺序执行。", PrimaryButtonText = "跳过此组", CloseButtonText = "返回编辑" };
                if (await skip.ShowAsync() != ContentDialogResult.Primary) continue;
                await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.SkipPending, groupId: entry.GroupId, edited: entry);
            }
            else
            {
                if (await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.UpdatePending, revised, edited: entry))
                {
                    if (syncedForceRescan) ForceRescanCheckBox.IsChecked = false;
                    ShowSuccess($"“{entry.Name}”已保存 {revised.Jobs.Count} 个成员的提取设置。", "等待组已更新");
                }
            }
            return;
        }
    }
}
