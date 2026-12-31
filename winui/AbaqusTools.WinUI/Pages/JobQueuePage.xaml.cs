using System.Collections.ObjectModel;
using AbaqusTools.WinUI.Explorer;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Windows.Storage.Pickers;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class JobQueuePage : Page, IWorkbenchExplorerPage
{
    private ListView CandidateList => CandidateTable.List;
    private ListView FormalQueueList => FormalTable.List;
    private readonly ObservableCollection<JobQueueItem> _candidates = [];
    private readonly ObservableCollection<JobQueueItem> _queueItems = [];
    private readonly CandidateSelectionBuffer _candidateChecks = new();
    private bool _candidateRefreshRequired;
    private int _invalidCandidateCount;
    private bool CanModifyCandidates => !_busy && !_candidateRefreshRequired;
    private readonly Microsoft.UI.Dispatching.DispatcherQueueTimer _runtimeTimer;
    private readonly QueueExplorerAdapter _queueExplorerAdapter;
    private bool _busy;
    private bool _runtimeRefreshBusy;
    private string _runtimeRevision = "0";
    private bool _hasReadQueue;
    private string? _lastSchedulerMessage;
    private bool _applyingSnapshot;
    private string? _lastRuntimePolicy;
    private string? _pendingFormalSelectionId;
    private TaskCompletionSource _menuReady = new(TaskCreationOptions.RunContinuationsAsynchronously);

    public JobQueuePage()
    {
        InitializeComponent();
        CandidateList.ItemsSource = _candidates;
        FormalQueueList.ItemsSource = _queueItems;
        FormalQueueList.DoubleTapped += OnFormalQueueDoubleTapped;
        CandidateList.SelectionChanged += (_, _) => UpdateEditorButtons();
        FormalQueueList.SelectionChanged += (_, _) =>
        {
            if (!_applyingSnapshot) App.Current.Commands.SelectQueueItems(
                FormalQueueList.SelectedItems.OfType<JobQueueItem>().Select(item => item.ItemId));
        };
        App.Current.Commands.Changed += UpdateCommandButtons;
        UpdateCommandButtons();
        _queueExplorerAdapter = new QueueExplorerAdapter(
            App.Current.ControlPlane,
            () => PickFolderAsync("选择队列工作目录"),
            ActivateExplorerItemAsync,
            SelectExplorerItem);
        _runtimeTimer = DispatcherQueue.CreateTimer();
        _runtimeTimer.Interval = TimeSpan.FromSeconds(1.5);
        _runtimeTimer.Tick += OnRuntimeTimerTick;
        App.Current.Session.Register(this, "job-queue",
            ["ExternalWorkDirTextBox", "RecursiveScanCheckBox", "SkipRestartNamesCheckBox", "SkipExistingResultsCheckBox",
             "ExistingResultPolicyComboBox", "ParallelLimitNumberBox"],
            () => WorkbenchSession.WaitForIdleAsync(() => _busy || _runtimeRefreshBusy, "队列修改"), _runtimeTimer.Stop, _runtimeTimer.Start);
        Loaded += OnPageLoaded;
        Unloaded += OnPageUnloaded;
    }

    public IWorkbenchExplorerAdapter ExplorerAdapter => _queueExplorerAdapter;

    private async void OnPageLoaded(object sender, RoutedEventArgs e)
    {
        var ready = _menuReady;
        try
        {
            if (!_hasReadQueue && App.Current.Commands.QueueKnown) App.Current.Commands.InvalidateQueue();
            await RefreshRuntimeAsync(showError: true);
            if (IsLoaded && !App.Current.Session.IsClosing) _runtimeTimer.Start();
        }
        finally { ready.TrySetResult(); }
    }

    public Task WaitForMenuReadyAsync() => _menuReady.Task.WaitAsync(TimeSpan.FromSeconds(30));

    private void OnPageUnloaded(object sender, RoutedEventArgs e)
    {
        _runtimeTimer.Stop();
        _runtimeRevision = "0";
        _menuReady = new(TaskCreationOptions.RunContinuationsAsynchronously);
    }

    private async void OnRuntimeTimerTick(
        Microsoft.UI.Dispatching.DispatcherQueueTimer sender,
        object args)
    {
        if (App.Current.Session.IsClosing) return;
        await RefreshRuntimeAsync(showError: false);
    }

    private async void OnRefreshClicked(object sender, RoutedEventArgs e)
    {
        if (_busy)
        {
            return;
        }

        SetBusy(true, "正在读取作业队列…");
        try
        {
            var snapshot = await App.Current.ControlPlane.GetJobQueuesAsync();
            ApplySnapshot(snapshot);
            ShowSuccess("队列已刷新", $"读取 {snapshot.CandidateCount} 个候选和 {snapshot.QueueCount} 个正式作业。",
                $"队列已读取 · {snapshot.QueueCount} 个正式作业");
            _hasReadQueue = true;
        }
        catch (ControlPlaneException exception)
        {
            MarkQueueUnavailable(exception.ToDisplayMessage());
            ShowError(exception.ToDisplayMessage());
        }
        catch (Exception exception)
        {
            MarkQueueUnavailable(exception.Message);
            ShowError(exception.Message);
        }
        finally
        {
            SetBusy(false);
        }
    }

    private async void OnAddCurrentInputClicked(object sender, RoutedEventArgs e)
    {
        var paths = await PickInpFilesAsync(multiple: false);
        if (paths.Count > 0)
        {
            await AddCandidatePathsAsync(paths);
        }
    }

    private async void OnAddCandidateFilesClicked(object sender, RoutedEventArgs e)
    {
        var paths = await PickInpFilesAsync(multiple: true);
        if (paths.Count > 0)
        {
            await AddCandidatePathsAsync(paths);
        }
    }

    private Task AddCandidatePathsAsync(IReadOnlyList<string> paths) =>
        RunMutationAsync(
            () => App.Current.ControlPlane.AddJobQueueCandidatesAsync(
                paths,
                SkipRestartNamesCheckBox.IsChecked is true,
                SkipExistingResultsCheckBox.IsChecked is true),
            "正在添加候选作业…");

    private async void OnScanCandidateFolderClicked(object sender, RoutedEventArgs e)
    {
        var root = await PickFolderAsync("选择 INP 扫描目录");
        if (root is null)
        {
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.ScanJobQueueCandidatesAsync(
                root,
                RecursiveScanCheckBox.IsChecked is true,
                SkipRestartNamesCheckBox.IsChecked is true,
                SkipExistingResultsCheckBox.IsChecked is true),
            "正在扫描 INP 文件…");
    }

    private async void OnChooseExternalWorkDirClicked(object sender, RoutedEventArgs e)
    {
        var root = await PickFolderAsync("选择外部作业工作目录");
        if (root is not null)
        {
            ExternalWorkDirTextBox.Text = root;
        }
    }

    private async void OnScanExternalJobsClicked(object sender, RoutedEventArgs e)
    {
        var root = ExternalWorkDirTextBox.Text.Trim();
        if (string.IsNullOrWhiteSpace(root))
        {
            root = await PickFolderAsync("选择并扫描外部作业目录") ?? string.Empty;
            if (string.IsNullOrWhiteSpace(root))
            {
                return;
            }
            ExternalWorkDirTextBox.Text = root;
        }
        await ScanExternalJobsAsync(root);
    }

    private Task ScanExternalJobsAsync(string root) =>
        RunMutationAsync(
            () => App.Current.ControlPlane.ScanExternalJobsAsync(root),
            "正在检测本机运行的 Abaqus 作业…");

    private async void OnCandidateCheckClicked(object sender, RoutedEventArgs e)
    {
        if (sender is not CheckBox checkBox
            || checkBox.DataContext is not JobQueueItem item)
        {
            return;
        }

        if (App.Current.Session.IsClosing || App.Current.Commands.Locked
            || (!CanModifyCandidates && !_candidateChecks.HasPending))
        {
            // Click has already toggled the OneWay target. An unchanged poll will not rebind it.
            item.RefreshCandidateCheck();
            if (!App.Current.Session.IsClosing)
                ShowNotice("勾选未更改", "请等待队列更新完成后再勾选。");
            return;
        }

        _candidateChecks.Record(item, checkBox.IsChecked is true);
        UpdateCandidateSummary();
        if (_busy) return; // The active write will also flush any later clicks.

        SetBusy(true, "正在保存候选勾选…");
        try
        {
            await _candidateChecks.FlushAsync(
                (ids, selected) => App.Current.ControlPlane.SetJobQueueCandidateSelectionAsync(ids, selected),
                ApplySnapshot);
            App.Current.MainWindow.ReportPageStatus("候选勾选已保存");
        }
        catch (Exception exception)
        {
            // If the reply was lost, the last write may have reached disk. Require a fresh
            // snapshot before allowing a confirmation based on the last acknowledged state.
            _candidateRefreshRequired = true;
            _runtimeRevision = "0";
            UpdateCandidateSummary();
            var reason = exception is ControlPlaneException error ? error.ToDisplayMessage() : exception.Message;
            ShowError($"候选勾选未全部确认，请在刷新后核对所选作业。{reason}");
        }
        finally { SetBusy(false); }
    }

    private async void OnSelectAllCandidatesClicked(object sender, RoutedEventArgs e)
    {
        if (!CanModifyCandidates) return;
        if (_candidates.Count == 0)
        {
            ShowNotice("没有候选作业", "请先添加或扫描 INP 文件。");
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.SetJobQueueCandidateSelectionAsync(
                _candidates.Select(item => item.ItemId).ToArray(),
                true),
            "正在全选候选作业…");
    }

    private async void OnInvertCandidatesClicked(object sender, RoutedEventArgs e)
    {
        if (!CanModifyCandidates) return;
        await RunMutationAsync(
            () => App.Current.ControlPlane.InvertJobQueueCandidateSelectionAsync(),
            "正在反选候选作业…");
    }

    private async void OnRemoveCandidatesClicked(object sender, RoutedEventArgs e)
    {
        if (!CanModifyCandidates) return;
        var selectedRows = CandidateList.SelectedItems.OfType<JobQueueItem>().ToArray();
        var targets = selectedRows.Length > 0
            ? selectedRows
            : _candidates.Where(item => item.Selected).ToArray();
        if (targets.Length == 0)
        {
            ShowNotice("没有选中候选", "请选择表格行或勾选要移除的候选作业。");
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.RemoveJobQueueCandidatesAsync(
                targets.Select(item => item.ItemId).ToArray()),
            "正在移除候选作业…");
    }

    private async void OnConfirmCandidatesClicked(object sender, RoutedEventArgs e)
    {
        if (!CanModifyCandidates) return;
        var itemIds = _candidates
            .Where(item => item.Selected)
            .Select(item => item.ItemId)
            .ToArray();
        if (itemIds.Length == 0)
        {
            ShowNotice("没有勾选候选", "请先勾选通过检查的候选作业。");
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.ConfirmJobQueueCandidatesAsync(itemIds),
            "正在加入正式队列…");
    }

    private async void OnEditQueueItemClicked(object sender, RoutedEventArgs e)
    {
        await EditSelectedItemAsync(candidate: false);
    }

    private async void OnStartQueueClicked(object sender, RoutedEventArgs e)
    {
        await StartQueueAsync();
    }

    public async Task StartQueueAsync()
    {
        if (!App.Current.Commands.CanStartQueue)
        {
            return;
        }

        SetBusy(true, "正在启动本机队列…");
        try
        {
            var runtime = await App.Current.ControlPlane.StartLocalQueueAsync(
                Math.Max(1, NumberValue(ParallelLimitNumberBox)),
                ExistingResultPolicy());
            ApplyRuntime(runtime);
            ShowSuccess(
                "本机队列已启动",
                $"最大并行 {runtime.MaxParallel}；同名结果策略：{PolicyDisplay(runtime.ExistingResultPolicy)}。",
                "本机队列正在调度");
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
            SetBusy(false);
        }
    }

    private async void OnStopQueueClicked(object sender, RoutedEventArgs e)
    {
        await StopQueueAsync();
    }

    public async Task StopQueueAsync()
    {
        if (!App.Current.Commands.CanStopQueue)
        {
            return;
        }

        SetBusy(true, "正在停止后续调度…");
        try
        {
            var runtime = await App.Current.ControlPlane.StopLocalQueueAsync();
            ApplyRuntime(runtime);
            ShowSuccess(
                "已停止后续调度",
                "正在运行的作业会继续计算；尚未启动的作业保留在正式队列。",
                "本机队列已停止调度");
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
            SetBusy(false);
        }
    }

    private async void OnTerminateQueueItemsClicked(object sender, RoutedEventArgs e)
        => await TerminateSelectedAsync();

    private async void OnTerminateEntireQueueClicked(object sender, RoutedEventArgs e)
        => await TerminateEntireQueueAsync();

    public async Task TerminateEntireQueueAsync()
    {
        if (!App.Current.Commands.CanTerminateEntireQueue) return;
        SetBusy(true, "正在核对整队终止范围…");
        var confirmationSent = false;
        try
        {
            var preview = await App.Current.ControlPlane.PreviewQueueTerminationAsync();
            if (!IsLoaded || App.Current.Session.IsClosing || App.Current.Commands.Locked) return;
            if (!preview.HasWork)
            {
                App.Current.MainWindow.ReportPageStatus("无需终止队列");
                ShowNotice("无需终止", "调度已停止，当前正式队列没有可取消或终止的作业。");
                return;
            }
            var dialog = new ContentDialog
            {
                XamlRoot = XamlRoot,
                Title = "终止整个正式队列？",
                Content = new ScrollViewer { MaxHeight = 360, Content = new TextBlock
                    { Text = preview.Describe(), TextWrapping = TextWrapping.Wrap, IsTextSelectionEnabled = true } },
                PrimaryButtonText = "终止整个队列",
                CloseButtonText = "取消",
                DefaultButton = ContentDialogButton.Close,
            };
            if (await dialog.ShowAsync() != ContentDialogResult.Primary)
            {
                App.Current.MainWindow.ReportPageStatus("已取消整队终止操作");
                return;
            }
            if (!IsLoaded || App.Current.Session.IsClosing || App.Current.Commands.Locked) return;
            confirmationSent = true;
            var receipt = await App.Current.ControlPlane.ConfirmQueueTerminationAsync(preview);
            ShowSuccess("整队终止请求已受理",
                $"已取消 {receipt.PendingCancelled} 个待运行作业，已对 {receipt.TerminationRequested} 个活动作业请求停止。",
                "已受理整队终止请求");
        }
        catch (ControlPlaneException error) when (error.Code == "LOCAL_QUEUE_TERMINATION_SCOPE_CHANGED")
        {
            App.Current.MainWindow.ReportPageStatus("终止范围已变化");
            App.Current.MainWindow.ShowFeedback("终止范围已变化", "请重新点击“终止整个队列…”并核对最新清单。", InfoBarSeverity.Warning);
        }
        catch (Exception error) when (confirmationSent && (error is OperationCanceledException
            || error is ControlPlaneException { Code: "CONTROL_PLANE_DISCONNECTED" or "LOCAL_QUEUE_TERMINATION_INTERRUPTED" }))
        {
            App.Current.MainWindow.ReportPageStatus("整队终止结果待核对");
            App.Current.MainWindow.ShowFeedback("整队终止结果待核对", "请查看正式队列与作业状态，确认前一次操作的结果。", InfoBarSeverity.Warning);
        }
        catch (ControlPlaneException error) { ShowError(error.ToDisplayMessage()); }
        catch (Exception error) { ShowError(error.Message); }
        finally { SetBusy(false); }
        if (IsLoaded && !App.Current.Session.IsClosing) await RefreshRuntimeAsync(showError: false);
    }

    public async Task TerminateSelectedAsync()
    {
        if (!App.Current.Commands.CanTerminateSelected) return;
        var selected = App.Current.Commands.SelectedActiveIds;
        SetBusy(true);
        try
        {
            var names = string.Join("、", _queueItems.Where(item => selected.Contains(item.ItemId)).Select(item => item.JobName));
            if (!await ConfirmAsync("终止所选运行中作业？",
                $"作业：{names}\n\n将向所选的 {selected.Count} 个运行中作业发送 Abaqus terminate，并等待 LCK 与求解进程退出后写回终止状态。")) return;
            App.Current.MainWindow.ReportPageStatus("正在发送终止请求…");
            var runtime = await App.Current.ControlPlane.TerminateLocalQueueItemsAsync(
                selected);
            ApplyRuntime(runtime);
            ShowSuccess(
                "终止请求已发送",
                "正在等待 Abaqus 完成安全终止。",
                "正在终止所选作业");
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
            SetBusy(false);
        }
    }

    private async void OnFormalQueueDoubleTapped(
        object sender,
        DoubleTappedRoutedEventArgs e)
    {
        await EditSelectedItemAsync(candidate: false);
    }

    private async void OnHoldQueueItemsClicked(object sender, RoutedEventArgs e)
    {
        await SetSelectedHoldAsync(true);
    }

    private async void OnResumeQueueItemsClicked(object sender, RoutedEventArgs e)
    {
        await SetSelectedHoldAsync(false);
    }

    private async Task SetSelectedHoldAsync(bool held)
    {
        var selected = RequireFormalSelection();
        if (selected is null)
        {
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.SetJobQueueHoldAsync(
                selected.Select(item => item.ItemId).ToArray(),
                held),
            held ? "正在暂停调度…" : "正在恢复调度…");
    }

    private async void OnRequeueItemsClicked(object sender, RoutedEventArgs e)
    {
        var selected = RequireFormalSelection();
        if (selected is null)
        {
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.RequeueJobQueueItemsAsync(
                selected.Select(item => item.ItemId).ToArray()),
            "正在重新排队…");
    }

    private async void OnRemoveQueueItemsClicked(object sender, RoutedEventArgs e)
    {
        var selected = RequireFormalSelection();
        if (selected is null
            || !await ConfirmAsync(
                "移除正式队列作业？",
                $"将从队列记录中移除 {selected.Length} 个作业；不会删除 INP 或结果文件。"))
        {
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.RemoveJobQueueItemsAsync(
                selected.Select(item => item.ItemId).ToArray()),
            "正在移除正式队列作业…");
    }

    private async void OnClearFinishedClicked(object sender, RoutedEventArgs e)
    {
        if (!await ConfirmAsync(
                "清理完成记录？",
                "清理已完成、失败、取消或终止的记录。保留后续重启动所需的前置记录和所有结果文件。"))
        {
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.ClearFinishedJobQueueItemsAsync(),
            "正在清理完成记录…");
    }

    private async void OnMoveQueueItemUpClicked(object sender, RoutedEventArgs e)
    {
        await MoveSelectedAsync("up");
    }

    private async void OnMoveQueueItemDownClicked(object sender, RoutedEventArgs e)
    {
        await MoveSelectedAsync("down");
    }

    private async Task MoveSelectedAsync(string direction)
    {
        var selected = SelectedFormalItems();
        if (selected.Length != 1)
        {
            ShowNotice("请选择一个作业", "队列排序一次只支持一个作业。");
            return;
        }

        await RunMutationAsync(
            () => App.Current.ControlPlane.MoveJobQueueItemAsync(
                selected[0].ItemId,
                direction),
            "正在调整队列顺序…");
    }

    private async Task RunMutationAsync(
        Func<Task<JobQueueCommandResponse>> operation,
        string busyStatus)
    {
        if (_busy)
        {
            return;
        }

        SetBusy(true, busyStatus);
        try
        {
            var result = await operation();
            ApplySnapshot(result.Snapshot);
            ShowSuccess("队列已更新", result.Message, result.Message);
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
            SetBusy(false);
        }
    }

    private async Task RefreshRuntimeAsync(bool showError)
    {
        if (_runtimeRefreshBusy || _busy)
        {
            return;
        }

        _runtimeRefreshBusy = true;
        var revision = App.Current.Commands.QueueRevision;
        try
        {
            var runtime = await App.Current.ControlPlane.GetLocalQueueUpdateAsync(
                App.Current.Commands.QueueKnown ? _runtimeRevision : "0", _candidates, _queueItems);
            if (!IsLoaded || App.Current.Session.IsClosing || !App.Current.Commands.QueueObservationIsCurrent(revision)) return;
            if (runtime.RefreshPending)
            {
                if (!_hasReadQueue) FormalQueueSummaryText.Text = "正在读取队列…";
                else if (!FormalQueueSummaryText.Text.EndsWith(" · 正在更新", StringComparison.Ordinal))
                    FormalQueueSummaryText.Text += " · 正在更新";
                return;
            }
            if (runtime.Unchanged)
            {
                const string pending = " · 正在更新";
                if (FormalQueueSummaryText.Text.EndsWith(pending, StringComparison.Ordinal))
                    FormalQueueSummaryText.Text = FormalQueueSummaryText.Text[..^pending.Length];
                return;
            }
            ApplyRuntime(runtime);
            _runtimeRevision = string.IsNullOrEmpty(runtime.Revision) ? "0" : runtime.Revision;
            if (!_hasReadQueue)
            {
                _hasReadQueue = true;
                ShowSuccess("队列已恢复", $"读取 {runtime.Queue.CandidateCount} 个候选和 {runtime.Queue.QueueCount} 个正式作业。",
                    $"队列已读取 · {runtime.Queue.QueueCount} 个正式作业");
            }
        }
        catch (Exception exception)
        {
            if (!IsLoaded || App.Current.Session.IsClosing || !App.Current.Commands.QueueObservationIsCurrent(revision)) return;
            var reason = exception is ControlPlaneException error ? error.ToDisplayMessage() : exception.Message;
            MarkQueueUnavailable(reason);
            if (showError) ShowError(reason);
        }
        finally
        {
            _runtimeRefreshBusy = false;
        }
    }

    private void MarkQueueUnavailable(string reason)
    {
        _runtimeRevision = "0";
        App.Current.Commands.InvalidateQueue();
        FormalQueueSummaryText.Text = _hasReadQueue ? "队列暂不可读 · 保留上次列表" : "队列暂不可读";
        if (!Equals(ToolTipService.GetToolTip(FormalQueueSummaryText), reason))
            ToolTipService.SetToolTip(FormalQueueSummaryText, reason);
    }

    private void ApplyRuntime(LocalQueueRuntimeSnapshot runtime)
    {
        App.Current.Commands.ApplyQueue(runtime);
        ApplySnapshot(runtime.Queue);
        if (_lastSchedulerMessage != runtime.SchedulerMessage)
        {
            _lastSchedulerMessage = runtime.SchedulerMessage;
            if (!string.IsNullOrWhiteSpace(_lastSchedulerMessage))
                App.Current.MainWindow.ShowFeedback("调度与恢复", _lastSchedulerMessage, InfoBarSeverity.Warning);
        }
        var drafts = App.Current.Session.State.Pages.GetValueOrDefault("job-queue");
        // ParallelLimitNumberBox is the next start's setting; the active limit appears in the status below.
        var updatePolicy = runtime.Active || (_lastRuntimePolicy is { } previousPolicy
            ? ExistingResultPolicy() == previousPolicy
            : drafts?.ContainsKey("ExistingResultPolicyComboBox") != true);
        _lastRuntimePolicy = runtime.ExistingResultPolicy;
        for (var index = 0; updatePolicy && index < ExistingResultPolicyComboBox.Items.Count; index++)
        {
            if (ExistingResultPolicyComboBox.Items[index] is ComboBoxItem item
                && string.Equals(
                    item.Tag?.ToString(),
                    runtime.ExistingResultPolicy,
                    StringComparison.Ordinal))
            {
                if (ExistingResultPolicyComboBox.SelectedIndex != index)
                    ExistingResultPolicyComboBox.SelectedIndex = index;
                break;
            }
        }
        if (runtime.Active)
        {
            App.Current.MainWindow.ReportPageStatus(
                $"本机队列运行中 · {runtime.ActiveItemIds.Count}/{runtime.MaxParallel} 个活动作业");
        }
    }

    private void UpdateCandidateSummary(int? confirmedCount = null)
    {
        var count = !_candidateChecks.HasPending && confirmedCount.HasValue
            ? confirmedCount.Value : _candidates.Count(row => row.CandidateChecked);
        var summary = $"候选：{_candidates.Count} · 已选 {count} · 异常 {_invalidCandidateCount}";
        if (CandidateSummaryText.Text != summary) CandidateSummaryText.Text = summary;
    }

    private void ApplySnapshot(JobQueueSnapshot snapshot)
    {
        // Manual refreshes and command results are not based on the polling cursor.
        _runtimeRevision = "0";
        _externalScanActive = snapshot.ExternalManualScanActive;
        var scanLabel = _externalScanActive ? "扫描中…" : "扫描";
        if (!Equals(ScanExternalJobsButton.Content, scanLabel)) ScanExternalJobsButton.Content = scanLabel;
        SetEnabledIfChanged(ScanExternalJobsButton, !_busy && !_externalScanActive);
        _queueExplorerAdapter.Update(snapshot);
        _applyingSnapshot = true;
        try
        {
            Controls.QueueListUpdates.Apply(CandidateList, _candidates, snapshot.Candidates);
            Controls.QueueListUpdates.Apply(FormalQueueList, _queueItems, snapshot.QueueItems);
        }
        finally { _applyingSnapshot = false; }
        App.Current.Commands.SelectQueueItems(SelectedFormalItems().Select(item => item.ItemId));
        SelectPendingFormalItem();
        _candidateRefreshRequired = false;
        UpdateEditorButtons();
        _invalidCandidateCount = snapshot.InvalidCandidateCount;
        UpdateCandidateSummary(snapshot.SelectedCandidateCount);
        var queueSummary = FormatQueueSummary(snapshot);
        ToolTipService.SetToolTip(FormalQueueSummaryText, null);
        if (FormalQueueSummaryText.Text != queueSummary) FormalQueueSummaryText.Text = queueSummary;
        if (string.IsNullOrWhiteSpace(ExternalWorkDirTextBox.Text))
        {
            ExternalWorkDirTextBox.Text = snapshot.QueueItems
                .FirstOrDefault(item => item.IsExternal
                    && !string.IsNullOrWhiteSpace(item.EffectiveWorkDir))
                ?.EffectiveWorkDir
                ?? string.Empty;
        }
        var candidateEmpty = snapshot.CandidateCount == 0
            ? Visibility.Visible
            : Visibility.Collapsed;
        if (CandidateEmptyPanel.Visibility != candidateEmpty) CandidateEmptyPanel.Visibility = candidateEmpty;
        var queueEmpty = snapshot.QueueCount == 0
            ? Visibility.Visible
            : Visibility.Collapsed;
        if (FormalQueueEmptyText.Visibility != queueEmpty) FormalQueueEmptyText.Visibility = queueEmpty;
    }

    public void SelectFormalItem(string itemId)
    {
        _pendingFormalSelectionId = itemId.Trim();
        SelectPendingFormalItem();
    }

    private void SelectExplorerItem(ExplorerItem item)
    {
        if (item.Kind == ExplorerItemKind.CandidateJob)
        {
            CandidateList.SelectedItem = _candidates.FirstOrDefault(
                candidate => string.Equals(candidate.ItemId, item.EntityId, StringComparison.Ordinal));
        }
        else if (item.Kind == ExplorerItemKind.QueueJob)
        {
            SelectFormalItem(item.EntityId);
        }
    }

    private async Task ActivateExplorerItemAsync(ExplorerItem item)
    {
        if (item.Kind == ExplorerItemKind.InputFile && !string.IsNullOrWhiteSpace(item.Path))
        {
            await AddCandidatePathsAsync([item.Path]);
            return;
        }
        if (item.Kind == ExplorerItemKind.QueueJob)
        {
            App.Current.MainWindow.NavigateToJobOverview($"local:{item.EntityId}");
            return;
        }
        SelectExplorerItem(item);
    }

    private void SelectPendingFormalItem()
    {
        if (string.IsNullOrWhiteSpace(_pendingFormalSelectionId))
        {
            return;
        }

        var item = _queueItems.FirstOrDefault(candidate => string.Equals(
            candidate.ItemId,
            _pendingFormalSelectionId,
            StringComparison.Ordinal));
        if (item is null)
        {
            return;
        }

        FormalQueueList.SelectedItem = item;
        FormalQueueList.ScrollIntoView(item);
        FormalQueueList.Focus(FocusState.Programmatic);
        _pendingFormalSelectionId = null;
    }

    private bool _externalScanActive;

    private void SetBusy(bool busy, string? status = null)
    {
        _busy = busy;
        App.Current.Commands.SetQueueBusy(busy);
        UpdateCommandButtons();
        UpdateEditorButtons();
        RefreshQueueButton.IsEnabled = !busy;
        AddCurrentInputButton.IsEnabled = !busy;
        AddCandidateFilesButton.IsEnabled = !busy;
        ScanCandidateFolderButton.IsEnabled = !busy;
        ChooseExternalWorkDirButton.IsEnabled = !busy;
        ScanExternalJobsButton.IsEnabled = !busy && !_externalScanActive;
        ExternalWorkDirTextBox.IsEnabled = !busy;
        if (!string.IsNullOrWhiteSpace(status))
        {
            App.Current.MainWindow.ReportPageStatus(status);
        }
    }

    private JobQueueItem[] SelectedFormalItems() =>
        FormalQueueList.SelectedItems.OfType<JobQueueItem>().ToArray();

    public JobPostprocessTarget CapturePostprocessTarget()
    {
        var rows = SelectedFormalItems();
        if (rows.Length != 1)
            throw new InvalidOperationException("请在正式队列中选中一个作业，再送入后处理。");
        return JobPostprocessTarget.Local(rows[0]);
    }

    private void UpdateCommandButtons()
    {
        var commands = App.Current.Commands;
        SetEnabledIfChanged(StartQueueButton, commands.CanStartQueue);
        SetEnabledIfChanged(StopQueueButton, commands.CanStopQueue);
        SetEnabledIfChanged(TerminateQueueItemsButton, commands.CanTerminateSelected);
        SetEnabledIfChanged(TerminateEntireQueueButton, commands.CanTerminateEntireQueue);
        SetEnabledIfChanged(ParallelLimitNumberBox, commands.CanEditQueueOptions);
        SetEnabledIfChanged(ExistingResultPolicyComboBox, commands.CanEditQueueOptions);
    }

    private static void SetEnabledIfChanged(Control control, bool enabled)
    {
        if (control.IsEnabled != enabled) control.IsEnabled = enabled;
    }

    private JobQueueItem[]? RequireFormalSelection()
    {
        var selected = SelectedFormalItems();
        if (selected.Length > 0)
        {
            return selected;
        }

        ShowNotice("没有选中作业", "请先在正式队列表格中选择作业。");
        return null;
    }

    private void ShowSuccess(string title, string message, string status)
    {
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Success);
        App.Current.MainWindow.ReportPageStatus(status);
    }

    private void ShowNotice(string title, string message)
    {
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Informational);
    }

    private void ShowError(string message)
    {
        App.Current.MainWindow.ShowFeedback("队列操作失败", message, InfoBarSeverity.Error);
        App.Current.MainWindow.ReportPageStatus("队列操作失败");
    }

    private async Task<bool> ConfirmAsync(string title, string message)
    {
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = title,
            Content = message,
            PrimaryButtonText = "继续",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
        };
        return await dialog.ShowAsync() == ContentDialogResult.Primary;
    }

    private static string FormatQueueSummary(JobQueueSnapshot snapshot)
    {
        if (snapshot.StatusCounts.Count == 0)
        {
            return $"队列：{snapshot.QueueCount}";
        }

        return $"队列：{snapshot.QueueCount} · "
            + string.Join(
                " · ",
                snapshot.StatusCounts.Select(pair => $"{pair.Key} {pair.Value}"));
    }

    private static int NumberValue(NumberBox numberBox) =>
        double.IsNaN(numberBox.Value) ? 0 : Convert.ToInt32(numberBox.Value);

    private string ExistingResultPolicy() =>
        (ExistingResultPolicyComboBox.SelectedItem as ComboBoxItem)?.Tag?.ToString()
        ?? "backup";

    private static string PolicyDisplay(string policy) => policy switch
    {
        "overwrite" => "覆盖旧结果",
        "cancel" => "遇到同名结果时取消该作业",
        _ => "备份旧结果",
    };

    private static async Task<IReadOnlyList<string>> PickInpFilesAsync(bool multiple)
    {
        var picker = new FileOpenPicker
        {
            SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            CommitButtonText = multiple ? "添加候选" : "加入当前 INP",
        };
        picker.FileTypeFilter.Add(".inp");
        var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
        if (multiple)
        {
            return (await picker.PickMultipleFilesAsync()).Select(file => file.Path).ToArray();
        }

        var file = await picker.PickSingleFileAsync();
        return file is null ? [] : [file.Path];
    }

    private static async Task<string?> PickFolderAsync(string commitButtonText)
    {
        var picker = new FolderPicker
        {
            SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            CommitButtonText = commitButtonText,
        };
        picker.FileTypeFilter.Add("*");
        var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
        return (await picker.PickSingleFolderAsync())?.Path;
    }
}
