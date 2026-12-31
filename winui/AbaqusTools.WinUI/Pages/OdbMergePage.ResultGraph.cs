using System.Collections.ObjectModel;
using AbaqusTools.WinUI.Explorer;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbMergePage
{
    private readonly ObservableCollection<OdbBatchTargetResult> _batchResults = [];
    private OdbResultBatchPlan? _batchPlan;
    private bool _batchBusy;
    private string? _activeBatchId;
    private OdbResultBatchSnapshot? _resumableBatch;
    private string? _displayedBatchId;
    private int _batchTotalSteps;
    private int _batchCompletedSteps;

    private void OnMergeModeChanged(object sender, SelectionChangedEventArgs e)
    {
        // SelectionChanged can run while InitializeComponent is constructing later controls.
        if (ResultGraphEditor is null || ManualOdbCard is null || _explorerAdapter is null)
        {
            return;
        }
        var manual = MergeModeComboBox.SelectedIndex == 1;
        ManualOdbCard.Visibility = manual ? Visibility.Visible : Visibility.Collapsed;
        ManualNamingPanel.Visibility = manual ? Visibility.Visible : Visibility.Collapsed;
        if (NeedsBatchCheck) return;
        DetachMaterializationPlan();
        InvalidatePlan();
        UpdateExplorer();
    }

    private void OnResultGraphChanged(object? sender, EventArgs e)
    {
        if (!_batchBusy && !NeedsBatchCheck && _batchPlan is not null)
        {
            DetachMaterializationPlan();
            InvalidatePlan();
        }
        UpdateExplorer();
    }

    private void OnGraphPlansRequested(object? sender, OdbResultBatchPlan batch)
    {
        if (MergeModeComboBox.SelectedIndex != 0 || _operationBusy || _previewBusy || _batchBusy
            || NeedsBatchCheck || !batch.Valid || batch.Plans.Count == 0)
        {
            return;
        }
        _materializationPlan = null;
        _submittedRestart = null;
        _batchPlan = batch;
        _displayedBatchId = null;
        _resumableBatch = null;
        _batchResults.Clear();
        BatchResultsList.Visibility = Visibility.Collapsed;
        _lastResultPath = string.Empty;
        OpenResultButton.IsEnabled = RevealResultButton.IsEnabled = false;
        MergeResultText.Text = "等待执行当前批量计划。";
        UpdateMergeLog(null, string.Empty);
        _planReady = true;
        var stepCount = DisplayGraphPlan(batch.Plans);
        MergeProgressBar.Value = 0;
        MergePlanSummaryText.Text = $"已检查 {batch.Plans.Count} 个目标，共 {stepCount} 个独立步骤。点击「执行合并」开始。";
        ShowPlanState("链式合并计划已就绪", "每个目标仅包含其祖先路径；共享阶段在本批次内复用，源 ODB 保持只读。", InfoBarSeverity.Success);
        RefreshInteractionState();
        UpdateExplorer();
    }

    private int DisplayGraphPlan(IReadOnlyList<RestartResultPlan> plans)
    {
        var steps = OdbResultBatchPlan.DisplaySteps(plans);
        MaterializationHeading.Text = "完整结果执行计划";
        MaterializationPlanCard.Visibility = Visibility.Visible;
        MaterializationTargetText.Text = $"{plans.Count} 个完整结果目标：" + string.Join("、", plans.Select(plan => plan.TargetJobName));
        MaterializationAncestryList.ItemsSource = plans.Count == 1 ? plans[0].Ancestry : null;
        MaterializationStepsList.ItemsSource = steps;
        return steps.Count;
    }

    private async Task ExecuteResultBatchAsync()
    {
        if (_batchBusy || NeedsBatchCheck) return;
        object source;
        if (_batchPlan is { } batch)
        {
            if (ResultGraphEditor.HasUnsavedChanges)
            {
                ShowPlanState("结果图已修改", "请重新检查并生成计划。", InfoBarSeverity.Warning);
                return;
            }
            source = new { kind = "graph", revision = batch.GraphRevision,
                targetNodeIds = batch.Plans.Select(p => p.TargetJobId).ToArray() };
        }
        else if (_materializationPlan is { } plan)
            source = new { kind = "restart", expectedPlan = plan };
        else return;
        var requestId = Guid.NewGuid();
        var identity = new OdbResultBatchIdentity(requestId.ToString("D"));
        var options = new OdbResultBatchOptions { IncludeHistory = IncludeHistoryCheckBox.IsChecked is true,
            CompressResult = CompressResultCheckBox.IsChecked is true, CopyOriginal = CopyOriginalCheckBox.IsChecked is true };
        var bookmark = OdbBatchBookmark.Create(identity, _materializationPlan is not null,
            _batchPlan?.Plans ?? [_materializationPlan!], options);
        var awaitingAdmission = true;
        var sent = false;
        _batchBusy = true;
        _cancelRequested = false;
        _resumableBatch = null;
        RefreshInteractionState();
        try
        {
            await _batchStore.BeginAsync(bookmark);
            if (_cancelRequested || App.Current.Session.IsClosing)
            {
                await _batchStore.CompleteAsync();
                MergePlanSummaryText.Text = "合并请求已取消，尚未提交。";
                return;
            }
            sent = true;
            var initial = await App.Current.ControlPlane.StartOdbResultBatchAsync(source, options, requestId);
            awaitingAdmission = false;
            await _batchStore.AcknowledgeAsync(initial);
            identity = identity with { OperationId = initial.OperationId };
            AcceptBatch(initial);
            _activeBatchId = initial.OperationId;
            if (_cancelRequested) initial = await App.Current.ControlPlane.CancelOdbResultBatchAsync(initial.OperationId);
            await ObserveBatchAsync(initial);
        }
        catch (ControlPlaneException exception) when (awaitingAdmission && _materializationPlan is not null &&
            OdbMergeExecution.RestartPlanRejected(exception.StatusCode, exception.Code))
        {
            if (await ClearRejectedBatchAsync(identity)) MarkRestartPreviewStale(exception.Message, exception.Code);
        }
        catch (ControlPlaneException exception) when (awaitingAdmission &&
            (exception.StatusCode, exception.Code) is (409, "RESULT_GRAPH_REVISION_CONFLICT" or "IDEMPOTENCY_CONFLICT")
                or (400, "INVALID_ODB_BATCH_REQUEST" or "INVALID_ODB_BATCH_PLAN"))
        {
            if (!await ClearRejectedBatchAsync(identity)) return;
            DetachMaterializationPlan();
            ShowPlanError(exception.Message);
        }
        catch (Exception exception)
        {
            if (!sent && _batchStore.Current is null)
            {
                ShowPlanState("无法保存合并记录，尚未提交", exception.Message, InfoBarSeverity.Error);
                return;
            }
            // A lost POST response does not prove that no batch was created.
            if (_pendingBatch is null) RequireBatchRecovery(identity);
            ShowPlanState("批量状态需要重新读取", exception.Message + " " + MergePlanSummaryText.Text, InfoBarSeverity.Warning);
        }
        finally
        {
            _batchBusy = false;
            _cancelRequested = false;
            RefreshInteractionState();
        }
    }

    private async Task<bool> ClearRejectedBatchAsync(OdbResultBatchIdentity identity)
    {
        try { await _batchStore.CompleteAsync(); return true; }
        catch (Exception error)
        {
            RequireBatchRecovery(identity);
            ShowPlanState("请求未受理，恢复记录未能清除", error.Message, InfoBarSeverity.Warning);
            return false;
        }
    }

    private void AcceptBatch(OdbResultBatchSnapshot initial)
    {
        if (_batchStore.Current is { FromRestart: true })
        {
            _submittedRestart = (initial.OperationId, initial.Plans.Single());
            _materializationPlan = null;
        }
        _planReady = false;
    }

    private void RequireBatchRecovery(OdbResultBatchIdentity identity)
    {
        _pendingBatch = identity;
        _displayedBatchId = null;
        _activeBatchId = null;
        _planReady = false;
        _recoveryAttempted = false;
        _resumableBatch = null;
        MaterializationPlanCard.Visibility = Visibility.Visible;
        MaterializationHeading.Text = "合并状态待核对";
        MergePlanSummaryText.Text = "请点「读取后台任务」核对本次请求。退出核对不会停止后台任务。";
        UpdateExplorer();
    }

    private async Task ObserveBatchAsync(OdbResultBatchSnapshot snapshot)
    {
        var identity = new OdbResultBatchIdentity(snapshot.ClientRequestId, snapshot.OperationId);
        _activeBatchId = snapshot.OperationId;
        _batchBusy = snapshot.IsActive;
        try
        {
            _batchStore.Current?.Verify(snapshot);
            ApplyBatchSnapshot(snapshot);
            while (snapshot.IsActive)
            {
                await Task.Delay(400);
                snapshot = await App.Current.ControlPlane.GetOdbResultBatchAsync(snapshot.OperationId);
                if (snapshot.ClientRequestId != identity.ClientRequestId)
                    throw new ControlPlaneException("合并请求标识发生变化，请重新核对后台任务。");
                _batchStore.Current?.Verify(snapshot);
                ApplyBatchSnapshot(snapshot);
            }
            await _batchStore.CompleteAsync();
        }
        catch
        {
            RequireBatchRecovery(_batchStore.Current?.Identity ?? identity);
            throw;
        }
        finally
        {
            _batchBusy = false;
            _activeBatchId = null;
            _cancelRequested = false;
            RefreshInteractionState();
        }
    }

    private void ApplyBatchSnapshot(OdbResultBatchSnapshot snapshot, bool notifyTerminal = true)
    {
        _resumableBatch = snapshot.CanResume ? snapshot : null;
        _batchTotalSteps = snapshot.TotalSteps;
        var stageChanged = _batchCompletedSteps != snapshot.CompletedSteps;
        _batchCompletedSteps = snapshot.CompletedSteps;
        _planReady = false;
        var batchChanged = _displayedBatchId != snapshot.OperationId;
        if (batchChanged)
        {
            _displayedBatchId = snapshot.OperationId;
            if (_submittedRestart?.Id != snapshot.OperationId) _submittedRestart = null;
            _materializationPlan = null;
            DisplayGraphPlan(snapshot.Plans);
            if (_submittedRestart is not null) MaterializationHeading.Text = "重启动链 · 执行记录";
            IncludeHistoryCheckBox.IsChecked = snapshot.Options.IncludeHistory;
            CompressResultCheckBox.IsChecked = snapshot.Options.CompressResult;
            CopyOriginalCheckBox.IsChecked = snapshot.Options.CopyOriginal;
        }
        BatchResultsList.Visibility = Visibility.Visible;
        // Keep the selected result and avoid rebuilding the list on every poll.
        var results = snapshot.Results.Select(r => new OdbBatchTargetResult(r.TargetJobName, r.OutputOdb)).ToArray();
        var resultsChanged = !_batchResults.SequenceEqual(results);
        if (resultsChanged)
        {
            var selected = BatchResultsList.SelectedItem as OdbBatchTargetResult;
            _batchResults.Clear();
            foreach (var result in results) _batchResults.Add(result);
            BatchResultsList.SelectedItem = _batchResults.FirstOrDefault(r => r == selected) ?? _batchResults.LastOrDefault();
        }
        if (_batchResults.Count == 0 && (batchChanged || resultsChanged))
        {
            _lastResultPath = string.Empty;
            OpenResultButton.IsEnabled = RevealResultButton.IsEnabled = false;
            MergeResultText.Text = "当前批次尚无完成校验的目标结果。";
        }
        var childProgress = snapshot.CurrentOperation is { IsTerminal: false } child ? child.Progress.Percent / 100.0 : 0;
        MergeProgressBar.Value = 100.0 * (snapshot.CompletedSteps + childProgress) / snapshot.TotalSteps;
        var summary = $"目标 {snapshot.Results.Count}/{snapshot.Plans.Count} · 独立阶段 {snapshot.CompletedSteps}/{snapshot.TotalSteps}";
        var text = snapshot.CurrentOperation is { } current ? string.Join(Environment.NewLine, current.Logs) : snapshot.Phase;
        UpdateMergeLog(snapshot.OperationId, text);
        var severity = snapshot.Status == "succeeded" ? (snapshot.Warnings.Count > 0 ? InfoBarSeverity.Warning : InfoBarSeverity.Success)
            : snapshot.Status == "failed" ? InfoBarSeverity.Error
            : snapshot.IsActive ? InfoBarSeverity.Informational : InfoBarSeverity.Warning;
        var message = snapshot.Phase + (snapshot.Warnings.Count > 0 ? "；" + string.Join("；", snapshot.Warnings) : string.Empty);
        if (snapshot.IsActive && snapshot.CurrentOperation is { IsTerminal: false } active
            && !string.IsNullOrWhiteSpace(active.Progress.Phase) && active.Progress.Phase != snapshot.Phase)
            message += $" · {active.Progress.Phase}";
        MergePlanSummaryText.Text = $"{summary} · {message}";
        if (!snapshot.IsActive && notifyTerminal)
            ShowPlanState(snapshot.CanResume ? "批量任务等待继续" : "批量任务已结束", message, severity);
        // A progress-only poll must not recreate the explorer tree or reset its selection.
        if (batchChanged || !snapshot.IsActive) RefreshInteractionState();
        if (batchChanged || stageChanged || resultsChanged || !snapshot.IsActive) UpdateExplorer();
    }

    private async void OnResumeBatchClicked(object sender, RoutedEventArgs e)
    {
        if (_resumableBatch is not { } saved || _batchBusy || NeedsBatchCheck) return;
        _displayedBatchId = null;
        _batchBusy = true;
        RefreshInteractionState();
        var identity = new OdbResultBatchIdentity(saved.ClientRequestId, saved.OperationId);
        try
        {
            await _batchStore.BeginAsync(OdbBatchBookmark.Create(identity,
                _submittedRestart?.Id == saved.OperationId, saved.Plans, saved.Options));
            if (_cancelRequested || App.Current.Session.IsClosing)
            {
                await _batchStore.CompleteAsync();
                MergePlanSummaryText.Text = "继续请求已取消，批次仍暂停。";
                return;
            }
            var resumed = await App.Current.ControlPlane.ResumeOdbResultBatchAsync(saved.OperationId);
            if (_cancelRequested) resumed = await App.Current.ControlPlane.CancelOdbResultBatchAsync(saved.OperationId);
            await ObserveBatchAsync(resumed);
        }
        catch (Exception exception)
        {
            if (_batchStore.Current is not null) RequireBatchRecovery(identity);
            ShowPlanState("未能继续批量任务", exception.Message, InfoBarSeverity.Warning);
        }
        finally { _batchBusy = false; _cancelRequested = false; RefreshInteractionState(); }
    }

    private void OnRefreshBatchClicked(object sender, RoutedEventArgs e)
    {
        if (_batchBusy || _operationBusy) return;
        _recoveryAttempted = false;
        _displayedBatchId = null;
        OnPageLoaded(sender, e);
    }

    private void OnBatchResultSelected(object sender, SelectionChangedEventArgs e)
    {
        if (BatchResultsList.SelectedItem is not OdbBatchTargetResult result)
        {
            return;
        }
        _lastResultPath = result.OutputOdb;
        MergeResultText.Text = $"{result.TargetJobName}：{result.OutputOdb}";
        OpenResultButton.IsEnabled = File.Exists(result.OutputOdb);
        RevealResultButton.IsEnabled = Directory.Exists(Path.GetDirectoryName(result.OutputOdb));
    }

    private void UpdateResultGraphExplorer()
    {
        var graph = ResultGraphEditor.Snapshot;
        if (graph is null) return;
        var nodes = graph.Nodes.Select(node => new ExplorerItem
        {
            StableId = $"merge:node:{node.NodeId}", EntityId = node.NodeId,
            Kind = ExplorerItemKind.MergeSource, Title = node.Name,
            Subtitle = Path.GetFileName(node.OdbPath), Path = node.OdbPath,
            Badge = string.IsNullOrWhiteSpace(node.OdbPath) ? "待配置" : "阶段 ODB",
            IconGlyph = "\uE8B7",
        });
        var plans = _batchPlan?.Plans ?? [];
        var steps = plans.SelectMany(plan => plan.Steps).GroupBy(step => step.OutputOdb).Select(group => group.First())
            .Select(step => MergeFileItem($"step:{step.JobId}", step.Title, step.OutputOdb));
        var results = _batchResults.Select((result, index) => MergeFileItem($"batch:{index}", result.TargetJobName, result.OutputOdb, true));
        _explorerAdapter.Update("独立结果图 · 链式 / 批量合并", $"节点 {graph.Nodes.Count} · 完整结果 {_batchResults.Count}",
            [WorkbenchExplorerAdapterBase.Group("merge:sources", "阶段 ODB", nodes, graph.Nodes.Count.ToString()),
             WorkbenchExplorerAdapterBase.Group("merge:steps", "生成步骤", steps),
             WorkbenchExplorerAdapterBase.Group("merge:results", "完整结果", results, _batchResults.Count.ToString())]);
    }
}
