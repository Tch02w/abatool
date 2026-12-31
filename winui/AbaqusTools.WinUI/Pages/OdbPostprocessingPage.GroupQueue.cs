using AbaqusTools.WinUI.Models;
using static AbaqusTools.WinUI.Services.GroupQueueDisplay;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private sealed record QueueBookmark(string Root, string RequestId, string? OperationId);

    private readonly RecoveryDraftFile<QueueBookmark> _queueFile = new(
        Path.Combine(WorkbenchProfile.Current.StateDirectory, "postprocess-group-queue.json"),
        bookmark =>
        {
            if (!Path.IsPathFullyQualified(bookmark.Root) || !Guid.TryParse(bookmark.RequestId, out _)
                || (bookmark.OperationId is not null && !Guid.TryParseExact(bookmark.OperationId, "N", out _)))
                throw new InvalidDataException("分组队列恢复记录无效。");
        });
    private readonly DispatcherTimer _groupQueueTimer = new() { Interval = TimeSpan.FromSeconds(1) };
    private readonly GroupQueuePollSchedule _groupQueueSchedule = new();
    private readonly OdbQueuedGroupSession _queueSelection = new();
    private bool _updatingQueueChoices;
    private QueueBookmark? _queueBookmark;
    private OdbPostprocessGroupQueueSnapshot? _groupQueue;
    private bool _groupQueueCommandBusy;
    private long _groupQueueCommandEpoch;
    private bool _groupQueueReadBusy;
    private bool _queueUnconfirmed;
    private bool _bookmarkUnreadable;
    private bool _groupQueueUnavailable;
    private readonly OdbPostprocessGroupLogReader _groupLogs = new();
    private string? _childLogId;
    private long _childLogVersion = -1;
    private OdbPostprocessOperationSnapshot? _liveGroupChild;

    private bool GroupQueueBlocksOtherOperations => _queueUnconfirmed || _groupQueueCommandBusy
        || _groupQueue is { IsTerminal: false };

    private static bool AcceptsPendingChanges(OdbPostprocessGroupQueueSnapshot? queue) =>
        queue?.Status is "queued" or "running";

    private IEnumerable<OdbPostprocessGroupQueueItem> UnfinishedGroups =>
        _groupQueue?.Groups.Where(item => item.Status is "queued" or "running" or "cancelling" or "interrupted")
            ?? Enumerable.Empty<OdbPostprocessGroupQueueItem>();

    private bool CanRemoveGroupMembership(OdbPostprocessGroupQueueItem? entry)
    {
        if (_queueUnconfirmed)
        {
            ShowWarning("请先刷新队列状态并核对正在使用的分组。", "分组状态待确认");
            return false;
        }
        if (entry is null) return true;
        ShowWarning(entry.Status == "queued"
            ? $"请先在“编辑等待组”中取消要移除的成员。取消全部成员并保存即可跳过“{entry.Name}”。"
            : $"“{entry.Name}”的执行尚未结束。请先核对队列状态，再调整成员。",
            "此分组仍在提取队列中");
        return false;
    }

    private async Task SubmitGroupQueueAsync(OdbPostprocessRunCreateRequest run)
    {
        if (_groupQueueCommandBusy || _queueUnconfirmed || _groupQueueUnavailable) return;
        if (_groupQueue is { IsTerminal: false } existing)
        {
            if (!AcceptsPendingChanges(existing)) return;
            if (await ChangeGroupQueueAsync(existing, PostprocessGroupQueueAction.Append, run) && _groupQueue is { } updated)
            {
                var added = updated.Groups.Count - existing.Groups.Count;
                if (added > 0) ForceRescanCheckBox.IsChecked = false;
                if (updated.IsActive)
                    App.Current.MainWindow.ShowFeedback("分组队列已核对", $"共提交 {run.Groups.Count} 项，实际追加 {added} 项。",
                        added > 0 ? InfoBarSeverity.Success : InfoBarSeverity.Informational);
            }
            return;
        }
        _groupQueueCommandEpoch++;
        _groupQueueCommandBusy = true;
        var submitted = false;
        var previous = _queueBookmark;
        RefreshInteractionState();
        try
        {
            var bookmark = new QueueBookmark(run.Root, run.ClientRequestId, null);
            await _queueFile.SaveAsync(bookmark);
            _queueBookmark = bookmark;
            submitted = true;
            var initial = await App.Current.ControlPlane.StartPostprocessGroupQueueAsync(run);
            _groupQueue = null;
            ResetPostprocessLog();
            await AttachGroupQueueAsync(initial);
            ForceRescanCheckBox.IsChecked = false;
            if (initial.IsActive) ShowSuccess($"已受理 {initial.Groups.Count} 个提取任务。", "分组队列已创建");
            else ShowGroupQueueOutcome(initial);
        }
        catch (Exception error)
        {
            if (submitted && (error is ControlPlaneException { StatusCode: >= 400 and < 500 and not 408 }
                || !new OdbPostprocessRecoveryState().RequiresVerification(error)))
            {
                _queueBookmark = previous;
                try { await _queueFile.SaveAsync(previous); }
                catch (IOException saveError) { _queueUnconfirmed = true; ShowWarning(saveError.Message, "恢复记录未能保存"); }
            }
            else if (submitted) _queueUnconfirmed = true;
            ShowWarning(QueueError(error), _queueUnconfirmed ? "分组队列是否受理待确认，请刷新队列状态" : "未能创建分组队列");
        }
        finally { _groupQueueCommandBusy = false; RefreshInteractionState(); }
    }

    private void VerifyQueueIdentity(OdbPostprocessGroupQueueSnapshot snapshot)
    {
        if (_queueBookmark is { } expected && (expected.RequestId != snapshot.ClientRequestId
            || (expected.OperationId is not null && expected.OperationId != snapshot.OperationId)
            || !PathKey(expected.Root).Equals(PathKey(snapshot.Root), StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("目录、请求或队列编号不一致，已保留原恢复记录。");
    }

    private async Task AttachGroupQueueAsync(OdbPostprocessGroupQueueSnapshot snapshot, bool deferLog = false)
    {
        VerifyQueueIdentity(snapshot);
        _queueBookmark = new(snapshot.Root, snapshot.ClientRequestId, snapshot.OperationId);
        ApplyGroupQueue(snapshot, deferLog);
        await _queueFile.SaveAsync(_queueBookmark);
        StartGroupQueuePolling();
    }

    private async Task<bool> RestoreGroupQueueAsync()
    {
        try
        {
            try { _queueBookmark = _queueFile.Load(); }
            catch { _bookmarkUnreadable = true; throw; }
            var queue = await FindGroupQueueAsync();
            _groupQueueUnavailable = false;
            if (queue is null)
            {
                if (_queueBookmark is not null) throw new InvalidDataException("尚未找到原队列，请用“刷新队列状态”重新查询。");
                return false;
            }
            if (queue.IsActive || queue.CanResume)
            {
                RootTextBox.Text = queue.Root;
                if (!string.Equals(_lastDiscoveryRoot, queue.Root, StringComparison.OrdinalIgnoreCase))
                    await DiscoverCoreAsync(queue.Root);
            }
            // A terminal queue can coexist with a separate active scan. Let startup
            // resolve ownership of the log box before requesting the old child's log.
            await AttachGroupQueueAsync(queue, deferLog: queue.IsTerminal);
            return !queue.IsTerminal;
        }
        catch (ControlPlaneException error) when (error.StatusCode == 404 && _queueBookmark is null)
        {
            _groupQueueUnavailable = true;
            ShowWarning("当前后台未提供分组队列。等待现有任务结束后重新启动新版后台，即可使用分组提取。", "分组队列暂不可用");
            RefreshInteractionState();
            return false;
        }
        catch (Exception error)
        {
            _queueUnconfirmed = true;
            ShowWarning(QueueError(error), "分组队列状态待确认");
            RefreshInteractionState();
            return false;
        }
    }

    private async Task<OdbPostprocessGroupQueueSnapshot?> FindGroupQueueAsync()
    {
        var host = App.Current.ControlPlane;
        if (_bookmarkUnreadable)
            throw new InvalidDataException($"请检查无法读取的恢复记录，然后重新打开应用。{_queueFile.FilePath}");
        if (_queueBookmark?.OperationId is { Length: > 0 } id)
        {
            try
            {
                var found = await host.GetPostprocessGroupQueueAsync(id);
                VerifyQueueIdentity(found);
                return found;
            }
            catch (ControlPlaneException error) when (error is { StatusCode: 404, Code: "POSTPROCESS_QUEUE_NOT_FOUND" })
            {
                // Only a successful full history lookup can establish absence.
            }
        }
        var queues = (await host.ListPostprocessGroupQueuesAsync()).Operations;
        if (_queueBookmark is { } saved)
        {
            var match = queues.SingleOrDefault(queue => queue.ClientRequestId == saved.RequestId
                || queue.OperationId == saved.OperationId);
            if (match is not null) VerifyQueueIdentity(match);
            else if (queues.Any(queue => !queue.IsTerminal
                && PathKey(queue.Root).Equals(PathKey(saved.Root), StringComparison.OrdinalIgnoreCase)))
                throw new InvalidDataException("此目录还有其他运行中或待核对的队列，已保留恢复记录。");
            return match;
        }
        // Without a bookmark, only reconnect to an unfinished queue in the displayed workspace.
        if (!Path.IsPathFullyQualified(RootTextBox.Text)) return null;
        return queues.SingleOrDefault(queue => !queue.IsTerminal
            && PathKey(queue.Root).Equals(PathKey(RootTextBox.Text), StringComparison.OrdinalIgnoreCase));
    }

    private async Task ConfirmMissingQueueAsync(QueueBookmark saved)
    {
        _groupQueueTimer.Stop();
        _queueUnconfirmed = true;
        RefreshInteractionState();
        if (!IsLoaded || _groupQueue is { IsTerminal: false } || _postprocessBusy || _compatibilityBusy
            || UpgradeBlocksEditing || _discoveryBusy)
            throw new InvalidDataException("仍有任务需要核对，已保留恢复记录。");
        var confirm = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = "未找到原提取队列",
            Content = $"目录  {saved.Root}\n请求  {saved.RequestId}\n\n请先核实原 Abaqus 后处理进程已退出，并检查已有输出。"
                + "确认后会备份本地恢复记录，阻止本次请求延迟入队。不会停止任务、删除结果或自动重提。",
            PrimaryButtonText = "已核实，归档并解除",
            CloseButtonText = "保留记录",
            DefaultButton = ContentDialogButton.Close
        };
        if (await confirm.ShowAsync() != ContentDialogResult.Primary || !IsLoaded || _queueBookmark != saved) return;

        // Recheck atomically with admission. A timed-out create can still be validating inputs.
        await App.Current.ControlPlane.WithdrawMissingGroupQueueAsync(saved.Root, saved.RequestId, saved.OperationId);
        await _queueFile.ArchiveAndClearIfUnchangedAsync(saved);
        _queueBookmark = null;
        _queueUnconfirmed = false;
        RefreshInteractionState();
        ShowSuccess("原恢复记录已备份。请检查目录和参数后再提交。", "已解除提取队列锁定");
    }

    private void StartGroupQueuePolling()
    {
        if (!IsLoaded || _groupQueue is not { IsActive: true } queue || _queueUnconfirmed) return;
        var interval = _groupQueueSchedule.Interval(queue, Environment.TickCount64);
        if (_groupQueueTimer.Interval != interval)
        {
            _groupQueueTimer.Stop();
            _groupQueueTimer.Interval = interval;
        }
        if (!_groupQueueTimer.IsEnabled) _groupQueueTimer.Start();
    }

    private async void OnGroupQueueTick(object? sender, object args) => await ReadGroupQueueAsync(false);
    private async void OnQueryGroupQueueClicked(object sender, RoutedEventArgs e) => await ReadGroupQueueAsync(true);

    private async Task ReadGroupQueueAsync(bool explicitRead)
    {
        if (_groupQueueReadBusy || _groupQueueCommandBusy || (_queueUnconfirmed && !explicitRead)) return;
        _groupQueueReadBusy = true;
        var expectedRequest = _queueBookmark?.RequestId;
        var known = _groupQueue;
        // An earlier GET cannot resolve a later POST whose outcome is unknown.
        var epoch = _groupQueueCommandEpoch;
        try
        {
            var queue = !explicitRead && !_queueUnconfirmed && known is not null && known.OperationId == _queueBookmark?.OperationId
                ? await App.Current.ControlPlane.GetPostprocessGroupQueueIfChangedAsync(known.OperationId, known.Version) ?? known
                : await FindGroupQueueAsync();
            if (epoch != _groupQueueCommandEpoch || _queueBookmark?.RequestId != expectedRequest
                || !ReferenceEquals(_groupQueue, known)) return;
            if (queue is null)
            {
                if (_queueBookmark is { } saved)
                {
                    if (explicitRead) await ConfirmMissingQueueAsync(saved);
                    return;
                }
                if (_queueUnconfirmed) { _queueUnconfirmed = false; RefreshInteractionState(); }
                if (explicitRead) App.Current.MainWindow.ShowFeedback("已查询分组队列", "当前工作区未找到相应的分组队列。",
                    InfoBarSeverity.Informational);
                return;
            }
            if (_queueBookmark?.OperationId != queue.OperationId) await AttachGroupQueueAsync(queue);
            else ApplyGroupQueue(queue, refreshPresentation: explicitRead);
            StartGroupQueuePolling();
        }
        catch (Exception error)
        {
            if (epoch != _groupQueueCommandEpoch || _queueBookmark?.RequestId != expectedRequest) return;
            _groupQueueTimer.Stop();
            _queueUnconfirmed = true;
            ShowWarning(QueueError(error), "分组队列状态待确认，请刷新队列状态");
            RefreshInteractionState();
        }
        finally { _groupQueueReadBusy = false; }
    }

    private bool IsVisibleQueue(OdbPostprocessGroupQueueSnapshot queue) =>
        OdbDiscoveryReconciler.ShowQueue(queue, DisplayedRoot);

    private void RefreshQueueForDirectory()
    {
        // Keep the bookmark, but never present a finished queue as a result of a different project.
        ResetPostprocessLog();
        PostprocessPhaseText.Text = "读取结构并完成配置后即可运行";
        PostprocessProgressRow.Visibility = Visibility.Visible;
        PostprocessProgress.IsIndeterminate = false;
        PostprocessProgress.Value = 0;
        PostprocessPercentText.Text = "0%";
        if (!_queueUnconfirmed && _groupQueue is { IsTerminal: true } queue && IsVisibleQueue(queue))
            ApplyGroupQueue(queue, refreshPresentation: true);
    }

    private void ShowGroupProgress(OdbPostprocessGroupQueueSnapshot queue)
    {
        if (!queue.IsActive) _liveGroupChild = null;
        var display = GroupQueueDisplay.From(queue, _liveGroupChild);
        PostprocessPhaseText.Text = display.Phase;
        PostprocessProgressRow.Visibility = queue.IsActive || display.Percent.HasValue ? Visibility.Visible : Visibility.Collapsed;
        PostprocessProgress.IsIndeterminate = queue.IsActive && !display.Percent.HasValue;
        if (display.Percent is { } percent)
        {
            PostprocessProgress.Value = percent;
            PostprocessPercentText.Text = $"{percent}%";
        }
        else PostprocessPercentText.Text = "";
        ReportPageStatus($"ODB 后处理 · {display.Status}");
    }

    private async Task RefreshGroupLogAsync(OdbPostprocessGroupQueueSnapshot queue)
    {
        if (!IsVisibleQueue(queue)) return;
        var selection = queue.IsTerminal ? SelectedQueueGroup?.GroupId ?? _queueSelection.Resolve(queue) : null;
        try
        {
            await _groupLogs.ReadAsync(queue,
                (childId, token) => App.Current.ControlPlane.GetOdbPostprocessOperationAsync(childId, token),
                () => IsLoaded && !_queueUnconfirmed && !_postprocessBusy && IsVisibleQueue(queue)
                    && (selection is null || SelectedQueueGroup?.GroupId == selection)
                    && _queueBookmark?.OperationId == _groupQueue?.OperationId
                    ? _groupQueue : null,
                (group, child) =>
                {
                    if (group.ChildOperationId is not null && LiveGroupChildId() == group.ChildOperationId)
                    {
                        if (child is null) ClearLiveParallelism();
                        else ShowLiveParallelism(child);
                    }
                    if (child is null && _childLogId == group.ChildOperationId && _childLogVersion >= 0
                        && _postprocessLog.LatestText.Length > 0) return;
                    if (child is not null && _childLogId == group.ChildOperationId && child.Version <= _childLogVersion) return;
                    var count = child is null ? -1 : child.LogOffset + child.Logs.Count;
                    if (child is null || _childLogId != group.ChildOperationId || count != _receivedLogCount)
                    {
                        SetPostprocessLog(child is null
                            ? $"实时日志不可用，显示队列记录。{Environment.NewLine}{OdbPostprocessGroupLogReader.Receipt(group)}"
                            : string.Join(Environment.NewLine, child.DisplayLogLines()));
                        _receivedLogCount = count;
                    }
                    _childLogId = group.ChildOperationId;
                    _childLogVersion = child?.Version ?? -1;
                    if (queue.IsActive && group.GroupId == queue.CurrentGroupId)
                    {
                        _liveGroupChild = child;
                        ShowGroupProgress(queue);
                    }
                }, selection);
        }
        catch (Exception error)
        {
            // A detached log refresh must never invalidate a confirmed parent.
            System.Diagnostics.Debug.WriteLine($"分组日志显示失败：{error.GetType().Name}");
        }
    }

    private void ApplyGroupQueue(OdbPostprocessGroupQueueSnapshot queue, bool deferLog = false, bool refreshPresentation = false)
    {
        VerifyQueueIdentity(queue);
        if (_queueBookmark?.OperationId != queue.OperationId || (_groupQueue?.OperationId == queue.OperationId
            && _groupQueue.Version > queue.Version)) return;
        var wasUnconfirmed = _queueUnconfirmed;
        _queueUnconfirmed = false;
        var changed = _groupQueue?.OperationId != queue.OperationId || _groupQueue.Version != queue.Version;
        var finished = _groupQueue is { IsActive: true } previous && previous.OperationId == queue.OperationId && !queue.IsActive;
        _groupQueue = queue;
        if (!_postprocessBusy && _liveParallelism.Current is { } live && live.OperationId != LiveGroupChildId())
            ClearLiveParallelism();
        if (!queue.IsActive) _groupQueueTimer.Stop();
        if (!changed && !refreshPresentation && !wasUnconfirmed)
        {
            if (!_postprocessBusy && !deferLog) _ = RefreshGroupLogAsync(queue);
            return;
        }
        if (!IsVisibleQueue(queue))
        {
            RefreshInteractionState();
            return;
        }
        if (OdbDiscoveryReconciler.MatchingRoot(DisplayedRoot ?? RootTextBox.Text, queue.Root) is not null)
            _resultLocations.SetGroupQueueResult(queue.OperationId, queue.Root, queue.Result, queue.IsTerminal);
        _updatingQueueChoices = true;
        try
        {
            var chosen = _queueSelection.UpdateChoices(queue, static (item, number) =>
                $"{number}. {item.Name} · {QueueStatus(item.Status)}" +
                (item.SharingWarnings > 0 ? " · 分担缺项" : ""));
            if (GroupQueueEntries.SelectedItem != chosen &&
                (!GroupQueueEntries.IsDropDownOpen || GroupQueueEntries.SelectedItem is null))
                GroupQueueEntries.SelectedItem = chosen;
        }
        finally { _updatingQueueChoices = false; }
        UpdateQueueGroupDetail();
        var waiting = queue.Groups.Count(item => item.Status == "queued");
        var warnings = queue.Groups.Count(item => item.SharingWarnings > 0);
        var progress = queue.IsTerminal ? $"{QueueStatus(queue.Status)} · " : $"等待 {waiting} 组 · ";
        var warningsText = warnings > 0 ? $" · 荷载分担缺项 {warnings} 组" : "";
        GroupQueueSummary.Text = $"{progress}已发布 {queue.Result.OutputCount} 个结果目录{warningsText}";
        if (finished) ShowGroupQueueOutcome(queue);
        if (!_postprocessBusy)
        {
            ShowGroupProgress(queue);
            if (!deferLog) _ = RefreshGroupLogAsync(queue);
        }
        RefreshInteractionState();
    }

    private OdbPostprocessGroupQueueItem? SelectedQueueGroup => _groupQueue?.Groups.FirstOrDefault(
        item => item.GroupId == (GroupQueueEntries.SelectedItem as OdbQueuedGroupChoice)?.Id);

    private void OnGroupQueueSelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_updatingQueueChoices || GroupQueueDetail is null) return;
        if (_groupQueue is { } queue && SelectedQueueGroup is { } entry)
        {
            _queueSelection.Select(queue, entry.GroupId);
            if (queue.IsTerminal && !_postprocessBusy && !_queueUnconfirmed && IsVisibleQueue(queue))
            {
                ResetPostprocessLog();
                ShowGroupProgress(queue);
                SetPostprocessLog(OdbPostprocessGroupLogReader.Receipt(entry));
                _ = RefreshGroupLogAsync(queue);
            }
        }
        UpdateQueueGroupDetail();
        RefreshInteractionState();
    }

    private void UpdateQueueGroupDetail() =>
        GroupQueueDetail.Text = SelectedQueueGroup is { } item
            ? $"{item.Members.Count} 个 ODB · {OdbPostprocessGroupLogReader.Receipt(item, showCheckpoint: item.Status is not ("running" or "cancelling"))}" : "";

    private void UpdateGroupQueueControls()
    {
        _refreshPendingDialog?.Invoke();
        var queue = _groupQueue;
        // Pending workspace drafts gate local edits. Frozen queue entries can still be managed.
        var canControl = !_groupQueueCommandBusy && !_queueUnconfirmed && !_draftActionBusy && !_updatingSelection
            && !_postprocessBusy && !_compatibilityBusy && !_discoveryBusy && !_upgradeBusy;
        GroupQueuePanel.Visibility = _queueUnconfirmed || (queue is not null && IsVisibleQueue(queue))
            ? Visibility.Visible : Visibility.Collapsed;
        GroupQueueRecoveryHint.Visibility = _queueUnconfirmed ? Visibility.Visible : Visibility.Collapsed;
        GroupQueueEditHint.Visibility = !_queueUnconfirmed && queue is { IsTerminal: false } ? Visibility.Visible : Visibility.Collapsed;
        RunPostprocessButton.Content = queue is { IsTerminal: false } ? "追加到队列" : "运行后处理";
        var canChangePending = canControl && AcceptsPendingChanges(queue);
        RunPostprocessButton.IsEnabled &= !_queueUnconfirmed && !_groupQueueUnavailable && (queue is null || queue.IsTerminal || canChangePending);
        CancelPostprocessButton.Content = queue?.IsActive == true && !_postprocessBusy ? "取消当前组" : "停止当前操作";
        if (queue?.IsActive == true && !_postprocessBusy)
            CancelPostprocessButton.IsEnabled = canChangePending
                && queue.Groups.Any(item => item.GroupId == queue.CurrentGroupId && item.Status == "running");
        EditQueuedGroupButton.IsEnabled = canChangePending && SelectedQueueGroup is { Status: "queued", Run: not null };
        ClearQueuedGroupsButton.IsEnabled = canChangePending && queue!.Groups.Any(item => item.Status == "queued");
        QueryGroupQueueButton.IsEnabled = !_groupQueueCommandBusy;
        ResumeGroupQueueButton.Visibility = queue?.CanResume == true ? Visibility.Visible : Visibility.Collapsed;
        ResumeGroupQueueButton.IsEnabled = canControl;
        ResumeGroupQueueButton.Content = queue?.CanResume == true && !string.IsNullOrWhiteSpace(queue.CurrentGroupId)
            ? "核对中断组…" : "继续等待组";
        StopGroupQueueButton.Visibility = queue is { IsTerminal: false } ? Visibility.Visible : Visibility.Collapsed;
        StopGroupQueueButton.IsEnabled = canControl && (AcceptsPendingChanges(queue)
            || queue is { CanResume: true } && string.IsNullOrEmpty(queue.CurrentGroupId));
    }

    private async Task<bool> ChangeGroupQueueAsync(OdbPostprocessGroupQueueSnapshot queue,
        PostprocessGroupQueueAction action, OdbPostprocessRunCreateRequest? run = null, string? groupId = null,
        OdbPostprocessGroupQueueItem? edited = null)
    {
        if (_queueUnconfirmed || _groupQueueCommandBusy || _groupQueue?.OperationId != queue.OperationId)
        {
            if (edited is not null) ShowWarning("请刷新队列状态并重新选择该组。", "等待组设置未保存");
            return false;
        }
        _groupQueueCommandEpoch++;
        _groupQueueCommandBusy = true;
        RefreshInteractionState();
        try
        {
            var host = App.Current.ControlPlane;
            Task<OdbPostprocessGroupQueueSnapshot> Send(long version) =>
                host.ChangePostprocessGroupQueueAsync(queue.OperationId, action, Guid.NewGuid(), version, run, groupId);
            var updated = edited is null ? await Send(queue.Version)
                : await OdbQueuedGroupSession.SavePendingAsync(queue, edited, _groupQueue, Send,
                    () => host.GetPostprocessGroupQueueAsync(queue.OperationId));
            ApplyGroupQueue(updated);
            StartGroupQueuePolling();
            if (edited is not null && run is not null)
            {
                var saved = updated.Groups.FirstOrDefault(item => item.GroupId == edited.GroupId);
                if (saved?.Run?.ForceRescan != run.ForceRescan ||
                    run.SoilSectionCoordinate is double y && saved.SoilSectionCoordinate != y)
                {
                    ShowWarning("请核对该组的强制重扫设置、土体切面和后台版本。", "等待组返回的设置与请求不一致");
                    return false;
                }
            }
            return true;
        }
        catch (Exception error)
        {
            try
            {
                ApplyGroupQueue(await App.Current.ControlPlane.GetPostprocessGroupQueueAsync(queue.OperationId));
                StartGroupQueuePolling();
            }
            catch { _queueUnconfirmed = true; _groupQueueTimer.Stop(); }
            ShowWarning(QueueError(error), "请核对最新分组队列状态");
            return false;
        }
        finally { _groupQueueCommandBusy = false; RefreshInteractionState(); }
    }

    private async void OnClearQueuedGroupsClicked(object sender, RoutedEventArgs e)
    {
        if (_groupQueue is not { } queue || !AcceptsPendingChanges(queue)) return;
        var names = queue.Groups.Where(item => item.Status == "queued").Select(item => item.Name).ToArray();
        if (names.Length == 0) return;
        var dialog = new ContentDialog { XamlRoot = XamlRoot, Title = $"清空 {names.Length} 个等待组？",
            Content = string.Join("、", names), PrimaryButtonText = "清空待办", CloseButtonText = "返回" };
        if (await dialog.ShowAsync() == ContentDialogResult.Primary)
            await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.ClearPending);
    }

    private async void OnResumeGroupQueueClicked(object sender, RoutedEventArgs e)
    {
        if (_groupQueue is not { CanResume: true } queue) return;
        if (string.IsNullOrEmpty(queue.CurrentGroupId))
            await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.Resume);
        else
        {
            var name = queue.Groups.First(item => item.GroupId == queue.CurrentGroupId).Name;
            var confirm = new ContentDialog { XamlRoot = XamlRoot, Title = $"核对中断组 · {name}",
                Content = "请先在运行主机上核对该组原 Abaqus 后处理进程已经退出，并检查已有输出。确认后其余组仍保持暂停。",
                PrimaryButtonText = "已核实原进程退出", CloseButtonText = "返回" };
            if (await confirm.ShowAsync() == ContentDialogResult.Primary)
                await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.AcknowledgeInterrupted, groupId: queue.CurrentGroupId);
        }
    }

    private async void OnStopGroupQueueClicked(object sender, RoutedEventArgs e)
    {
        if (_groupQueue is not { IsTerminal: false } queue) return;
        var confirm = new ContentDialog { XamlRoot = XamlRoot, Title = "停止整个提取队列？",
            Content = "取消仍在执行的组并清除待办。已发布的结果可以继续浏览。",
            PrimaryButtonText = "停止队列", CloseButtonText = "返回" };
        if (await confirm.ShowAsync() == ContentDialogResult.Primary)
            await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.Stop);
    }

    private static void ShowGroupQueueOutcome(OdbPostprocessGroupQueueSnapshot queue)
    {
        var warnings = queue.Groups.Count(item => item.SharingWarnings > 0);
        var severity = queue.Status switch
        {
            "succeeded" when warnings > 0 => InfoBarSeverity.Warning,
            "succeeded" when queue.Result.OutputCount > 0 => InfoBarSeverity.Success,
            "failed" => InfoBarSeverity.Error,
            "cancelled" => InfoBarSeverity.Informational,
            _ => InfoBarSeverity.Warning,
        };
        App.Current.MainWindow.ShowFeedback($"分组队列{QueueStatus(queue.Status)}", queue.OutcomeMessage(warnings), severity);
    }

    private static string QueueError(Exception error) => error is ControlPlaneException api ? api.ToDisplayMessage() : error.Message;
}
