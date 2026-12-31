using AbaqusTools.WinUI.Explorer;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.Storage;
using Windows.Storage.Pickers;
using Windows.System;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbMergePage : Page, IWorkbenchExplorerPage
{
    private bool _previewBusy;
    private bool _operationBusy;
    private bool _cancelRequested;
    private bool _planReady;
    private bool _recoveryAttempted;
    private OdbResultBatchIdentity? _pendingBatch;
    private readonly OdbBatchRecoveryStore _batchStore = new(WorkbenchProfile.Current.StateDirectory);
    private bool _bookmarkUnreadable;
    private bool NeedsBatchCheck => _pendingBatch is not null || _bookmarkUnreadable;
    private string? _activeOperationId;
    private long _lastOperationVersion = -1;
    private string _lastResultPath = string.Empty;
    private RestartResultPlan? _materializationPlan;
    private (string Id, RestartResultPlan Plan)? _submittedRestart;
    private readonly OdbMergeExplorerAdapter _explorerAdapter;
    private readonly RuntimeLogUpdateState _mergeLog = new(string.Empty);

    public OdbMergePage()
    {
        InitializeComponent();
        MergeOperationLogTextBox.SelectionChanged += (_, _) =>
        {
            if (_mergeLog.Flush(MergeOperationLogTextBox.SelectionLength > 0) is { } update)
                MergeOperationLogTextBox.Text = update.Text;
        };
        NavigationCacheMode = Microsoft.UI.Xaml.Navigation.NavigationCacheMode.Required;
        _explorerAdapter = new OdbMergeExplorerAdapter(SelectExplorerItem);
        ResultGraphEditor.PlansRequested += OnGraphPlansRequested;
        ResultGraphEditor.GraphChanged += OnResultGraphChanged;
        BatchResultsList.ItemsSource = _batchResults;
        App.Current.Session.Register(this, "odb-merge",
            ["MergeModeComboBox", "OriginalOdbTextBox", "RestartOdbTextBox", "OutputOdbTextBox", "IncludeHistoryCheckBox",
             "CompressResultCheckBox", "CopyOriginalCheckBox", "ResultNamingComboBox", "ConflictPolicyComboBox"],
            ResultGraphEditor.SaveForCloseAsync);
        ReadBatchBookmark();
        Loaded += OnPageLoaded;
        UpdateExplorer();
        RefreshInteractionState();
    }

    public IWorkbenchExplorerAdapter ExplorerAdapter => _explorerAdapter;

    private OdbMergeCommand ExecutionCommand => OdbMergeExecution.Resolve(
        MergeModeComboBox.SelectedIndex, _previewBusy || _operationBusy || _batchBusy || NeedsBatchCheck,
        _planReady, _batchPlan is not null || _materializationPlan is not null);

    public void LoadMaterializationPlan(RestartResultPlan plan)
    {
        if (NeedsBatchCheck)
        {
            ShowPlanState("合并状态待核对", "请先读取后台任务，或点「退出核对」后再加载计划。", InfoBarSeverity.Warning);
            return;
        }
        if (_batchBusy || _operationBusy || _previewBusy)
        {
            ShowPlanState("合并正在运行", "当前操作结束后再加载其他计划。", InfoBarSeverity.Warning);
            return;
        }
        ShowRestartPreview(plan);
    }

    private void ShowRestartPreview(RestartResultPlan plan)
    {
        MergeModeComboBox.SelectedIndex = 0;
        ResultGraphEditor.InvalidatePlanRequest();
        _displayedBatchId = null;
        _resumableBatch = null;
        _batchPlan = null;
        _materializationPlan = plan;
        _submittedRestart = null;
        _lastResultPath = string.Empty;
        _batchResults.Clear();
        BatchResultsList.Visibility = Visibility.Collapsed;
        OpenResultButton.IsEnabled = RevealResultButton.IsEnabled = false;
        MergeResultText.Text = "等待执行当前重启动计划。";
        MergeProgressBar.Value = 0;
        MergePlanExpander.IsExpanded = false;
        MergeLogExpander.IsExpanded = false;
        UpdateMergeLog(null, string.Empty);
        MaterializationHeading.Text = "重启动链 · 完整结果计划";
        MaterializationPlanCard.Visibility = Visibility.Visible;
        MaterializationTargetText.Text =
            $"目标节点：{plan.TargetJobName} · 仅合并下列祖先路径";
        MaterializationAncestryList.ItemsSource = plan.Ancestry;
        MaterializationStepsList.ItemsSource = plan.Steps;
        _planReady = plan.Valid && plan.Steps.Count > 0;
        MergePlanSummaryText.Text = plan.Valid
            ? $"共 {plan.Steps.Count} 个步骤。请核对来源和输出路径，再点「执行合并」。"
            : string.Join(Environment.NewLine, plan.Issues);
        ShowPlanState(
            plan.Valid ? "完整结果计划已加载" : "完整结果计划不可执行",
            plan.Valid
                ? $"已读取 {plan.TargetJobName} 的最新依赖，尚未开始合并。"
                : MergePlanSummaryText.Text,
            plan.Valid ? InfoBarSeverity.Success : InfoBarSeverity.Warning);
        UpdateExplorer();
        RefreshInteractionState();
    }

    private void ReadBatchBookmark()
    {
        try
        {
            var saved = _batchStore.Load();
            if (saved is null && _bookmarkUnreadable)
                throw new InvalidDataException("尚未找到可用的原合并记录。请恢复原文件或选择退出核对。");
            _bookmarkUnreadable = false;
            if (saved is null) return;
            RequireBatchRecovery(saved.Identity);
            MaterializationTargetText.Text = string.Join(Environment.NewLine,
                saved.Targets.Take(3).Select(t => $"{t.Name} · {t.Output}"))
                + (saved.Targets.Length > 3 ? $"\n共 {saved.Targets.Length} 个目标" : "");
            MergeResultText.Text = "上次合并的实际输出待核对。";
        }
        catch (Exception error)
        {
            _bookmarkUnreadable = true;
            MaterializationPlanCard.Visibility = Visibility.Visible;
            MaterializationHeading.Text = "上次合并记录无法读取";
            MaterializationTargetText.Text = "可修复记录后点「读取后台任务」，或保留备份后退出核对。";
            MergePlanSummaryText.Text = error.Message;
        }
    }

    private async void OnPageLoaded(object sender, RoutedEventArgs e)
    {
        if (_recoveryAttempted || _batchBusy || _operationBusy || _previewBusy)
        {
            return;
        }

        if (NeedsBatchCheck)
        {
            MergeModeComboBox.SelectedIndex = 0;
            if (_bookmarkUnreadable)
            {
                ReadBatchBookmark();
                RefreshInteractionState();
                if (_bookmarkUnreadable) return;
            }
            if (_batchStore.Current is { } saved)
            {
                IncludeHistoryCheckBox.IsChecked = saved.IncludeHistory;
                CompressResultCheckBox.IsChecked = saved.CompressResult;
                CopyOriginalCheckBox.IsChecked = saved.CopyOriginal;
            }
        }
        _recoveryAttempted = true;
        var explicitRead = ReferenceEquals(sender, RefreshBatchButton);
        _previewBusy = true;
        RefreshInteractionState();
        try
        {
            var batches = await App.Current.ControlPlane.ListOdbResultBatchesAsync();
            if (_pendingBatch is { } pending)
            {
                var recovered = pending.Find(batches.Operations);
                if (recovered is null)
                {
                    MergePlanSummaryText.Text = "暂未查到本次请求。请稍后再点「读取后台任务」，避免重复提交。";
                    ShowPlanState("仍待核对", MergePlanSummaryText.Text, InfoBarSeverity.Warning);
                    return;
                }
                await _batchStore.AcknowledgeAsync(recovered);
                _pendingBatch = null;
                AcceptBatch(recovered);
                await ObserveBatchAsync(recovered);
                return;
            }
            var batch = batches.Operations.FirstOrDefault(b => b.IsActive || b.CanResume);
            if (batch is not null)
            {
                if (batch.IsActive) await ObserveBatchAsync(batch);
                else ApplyBatchSnapshot(batch, notifyTerminal: explicitRead);
                return;
            }
            var active = await App.Current.ControlPlane.ListOdbMergeOperationsAsync(
                activeOnly: true);
            var snapshot = active.Operations.FirstOrDefault();
            if (snapshot is not null && _materializationPlan is null && _batchPlan is null)
            {
                MergeModeComboBox.SelectedIndex = 1;
                RestoreDraft(snapshot.Request);
                SetOperationBusy(true);
                await ObserveOperationAsync(snapshot);
                return;
            }

            var history = await App.Current.ControlPlane.ListOdbMergeOperationsAsync();
            var latest = history.Operations.FirstOrDefault(item => item.Request?.ClientRequestId.StartsWith("batch:", StringComparison.Ordinal) != true);
            var latestBatch = batches.Operations.FirstOrDefault();
            if (latestBatch is not null && _materializationPlan is null && _batchPlan is null
                && (latest is null || latestBatch.CreatedAt >= latest.CreatedAt))
            {
                ApplyBatchSnapshot(latestBatch, notifyTerminal: explicitRead);
                return;
            }
            if (latest is not null && _materializationPlan is null && _batchPlan is null)
            {
                MergeModeComboBox.SelectedIndex = 1;
                RestoreDraft(latest.Request);
                if (!latest.IsTerminal)
                {
                    // Another client can admit work between the two list calls.
                    SetOperationBusy(true);
                    await ObserveOperationAsync(latest);
                    return;
                }
                ApplyOperationSnapshot(latest);
                ApplyCompletedOperation(latest, notify: explicitRead);
                _activeOperationId = null;
            }
            else if (explicitRead && latest is null && latestBatch is null)
                ShowPlanState("已查询后台任务", "当前没有 ODB 合并任务记录。", InfoBarSeverity.Informational);
        }
        catch (OperationCanceledException)
        {
            // Normal during application shutdown.
        }
        catch (ControlPlaneException exception)
        {
            _recoveryAttempted = false;
            if (NeedsBatchCheck) MergePlanSummaryText.Text = exception.Message;
            ShowPlanState("无法恢复合并状态", exception.ToDisplayMessage(), InfoBarSeverity.Warning);
        }
        catch (Exception exception)
        {
            if (NeedsBatchCheck) MergePlanSummaryText.Text = exception.Message;
            ShowPlanState("无法恢复合并状态", exception.Message, InfoBarSeverity.Warning);
        }
        finally
        {
            _previewBusy = false;
            RefreshInteractionState();
        }
    }

    private async void OnChooseOriginalClicked(object sender, RoutedEventArgs e)
    {
        var path = await PickOdbAsync("选择原始 ODB");
        if (path is null)
        {
            return;
        }

        OriginalOdbTextBox.Text = path;
        DetachMaterializationPlan();
        ApplySuggestedOutput(force: false);
        InvalidatePlan();
        UpdateExplorer();
    }

    private async void OnChooseRestartClicked(object sender, RoutedEventArgs e)
    {
        var path = await PickOdbAsync("选择重启动 ODB");
        if (path is null)
        {
            return;
        }

        RestartOdbTextBox.Text = path;
        DetachMaterializationPlan();
        ApplySuggestedOutput(force: false);
        InvalidatePlan();
        UpdateExplorer();
    }

    private async void OnChooseOutputClicked(object sender, RoutedEventArgs e)
    {
        var folder = await PickOutputFolderAsync();
        if (folder is null)
        {
            return;
        }

        OutputOdbTextBox.Text = Path.Combine(folder, $"{SuggestedResultStem()}_joined.odb");
        InvalidatePlan();
        UpdateExplorer();
    }

    private void OnResultNamingChanged(object sender, SelectionChangedEventArgs e)
    {
        if (IsLoaded && ResultNamingComboBox.SelectedIndex != 2)
        {
            ApplySuggestedOutput(force: true);
            InvalidatePlan();
        }
    }

    private void MarkRestartPreviewStale(string reason, string? code = null)
    {
        _planReady = false;
        MaterializationHeading.Text = "重启动链 · 上次预览（不可执行）";
        MergePlanSummaryText.Text = OdbMergeExecution.RestartPreviewHint(code, reason);
        MergeResultText.Text = "尚未提交合并任务。";
        ShowPlanState("重启动计划需要重新检查", reason, InfoBarSeverity.Warning);
        UpdateExplorer();
    }

    private async Task RefreshRestartPreviewAsync(RestartResultPlan previous)
    {
        _previewBusy = true;
        _planReady = false;
        RefreshInteractionState();
        MergePlanSummaryText.Text = "正在重新读取正式队列和各阶段 ODB 路径…";
        try
        {
            var directory = Path.GetDirectoryName(previous.FinalOutputOdb);
            if (string.IsNullOrWhiteSpace(directory))
            {
                MarkRestartPreviewStale("缺少原输出目录，请从重启动链重新选择目标。");
                return;
            }
            var next = await App.Current.ControlPlane.CreateRestartResultPlanAsync(previous.TargetItemId, directory);
            if (!ReferenceEquals(previous, _materializationPlan)) return;
            if (!OdbMergeExecution.SameRestartTarget(previous, next))
            {
                MarkRestartPreviewStale("原作业标识已变化，请从重启动链重新选择目标。");
                return;
            }
            if (!next.Valid)
            {
                MarkRestartPreviewStale(next.Issues.Count == 0 ? "当前依赖不可用。" : string.Join("\n", next.Issues));
                return;
            }
            // Only replace the preview. Submission always requires a separate click.
            ShowRestartPreview(next);
        }
        catch (Exception exception)
        {
            if (!ReferenceEquals(previous, _materializationPlan)) return;
            if (exception is ControlPlaneException api)
                MarkRestartPreviewStale(api.ToDisplayMessage(), api.Code);
            else
                MarkRestartPreviewStale(exception.Message);
        }
        finally
        {
            _previewBusy = false;
            RefreshInteractionState();
        }
    }

    private async void OnPreviewClicked(object sender, RoutedEventArgs e)
    {
        if (_previewBusy || _operationBusy || _batchBusy) return;
        if (MergeModeComboBox.SelectedIndex == 0 && _materializationPlan is { } previous)
        {
            await RefreshRestartPreviewAsync(previous);
            return;
        }
        if (MergeModeComboBox.SelectedIndex != 1) return;

        _previewBusy = true;
        RefreshInteractionState();
        MergeProgressBar.IsIndeterminate = true;
        App.Current.MainWindow.ReportPageStatus("正在检查 ODB 安全合并计划…");
        try
        {
            var preview = await PreviewDraftAsync();
            ApplyDraftPreview(preview, notifySuccess: true);
        }
        catch (ControlPlaneException exception)
        {
            ShowPlanError(exception.ToDisplayMessage());
        }
        catch (Exception exception)
        {
            ShowPlanError(exception.Message);
        }
        finally
        {
            _previewBusy = false;
            MergeProgressBar.IsIndeterminate = false;
            RefreshInteractionState();
        }
    }

    private async void OnExecuteClicked(object sender, RoutedEventArgs e)
    {
        switch (ExecutionCommand)
        {
            case OdbMergeCommand.Batch:
                await ExecuteResultBatchAsync();
                return;
            case OdbMergeCommand.Manual:
                break;
            default:
                return;
        }

        _previewBusy = true;
        RefreshInteractionState();
        try
        {
            var preview = await PreviewDraftAsync();
            ApplyDraftPreview(preview);
            if (!preview.Valid)
            {
                return;
            }

            if (preview.WillOverwrite && !await ConfirmOverwriteAsync(preview.NormalizedOutputOdb))
            {
                ShowPlanState("已取消覆盖现有 ODB", preview.NormalizedOutputOdb, InfoBarSeverity.Informational);
                return;
            }

            _previewBusy = false;
            SetOperationBusy(true);
            UpdateMergeLog(null, string.Empty);
            App.Current.MainWindow.ReportPageStatus("正在创建 ODB 合并操作…");
            var initial = await App.Current.ControlPlane.StartOdbMergeAsync(
                OriginalOdbTextBox.Text,
                RestartOdbTextBox.Text,
                preview.NormalizedOutputOdb,
                IncludeHistoryCheckBox.IsChecked is true,
                CompressResultCheckBox.IsChecked is true,
                CopyOriginalCheckBox.IsChecked is true,
                // A new file can appear after preview. Only replace a confirmed target.
                preview.WillOverwrite ? "overwrite" : "auto_number",
                Guid.NewGuid());
            await ObserveOperationAsync(initial);
        }
        catch (OperationCanceledException)
        {
            if (!_cancelRequested)
            {
                ShowPlanState("ODB 合并已停止", "操作在完成前被取消。", InfoBarSeverity.Warning);
            }
        }
        catch (ControlPlaneException exception)
        {
            ShowPlanState("ODB 合并失败", exception.ToDisplayMessage(), InfoBarSeverity.Error);
            App.Current.MainWindow.ReportPageStatus("ODB 合并失败");
        }
        catch (Exception exception)
        {
            ShowPlanState("ODB 合并失败", exception.Message, InfoBarSeverity.Error);
            App.Current.MainWindow.ReportPageStatus("ODB 合并失败");
        }
        finally
        {
            _previewBusy = false;
            if (_operationBusy)
            {
                SetOperationBusy(false);
            }
            RefreshInteractionState();
        }
    }

    private async void OnStopClicked(object sender, RoutedEventArgs e)
    {
        if (_batchBusy)
        {
            _cancelRequested = true;
            MergePlanSummaryText.Text = "正在停止整批合并，后续步骤不会启动。";
            RefreshInteractionState();
            if (!string.IsNullOrWhiteSpace(_activeBatchId))
            {
                try
                {
                    await App.Current.ControlPlane.CancelOdbResultBatchAsync(_activeBatchId);
                }
                catch (Exception exception)
                {
                    ShowPlanState("停止请求未确认", exception.Message + "；尚不能确认后台已停止，请重新读取任务。", InfoBarSeverity.Warning);
                }
            }
            return;
        }
        var operationId = _activeOperationId;
        if (!_operationBusy || string.IsNullOrWhiteSpace(operationId) || _cancelRequested)
        {
            return;
        }

        _cancelRequested = true;
        MergePlanSummaryText.Text = "正在请求停止；当前进程结束后将清理隔离工作区。";
        App.Current.MainWindow.ReportPageStatus("正在停止 ODB 合并…");
        RefreshInteractionState();
        try
        {
            var snapshot = await App.Current.ControlPlane.CancelOdbMergeOperationAsync(operationId);
            ApplyMonitoredSnapshot(snapshot);
        }
        catch (OperationCanceledException)
        {
            // Normal during application shutdown.
        }
        catch (Exception exception)
        {
            if (_activeOperationId != operationId) return;
            _cancelRequested = false;
            ShowPlanState("无法停止 ODB 合并", exception is ControlPlaneException error ? error.ToDisplayMessage() : exception.Message,
                InfoBarSeverity.Error);
            RefreshInteractionState();
        }
    }

    private async Task<OdbMergeOperationSnapshot> ObserveOperationAsync(
        OdbMergeOperationSnapshot initial,
        bool applyCompletion = true)
    {
        _activeOperationId = initial.IsTerminal ? null : initial.OperationId;
        _lastOperationVersion = -1;
        _cancelRequested = string.Equals(initial.Status, "cancelling", StringComparison.Ordinal);
        ApplyOperationSnapshot(initial);
        RefreshInteractionState();
        try
        {
            var progress = new Progress<OdbMergeOperationSnapshot>(ApplyMonitoredSnapshot);
            var final = await App.Current.ControlPlane.PollOdbMergeUntilTerminalAsync(
                initial,
                progress);
            ApplyOperationSnapshot(final);
            if (applyCompletion)
            {
                ApplyCompletedOperation(final);
            }
            return final;
        }
        finally
        {
            _activeOperationId = null;
            _lastOperationVersion = -1;
            if (!_batchBusy)
            {
                _cancelRequested = false;
            }
            SetOperationBusy(false);
        }
    }

    private async void OnClearMaterializationClicked(object sender, RoutedEventArgs e)
    {
        if (NeedsBatchCheck)
        {
            await ExitBatchCheckAsync();
            return;
        }
        ClearExecutionPlan(leavingRecovery: false);
    }

    private async Task ExitBatchCheckAsync()
    {
        _previewBusy = true;
        RefreshInteractionState();
        try
        {
            if (_batchStore.Current is not null || _bookmarkUnreadable)
                await _batchStore.ArchiveAsync();
            _pendingBatch = null;
            _bookmarkUnreadable = false;
            ClearExecutionPlan(leavingRecovery: true);
        }
        catch (Exception error)
        {
            ShowPlanState("无法备份合并记录，仍在核对", error.Message, InfoBarSeverity.Warning);
        }
        finally { _previewBusy = false; RefreshInteractionState(); }
    }

    private void ClearExecutionPlan(bool leavingRecovery)
    {
        if (_materializationPlan is not null || (leavingRecovery && _lastResultPath.Length == 0))
            MergeResultText.Text = leavingRecovery ? "后台任务状态待确认。" : "尚未生成合并结果。";
        DetachMaterializationPlan();
        InvalidatePlan();
        MergePlanSummaryText.Text = leavingRecovery
            ? "已退出核对。此操作不会停止后台任务，请确认状态后再提交。"
            : "已清除当前执行计划。";
    }

    private void DetachMaterializationPlan()
    {
        ResultGraphEditor.InvalidatePlanRequest();
        _displayedBatchId = null;
        _resumableBatch = null;
        _batchPlan = null;
        _materializationPlan = null;
        _submittedRestart = null;
        MaterializationPlanCard.Visibility = Visibility.Collapsed;
        MaterializationAncestryList.ItemsSource = null;
        MaterializationStepsList.ItemsSource = null;
        UpdateExplorer();
    }

    private void UpdateExplorer()
    {
        if ((_materializationPlan ?? _submittedRestart?.Plan) is { } plan)
        {
            var stale = !_planReady && _submittedRestart is null;
            var ancestry = plan.Ancestry.Select(item => new ExplorerItem
            {
                StableId = $"merge:ancestor:{item.JobId}",
                Kind = ExplorerItemKind.MergeSource,
                Title = item.JobName,
                Subtitle = Path.GetFileName(item.OutputOdb),
                Path = item.OutputOdb,
                Badge = stale ? "上次预览" : item.Status,
                IconGlyph = "\uE8B7",
            });
            var outputs = plan.Steps.Select(step => new ExplorerItem
            {
                StableId = $"merge:step:{step.Index}:{step.JobId}",
                Kind = ExplorerItemKind.MergeResult,
                Title = step.Title,
                Subtitle = Path.GetFileName(step.OutputOdb),
                Path = step.OutputOdb,
                Badge = stale ? "上次预览" : "计划输出",
                IconGlyph = "\uE895",
            });
            var groups = new List<ExplorerItem>
            {
                WorkbenchExplorerAdapterBase.Group("merge:sources", "源 ODB", ancestry),
                WorkbenchExplorerAdapterBase.Group("merge:steps", "生成步骤", outputs),
            };
            if (_batchResults.Count > 0)
                groups.Add(WorkbenchExplorerAdapterBase.Group("merge:results", "已验证完整结果",
                    _batchResults.Select((result, index) =>
                        MergeFileItem($"batch:{index}", result.TargetJobName, result.OutputOdb, true))));
            _explorerAdapter.Update($"重启动链 · {plan.TargetJobName}",
                _pendingBatch is not null ? "合并状态待核对" :
                    stale ? "需要重新预览" : $"源 {plan.Ancestry.Count} · 步骤 {plan.Steps.Count}", groups);
            return;
        }
        if (MergeModeComboBox.SelectedIndex == 0 && ResultGraphEditor.Snapshot is not null)
        {
            UpdateResultGraphExplorer();
            return;
        }
        var sources = new List<ExplorerItem>();
        if (!string.IsNullOrWhiteSpace(OriginalOdbTextBox.Text))
        {
            sources.Add(MergeFileItem("original", "原始 ODB", OriginalOdbTextBox.Text));
        }
        if (!string.IsNullOrWhiteSpace(RestartOdbTextBox.Text))
        {
            sources.Add(MergeFileItem("restart", "重启动 ODB", RestartOdbTextBox.Text));
        }
        var results = string.IsNullOrWhiteSpace(_lastResultPath)
            ? Array.Empty<ExplorerItem>()
            : [MergeFileItem("result", "已验证完整结果", _lastResultPath, true)];
        _explorerAdapter.Update(
            "手工单次合并",
            $"源 {sources.Count} · 结果 {results.Length}",
            [
                WorkbenchExplorerAdapterBase.Group("merge:sources", "源 ODB", sources, sources.Count.ToString()),
                WorkbenchExplorerAdapterBase.Group("merge:results", "完整结果", results, results.Length.ToString()),
            ]);
    }

    private static ExplorerItem MergeFileItem(string id, string title, string path, bool result = false) =>
        new()
        {
            StableId = $"merge:{id}:{path.ToUpperInvariant()}",
            Kind = result ? ExplorerItemKind.MergeResult : ExplorerItemKind.MergeSource,
            Title = title,
            Subtitle = Path.GetFileName(path),
            Path = path,
            Status = File.Exists(path) ? "可用" : "等待生成",
            IconGlyph = result ? "\uE73E" : "\uE8A5",
        };

    private void SelectExplorerItem(ExplorerItem item)
    {
        if (_materializationPlan is not null || (_submittedRestart is not null &&
            !item.StableId.StartsWith("merge:batch:", StringComparison.Ordinal))) return;
        if (item.Kind == ExplorerItemKind.MergeSource && !string.IsNullOrWhiteSpace(item.EntityId))
        {
            ResultGraphEditor.SelectNode(item.EntityId);
        }
        if (item.Kind == ExplorerItemKind.MergeResult && File.Exists(item.Path))
        {
            _lastResultPath = item.Path;
            OpenResultButton.IsEnabled = true;
            RevealResultButton.IsEnabled = true;
        }
    }

    private void ApplyMonitoredSnapshot(OdbMergeOperationSnapshot snapshot)
    {
        if (_activeOperationId != snapshot.OperationId) return;
        if (!_cancelRequested && snapshot.Status == "cancelling")
        {
            _cancelRequested = true;
            RefreshInteractionState();
        }
        ApplyOperationSnapshot(snapshot);
    }

    private void UpdateMergeLog(string? operationId, string text)
    {
        if (_mergeLog.SetSnapshot(operationId, text, MergeOperationLogTextBox.SelectionLength > 0) is not { } update)
            return;

        MergeOperationLogTextBox.Text = update.Text;
        if (update.ResetView && operationId is not null)
            MergeLogExpander.IsExpanded = true;
    }

    private void ApplyOperationSnapshot(OdbMergeOperationSnapshot snapshot)
    {
        if (snapshot.Version < _lastOperationVersion)
        {
            return;
        }

        _lastOperationVersion = snapshot.Version;
        MergeProgressBar.IsIndeterminate = !_batchBusy && snapshot.Status is "queued" or "starting"
            && snapshot.Progress.Percent == 0;
        MergeProgressBar.Value = _batchBusy && _batchTotalSteps > 0
            ? 100.0 * (_batchCompletedSteps + snapshot.Progress.Percent / 100.0) / _batchTotalSteps
            : snapshot.Progress.Percent;
        MergePlanSummaryText.Text = string.IsNullOrWhiteSpace(snapshot.Progress.Phase)
            ? $"ODB 合并状态：{snapshot.Status}"
            : snapshot.Progress.Phase;
        UpdateMergeLog(snapshot.OperationId, string.Join(Environment.NewLine, snapshot.Logs));
        if (!string.IsNullOrWhiteSpace(snapshot.PersistenceWarning))
            MergePlanSummaryText.Text += "\n" + snapshot.PersistenceWarning;
        App.Current.MainWindow.ReportPageStatus(
            $"ODB 合并 {snapshot.Progress.Percent}% · {MergePlanSummaryText.Text}");
    }

    private void ApplyCompletedOperation(OdbMergeOperationSnapshot snapshot, bool notify = true)
    {
        MergeProgressBar.IsIndeterminate = false;
        MergePlanSummaryText.Text = snapshot.CompletionMessage;
        if (snapshot.IsSuccessful && snapshot.Result is not null)
        {
            _lastResultPath = snapshot.Result.OutputOdb;
            if (!_batchBusy)
                OutputOdbTextBox.Text = _lastResultPath;
            MergeResultText.Text =
                $"结果：{snapshot.Result.OutputOdb}\n"
                + $"原始备份：{snapshot.Result.OriginalBackup}\n"
                + $"重启动备份：{snapshot.Result.RestartBackup}";
            if (!string.IsNullOrWhiteSpace(snapshot.Result.ValidationReport))
                MergeResultText.Text += $"\n校验回执：{snapshot.Result.ValidationReport}";
            OpenResultButton.IsEnabled = File.Exists(_lastResultPath);
            RevealResultButton.IsEnabled = Directory.Exists(Path.GetDirectoryName(_lastResultPath));
            UpdateExplorer();
            if (notify) ShowPlanState(
                string.IsNullOrWhiteSpace(snapshot.PersistenceWarning) ? "ODB 合并完成" : "结果已保存，任务记录待核对",
                snapshot.CompletionMessage,
                string.IsNullOrWhiteSpace(snapshot.PersistenceWarning) ? InfoBarSeverity.Success : InfoBarSeverity.Warning);
            App.Current.MainWindow.ReportPageStatus(snapshot.CompletionMessage);
            return;
        }

        _lastResultPath = string.Empty;
        MergeResultText.Text = string.Empty;
        OpenResultButton.IsEnabled = false;
        RevealResultButton.IsEnabled = false;
        UpdateExplorer();

        if (string.Equals(snapshot.Status, "cancelled", StringComparison.Ordinal))
        {
            if (notify) ShowPlanState(
                "ODB 合并已停止",
                snapshot.CompletionMessage,
                InfoBarSeverity.Warning);
            App.Current.MainWindow.ReportPageStatus("ODB 合并已停止");
            return;
        }

        var title = snapshot.IsInterrupted ? "合并中断，待核对" : "ODB 合并失败";
        if (notify) ShowPlanState(title, snapshot.CompletionMessage,
            snapshot.IsInterrupted ? InfoBarSeverity.Warning : InfoBarSeverity.Error);
        App.Current.MainWindow.ReportPageStatus(title);
    }

    private async void OnOpenResultClicked(object sender, RoutedEventArgs e)
    {
        try
        {
            if (!File.Exists(_lastResultPath))
            {
                throw new FileNotFoundException("合并结果已不存在。", _lastResultPath);
            }
            var file = await StorageFile.GetFileFromPathAsync(_lastResultPath);
            await Launcher.LaunchFileAsync(file);
        }
        catch (Exception exception)
        {
            ShowPlanState("无法打开合并结果", exception.Message, InfoBarSeverity.Error);
        }
    }

    private async void OnRevealResultClicked(object sender, RoutedEventArgs e)
    {
        try
        {
            var directory = Path.GetDirectoryName(_lastResultPath);
            if (string.IsNullOrWhiteSpace(directory) || !Directory.Exists(directory))
            {
                throw new DirectoryNotFoundException("合并结果目录已不存在。");
            }
            var folder = await StorageFolder.GetFolderFromPathAsync(directory);
            await Launcher.LaunchFolderAsync(folder);
        }
        catch (Exception exception)
        {
            ShowPlanState("无法打开结果目录", exception.Message, InfoBarSeverity.Error);
        }
    }

    private async Task<OdbMergeDraftPreviewResponse> PreviewDraftAsync(CancellationToken cancellationToken = default)
    {
        return await App.Current.ControlPlane.PreviewOdbMergeDraftAsync(
            OriginalOdbTextBox.Text,
            RestartOdbTextBox.Text,
            OutputOdbTextBox.Text,
            IncludeHistoryCheckBox.IsChecked is true,
            CompressResultCheckBox.IsChecked is true,
            CopyOriginalCheckBox.IsChecked is true,
            _batchBusy ? "auto_number" : ConflictPolicyComboBox.SelectedIndex == 1 ? "overwrite" : "auto_number",
            cancellationToken);
    }

    private void ApplyDraftPreview(OdbMergeDraftPreviewResponse preview, bool notifySuccess = false)
    {
        _planReady = preview.Valid;
        if (!preview.Valid)
        {
            ShowPlanState("合并计划需要修正", preview.ValidationMessage, InfoBarSeverity.Warning);
            MergePlanSummaryText.Text = preview.ValidationMessage;
            MergePlanExpander.IsExpanded = false;
            MergeProgressBar.Value = 0;
            App.Current.MainWindow.ReportPageStatus("ODB 合并计划需要修正");
            RefreshInteractionState();
            return;
        }

        OutputOdbTextBox.Text = preview.NormalizedOutputOdb;
        MergePlanSummaryText.Text = preview.AutoNumbered
            ? "目标文件已存在，已自动选择不冲突的新编号。"
            : preview.WillOverwrite
                ? "目标文件已存在；执行前必须再次确认覆盖。"
                : "路径保护和结果命名已通过检查。";
        MergePlanDetailsText.Text =
            $"输出：{preview.NormalizedOutputOdb}\n"
            + $"原始备份：{preview.OriginalBackup}\n"
            + $"重启动备份：{preview.RestartBackup}\n"
            + $"源文件总计：{FormatBytes(preview.SourceTotalBytes)}\n"
            + $"命令：{preview.Command}";
        MergeStepsList.ItemsSource = preview.ExecutionSteps;
        MergePlanExpander.IsExpanded = true;
        if (!_batchBusy)
        {
            MergeProgressBar.Value = 0;
        }
        if (notifySuccess) ShowPlanState("安全合并计划已生成", preview.ValidationMessage, InfoBarSeverity.Success);
        App.Current.MainWindow.ReportPageStatus("ODB 合并计划检查通过");
        RefreshInteractionState();
    }

    private async Task<bool> ConfirmOverwriteAsync(string outputPath)
    {
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = "覆盖已有合并结果？",
            Content = $"现有文件将被替换：\n{outputPath}\n\n两个源 ODB 仍保持不变。",
            PrimaryButtonText = "确认覆盖",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Close,
        };
        return await dialog.ShowAsync() == ContentDialogResult.Primary;
    }

    private void RestoreDraft(OdbMergeOperationRequest? request)
    {
        if (request is null)
        {
            return;
        }
        OriginalOdbTextBox.Text = request.OriginalOdb;
        RestartOdbTextBox.Text = request.RestartOdb;
        OutputOdbTextBox.Text = request.OutputOdb;
        IncludeHistoryCheckBox.IsChecked = request.IncludeHistory;
        CompressResultCheckBox.IsChecked = request.CompressResult;
        CopyOriginalCheckBox.IsChecked = request.CopyOriginal;
        ConflictPolicyComboBox.SelectedIndex = string.Equals(
            request.ConflictPolicy,
            "overwrite",
            StringComparison.Ordinal) ? 1 : 0;
        ResultNamingComboBox.SelectedIndex = 2;
        UpdateExplorer();
    }

    private void ApplySuggestedOutput(bool force)
    {
        if (!force && !string.IsNullOrWhiteSpace(OutputOdbTextBox.Text))
        {
            return;
        }

        var source = ResultNamingComboBox.SelectedIndex == 1
            ? OriginalOdbTextBox.Text.Trim()
            : RestartOdbTextBox.Text.Trim();
        if (string.IsNullOrWhiteSpace(source))
        {
            source = !string.IsNullOrWhiteSpace(RestartOdbTextBox.Text)
                ? RestartOdbTextBox.Text.Trim()
                : OriginalOdbTextBox.Text.Trim();
        }
        if (string.IsNullOrWhiteSpace(source))
        {
            return;
        }

        var directory = !string.IsNullOrWhiteSpace(OutputOdbTextBox.Text)
            ? Path.GetDirectoryName(OutputOdbTextBox.Text.Trim())
            : Path.GetDirectoryName(source);
        if (!string.IsNullOrWhiteSpace(directory))
        {
            OutputOdbTextBox.Text = Path.Combine(directory, $"{SuggestedResultStem()}_joined.odb");
        }
    }

    private string SuggestedResultStem()
    {
        var path = ResultNamingComboBox.SelectedIndex == 1
            ? OriginalOdbTextBox.Text.Trim()
            : RestartOdbTextBox.Text.Trim();
        if (string.IsNullOrWhiteSpace(path))
        {
            path = OriginalOdbTextBox.Text.Trim();
        }

        var stem = string.IsNullOrWhiteSpace(path)
            ? "joined"
            : Path.GetFileNameWithoutExtension(path);
        return stem.EndsWith("_original", StringComparison.OrdinalIgnoreCase)
            ? stem[..^"_original".Length]
            : stem;
    }

    private void InvalidatePlan()
    {
        _planReady = false;
        MergePlanSummaryText.Text = "参数已更改，请重新检查合并计划。";
        RefreshInteractionState();
    }

    private void SetOperationBusy(bool busy)
    {
        _operationBusy = busy;
        if (!busy)
        {
            MergeProgressBar.IsIndeterminate = false;
        }
        RefreshInteractionState();
    }

    private void RefreshInteractionState()
    {
        ResumeBatchButton.Visibility = _resumableBatch is null ? Visibility.Collapsed : Visibility.Visible;
        ResumeBatchButton.IsEnabled = !_batchBusy && !_operationBusy && !_previewBusy;
        RefreshBatchButton.IsEnabled = !_batchBusy && !_operationBusy && !_previewBusy;
        var editingEnabled = RefreshBatchButton.IsEnabled && !NeedsBatchCheck;
        MergeModeComboBox.IsEnabled = editingEnabled;
        ResultGraphEditor.SetExecutionBusy(!editingEnabled);
        ClearMaterializationButton.IsEnabled = RefreshBatchButton.IsEnabled;
        ClearMaterializationButton.Content = _bookmarkUnreadable ? "备份并退出核对" :
            _pendingBatch is null ? "清除计划" : "退出核对";
        ChooseOriginalButton.IsEnabled = editingEnabled;
        ChooseRestartButton.IsEnabled = editingEnabled;
        ChooseOutputButton.IsEnabled = editingEnabled;
        OutputOdbTextBox.IsEnabled = editingEnabled;
        IncludeHistoryCheckBox.IsEnabled = editingEnabled;
        CompressResultCheckBox.IsEnabled = editingEnabled;
        CopyOriginalCheckBox.IsEnabled = editingEnabled;
        ResultNamingComboBox.IsEnabled = editingEnabled;
        ConflictPolicyComboBox.IsEnabled = editingEnabled;
        var manual = MergeModeComboBox.SelectedIndex == 1;
        var restart = !manual && _materializationPlan is not null;
        ResultGraphEditor.Visibility = manual || restart || _submittedRestart is not null || NeedsBatchCheck
            ? Visibility.Collapsed : Visibility.Visible;
        PreviewButton.Content = restart ? "重新预览" : "检查合并计划";
        PreviewButton.Visibility = manual || restart ? Visibility.Visible : Visibility.Collapsed;
        PreviewButton.IsEnabled = editingEnabled && (manual || restart);
        MergePlanExpander.Visibility = manual ? Visibility.Visible : Visibility.Collapsed;
        ExecuteButton.IsEnabled = ExecutionCommand != OdbMergeCommand.None;
        StopButton.IsEnabled = OdbMergeExecution.CanStop(_batchBusy, _operationBusy, _activeOperationId, _cancelRequested);
    }

    private void ShowPlanError(string message)
    {
        _planReady = false;
        ShowPlanState("合并计划检查失败", message, InfoBarSeverity.Error);
        MergePlanSummaryText.Text = message;
        MergeProgressBar.Value = 0;
        App.Current.MainWindow.ReportPageStatus("ODB 合并计划检查失败");
    }

    private void ShowPlanState(string title, string message, InfoBarSeverity severity)
    {
        App.Current.MainWindow.ShowFeedback(title, message, severity);
    }

    private static string FormatBytes(long bytes)
    {
        if (bytes >= 1024L * 1024 * 1024)
        {
            return $"{bytes / (1024d * 1024 * 1024):0.##} GB";
        }
        if (bytes >= 1024L * 1024)
        {
            return $"{bytes / (1024d * 1024):0.##} MB";
        }
        return $"{Math.Max(0, bytes) / 1024d:0.##} KB";
    }

    private static async Task<string?> PickOdbAsync(string commitButtonText)
    {
        var picker = new FileOpenPicker
        {
            SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            CommitButtonText = commitButtonText,
        };
        picker.FileTypeFilter.Add(".odb");
        var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
        return (await picker.PickSingleFileAsync())?.Path;
    }

    private static async Task<string?> PickOutputFolderAsync()
    {
        var picker = new FolderPicker
        {
            SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
            CommitButtonText = "选择 ODB 合并结果目录",
        };
        picker.FileTypeFilter.Add("*");
        var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
        WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
        return (await picker.PickSingleFolderAsync())?.Path;
    }
}
