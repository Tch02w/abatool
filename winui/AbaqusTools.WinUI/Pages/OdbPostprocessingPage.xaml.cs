using System.Collections.ObjectModel;
using System.Diagnostics;
using AbaqusTools.WinUI.Explorer;
using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Data;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Navigation;
using Windows.Storage.Pickers;
using Windows.System;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage : Page, IWorkbenchExplorerPage
{
    private ObservableCollection<OdbFileRow> _odbItems = [];
    private OdbScanProgress? _scanProgress;
    private readonly Dictionary<string, OdbFileRow> _odbByPath =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly HashSet<string> _activePathKeys =
        new(StringComparer.OrdinalIgnoreCase);
    private readonly Dictionary<string, IReadOnlyDictionary<string, OdbLegendOverride>> _legendOverridesByGroup =
        new(StringComparer.OrdinalIgnoreCase);
    private static readonly (string Field, string Label)[] LegendFields = OdbOutputSelection.Fields;

    private bool _discoveryBusy;
    private bool _openingResults;
    private bool _updatingSelection;
    private string? _lastDiscoveryRoot;
    // A recovered operation may own a subset of rows, never a complete workspace.
    private string? _recoveredRowsRoot;
    private readonly OdbScanBookmark? _savedScan;
    private string? _groupInputRoot;
    private string? DisplayedRoot => _lastDiscoveryRoot ?? _recoveredRowsRoot;
    private string? CurrentSourceRoot => OdbDiscoveryReconciler.MatchingRoot(RootTextBox.Text, DisplayedRoot);
    private bool HasPendingRoot => DisplayedRoot is not null && CurrentSourceRoot is null;
    private bool _updatingRunScopes;
    private string _imageUnit = "px";
    private string? _scopeCatalogRoot;
    private List<OdbRunScope>? _runScopeChoices;
    private readonly OdbPostprocessResultLocations _resultLocations = new();
    private readonly Dictionary<string, List<string>> _groupMemberOrder = new(StringComparer.OrdinalIgnoreCase);
    private List<string> _groupExecutionOrder = [];
    private List<string>? _groupCreationOrder = [];
    private List<OdbPostprocessSavedRow> _unavailableRows = [];
    private OdbLegacyPostprocessWorkspace? _legacyWorkspace;
    private readonly OdbPostprocessWorkspaceStore _workspaceStore = new(Path.Combine(
        WorkbenchProfile.Current.StateDirectory, "postprocess-workspaces"));
    private readonly HashSet<string> _unreadableWorkspaces = new(StringComparer.OrdinalIgnoreCase);
    private bool _compatibilityBusy;
    private bool _compatibilityNeedsLookup;
    private string? _compatibilityRequestId;
    private string? _compatibilityInputKey;
    private bool _postprocessBusy;
    private bool _cancelRequested;
    private bool _recoveryAttempted;
    private Task? _initialLoadTask;
    private string? _activeOperationId;
    private string? _activeAttemptId;
    private long _lastOperationVersion = -1;
    private string? _activePostprocessOperationId;
    private string? _activePostprocessKind;
    private long _lastPostprocessVersion = -1;
    private readonly PostprocessingExplorerAdapter _explorerAdapter;

    public OdbPostprocessingPage()
    {
        InitializeComponent();
        GroupQueueEntries.ItemsSource = _queueSelection.Choices;
        InitializePostprocessLog();
        ParallelWorkersNumberBox.Maximum = Math.Max(1, Environment.ProcessorCount);
        RebarToleranceNumberBox.NumberFormatter = new Controls.PlainDecimalFormatter();
        RebarToleranceNumberBox.Value = 0.0001d;
        RebarToleranceNumberBox.SmallChange = 0.0001d;
        Controls.ParameterHelpButton.AddToHeader(ExpectedRebarCountNumberBox, "rebar-count");
        Controls.ParameterHelpButton.AddToHeader(AnimationFpsNumberBox, "animation-fps");
        // Compiled XAML stores fractional literals at float precision. NumberBox steps in doubles.
        AnimationDurationNumberBox.Minimum = 0.01d;
        AnimationDurationNumberBox.SmallChange = 0.1d;
        AnimationDurationNumberBox.NumberFormatter = new Controls.PlainDecimalFormatter();
        Controls.ParameterHelpButton.AddToHeader(AnimationDurationNumberBox, "animation-duration");
        Controls.ParameterHelpButton.AddToHeader(ImageWidthNumberBox, "image-size");
        Controls.ParameterHelpButton.AddToHeader(ImageHeightNumberBox, "image-size");
        Controls.ParameterHelpButton.AddToHeader(RebarToleranceNumberBox, "rebar-tolerance");
        _explorerAdapter = new PostprocessingExplorerAdapter(
            () => string.IsNullOrWhiteSpace(RootTextBox.Text) ? Task.CompletedTask : DiscoverAsync(),
            SelectExplorerOdb,
            ActivateExplorerOdbAsync);
        NavigationCacheMode = NavigationCacheMode.Required;
        _modelFilter.Update(_odbItems, ModelFilterTextBox.Text);
        OdbList.ItemsSource = VisibleOdbRows();
        UpdateRunScopeChoices();
        RootTextBox.TextChanged += (_, _) => RefreshInteractionState();
        var session = App.Current.Session;
        if (session.State.Pages.TryGetValue("odb-postprocessing", out var saved))
        {
            saved.TryGetValue("RootTextBox", out _groupInputRoot);
            _queueSelection.Restore(saved);
            _savedScan = OdbScanBookmark.Read(saved);
            saved.TryGetValue("CompatibilityRequestId", out _compatibilityRequestId);
            saved.TryGetValue("CompatibilityInputKey", out _compatibilityInputKey);
        }
        session.Register(this, "odb-postprocessing", ["RootTextBox", "RecursiveCheckBox", "GroupNameTextBox", "GroupOperationComboBox"], async () =>
        {
            await WorkbenchSession.WaitForIdleAsync(() => _discoveryBusy || _postprocessRecoveryBusy || _updatingSelection || _draftActionBusy,
                "后处理目录读取、选择或恢复");
            if (!SaveWorkspace(forClose: true)) throw new IOException("后处理配置未能保存，关闭已取消。");
        }, captureContext: fields =>
        {
            if (HasPendingRoot || (_groupInputRoot is not null &&
                OdbDiscoveryReconciler.MatchingRoot(RootTextBox.Text, _groupInputRoot) is null))
            {
                fields.Remove("GroupNameTextBox");
                fields.Remove("GroupOperationComboBox");
            }
            _queueSelection.Capture(fields);
            OdbScanBookmark.Capture(fields, _postprocessTracking);
            if (_compatibilityRequestId is not null) fields["CompatibilityRequestId"] = _compatibilityRequestId;
            if (_compatibilityInputKey is not null) fields["CompatibilityInputKey"] = _compatibilityInputKey;
        });
        App.Current.Session.RegisterCheckpoint("postprocess-workspace", SavePostprocessDraftAsync);
        _groupQueueTimer.Tick += OnGroupQueueTick;
        SizeChanged += OnPostprocessPageSizeChanged;
        Loaded += OnPageLoaded;
        Unloaded += (_, _) => { _groupQueueTimer.Stop(); ClearLiveParallelism(); SaveWorkspace(); };
        RefreshInteractionState();
    }

    public IWorkbenchExplorerAdapter ExplorerAdapter => _explorerAdapter;

    // Reattaching a cached page must not load a draft path or replace the active operation's status.
    internal bool HasLoadedDirectory => DisplayedRoot is not null;
    internal string StatusBarMessage { get; private set; } = "选择目录以发现 ODB 文件";

    private void ReportPageStatus(string message)
    {
        if (StatusBarMessage == message) return;
        StatusBarMessage = message;
        if (ReferenceEquals(Frame?.Content, this) && !App.Current.Session.IsClosing)
            App.Current.MainWindow.ReportPageStatus(message);
    }

    private bool? _logExpandedBeforeShortLayout;

    private void OnPostprocessPageSizeChanged(object sender, SizeChangedEventArgs args)
    {
        // At the minimum window height an expanded log can consume the entire
        // model/operation viewport. Keep the log accessible by its own expander.
        var height = args.NewSize.Height;
        if (height <= 0) return;
        PostprocessLogTextBox.Height = Math.Clamp(height - 540, 40, 118);
        if (height < 680)
        {
            if (_logExpandedBeforeShortLayout is not null) return;
            _logExpandedBeforeShortLayout = PostprocessLogExpander.IsExpanded;
            PostprocessLogExpander.IsExpanded = false;
        }
        else if (_logExpandedBeforeShortLayout is bool expanded)
        {
            PostprocessLogExpander.IsExpanded = expanded || PostprocessLogExpander.IsExpanded;
            _logExpandedBeforeShortLayout = null;
        }
    }

    public async Task<bool> LoadOdbPathAsync(string path, Func<bool>? canApply = null)
    {
        var deadline = DateTime.UtcNow.AddSeconds(30);
        try
        {
            // Session restoration and operation recovery must finish before applying a route.
            // Observe the existing load; do not start a second recovery after a timeout.
            while (_initialLoadTask is null || !_initialLoadTask.IsCompleted)
            {
                if (canApply?.Invoke() is false || App.Current.Session.IsClosing) return false;
                if (DateTime.UtcNow >= deadline)
                    throw new InvalidOperationException("后处理页面仍在加载或恢复原操作，请稍后重试；原操作没有重新启动。");
                await Task.Delay(50);
            }
            await _initialLoadTask;
        }
        catch (Exception error)
        {
            if (canApply?.Invoke() is not false) ShowWarning(error.Message, "不能切换 ODB");
            return false;
        }
        if (!IsLoaded || canApply?.Invoke() is false || App.Current.Session.IsClosing) return false;
        if (GroupQueueBlocksOtherOperations) { ShowWarning("请先结束当前工作区的提取队列。", "不能切换 ODB"); return false; }
        if (_discoveryBusy || _updatingSelection || _postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing
            || _postprocessRecoveryBusy || DraftPending || _draftActionBusy)
        {
            ShowWarning("请先完成当前读取、检查、后处理或升级操作，并处理待恢复的草稿，再切换 ODB。", "不能切换 ODB");
            return false;
        }
        if (!Path.IsPathFullyQualified(path) || !string.Equals(Path.GetExtension(path), ".odb", StringComparison.OrdinalIgnoreCase))
        {
            ShowWarning("请选择完整的本地 ODB 文件路径。", "不能切换 ODB");
            return false;
        }
        var directory = Path.GetDirectoryName(path)!;
        if (!await DiscoverCoreAsync(directory, canApply)) return false;
        if (DraftPending)
        {
            ShowWarning("该目录存在待恢复草稿，请先选择恢复或保留当前配置，再选择要处理的作业。", "已读取目录，尚未切换选择");
            return false;
        }
        if (_odbByPath.TryGetValue(PathKey(path), out var row))
        {
            SelectOnlyOdbRow(row);
            return true;
        }
        ShowWarning($"目录已读取，但未找到请求的 ODB：{path}。请核对文件是否已移动或被扫描规则排除。", "未能定位作业 ODB");
        return false;
    }

    private async void OnPageLoaded(object sender, RoutedEventArgs e)
    {
        if (_initialLoadTask?.IsCompleted == true && _groupQueue is { IsActive: true }) StartGroupQueuePolling();
        _initialLoadTask ??= InitializePageAsync();
        try { await _initialLoadTask; }
        catch (Exception error) { ShowWarning(error.Message, "后处理页面恢复未完成"); }
    }

    private async Task InitializePageAsync()
    {
        try
        {
            var resource = await App.Current.ControlPlane.GetLocalResourceAsync();
            ParallelWorkersNumberBox.Maximum = resource.LogicalCpus;
            ToolTipService.SetToolTip(ParallelWorkersNumberBox, $"同时运行的 Abaqus 进程数，上限为本机 {resource.LogicalCpus} 个逻辑线程。每个进程另占内存及许可证。");
        }
        catch (Exception)
        {
            // Keep the local runtime topology fallback; the API validates again.
        }
        if (_recoveryAttempted)
        {
            return;
        }

        _recoveryAttempted = true;
        if (await RecoverUpgradeAsync(showHistory: false)) return;
        if (await RestoreGroupQueueAsync()) return;
        if (!await RecoverActivePostprocessOperationAsync())
        {
            if (!_queueUnconfirmed && !_postprocessBusy && _groupQueue is { IsTerminal: true } restored)
                _ = RefreshGroupLogAsync(restored);
            await RecoverActiveCompatibilityOperationAsync();
        }
    }

    private async Task<bool> RecoverActivePostprocessOperationAsync()
    {
        SetPostprocessBusy(true);
        try
        {
            OdbPostprocessOperationSnapshot? snapshot;
            if (_savedScan?.OperationId is { } knownId)
                snapshot = await App.Current.ControlPlane.GetOdbPostprocessOperationAsync(knownId);
            else
            {
                var operations = await App.Current.ControlPlane.ListOdbPostprocessOperationsAsync(activeOnly: _savedScan is null);
                snapshot = _savedScan is null
                    ? operations.Operations.FirstOrDefault(operation => !operation.IsTerminal
                        && !operation.Request.ClientRequestId.StartsWith("pgq:", StringComparison.OrdinalIgnoreCase))
                    : operations.Operations.SingleOrDefault(_savedScan.Matches);
                // Lists omit per-file changes. Load the complete result before advancing the cursor.
                if (snapshot?.Kind == "odb.postprocess.scan")
                    snapshot = await App.Current.ControlPlane.GetOdbPostprocessOperationAsync(snapshot.OperationId);
            }
            if (_savedScan is not null && (snapshot is null || !_savedScan.Matches(snapshot)))
                throw new InvalidDataException("未找到匹配的原结构读取记录，请重新发现目录并核对文件。");
            if (snapshot is null) return false;

            if (snapshot.Kind == "odb.postprocess.scan")
            {
                if (snapshot.Request.Paths.Count == 0)
                    throw new InvalidDataException("未返回结构读取的 ODB 路径，无法恢复原操作。");
                RestoreRowsFromPostprocessRequest(snapshot.Request);
            }
            else if (!string.IsNullOrWhiteSpace(snapshot.Request.Root))
            {
                RootTextBox.Text = snapshot.Request.Root;
            }

            BeginPostprocessMonitoring(snapshot.Request.ClientRequestId, snapshot.Kind);
            _activePostprocessOperationId = snapshot.OperationId;
            _activePostprocessKind = snapshot.Kind;
            _lastPostprocessVersion = -1;
            ResetPostprocessLog();
            ApplyPostprocessSnapshot(snapshot);
            if (snapshot.IsTerminal)
            {
                CompletePostprocessOperation(snapshot);
                return true;
            }
            ReportPageStatus("已恢复未完成的 ODB 后处理操作");
            var progress = new PostprocessProgressSink(ApplyPostprocessProgressSnapshot);
            var final = await App.Current.ControlPlane.PollOdbPostprocessUntilTerminalAsync(
                snapshot,
                progress, _postprocessMonitoringSource!.Token);
            ApplyPostprocessSnapshot(final);
            CompletePostprocessOperation(final);
            return true;
        }
        catch (Exception exception)
        {
            if (_postprocessTracking.Active)
            {
                HandlePostprocessInterruption(exception, "原操作恢复失败");
                return true;
            }
            ShowWarning(exception.Message, "未能恢复 ODB 后处理操作");
            return false;
        }
        finally
        {
            EndPostprocessMonitoring();
        }
    }

    private void RestoreRowsFromPostprocessRequest(OdbPostprocessOperationRequestSummary request)
    {
        RootTextBox.Text = request.Root;
        // An operation request contains only selected paths, not a complete workspace.
        // Do not persist this partial view; the next discovery must reload saved drafts.
        _lastDiscoveryRoot = null;
        _recoveredRowsRoot = request.Root;
        ParallelWorkersNumberBox.Value = Math.Clamp(request.ParallelWorkers, 1, (int)ParallelWorkersNumberBox.Maximum);
        ReplaceOdbRows(request.Paths.Select(path => new OdbFileRow(CreateRecoveryDiscoveryItem(request.Root, path))));
        _activePathKeys.Clear();
        foreach (var row in _odbItems) _activePathKeys.Add(PathKey(row.Path));
        _scanProgress = new OdbScanProgress(_odbItems);

        _modelFilter.RememberHidden(_odbItems);
        OdbList.SelectAll();
        ResultCountText.Text = $"{_odbItems.Count} 个";
        DiscoveryMetadataText.Text = "仅显示本次读取的文件";
        EmptyState.Visibility = _odbItems.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
        UpdateExplorer();
    }

    private async Task RecoverActiveCompatibilityOperationAsync()
    {
        _compatibilityNeedsLookup = false;
        SetCompatibilityBusy(true);
        try
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
            var requested = _compatibilityRequestId;
            var operations = await App.Current.ControlPlane.ListOperationsAsync(
                activeOnly: requested is null, cancellationToken: timeout.Token, clientRequestId: requested);
            var snapshot = requested is null
                ? operations.Operations.FirstOrDefault(item => !item.IsTerminal && item.Request is { Paths.Count: > 0 })
                : operations.Operations.SingleOrDefault(item => item.Request?.ClientRequestId == requested);
            if (snapshot?.Request is not { } request)
            {
                if (requested is not null)
                {
                    CompatibilityStatusText.Text = "当前后台没有原检查记录，执行结果未确认。可选择文件重新检查。";
                    MarkUnfinishedRows("未确认", CompatibilityStatusText.Text);
                }
                return;
            }

            if (_activePathKeys.Count == 0)
                RestoreRowsFromOperationRequest(request);
            _compatibilityRequestId = request.ClientRequestId;
            await ObserveCompatibilityAsync(snapshot);
        }
        catch (Exception error)
        {
            if (_compatibilityRequestId is not null) CompatibilityUnconfirmed(error);
            else ShowWarning(error.Message, "未能查询兼容性检查");
        }
        finally
        {
            ReleaseCompatibilityMonitoring();
        }
    }

    private async Task ObserveCompatibilityAsync(OdbCompatibilityOperationSnapshot initial)
    {
        if (initial.Request?.ClientRequestId != _compatibilityRequestId
            || (_activeOperationId is not null && _activeOperationId != initial.OperationId)
            || (_activeAttemptId is not null && _activeAttemptId != initial.AttemptId))
            throw new InvalidDataException("后台返回的检查与原请求不一致。");
        // Reconnecting to an accepted request also consumes the one-shot option.
        ForceRescanCheckBox.IsChecked = false;
        _activeOperationId = initial.OperationId;
        _activeAttemptId = initial.AttemptId;
        _cancelRequested = initial.Status == "cancelling";
        ApplyOperationSnapshot(initial);
        var progress = new Progress<OdbCompatibilityOperationSnapshot>(ApplyOperationSnapshot);
        var final = await App.Current.ControlPlane.PollOperationUntilTerminalAsync(initial, progress);
        if (final.Request?.ClientRequestId != _compatibilityRequestId
            || final.OperationId != _activeOperationId || final.AttemptId != _activeAttemptId)
            throw new InvalidDataException("后台终态与原检查不一致。");
        ApplyOperationSnapshot(final);
        CompleteCompatibilityOperation(final);
        _compatibilityRequestId = null;
        _compatibilityInputKey = null;
    }

    private void CompatibilityUnconfirmed(Exception error)
    {
        _compatibilityNeedsLookup = true;
        CompatibilityProgress.IsIndeterminate = false;
        CompatibilityStatusText.Text = "状态待确认 · 可点击“查询原检查”接回后台进度和结果";
        var detail = error is ControlPlaneException api ? api.ToDisplayMessage() : error.Message;
        ShowWarning(detail, "兼容性检查状态待确认");
        ReportPageStatus("兼容性检查状态待确认");
    }

    private void ReleaseCompatibilityMonitoring()
    {
        if (!_compatibilityNeedsLookup)
        {
            _activeOperationId = null;
            _activeAttemptId = null;
            _lastOperationVersion = -1;
            _activePathKeys.Clear();
            _cancelRequested = false;
        }
        CompatibilityProgress.IsIndeterminate = false;
        SetCompatibilityBusy(_compatibilityNeedsLookup);
    }

    private void RestoreRowsFromOperationRequest(OdbCompatibilityOperationRequest request)
    {
        _activePathKeys.Clear();
        RootTextBox.Text = request.Root;
        // Compatibility recovery is also a partial view, not an editable workspace snapshot.
        _lastDiscoveryRoot = null;
        _recoveredRowsRoot = request.Root;

        ReplaceOdbRows(request.Paths.Select(path =>
        {
            var item = CreateRecoveryDiscoveryItem(request.Root, path);
            var row = new OdbFileRow(item);
            row.MarkPending();
            _activePathKeys.Add(PathKey(row.Path));
            return row;
        }));

        _modelFilter.RememberHidden(_odbItems);
        OdbList.SelectAll();
        ResultCountText.Text = $"{_odbItems.Count} 个";
        DiscoveryMetadataText.Text = "仅显示本次检查的文件";
        EmptyState.Visibility = _odbItems.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
        EmptyStateTitle.Text = _odbItems.Count == 0 ? "未能恢复 ODB 列表" : "尚未发现 ODB";
        UpdateExplorer();
    }

    private static OdbDiscoveryItem CreateRecoveryDiscoveryItem(string root, string path)
    {
        var info = new FileInfo(path);
        string relativePath;
        try
        {
            relativePath = Path.GetRelativePath(root, path);
        }
        catch (Exception exception) when (exception is ArgumentException or NotSupportedException)
        {
            relativePath = Path.GetFileName(path);
        }

        return new OdbDiscoveryItem
        {
            Path = path,
            RelativePath = relativePath,
            Name = Path.GetFileName(path),
            SizeBytes = info.Exists ? info.Length : 0,
            ModifiedAt = info.Exists
                ? new DateTimeOffset(info.LastWriteTimeUtc)
                : DateTimeOffset.MinValue,
        };
    }

    private async void OnBrowseClicked(object sender, RoutedEventArgs e)
    {
        if (GroupQueueBlocksOtherOperations) return;
        try
        {
            var picker = new FolderPicker
            {
                SuggestedStartLocation = PickerLocationId.DocumentsLibrary,
                CommitButtonText = "选择此目录",
            };
            picker.FileTypeFilter.Add("*");

            var windowHandle = WinRT.Interop.WindowNative.GetWindowHandle(App.Current.MainWindow);
            WinRT.Interop.InitializeWithWindow.Initialize(picker, windowHandle);
            var folder = await picker.PickSingleFolderAsync();
            if (folder is not null)
            {
                RootTextBox.Text = folder.Path;
                ReportPageStatus($"已选择目录 · {folder.Path}");
            }
        }
        catch (Exception exception)
        {
            ShowError("无法打开文件夹选择器。" + Environment.NewLine + exception.Message);
        }
    }

    private async void OnDiscoverClicked(object sender, RoutedEventArgs e)
    {
        await DiscoverAsync();
    }

    private void OnRestoreRootClicked(object sender, RoutedEventArgs e)
    {
        if (DisplayedRoot is not { } root || !RootTextBox.IsEnabled) return;
        RootTextBox.Text = root;
        RootTextBox.Focus(FocusState.Programmatic);
    }

    private void ResetRootInputs(string nextRoot)
    {
        // A failed discovery, a same-directory refresh or undoing a path edit
        // must leave the current selection and one-shot options intact.
        if (DisplayedRoot is { } current && OdbDiscoveryReconciler.MatchingRoot(nextRoot, current) is null)
        {
            ModelFilterTextBox.Text = "";
            ForceRescanCheckBox.IsChecked = false;
            UpgradeDetailsExpander.Visibility = Visibility.Collapsed;
            UpgradeProgress.Visibility = Visibility.Collapsed;
            UpgradeStatusText.Text = "旧版 ODB 请先检查兼容性，再确认备份并升级。";
        }
        if (_groupInputRoot is not null && OdbDiscoveryReconciler.MatchingRoot(nextRoot, _groupInputRoot) is null)
        {
            GroupNameTextBox.Text = "";
            GroupNameTextBox.Description = null;
            GroupOperationComboBox.SelectedIndex = 0;
        }
        _groupInputRoot = nextRoot;
    }

    private async void OnRootTextBoxKeyDown(object sender, KeyRoutedEventArgs e)
    {
        if (e.Key == VirtualKey.Enter && !_compatibilityBusy && !_postprocessBusy)
        {
            e.Handled = true;
            await DiscoverAsync();
        }
    }

    private async Task DiscoverAsync()
    {
        if (!GroupQueueBlocksOtherOperations) await DiscoverCoreAsync();
    }

    private async Task<bool> DiscoverCoreAsync(string? requestedRoot = null, Func<bool>? canApply = null)
    {
        if (_discoveryBusy || _updatingSelection || _compatibilityBusy || _postprocessBusy || UpgradeBlocksEditing || DraftPending || _draftActionBusy) return false;
        var root = (requestedRoot ?? RootTextBox.Text).Trim();
        if (string.IsNullOrWhiteSpace(root))
        {
            ShowError("请选择或输入 ODB 根目录。", "无法发现 ODB");
            RootTextBox.Focus(FocusState.Programmatic);
            return false;
        }

        if (!SaveWorkspace()) return false;
        Task draftSave;
        try { draftSave = SavePostprocessDraftAsync(); }
        catch (Exception error) { ShowWarning(error.Message, "草稿未能保存，未切换目录"); return false; }
        SetDiscoveryBusy(true);
        var previousRows = _odbItems.ToArray();
        var selectedPaths = SelectedOdbRows().Select(row => row.Path).ToArray();
        var previousStatus = StatusBarMessage;
        var previousMetadata = DiscoveryMetadataText.Text;
        var previousTitle = EmptyStateTitle.Text;
        var previousVisibility = EmptyState.Visibility;
        bool AbandonDiscovery()
        {
            DiscoveryMetadataText.Text = previousMetadata;
            EmptyStateTitle.Text = previousTitle;
            EmptyState.Visibility = previousVisibility;
            ReportPageStatus(previousStatus);
            return false;
        }
        DiscoveryMetadataText.Text = "正在扫描";
        EmptyState.Visibility = previousRows.Length == 0 ? Visibility.Visible : Visibility.Collapsed;
        EmptyStateTitle.Text = "正在发现 ODB…";
        ReportPageStatus("正在通过本地控制面发现 ODB…");
        try
        {
            // Lock discovery before the first await, then finish the old root's snapshot.
            await draftSave;
            if (canApply?.Invoke() is false || App.Current.Session.IsClosing) return AbandonDiscovery();
            var result = await App.Current.ControlPlane.DiscoverOdbsAsync(
                root,
                RecursiveCheckBox.IsChecked is not false);
            if (canApply?.Invoke() is false || App.Current.Session.IsClosing) return AbandonDiscovery();

            var sameRoot = _lastDiscoveryRoot is not null
                && OdbDiscoveryReconciler.MatchingRoot(result.Root, _lastDiscoveryRoot) is not null
                && !_unreadableWorkspaces.Contains(PathKey(result.Root));
            var recovering = OdbDiscoveryReconciler.MatchingRoot(result.Root, _recoveredRowsRoot) is not null;
            var refreshed = OdbDiscoveryReconciler.Reconcile(
                result.Odbs, previousRows, selectedPaths, sameRoot, recoveringSelection: recovering);
            OdbPostprocessWorkspace? saved = null;
            _legacyWorkspace = null;
            try { _legacyWorkspace = OdbLegacyPostprocessWorkspace.Read(result.LegacyWorkspace, result.Root); }
            catch (Exception error) { ShowWarning(error.Message, "旧版配置无法读取"); }
            var autoImported = false;
            if (!sameRoot)
            {
                try
                {
                    saved = _workspaceStore.Load(result.Root);
                    _unreadableWorkspaces.Remove(PathKey(result.Root));
                }
                catch (Exception exception)
                {
                    _unreadableWorkspaces.Add(PathKey(result.Root));
                    ShowWarning($"已保留原配置文件，未覆盖：{exception.Message}", "无法恢复后处理配置");
                }
                await LoadWorkspaceRecoveryAsync(result.Root, saved);
                if (saved is null && _legacyWorkspace is not null && !DraftPending && !_unreadableWorkspaces.Contains(PathKey(result.Root)))
                {
                    var candidate = new OdbPostprocessWorkspace();
                    try
                    {
                        _legacyWorkspace.ApplyTo(candidate, refreshed.Rows.Select(r => r.Path).ToArray());
                        autoImported = _workspaceStore.TryCreate(result.Root, candidate);
                        if (autoImported) saved = candidate;
                        else
                        {
                            try { saved = _workspaceStore.Load(result.Root); }
                            catch { _unreadableWorkspaces.Add(PathKey(result.Root)); throw; }
                        }
                        _workspaceBasis = OdbPostprocessDraftRecovery.Fingerprint(saved);
                        _lastSavedOutput = saved?.Output ?? new();
                    }
                    catch (Exception error)
                    {
                        ShowWarning(error.Message, "旧版配置未能导入");
                    }
                }
            }
            ResetCompatibilityPresentation();
            if (!sameRoot) _legendOverridesByGroup.Clear();
            if (!sameRoot)
            {
                _groupMemberOrder.Clear();
                _groupExecutionOrder = saved?.GroupExecutionOrder.ToList() ?? [];
                _groupCreationOrder = saved is null ? [] : saved.GroupCreationOrder?.ToList();
                if (saved is not null)
                    foreach (var pair in saved.GroupMemberOrder) _groupMemberOrder[pair.Key] = pair.Value;
            }
            if (!sameRoot) RestoreOutputOptions(saved?.Output ?? new OdbPostprocessOutputOptions());
            if (saved is not null)
                foreach (var pair in saved.Legends) _legendOverridesByGroup[pair.Key] = pair.Value;
            var discoveredPaths = refreshed.Rows.Select(r => PathKey(r.Path)).ToHashSet(StringComparer.OrdinalIgnoreCase);
            var selectedBefore = selectedPaths.ToHashSet(StringComparer.OrdinalIgnoreCase);
            var remembered = sameRoot ? _unavailableRows.Concat(previousRows.Where(r => !discoveredPaths.Contains(PathKey(r.Path)))
                .Select(r => r.SaveSettings(selectedBefore.Contains(r.Path)))) : saved?.AllRows ?? [];
            var savedRows = remembered.ToDictionary(item => PathKey(item.Path), StringComparer.OrdinalIgnoreCase);
            foreach (var row in refreshed.Rows)
                if (savedRows.TryGetValue(PathKey(row.Path), out var previous)) row.RestoreSettings(previous);
            // Only the saved workspace owns parameters, groups and selection. A
            // reconnected operation can contribute checked results to those rows.
            var restored = OdbDiscoveryReconciler.RestoreRecoveredResults(
                result.Root, _recoveredRowsRoot, refreshed.Rows, previousRows);
            var checks = sameRoot ? refreshed.Rows.Count(row => row.HasCompatibilityResult) : restored.Checks;
            if (checks > 0)
            {
                CompatibilityProgress.Maximum = result.Count;
                CompatibilityProgress.Value = checks;
                CompatibilityProgressText.Text = $"{checks} / {result.Count}";
                CompatibilityStatusText.Text = $"已有 {checks} 份兼容性检查结果";
            }
            _unavailableRows = savedRows.Where(p => !discoveredPaths.Contains(p.Key)).Select(p => p.Value).ToList();
            ResetRootInputs(result.Root);
            ReplaceOdbRows(refreshed.Rows);

            // Old workspaces sometimes kept a group only on its members. Keep
            // its name available if a refresh no longer finds the last member.
            var previousGroups = sameRoot ? previousRows.SelectMany(row => row.ComparisonGroups)
                : saved?.AllRows.SelectMany(row => row.Membership) ?? [];
            var memberGroups = _odbItems.SelectMany(row => row.ComparisonGroups);
            foreach (var name in previousGroups.Except(memberGroups, StringComparer.OrdinalIgnoreCase))
                _groupMemberOrder.TryAdd(name, []);

            var discoverySelection = refreshed.SelectedRows.ToHashSet();
            var restoredSelection = refreshed.Rows.Where(row => savedRows.TryGetValue(PathKey(row.Path), out var previous)
                ? previous.Selected : (sameRoot || saved is null) && discoverySelection.Contains(row)).ToArray();
            await RestoreOdbSelectionAsync(restoredSelection);

            var previousRoot = DisplayedRoot;
            RootTextBox.Text = result.Root;
            _lastDiscoveryRoot = result.Root;
            _recoveredRowsRoot = null;
            _resultLocations.DiscoveryAccepted(result.Root);
            if (OdbDiscoveryReconciler.MatchingRoot(previousRoot, result.Root) is null)
                RefreshQueueForDirectory();
            ResultCountText.Text = $"{result.Count} 个";
            DiscoveryMetadataText.Text = restored.Scans > 0
                ? $"已恢复 {restored.Scans} 份结构结果"
                : $"游标 {result.EventCursor} · {FormatDiscoveryId(result.DiscoveryId)}";
            EmptyState.Visibility = result.Count == 0 ? Visibility.Visible : Visibility.Collapsed;
            EmptyStateTitle.Text = result.Count == 0 ? "目录中没有 ODB" : "尚未发现 ODB";

            if (result.Warnings.Count > 0)
            {
                ShowWarning(
                    string.Join(Environment.NewLine, result.Warnings),
                    "扫描完成，但有警告");
            }
            else if (autoImported)
                ShowSuccess($"已载入 {_legacyWorkspace!.Groups.Count} 个旧版对比组和 {_legacyWorkspace.Rows.Count} 份模型设置。请读取结构以核对参数。", "旧版后处理设置已导入");
            else if (requestedRoot is null)
                App.Current.MainWindow.ShowFeedback("ODB 扫描完成", $"发现 {result.Count} 个 ODB。",
                    result.Count > 0 ? InfoBarSeverity.Success : InfoBarSeverity.Informational);

            ReportPageStatus(result.Count == 0 ? "扫描完成 · 未发现 ODB" : $"扫描完成 · 发现 {result.Count} 个 ODB");
            UpdateExplorer();
            return canApply?.Invoke() is not false && !App.Current.Session.IsClosing;
        }
        catch (ControlPlaneException exception)
        {
            if (DisplayedRoot is { } previous) RootTextBox.Text = previous;
            DiscoveryMetadataText.Text = "扫描失败";
            ReportPageStatus("ODB 发现失败");
            EmptyStateTitle.Text = "未能发现 ODB";
            ShowError(exception.ToDisplayMessage(), "ODB 发现失败");
        }
        catch (Exception exception)
        {
            if (DisplayedRoot is { } previous) RootTextBox.Text = previous;
            DiscoveryMetadataText.Text = "扫描失败";
            ReportPageStatus("ODB 发现失败");
            EmptyStateTitle.Text = "未能发现 ODB";
            ShowError("ODB 发现失败。" + Environment.NewLine + exception.Message, "ODB 发现失败");
        }
        finally
        {
            SetDiscoveryBusy(false);
            SaveWorkspace();
        }
        return false;
    }

    private readonly Dictionary<OdbFileRow, List<ExplorerItem>> _explorerNodes = [];

    private ExplorerItem CreateExplorerOdb(OdbFileRow row, string group)
    {
        var node = new ExplorerItem
        {
            StableId = $"postprocess:odb:{Uri.EscapeDataString(group.ToUpperInvariant())}:{row.Path.ToUpperInvariant()}",
            Kind = ExplorerItemKind.OdbFile, Title = row.Name, Path = row.Path, IconGlyph = "\uE8A5"
        };
        if (!_explorerNodes.TryGetValue(row, out var nodes))
        {
            _explorerNodes[row] = nodes = [];
            row.PropertyChanged += OnExplorerOdbChanged;
        }
        nodes.Add(node);
        UpdateOdbNode(row, node);
        return node;
    }

    private static void UpdateOdbNode(OdbFileRow row, ExplorerItem node)
    {
        var badge = row.CompatibilityStatus is "pending" or "running" || row.RowStatus == "未分析"
            ? row.CompatibilityStatusDisplay : row.RowStatus;
        if (!string.IsNullOrWhiteSpace(row.ScanDetails?.AnalysisWarning))
            badge = "求解未完成";
        node.UpdateDetails($"兼容性 {row.CompatibilityStatusDisplay} · {row.RowStatus}",
            row.PostprocessSummary, badge);
    }

    private void OnExplorerOdbChanged(object? sender, System.ComponentModel.PropertyChangedEventArgs args)
    {
        if (args.PropertyName is not (nameof(OdbFileRow.CompatibilityStatusDisplay)
                or nameof(OdbFileRow.RowStatus) or nameof(OdbFileRow.PostprocessSummary))
            || sender is not OdbFileRow row || !_explorerNodes.TryGetValue(row, out var nodes)) return;
        foreach (var node in nodes) UpdateOdbNode(row, node);
    }

    private void UpdateExplorer()
    {
        RefreshFilteredRows();
        UpdateRunScopeChoices();
        foreach (var row in _explorerNodes.Keys) row.PropertyChanged -= OnExplorerOdbChanged;
        _explorerNodes.Clear();
        var groups = OdbComparisonGroups.ForBrowser(_odbItems, SavedGroupNames())
            .Select(group => WorkbenchExplorerAdapterBase.Group(
                group.Unassigned ? "postprocess:ungrouped" : $"postprocess:group:{group.Name}",
                group.Name,
                group.Members.Select(row => CreateExplorerOdb(row, group.Unassigned ? "" : group.Name)),
                group.Members.Count.ToString()))
            .ToList();
        _explorerAdapter.Update(
            DisplayedRoot ?? RootTextBox.Text.Trim(),
            $"ODB {_odbItems.Count} · 分组 {groups.Count}",
            groups);
    }

    private void SelectExplorerOdb(ExplorerItem item)
    {
        if (DraftPending || _draftActionBusy || _discoveryBusy || _updatingSelection || HasPendingRoot) return;
        // Inspecting a live item may update the details card, but must not shrink
        // the batch or discard selections hidden behind the current filter.
        if (_postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing)
        {
            if (item.Kind == ExplorerItemKind.OdbFile && _odbByPath.TryGetValue(PathKey(item.Path), out var live)
                && VisibleOdbRows().Contains(live)) OdbList.ScrollIntoView(live);
            return;
        }
        if (item.Kind == ExplorerItemKind.Group)
        {
            if (item.StableId.StartsWith("postprocess:group:", StringComparison.Ordinal))
                GroupNameTextBox.Text = OdbComparisonGroups.FormatName(item.Title);
            return;
        }
        if (_odbByPath.TryGetValue(PathKey(item.Path), out var row))
        {
            SelectOnlyOdbRow(row);
        }
    }

    private Task ActivateExplorerOdbAsync(ExplorerItem item)
    {
        SelectExplorerOdb(item);
        return Task.CompletedTask;
    }

    private void OnOdbSelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (_updatingSelection || _discoveryBusy || _draftActionBusy) return;
        RefreshInteractionState();
        SaveWorkspace();
    }

    private bool SaveWorkspace(bool forClose = false)
    {
        if (DraftPending || _draftActionBusy || _updatingSelection) return true;
        if (forClose && _lastDiscoveryRoot is not null && _unreadableWorkspaces.Contains(PathKey(_lastDiscoveryRoot)))
            throw new IOException("原后处理配置无法读取，未覆盖它；请先检查配置后再关闭。");
        if (_lastDiscoveryRoot is null || _discoveryBusy || (!forClose && (_postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing))
            || _unreadableWorkspaces.Contains(PathKey(_lastDiscoveryRoot))) return true;
        try
        {
            CommitWorkspace(_lastDiscoveryRoot, CaptureEditableWorkspace(CaptureOutputOptions()));
            return true;
        }
        catch (Exception exception)
        {
            ShowWarning(exception.Message, "后处理配置未能保存");
            return false;
        }
    }

    private bool TrySaveWorkspaceChange(Action<OdbPostprocessWorkspace> change, Action<string>? inlineError = null)
    {
        try
        {
            if (_lastDiscoveryRoot is null || _unreadableWorkspaces.Contains(PathKey(_lastDiscoveryRoot))
                || _discoveryBusy || _postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing
                || DraftPending || _draftActionBusy || App.Current.Session.IsClosing
                || HasPendingRoot)
                throw new InvalidOperationException("请先回到已读取的工作区，处理待恢复草稿或等待当前操作结束。");
            var next = CaptureEditableWorkspace(CaptureOutputOptions());
            change(next);
            if (next.GroupCreationOrder is { } created)
            {
                var names = next.GroupMemberOrder.Keys.Concat(next.Legends.Keys)
                    .Concat(next.AllRows.SelectMany(row => row.Membership));
                next.GroupCreationOrder = [.. OdbComparisonGroups.OrderGroupNames(names, created)];
            }
            CommitWorkspace(_lastDiscoveryRoot, next);
            _groupCreationOrder = next.GroupCreationOrder;
            _unavailableRows = next.UnavailableRows ?? [];
            return true;
        }
        catch (Exception error)
        {
            if (inlineError is null) ShowWarning(error.Message, "工作区修改未能保存");
            else inlineError("工作区修改未能保存：" + error.Message);
            return false;
        }
    }

    private string? CommitWorkspace(string root, OdbPostprocessWorkspace workspace, bool keepPrevious = false)
    {
        var backup = _workspaceStore.Write(root, workspace, keepPrevious);
        _workspaceBasis = OdbPostprocessDraftRecovery.Fingerprint(workspace);
        _lastSavedOutput = workspace.Output;
        return backup;
    }

    private OdbPostprocessOutputOptions CaptureOutputOptions() => new()
    {
        OutputSelection = _outputSelection,
        AllFramesForCurves = _allFramesForCurves,
        SoilSectionCoordinate = _soilSectionCoordinate,
        ParallelWorkers = ParallelWorkerCount(),
        FullTimehistory = FullTimehistoryCheckBox.IsChecked is true,
        RebarMethod = SelectedTag(RebarMethodComboBox, "element_cut"),
        ExpectedRebarCount = (int)Math.Round(ExpectedRebarCountNumberBox.Value),
        ImageUnit = _imageUnit,
        ImageWidth = ImageDimensionForSave(ImageWidthNumberBox),
        ImageHeight = ImageDimensionForSave(ImageHeightNumberBox),
        AnimationFps = DurationMode && double.IsNaN(AnimationFpsNumberBox.Value) ? 25 : (int)Math.Round(AnimationFpsNumberBox.Value),
        AnimationTimingMode = DurationMode ? "duration" : "fps",
        AnimationDurationSeconds = !DurationMode && double.IsNaN(AnimationDurationNumberBox.Value) ? 4 : AnimationDurationNumberBox.Value,
        RebarTolerance = RebarToleranceNumberBox.Value,
        WhiteBackground = WhiteBackgroundCheckBox.IsChecked is true,
        TransparentBackground = TransparentBackgroundCheckBox.IsChecked is true,
        ReuseMatchingGroupImages = ReuseMatchingGroupImagesCheckBox.IsChecked is true,
        ParallelFieldRendering = ParallelFieldRenderingCheckBox.IsChecked is true,
    };

    private void RestoreOutputOptions(OdbPostprocessOutputOptions options)
    {
        SetOutputSelection(options.OutputSelection, options.AllFramesForCurves, options.SoilSectionCoordinate);
        ParallelWorkersNumberBox.Value = Math.Clamp(options.ParallelWorkers, 1, (int)ParallelWorkersNumberBox.Maximum);
        FullTimehistoryCheckBox.IsChecked = options.FullTimehistory;
        RebarMethodComboBox.SelectedIndex = options.RebarMethod == "element_cut" ? 0 : 1;
        ExpectedRebarCountNumberBox.Value = options.ExpectedRebarCount;
        // Saved values are already expressed in their stored unit.
        ApplyImageDimensions(options.ImageUnit, options.ImageWidth, options.ImageHeight);
        ImageUnitComboBox.SelectedIndex = options.ImageUnit == "px" ? 0 : 1;
        AnimationFpsNumberBox.Value = options.AnimationFps;
        AnimationDurationNumberBox.Value = options.AnimationDurationSeconds;
        AnimationTimingModeComboBox.SelectedIndex = options.AnimationTimingMode == "duration" ? 1 : 0;
        RebarToleranceNumberBox.Value = Math.Round(options.RebarTolerance, 10);
        WhiteBackgroundCheckBox.IsChecked = options.WhiteBackground;
        TransparentBackgroundCheckBox.IsChecked = options.TransparentBackground;
        ReuseMatchingGroupImagesCheckBox.IsChecked = options.ReuseMatchingGroupImages;
        ParallelFieldRenderingCheckBox.IsChecked = options.ParallelFieldRendering;
    }

    private void OnSelectAllClicked(object sender, RoutedEventArgs e)
    {
        OdbList.SelectAll();
        RefreshInteractionState();
    }

    private void OnSelectNoneClicked(object sender, RoutedEventArgs e)
    {
        OdbList.SelectedItems.Clear();
        RefreshInteractionState();
    }

    private async void OnInvertSelectionClicked(object sender, RoutedEventArgs e)
    {
        if (_updatingSelection) return;
        _updatingSelection = true;
        try
        {
            if (OdbList.SelectedItems.Count == VisibleOdbRows().Count) OdbList.SelectedItems.Clear();
            else
            {
                var previouslySelected = OdbList.SelectedRanges.ToArray();
                OdbList.SelectAll();
                await ApplySelectionRangesAsync(previouslySelected, OdbList.DeselectRange);
            }
        }
        finally
        {
            _updatingSelection = false;
            RefreshInteractionState();
        }
        SaveWorkspace();
    }

    private void ReplaceOdbRows(IEnumerable<OdbFileRow> rows)
    {
        _lastGroupRemoval = null;
        var replacement = new ObservableCollection<OdbFileRow>(rows);
        _odbByPath.Clear();
        foreach (var row in replacement)
        {
            row.SetOutputSelection(_outputSelection);
            _odbByPath[PathKey(row.Path)] = row;
        }
        _odbItems = replacement;
        _modelFilter.Update(_odbItems, ModelFilterTextBox.Text);
        _modelFilter.RememberHidden([]);
        OdbList.ItemsSource = VisibleOdbRows();
    }

    // A newly bound list starts with an empty selection. Apply contiguous runs in display order.
    private Task RestoreOdbSelectionAsync(IReadOnlyCollection<OdbFileRow> rows)
    {
        _modelFilter.RememberHidden(rows);
        if (rows.Count == 0) return Task.CompletedTask;
        if (rows.Count == _odbItems.Count)
        {
            OdbList.SelectAll();
            return Task.CompletedTask;
        }

        return ApplySelectionRangesAsync(VisibleSelectionRanges(rows), OdbList.SelectRange);
    }

    private List<ItemIndexRange> VisibleSelectionRanges(IReadOnlyCollection<OdbFileRow> rows)
    {
        var visible = VisibleOdbRows();
        var selected = rows.ToHashSet();
        var ranges = new List<ItemIndexRange>();
        var index = 0;
        while (index < visible.Count)
        {
            if (!selected.Contains(visible[index]))
            {
                index++;
                continue;
            }
            var first = index++;
            while (index < visible.Count && selected.Contains(visible[index])) index++;
            ranges.Add(new ItemIndexRange(first, (uint)(index - first)));
        }
        return ranges;
    }

    private async Task ApplySelectionRangesAsync(IReadOnlyList<ItemIndexRange> ranges, Action<ItemIndexRange> apply)
    {
        var slice = Stopwatch.StartNew();
        var yielded = false;
        for (var i = 0; i < ranges.Count; i++)
        {
            apply(ranges[i]);
            if (slice.ElapsedMilliseconds < 12 || i == ranges.Count - 1) continue;
            // A fragmented selection can take several frames. Lock dependent commands
            // before yielding for the first time, and publish the completed selection once.
            if (!yielded && _updatingSelection)
            {
                RefreshInteractionState();
                SelectionCountText.Text = "正在反选…";
            }
            yielded = true;
            await Task.Delay(1);
            slice.Restart();
        }
    }

    private async void OnCompatibilityCheckClicked(object sender, RoutedEventArgs e)
    {
        if (_compatibilityNeedsLookup)
            await RecoverActiveCompatibilityOperationAsync();
        else
            await StartCompatibilityCheckAsync();
    }

    private async void OnOpenResultsClicked(object sender, RoutedEventArgs e)
    {
        await OpenResultsAsync();
    }

    internal async Task OpenResultsAsync()
    {
        if (_openingResults || App.Current.Commands.Locked || HasPendingRoot) return;
        if (_updatingSelection) return;
        if (_discoveryBusy || _postprocessBusy)
        {
            ShowWarning("请等待 ODB 发现或后处理操作结束后再打开工程结果。", "暂时无法打开工程结果");
            return;
        }
        _openingResults = true;
        try
        {
            var roots = _resultLocations.Resolve(RootTextBox.Text, _lastDiscoveryRoot,
                SelectedOdbRows().Select(row => row.Path), _odbItems.Select(row => row.Path));
            var resultRoot = roots[0];
            if (roots.Count > 1)
            {
                var choices = new ListView { MaxHeight = 320, SelectionMode = ListViewSelectionMode.Single };
                foreach (var path in roots) choices.Items.Add(new TextBlock { Text = path, TextWrapping = TextWrapping.Wrap });
                var dialog = new ContentDialog
                {
                    XamlRoot = XamlRoot, Title = "选择要浏览的结果目录", Content = choices,
                    PrimaryButtonText = "打开", CloseButtonText = "取消", IsPrimaryButtonEnabled = false
                };
                choices.SelectionChanged += (_, _) => dialog.IsPrimaryButtonEnabled = choices.SelectedIndex >= 0;
                if (await dialog.ShowAsync() != ContentDialogResult.Primary) return;
                if (App.Current.Commands.Locked || !ReferenceEquals(Frame?.Content, this)) return;
                resultRoot = roots[choices.SelectedIndex];
            }
            await App.Current.MainWindow.OpenResultBrowserAsync(resultRoot, _resultLocations.PublishedOutputs(resultRoot));
        }
        catch (Exception error) { ShowWarning(error.Message + " 可通过顶部“结果浏览”选项卡浏览其他目录。", "无法打开结果浏览"); }
        finally { _openingResults = false; }
    }

    private async void OnAnalyzeClicked(object sender, RoutedEventArgs e)
    {
        await AnalyzeSelectedAsync();
    }

    private async void OnRetryStructureClicked(object sender, RoutedEventArgs e) =>
        await AnalyzeSelectedAsync(unfinishedOnly: true);

    private async Task AnalyzeSelectedAsync(bool unfinishedOnly = false, bool fullCatalog = false)
    {
        if (GroupQueueBlocksOtherOperations || _postprocessBusy || _compatibilityBusy || _discoveryBusy || UpgradeBlocksEditing)
        {
            return;
        }

        var selected = SelectedOdbRows();
        if (unfinishedOnly) selected = selected.Where(row => row.NeedsStructureRetry).ToArray();
        if (selected.Length == 0)
        {
            ShowWarning("请至少选择一个 ODB。", "无法读取 ODB 结构");
            return;
        }

        if (CurrentSourceRoot is not { } root) return;
        _scanProgress = new OdbScanProgress(selected);
        _activePathKeys.Clear();
        foreach (var row in selected)
        {
            _activePathKeys.Add(PathKey(row.Path));
        }

        var requestId = Guid.NewGuid();
        BeginPostprocessMonitoring(requestId.ToString("D"), "odb.postprocess.scan");
        _activePostprocessOperationId = null;
        _activePostprocessKind = "odb.postprocess.scan";
        _lastPostprocessVersion = -1;
        ResetPostprocessLog();
        SetPostprocessBusy(true);
        try
        {
            var initial = await App.Current.ControlPlane.StartOdbPostprocessScanAsync(
                root,
                selected.Select(row => row.Path).ToArray(),
                ParallelWorkerCount(),
                ForceRescanCheckBox.IsChecked is true,
                requestId,
                outputSelection: fullCatalog ? null : _outputSelection,
                parametersOnly: !fullCatalog);
            _activePostprocessOperationId = initial.OperationId;
            ApplyPostprocessSnapshot(initial);
            var progress = new PostprocessProgressSink(ApplyPostprocessProgressSnapshot);
            var final = await App.Current.ControlPlane.PollOdbPostprocessUntilTerminalAsync(
                initial,
                progress, _postprocessMonitoringSource!.Token);
            ApplyPostprocessSnapshot(final);
            CompletePostprocessOperation(final);
        }
        catch (Exception exception)
        {
            HandlePostprocessInterruption(exception, "ODB 结构读取失败");
        }
        finally
        {
            EndPostprocessMonitoring();
        }
    }

    private void OnApplyGroupClicked(object sender, RoutedEventArgs e)
    {
        var operation = SelectedTag(GroupOperationComboBox, "replace");
        GroupNameTextBox.Description = null;
        string[] names = [];
        if (operation != "clear" && !TryReadGroupInput(out names)) return;
        if (names.Length == 0 && operation != "clear")
        {
            ShowGroupInputError("请输入至少一个对比组名称。");
            return;
        }

        TryApplyGroupMembership(OdbList.SelectedItems.OfType<OdbFileRow>().ToArray(), names, operation);
    }

    private bool TryApplyGroupMembership(OdbFileRow[] selected, string[] names, string operation)
    {
        if (!CreateGroupsButton.IsEnabled || selected.Length == 0) return false;
        var currentRows = _odbItems.ToHashSet();
        if (selected.Any(row => !currentRows.Contains(row)))
        {
            ShowWarning("模型列表已更新，请重新选择要操作的文件。", "分组未更改");
            return false;
        }
        var memberships = selected.Select(row => new OdbMembershipEdit(row, row.ComparisonGroups,
            OdbComparisonGroups.UpdateMembership(row.ComparisonGroups, names, operation)))
            .Where(edit => !edit.Before.SequenceEqual(edit.After, StringComparer.Ordinal)).ToArray();
        if (memberships.Length == 0) return true;
        if (!TrySaveMembershipEdits(memberships, operation)) return false;
        ShowSuccess($"已更新 {memberships.Length} 个 ODB 的分组。", "成员关系已保存");
        return true;
    }

    private bool TrySaveMembershipEdits(OdbMembershipEdit[] memberships, string operation)
    {
        foreach (var (row, priorNames, value) in memberships)
        {
            var removedNames = priorNames.Except(value, StringComparer.OrdinalIgnoreCase).ToHashSet(StringComparer.OrdinalIgnoreCase);
            var affected = UnfinishedGroups.FirstOrDefault(entry => entry.Members.Contains(row.Path, StringComparer.OrdinalIgnoreCase)
                && (entry.Standalone ? priorNames.Count == 0 && value.Count > 0 : removedNames.Contains(entry.Name)));
            if (!CanRemoveGroupMembership(affected)) return false;
        }
        var changes = memberships.ToDictionary(edit => PathKey(edit.Row.Path), edit => edit.After, StringComparer.OrdinalIgnoreCase);
        var retainedNames = memberships.SelectMany(edit => edit.Before.Concat(edit.After)).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        if (!TrySaveWorkspaceChange(next =>
            {
                foreach (var name in retainedNames) next.GroupMemberOrder.TryAdd(name, []);
                foreach (var saved in next.Rows)
                    if (changes.TryGetValue(PathKey(saved.Path), out var value)) saved.SetGroups(value);
            })) return false;
        foreach (var name in retainedNames) _groupMemberOrder.TryAdd(name, []);
        foreach (var edit in memberships) edit.Row.SetGroups(edit.After);
        _lastGroupRemoval = operation is "remove" or "clear" ? new(_lastDiscoveryRoot!, memberships) : null;
        UpdateExplorer();
        RefreshInteractionState();
        return true;
    }

    private async void OnLegendClicked(object sender, RoutedEventArgs e)
    {
        if (!TryReadGroupInput(out var typedGroups)) return;
        var selectedGroups = SelectedOdbRows()
                .SelectMany(row => row.ComparisonGroups)
                .Distinct(StringComparer.OrdinalIgnoreCase)
                .Take(2)
                .ToArray();
        var groupName = typedGroups.Length == 1
            ? typedGroups[0]
            : typedGroups.Length == 0 && selectedGroups.Length == 1 ? selectedGroups[0] : null;
        if (string.IsNullOrWhiteSpace(groupName))
        {
            ShowGroupInputError("请在此填写一个对比组，或从左侧选择要设置图例的组。");
            return;
        }

        _legendOverridesByGroup.TryGetValue(groupName, out var existing);
        var rows = new List<(string Field, string Label, CheckBox Manual, TextBox Minimum, TextBox Maximum)>();
        var grid = new Grid { ColumnSpacing = 8, RowSpacing = 6 };
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(2, GridUnitType.Star) });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = GridLength.Auto });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });
        grid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        var headers = new[] { "变量", "手动", "最小值", "最大值" };
        for (var column = 0; column < headers.Length; column++)
        {
            var text = new TextBlock { Text = headers[column] };
            Grid.SetColumn(text, column);
            grid.Children.Add(text);
        }
        var rowIndex = 1;
        foreach (var (field, displayName) in LegendFields)
        {
            grid.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            OdbLegendOverride? rule = null;
            var enabled = existing is not null && existing.TryGetValue(field, out rule);
            var label = new StackPanel { VerticalAlignment = VerticalAlignment.Center };
            label.Children.Add(new TextBlock { Text = displayName, TextWrapping = TextWrapping.Wrap });
            label.Children.Add(new TextBlock { Text = field, FontSize = 11, Opacity = 0.72, TextWrapping = TextWrapping.Wrap });
            var manual = new CheckBox { IsChecked = enabled, VerticalAlignment = VerticalAlignment.Center };
            var minimum = new TextBox
            {
                Text = enabled ? rule!.Minimum.ToString("G17") : string.Empty,
                PlaceholderText = "自动",
                IsEnabled = enabled,
            };
            var maximum = new TextBox
            {
                Text = enabled ? rule!.Maximum.ToString("G17") : string.Empty,
                PlaceholderText = "自动",
                IsEnabled = enabled,
            };
            AutomationProperties.SetAutomationId(manual, $"LegendManual_{field}");
            AutomationProperties.SetName(manual, $"{displayName} 手动设置图例");
            AutomationProperties.SetAutomationId(minimum, $"LegendMin_{field}");
            AutomationProperties.SetName(minimum, $"{displayName} 最小值");
            AutomationProperties.SetAutomationId(maximum, $"LegendMax_{field}");
            AutomationProperties.SetName(maximum, $"{displayName} 最大值");
            manual.Checked += (_, _) => minimum.IsEnabled = maximum.IsEnabled = true;
            manual.Unchecked += (_, _) => minimum.IsEnabled = maximum.IsEnabled = false;
            Grid.SetRow(label, rowIndex);
            Grid.SetRow(manual, rowIndex);
            Grid.SetRow(minimum, rowIndex);
            Grid.SetRow(maximum, rowIndex);
            Grid.SetColumn(manual, 1);
            Grid.SetColumn(minimum, 2);
            Grid.SetColumn(maximum, 3);
            grid.Children.Add(label);
            grid.Children.Add(manual);
            grid.Children.Add(minimum);
            grid.Children.Add(maximum);
            rows.Add((field, displayName, manual, minimum, maximum));
            rowIndex++;
        }

        var content = new StackPanel { Spacing = 10 };
        content.Children.Add(new TextBlock
        {
            Text = "静态云图按组内选定帧统一色标，动画按完整时程统一。手动上下限同时用于两者。",
            TextWrapping = TextWrapping.Wrap,
            Opacity = 0.72,
        });
        var validation = new TextBlock { TextWrapping = TextWrapping.Wrap, Visibility = Visibility.Collapsed };
        content.Children.Add(grid);
        var editor = new Grid { MaxHeight = 620, RowSpacing = 6 };
        editor.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
        editor.RowDefinitions.Add(new RowDefinition { Height = new GridLength(1, GridUnitType.Star) });
        editor.Children.Add(validation);
        var scroller = new ScrollViewer { Content = content, VerticalScrollBarVisibility = ScrollBarVisibility.Auto };
        Grid.SetRow(scroller, 1);
        editor.Children.Add(scroller);
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = $"图例范围 · {groupName}",
            Content = editor,
            PrimaryButtonText = "保存范围",
            SecondaryButtonText = "全部恢复自动",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Primary,
        };
        var values = new Dictionary<string, OdbLegendOverride>(StringComparer.Ordinal);
        bool PersistLegend(bool reset)
        {
            if (TrySaveWorkspaceChange(next =>
                {
                    next.GroupMemberOrder.TryAdd(groupName, []);
                    if (reset) next.Legends.Remove(groupName);
                    else next.Legends[groupName] = values;
                }, message => validation.Text = message)) return true;
            validation.Visibility = Visibility.Visible;
            return false;
        }
        dialog.PrimaryButtonClick += (_, args) =>
        {
            values.Clear();
            foreach (var row in rows.Where(row => row.Manual.IsChecked is true))
            {
                var validMin = OdbComparisonGroups.TryParseLegendBound(row.Minimum.Text, out var minimum);
                var validMax = OdbComparisonGroups.TryParseLegendBound(row.Maximum.Text, out var maximum);
                if (!validMin || !validMax || maximum <= minimum)
                {
                    args.Cancel = true;
                    var input = !validMin ? row.Minimum : row.Maximum;
                    validation.Text = !validMin || !validMax
                        ? $"{row.Label}的{(!validMin ? "最小值" : "最大值")}须为 −1×10³⁰ 至 1×10³⁰ 之间的有限数。"
                        : $"{row.Label}的最大值必须大于最小值。";
                    validation.Visibility = Visibility.Visible;
                    input.Focus(FocusState.Programmatic);
                    input.SelectAll();
                    return;
                }
                values[row.Field] = new OdbLegendOverride { Minimum = minimum, Maximum = maximum };
            }
            args.Cancel = !PersistLegend(false);
        };
        dialog.SecondaryButtonClick += (_, args) => args.Cancel = !PersistLegend(true);
        var legendInputs = new Dictionary<string, Control>();
        foreach (var row in rows)
        {
            legendInputs[row.Label + " 手动"] = row.Manual;
            legendInputs[row.Label + " 最小值"] = row.Minimum;
            legendInputs[row.Label + " 最大值"] = row.Maximum;
        }
        var result = await ShowRecoverableDialogAsync(dialog, content, "图例范围", groupName,
            new { groupName, existing }, legendInputs);
        if (result == ContentDialogResult.None) return;
        _groupMemberOrder.TryAdd(groupName, []);
        if (result == ContentDialogResult.Secondary) _legendOverridesByGroup.Remove(groupName);
        else _legendOverridesByGroup[groupName] = values;
        UpdateExplorer();
        RefreshInteractionState();
        if (!await CompleteDialogDraftAsync("图例范围", groupName)) return;
        ShowSuccess(result == ContentDialogResult.Secondary
            ? $"“{groupName}”已恢复为自动图例范围。"
            : $"已保存“{groupName}”的 {values.Count} 个手动图例范围。", "图例设置已更新");
    }

    private async void OnManageGroupsClicked(object sender, RoutedEventArgs e)
    {
        if (_discoveryBusy || _postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing) return;
        var names = KnownGroupNames();
        if (names.Length == 0) return;
        var selector = Choice(names, names[0], "对比组");
        var nameBox = new TextBox { Header = "新名称（重命名时使用）", Text = names[0] };
        selector.SelectionChanged += (_, _) => nameBox.Text = SelectedText(selector);
        var panel = new StackPanel { Spacing = 10, MinWidth = 380 };
        panel.Children.Add(selector);
        panel.Children.Add(nameBox);
        panel.Children.Add(new TextBlock { Text = "删除仅解除该组的成员关系和分组设置，不删除 ODB 或已有结果。", TextWrapping = TextWrapping.Wrap });
        var dialog = new ContentDialog { XamlRoot = XamlRoot, Title = "管理对比组", Content = panel,
            PrimaryButtonText = "重命名", SecondaryButtonText = "删除分组", CloseButtonText = "取消" };
        var result = await ShowRecoverableDialogAsync(dialog, panel, "管理分组", "当前目录", names,
            new() { ["原组名"] = selector, ["新名称"] = nameBox });
        if (result == ContentDialogResult.None) return;
        var oldName = SelectedText(selector);
        var affected = UnfinishedGroups.FirstOrDefault(entry => !entry.Standalone && entry.Name.Equals(oldName, StringComparison.OrdinalIgnoreCase));
        if (!CanRemoveGroupMembership(affected)) return;
        if (result == ContentDialogResult.Secondary)
        {
            var confirmation = new ContentDialog { XamlRoot = XamlRoot, Title = "删除对比组？",
                Content = $"解除“{oldName}”的分组关系；原始 ODB 和已生成结果保持不变。",
                PrimaryButtonText = "删除分组", CloseButtonText = "取消" };
            if (await confirmation.ShowAsync() != ContentDialogResult.Primary)
            {
                await CompleteDialogDraftAsync("管理分组", "当前目录");
                return;
            }
        }
        try
        {
            var replacement = result == ContentDialogResult.Secondary ? null : nameBox.Text;
            if (!TrySaveWorkspaceChange(next => OdbComparisonGroups.ChangeGroup(next, oldName, replacement))) return;
            OdbComparisonGroups.ChangeGroup(_odbItems, oldName, replacement, _legendOverridesByGroup, _groupMemberOrder, _groupExecutionOrder);
            _lastGroupRemoval = null;
            GroupNameTextBox.Text = replacement is null ? "" : OdbComparisonGroups.FormatName(replacement.Trim());
            UpdateExplorer();
            RefreshInteractionState();
            if (await CompleteDialogDraftAsync("管理分组", "当前目录"))
                ShowSuccess(replacement is null ? $"已移除“{oldName}”的分组关系。" : $"“{oldName}”已改名为“{replacement.Trim()}”。", "对比组已更新");
        }
        catch (ArgumentException exception) { ShowWarning(exception.Message, "无法更新对比组"); }
    }

    private async void OnGroupOrderClicked(object sender, RoutedEventArgs e)
    {
        if (_discoveryBusy || _postprocessBusy || _compatibilityBusy || UpgradeBlocksEditing) return;
        var groups = OdbComparisonGroups.ForExecution(WorkspaceRowsForRun()).Where(group => !group.Standalone).ToArray();
        if (groups.Length == 0) return;
        var drafts = groups.ToDictionary(group => group.Name, group =>
            new ObservableCollection<OdbFileRow>(OdbComparisonGroups.OrderMembers(group.Members,
                _groupMemberOrder.TryGetValue(group.Name, out var order) ? order : [])), StringComparer.OrdinalIgnoreCase);
        var selector = Choice(groups.Select(group => group.Name).ToArray(), groups[0].Name, "选择对比组");
        var list = new ListView { Height = 300, SelectionMode = ListViewSelectionMode.Single,
            DisplayMemberPath = "RelativePath", ItemsSource = drafts[groups[0].Name] };
        selector.SelectionChanged += (_, _) => list.ItemsSource = drafts[SelectedText(selector)];
        var up = new Button { Content = "上移", Width = 100 };
        var down = new Button { Content = "下移", Width = 100 };
        void Move(int delta)
        {
            var items = drafts[SelectedText(selector)];
            var index = list.SelectedIndex;
            if (index < 0 || index + delta < 0 || index + delta >= items.Count) return;
            items.Move(index, index + delta);
            list.SelectedIndex = index + delta;
        }
        up.Click += (_, _) => Move(-1);
        down.Click += (_, _) => Move(1);
        var buttons = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 8 };
        buttons.Children.Add(up);
        buttons.Children.Add(down);
        var panel = new StackPanel { Spacing = 10, MinWidth = 420 };
        panel.Children.Add(new TextBlock { Text = "各组独立排序；未勾选的成员仍保留顺序，新增成员排在末尾。", TextWrapping = TextWrapping.Wrap });
        panel.Children.Add(selector);
        panel.Children.Add(list);
        panel.Children.Add(buttons);
        var dialog = new ContentDialog { XamlRoot = XamlRoot, Title = "组内成员顺序",
            Content = panel, PrimaryButtonText = "保存", CloseButtonText = "取消" };
        Dictionary<string, string> CaptureOrders() => drafts.ToDictionary(p => "顺序：" + p.Key,
            p => string.Join("\n", p.Value.Select(row => row.Path)));
        var initialOrders = CaptureOrders();
        void RestoreOrders(IReadOnlyDictionary<string, string> stored)
        {
            var restored = new Dictionary<string, string[]>();
            foreach (var pair in drafts)
            {
                if (!stored.TryGetValue("顺序：" + pair.Key, out var value)) throw new InvalidDataException("草稿缺少组内顺序，未套用旧输入。");
                var paths = value.Split('\n', StringSplitOptions.RemoveEmptyEntries);
                var known = pair.Value.Select(row => PathKey(row.Path)).ToHashSet(StringComparer.OrdinalIgnoreCase);
                if (paths.Length != known.Count || paths.Select(PathKey).Distinct(StringComparer.OrdinalIgnoreCase).Count() != known.Count
                    || paths.Any(path => !known.Contains(PathKey(path)))) throw new InvalidDataException("组内成员已变化，未套用旧顺序。");
                restored[pair.Key] = paths;
            }
            foreach (var pair in restored)
            {
                var items = drafts[pair.Key];
                var byPath = items.ToDictionary(row => PathKey(row.Path), StringComparer.OrdinalIgnoreCase);
                items.Clear();
                foreach (var path in pair.Value) items.Add(byPath[PathKey(path)]);
            }
        }
        if (await ShowRecoverableDialogAsync(dialog, panel, "组内顺序", "当前目录", initialOrders,
            new() { ["对比组"] = selector }, CaptureOrders, RestoreOrders) != ContentDialogResult.Primary) return;
        var orders = drafts.ToDictionary(pair => pair.Key, pair => pair.Value.Select(row => row.Path).ToList());
        if (!TrySaveWorkspaceChange(next =>
            {
                foreach (var pair in orders) next.GroupMemberOrder[pair.Key] = pair.Value;
            })) return;
        foreach (var pair in orders) _groupMemberOrder[pair.Key] = pair.Value;
        if (await CompleteDialogDraftAsync("组内顺序", "当前目录"))
            ShowSuccess("下次执行将沿用此顺序。", "组内顺序已保存");
    }

    private async void OnConfigureClicked(object sender, RoutedEventArgs e)
    {
        var selected = SelectedOdbRows();
        if (selected.Length == 0)
        {
            ShowWarning("请选择要编辑的 ODB。", "尚未选择模型");
            return;
        }
        if (selected.Any(row => row.ScanDetails is not { Error.Length: 0 } || row.PostprocessJob is null))
        {
            ShowWarning("请为每个所选模型运行“读取结构与默认参数”。", "参数尚未就绪");
            return;
        }
        if (selected.Length > 1)
        {
            try { await ShowParameterComparisonAsync(selected); }
            catch (Exception error) { ShowWarning(error.Message, "模型参数对照未完成"); }
            return;
        }
        var row = selected[0];

        var draft = await ShowJobConfigurationDialogAsync(row);
        if (draft is not null)
        {
            if (!TrySaveWorkspaceChange(next =>
                next.Rows.Single(saved => string.Equals(saved.Path, row.Path, StringComparison.OrdinalIgnoreCase)).SetEditedDraft(draft))) return;
            row.UpdatePostprocessJob(draft);
            if (await CompleteDialogDraftAsync("提取参数", PathKey(row.Path)))
                ShowSuccess(row.Name, "提取参数已保存");
            SelectedPlanText.Text = $"已更新 {row.Name} 的提取参数";
            RefreshInteractionState();
        }
    }

    private async Task<OdbPostprocessJobDraft?> ShowJobConfigurationDialogAsync(OdbFileRow row,
        OdbPostprocessJobDraft? queued = null, OdbPendingGroupEdit? pendingEdit = null)
    {
        var current = (queued ?? row.PostprocessJob!).Clone();
        var scan = row.ScanDetails ?? new OdbPostprocessScanItem
        {
            Steps = [current.StartStep, current.EndStep], AssemblyNodeSets = [current.LoadSet],
            AssemblyElementSets = [current.PileDisplaySet, current.PileConcreteSet, current.PileSteelSet, current.SoilSet, current.RebarSet]
        };
        var startStep = Choice(scan.Steps, current.StartStep, "起始分析步");
        var endStep = Choice(scan.Steps, current.EndStep, "结束分析步");
        var frameMode = Choice(
            OdbFrameModes.Codes.Select(OdbFrameModes.Display),
            OdbFrameModes.Display(current.FrameMode),
            "提取帧选择");
        var frameOptions = Controls.ParameterHelpButton.WithHeader(frameMode, "extraction-frames");
        AutomationProperties.SetAutomationId(frameMode, "ExtractionFrameMode");
        var manualFrames = new TextBox
        {
            Header = "手动帧序号（从 0 开始）",
            PlaceholderText = "例如 0,10,20-25",
            Text = current.ManualSequenceExpression,
        };
        AutomationProperties.SetAutomationId(manualFrames, "ManualFrameSequence");
        var direction = Choice(["1", "3", "1+3"], current.LoadDirection, "加载方向");
        var loadSet = Choice(scan.AssemblyNodeSets, current.LoadSet, "加载节点集");
        var pileType = Choice(["RC", "CFST"], current.PileType, "桩体类型");
        var pileDisplay = Choice(scan.AssemblyElementSets, current.PileDisplaySet, "桩体显示集合");
        var concrete = Choice(scan.AssemblyElementSets, current.PileConcreteSet, "混凝土集合");
        var steel = Choice(["", .. scan.AssemblyElementSets], current.PileSteelSet, "钢构件集合（可留空，与旧版一致）");
        var soil = Choice(scan.AssemblyElementSets, current.SoilSet, "土体截面集合");
        var rebar = Choice(scan.AssemblyElementSets, current.RebarSet, "纵筋集合");
        var reinforcement = Choice(["有纵筋", "无纵筋（素混凝土主体）"],
            current.ReinforcementMode == "none" ? "无纵筋（素混凝土主体）" : "有纵筋", "主体配筋");
        var material = new TextBox { Header = "纵筋材料", Text = current.LongitudinalMaterial };
        var diameter = new Controls.WorkbenchNumberBox
        {
            Header = "纵筋直径 mm",
            Minimum = 1,
            Maximum = 100,
            Value = current.RebarDiameterMm,
            SpinButtonPlacementMode = NumberBoxSpinButtonPlacementMode.Inline,
        };
        var prefracture = new Controls.WorkbenchNumberBox
        {
            Header = "断裂前帧序号（-1=自动）",
            Minimum = -1,
            Maximum = 1_000_000,
            Value = current.PrefractureSequenceIndex,
            SpinButtonPlacementMode = NumberBoxSpinButtonPlacementMode.Inline,
        };
        Controls.ParameterHelpButton.AddToHeader(diameter, "rebar-diameter");
        Controls.ParameterHelpButton.AddToHeader(prefracture, "prefracture-frame");
        AutomationProperties.SetAutomationId(prefracture, "PrefractureSequenceIndex");
        void UpdateRebarFields()
        {
            var enabled = SelectedText(reinforcement) == "有纵筋";
            rebar.IsEnabled = material.IsEnabled = diameter.IsEnabled = enabled;
        }
        reinforcement.SelectionChanged += (_, _) => UpdateRebarFields();
        UpdateRebarFields();
        if (queued is not null && row.ScanDetails is null)
            foreach (var choice in new[] { startStep, endStep, loadSet, pileDisplay, concrete, steel, soil, rebar })
                choice.IsEditable = true;
        var fields = new StackPanel { Spacing = 10 };
        fields.Children.Add(new TextBlock
        {
            Text = row.ScanDetails is null ? "显示排队时保存的集合与分析步。可直接输入其他已核对的名称。" : scan.NameMetadata.Condition.Length > 0
                ? $"文件名识别：{scan.NameMetadata.SampleId} · {scan.NameMetadata.Condition}"
                : "文件名没有提供加载方向，请在下方手动选择。",
            TextWrapping = TextWrapping.Wrap,
            Opacity = 0.72,
        });
        foreach (var control in new UIElement[]
        {
            startStep, endStep, frameOptions, manualFrames, direction, loadSet, pileType,
            pileDisplay, concrete, steel, soil, reinforcement, rebar, material, diameter, prefracture,
        })
        {
            fields.Children.Add(control);
        }

        var validationMessage = new TextBlock
        {
            TextWrapping = TextWrapping.Wrap,
            Visibility = Visibility.Collapsed,
        };
        fields.Children.Add(validationMessage);
        const string missingFrames = "手动帧模式必须填写帧序号表达式。";
        const string invalidFrameIndex = "断裂前帧序号应为 -1（自动）或非负整数。";
        const string missingMode = "请选择提取帧方式。";
        string SelectedMode() => frameMode.SelectedIndex < 0 ? string.Empty : OdbFrameModes.Codes[frameMode.SelectedIndex];
        void UpdateFrameOptions()
        {
            var manual = SelectedMode() == "manual";
            prefracture.Visibility = SelectedMode() == "last" ? Visibility.Collapsed : Visibility.Visible;
            manualFrames.Visibility = manual ? Visibility.Visible : Visibility.Collapsed;
            if ((!manual && validationMessage.Text == missingFrames)
                || (SelectedMode() == "last" && validationMessage.Text == invalidFrameIndex)
                || (frameMode.SelectedIndex >= 0 && validationMessage.Text == missingMode))
                validationMessage.Visibility = Visibility.Collapsed;
        }
        frameMode.SelectionChanged += (_, _) => UpdateFrameOptions();
        UpdateFrameOptions();
        var pendingForm = pendingEdit is null ? null : new ContentControl
            { Content = fields, HorizontalContentAlignment = HorizontalAlignment.Stretch };
        var dialog = new ContentDialog
        {
            XamlRoot = XamlRoot,
            Title = $"提取参数 · {row.Name}",
            Content = new ScrollViewer
            {
                MaxHeight = 620,
                VerticalScrollBarVisibility = ScrollBarVisibility.Auto,
                Content = pendingForm is null ? fields : pendingForm,
            },
            PrimaryButtonText = "保存参数",
            CloseButtonText = "取消",
            DefaultButton = ContentDialogButton.Primary,
        };
        dialog.PrimaryButtonClick += (_, args) =>
        {
            var diameterMm = diameter.ParseEditingValue(diameter.EditingText);
            var frameIndex = prefracture.ParseEditingValue(prefracture.EditingText);
            var mode = SelectedMode();
            if (mode == "last" && (frameIndex is null || frameIndex != Math.Truncate(frameIndex.Value)))
                frameIndex = current.PrefractureSequenceIndex;
            var error = mode switch
            {
                "" => missingMode,
                "manual" when string.IsNullOrWhiteSpace(manualFrames.Text) => missingFrames,
                _ when diameterMm is null => "请填写 1–100 mm 的纵筋直径。",
                _ when frameIndex is null || frameIndex != Math.Truncate(frameIndex.Value) => invalidFrameIndex,
                _ => string.Empty,
            };
            validationMessage.Text = error;
            validationMessage.Visibility = error.Length > 0 ? Visibility.Visible : Visibility.Collapsed;
            args.Cancel = error.Length > 0;
            if (!args.Cancel)
            {
                current.RebarDiameterMm = diameterMm!.Value;
                current.PrefractureSequenceIndex = (int)frameIndex!.Value;
            }
        };
        var inputControls = new Dictionary<string, Control>
        {
            ["起始分析步"] = startStep, ["结束分析步"] = endStep, ["帧方式"] = frameMode,
            ["手动帧序号"] = manualFrames, ["加载方向"] = direction, ["加载节点集"] = loadSet,
            ["桩体类型"] = pileType, ["桩体集合"] = pileDisplay, ["混凝土集合"] = concrete,
            ["钢构件集合"] = steel, ["土体集合"] = soil, ["配筋"] = reinforcement,
            ["纵筋集合"] = rebar, ["纵筋材料"] = material, ["纵筋直径"] = diameter, ["断裂前帧"] = prefracture,
        };
        var response = pendingEdit is null
            ? await ShowRecoverableDialogAsync(dialog, fields, "提取参数", PathKey(row.Path),
                new { current, scan.Steps, scan.AssemblyNodeSets, scan.AssemblyElementSets }, inputControls)
            : await ShowPendingDialogAsync(dialog, pendingEdit, pendingForm);
        if (response != ContentDialogResult.Primary)
        {
            return null;
        }

        current.StartStep = SelectedText(startStep);
        current.EndStep = SelectedText(endStep);
        current.FrameMode = SelectedMode();
        current.ManualSequenceExpression = manualFrames.Text.Trim();
        current.LoadDirection = SelectedText(direction);
        current.LoadSet = SelectedText(loadSet);
        current.PileType = SelectedText(pileType);
        current.PileDisplaySet = SelectedText(pileDisplay);
        current.PileConcreteSet = SelectedText(concrete);
        current.PileSteelSet = SelectedText(steel);
        current.SoilSet = SelectedText(soil);
        current.RebarSet = SelectedText(rebar);
        current.ReinforcementMode = SelectedText(reinforcement) == "有纵筋" ? "required" : "none";
        current.LongitudinalMaterial = material.Text.Trim();
        return current;
    }

    private static ComboBox Choice(IEnumerable<string> values, string selected, string header)
    {
        var items = values.Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        var combo = new ComboBox
        {
            Header = header,
            ItemsSource = items,
            PlaceholderText = "请选择（未自动识别）",
            HorizontalAlignment = HorizontalAlignment.Stretch,
        };
        var index = Array.FindIndex(items, value => string.Equals(value, selected, StringComparison.OrdinalIgnoreCase));
        combo.SelectedIndex = index;
        return combo;
    }

    private static string SelectedText(ComboBox combo) => (combo.IsEditable ? combo.Text : combo.SelectedItem?.ToString())?.Trim() ?? string.Empty;

    private void OnShowExecutionClicked(object sender, RoutedEventArgs e)
    {
        // Scroll only on request. Background updates must not pull the user away from settings.
        var showQueue = GroupQueuePanel.Visibility == Visibility.Visible
            && !_postprocessBusy && !_compatibilityBusy && !_upgradeBusy
            && (_queueUnconfirmed || _groupQueue?.IsTerminal == true);
        var target = showQueue ? GroupQueuePanel : ExecutionPanel;
        target.StartBringIntoView(new BringIntoViewOptions { AnimationDesired = false, VerticalAlignmentRatio = 0 });
    }

    private async void OnRunPostprocessClicked(object sender, RoutedEventArgs e)
    {
        await RunPostprocessAsync();
    }

    private async Task RunPostprocessAsync()
    {
        if (!RunPostprocessButton.IsEnabled)
        {
            return;
        }
        var submission = BuildScopedQueueRequest();
        if (submission is not null && SaveWorkspace()) await SubmitGroupQueueAsync(submission);
    }

    private void UpdateRunScopeChoices()
    {
        var previous = RunScopeComboBox.SelectedItem as OdbRunScope;
        var choices = new List<OdbRunScope> { new(OdbRunScopeKind.Selection), new(OdbRunScopeKind.SingleModel) };
        choices.AddRange(KnownGroupNames().Select(name => new OdbRunScope(OdbRunScopeKind.NamedGroup, name)));
        var sameRoot = string.Equals(_scopeCatalogRoot, _lastDiscoveryRoot, StringComparison.OrdinalIgnoreCase);
        if (sameRoot && _runScopeChoices is not null && _runScopeChoices.SequenceEqual(choices)) return;
        var selectedIndex = -1;
        if (_runScopeChoices is null) selectedIndex = 0;
        else if (previous is not null && (sameRoot || previous.Kind != OdbRunScopeKind.NamedGroup))
            selectedIndex = choices.FindIndex(item => item.Kind == previous.Kind
                && string.Equals(item.GroupName, previous.GroupName, StringComparison.OrdinalIgnoreCase));
        _updatingRunScopes = true;
        try
        {
            _runScopeChoices = choices;
            RunScopeComboBox.ItemsSource = choices;
            // A deleted group or a new workspace must not silently widen the request.
            RunScopeComboBox.SelectedIndex = selectedIndex;
            _scopeCatalogRoot = _lastDiscoveryRoot;
        }
        finally { _updatingRunScopes = false; }
    }

    private void OnRunScopeChanged(object sender, SelectionChangedEventArgs args)
    {
        if (!_updatingRunScopes && RunPostprocessButton is not null) RefreshInteractionState();
    }

    private IEnumerable<OdbFileRow> WorkspaceRowsForRun() =>
        _groupCreationOrder is null ? _odbItems : OdbComparisonGroups.InFileNameOrder(_odbItems);

    private OdbScopedRunPlan ResolveRunScope(IEnumerable<OdbFileRow> selectedRows) => OdbScopedRunPlan.Resolve(
        RunScopeComboBox.SelectedItem as OdbRunScope, selectedRows, _odbItems, RootTextBox.Text, _lastDiscoveryRoot,
        _groupQueue is { IsTerminal: false } queue ? queue.Root : null, _groupQueue?.Groups,
        _lastDiscoveryRoot is null || !_unreadableWorkspaces.Contains(PathKey(_lastDiscoveryRoot)), _groupExecutionOrder,
        _groupCreationOrder);

    private OdbPostprocessRunCreateRequest? BuildScopedQueueRequest()
    {
        var plan = ResolveRunScope(SelectedOdbRows());
        if (plan.CanRun) return BuildQueueRequest(plan.Rows, plan.Groups);
        ShowWarning(plan.Summary, "请核对运行范围");
        return null;
    }

    private OdbPostprocessRunCreateRequest? BuildQueueRequest(OdbFileRow[] rows, IReadOnlyList<OdbExecutionGroup> selectedGroups)
    {
        if (CurrentSourceRoot is not { } root) return null;
        var blocker = rows.Length == 0 ? "请选择要运行的模型。" : OdbScopedRunPlan.FirstBlocker(rows);
        if (blocker is not null)
        {
            ShowWarning(blocker, "处理计划不完整");
            return null;
        }
        if (HasStaticImages && WhiteBackgroundCheckBox.IsChecked is not true
            && TransparentBackgroundCheckBox.IsChecked is not true)
        {
            ShowWarning("白底 PNG 与透明底 PNG 至少启用一项。", "输出设置无效");
            return null;
        }

        if (HasAnimations && DurationMode && (!double.IsFinite(AnimationDurationNumberBox.Value) || AnimationDurationNumberBox.Value < 0.01))
        {
            ShowWarning("请填写至少 0.01 秒的 GIF 单轮时长。", "输出设置无效");
            return null;
        }
        if (HasAnimations && !DurationMode && (!double.IsFinite(AnimationFpsNumberBox.Value)
            || AnimationFpsNumberBox.Value != Math.Round(AnimationFpsNumberBox.Value)))
        {
            ShowWarning("请填写 1 至 60 之间的整数帧率。", "输出设置无效");
            return null;
        }
        OdbPostprocessOutputOptions options;
        try { options = CaptureOutputOptions(); }
        catch (InvalidDataException error)
        {
            ShowWarning(error.Message, "输出设置无效");
            return null;
        }
        return OdbScopedRunPlan.BuildRequest(root, rows, selectedGroups, options,
            ForceRescanCheckBox.IsChecked is true, _groupMemberOrder, _legendOverridesByGroup);
    }

    private async void OnCancelPostprocessClicked(object sender, RoutedEventArgs e)
    {
        if (_groupQueue is { IsActive: true } queue && !_postprocessBusy)
        {
            await ChangeGroupQueueAsync(queue, PostprocessGroupQueueAction.CancelCurrent, groupId: queue.CurrentGroupId);
            return;
        }
        if (_postprocessCancelInFlight || !_postprocessTracking.RequestCancel())
        {
            return;
        }
        var operationId = _activePostprocessOperationId!;
        var wasRecovering = _postprocessTracking.NeedsRecovery && _postprocessMonitoringSource is null;
        _postprocessCancelInFlight = true;
        ClearLiveParallelism();
        CancelPostprocessButton.IsEnabled = false;
        PostprocessPhaseText.Text = "正在停止 Abaqus 子进程，请稍候…";
        try
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(15));
            var snapshot = await App.Current.ControlPlane.CancelOdbPostprocessOperationAsync(
                operationId, timeout.Token);
            if (_activePostprocessOperationId != operationId) return;
            ApplyPostprocessSnapshot(snapshot);
            if (wasRecovering && snapshot.IsTerminal)
            {
                CompletePostprocessOperation(snapshot);
                ReleasePostprocessMonitoring();
            }
        }
        catch (Exception exception)
        {
            if (_activePostprocessOperationId != operationId) return;
            HandlePostprocessInterruption(exception, "停止请求状态待确认");
            _postprocessMonitoringSource?.Cancel();
        }
        finally
        {
            _postprocessCancelInFlight = false;
            if (_postprocessMonitoringSource is null) ReleasePostprocessMonitoring();
            else RefreshInteractionState();
        }
    }

    // The poll loop resumes on the UI thread. Apply each delta before advancing its cursor
    // so a terminal response cannot overtake an earlier update posted to the dispatcher.
    private sealed class PostprocessProgressSink(Action<OdbPostprocessOperationSnapshot> apply)
        : IProgress<OdbPostprocessOperationSnapshot>
    {
        public void Report(OdbPostprocessOperationSnapshot value) => apply(value);
    }

    private void ApplyPostprocessProgressSnapshot(OdbPostprocessOperationSnapshot snapshot)
    {
        // Progress callbacks can arrive after an older request has already finished.
        if (_postprocessTracking.MatchesProgress(snapshot)) ApplyPostprocessSnapshot(snapshot);
    }

    private void ApplyPostprocessSnapshot(OdbPostprocessOperationSnapshot snapshot) => ApplyPostprocessSnapshot(snapshot, false);

    private void ApplyPostprocessSnapshot(OdbPostprocessOperationSnapshot snapshot, bool recovered)
    {
        if (!_postprocessBusy && !_postprocessTracking.Active) return;
        if (_activePostprocessOperationId is not null
            && !string.Equals(_activePostprocessOperationId, snapshot.OperationId, StringComparison.Ordinal))
        {
            return;
        }
        if (snapshot.Version < _lastPostprocessVersion)
        {
            return;
        }
        _postprocessTracking.Observe(snapshot, recovered);
        if (snapshot.Kind == "odb.postprocess.scan" && ForceRescanCheckBox.IsChecked is true)
            ForceRescanCheckBox.IsChecked = false;
        _activePostprocessOperationId ??= snapshot.OperationId;
        _activePostprocessKind ??= snapshot.Kind;
        _lastPostprocessVersion = snapshot.Version;
        if (!_postprocessCancelInFlight) ShowLiveParallelism(snapshot);
        PostprocessProgressRow.Visibility = Visibility.Visible;
        PostprocessProgress.IsIndeterminate = false;
        PostprocessProgress.Value = Math.Clamp(snapshot.Progress.Percent, 0, 100);
        PostprocessPercentText.Text = $"{snapshot.Progress.Percent}%";
        PostprocessPhaseText.Text = string.IsNullOrWhiteSpace(snapshot.Progress.Phase)
            ? PostprocessStatusDisplay(snapshot.Status)
            : snapshot.Progress.Phase;
        var logCount = snapshot.LogOffset + snapshot.Logs.Count;
        if (logCount != _receivedLogCount)
        {
            var replace = snapshot.LogOffset != 0 || logCount < _receivedLogCount;
            var lines = snapshot.DisplayLogLines(replace ? 0 : _receivedLogCount);
            var text = string.Join(Environment.NewLine, lines);
            if (text.Length > 0) text += Environment.NewLine;
            SetPostprocessLog(replace ? text : _postprocessLog.LatestText + text);
            _receivedLogCount = logCount;
        }
        if (snapshot.Kind == "odb.postprocess.scan" && _scanProgress is { } scan)
        {
            scan.Apply(snapshot.ScanChanges);
            if (snapshot.Status == "running")
                PostprocessPhaseText.Text = scan.DisplayPhase(PostprocessPhaseText.Text, snapshot.Progress.ScanDetail);
        }
        ReportPageStatus($"ODB 后处理 · {snapshot.Progress.Percent}% · {PostprocessStatusDisplay(snapshot.Status)}");
        RefreshInteractionState();
    }

    private void CompletePostprocessOperation(OdbPostprocessOperationSnapshot snapshot)
    {
        if (_activePostprocessOperationId != snapshot.OperationId) return;
        _resultLocations.Complete(snapshot);
        if (snapshot.Status == "succeeded" && snapshot.Result is { } result)
        {
            if (snapshot.Kind == "odb.postprocess.scan")
            {
                var missing = _scanProgress!.FinishSuccess(result.Items);
                PostprocessPhaseText.Text = $"结构读取完成 · {result.Count} 个 ODB · 缓存命中 {result.CacheHits}";
                var quick = result.Items.Count(item => item.StructureCatalog.ParametersOnly);
                if (quick > 0) PostprocessPhaseText.Text += $" · {quick} 个快速读取，浏览时补全目录";
                var issues = result.Items.Count(item => !string.IsNullOrWhiteSpace(item.Error));
                App.Current.MainWindow.ShowFeedback("ODB 结构读取完成", PostprocessPhaseText.Text
                    + (issues + missing > 0 ? $" · {issues} 项错误 · {missing} 项未返回" : ""),
                    issues + missing > 0 ? InfoBarSeverity.Warning : InfoBarSeverity.Success);
            }
            else if (!OdbPostprocessResultLocations.HasPublishedOutputs(result))
            {
                MarkPostprocessRowsIncomplete("未发布结果", "回执缺少已发布的结果目录。");
                PostprocessPhaseText.Text = "后处理结束 · 未收到完整的结果目录";
                ShowWarning("请查看运行日志核对输出。", "没有可打开的已发布结果");
            }
            else
            {
                foreach (var pathKey in _activePathKeys)
                {
                    if (_odbByPath.TryGetValue(pathKey, out var row))
                    {
                        row.MarkProcessing(snapshot.Kind == "odb.postprocess.region" ? "对象提取完成" : "已完成",
                            $"本批次共生成 {result.OutputCount} 个结果目录");
                    }
                }
                PostprocessPhaseText.Text = $"后处理完成 · {result.OutputCount} 个结果";
                AppendPostprocessLog($"结果根目录：{string.Join("；", result.ResultRoots)}", snapshot.UpdatedAt);
                ShowSuccess(PostprocessPhaseText.Text, "ODB 后处理完成");
            }
        }
        else if (snapshot.Status == "cancelled")
        {
            MarkPostprocessRowsIncomplete("已取消", "操作已取消，已完成的缓存与结果会保留。 ");
            PostprocessPhaseText.Text = _scanProgress is { } scan
                ? $"已取消 · 保留 {scan.Completed} / {scan.Count} 份结构"
                : "ODB 后处理操作已取消";
            App.Current.MainWindow.ShowFeedback(PostprocessPhaseText.Text, "已完成的缓存与结果已保留。", InfoBarSeverity.Informational);
        }
        else if (snapshot.Status == "failed")
        {
            var message = snapshot.Error?.Message ?? "控制面未返回详细原因。";
            MarkPostprocessRowsIncomplete("处理失败", message);
            if (_scanProgress is { } scan)
                PostprocessPhaseText.Text = $"结构读取失败 · 保留 {scan.Completed} / {scan.Count} 份结构";
            ShowError(message, snapshot.Kind == "odb.postprocess.scan" ? "ODB 结构读取失败" : "ODB 后处理失败");
        }
        RefreshInteractionState();
    }

    private void MarkPostprocessRowsIncomplete(string status, string message)
    {
        if (_scanProgress is { } scan)
        {
            scan.FinishIncomplete(status, message);
            return;
        }
        foreach (var pathKey in _activePathKeys)
        {
            if (_odbByPath.TryGetValue(pathKey, out var row))
            {
                row.MarkPostprocessIncomplete(status, message);
            }
        }
    }

    private void AppendPostprocessLog(string message, DateTimeOffset? occurredAt = null)
    {
        if (string.IsNullOrWhiteSpace(message))
        {
            return;
        }
        var timestamp = (occurredAt ?? DateTimeOffset.Now).ToLocalTime().ToString("HH:mm:ss");
        SetPostprocessLog(_postprocessLog.LatestText + $"[{timestamp}] {message.Trim()}{Environment.NewLine}");
    }

    private int ParallelWorkerCount() => Math.Clamp(
        double.IsFinite(ParallelWorkersNumberBox.Value) ? (int)Math.Round(ParallelWorkersNumberBox.Value) : 1,
        1, (int)ParallelWorkersNumberBox.Maximum);

    private static string SelectedTag(ComboBox comboBox, string fallback) =>
        (comboBox.SelectedItem as ComboBoxItem)?.Tag?.ToString() ?? fallback;

    private bool TryReadGroupInput(out string[] names)
    {
        try { names = OdbComparisonGroups.ParseNames(GroupNameTextBox.Text); return true; }
        catch (ArgumentException error)
        {
            names = [];
            ShowGroupInputError(error.Message);
            return false;
        }
    }

    private void ShowGroupInputError(string message)
    {
        GroupNameTextBox.Description = message;
        GroupNameTextBox.Focus(FocusState.Programmatic);
    }

    private void OnGroupNameTextChanged(object sender, TextChangedEventArgs args) =>
        ((TextBox)sender).Description = null;

    private bool DurationMode => AnimationTimingModeComboBox.SelectedIndex == 1;

    private void OnAnimationTimingModeChanged(object sender, SelectionChangedEventArgs e)
    {
        if (AnimationFpsNumberBox is null || AnimationDurationNumberBox is null) return;
        AnimationFpsNumberBox.Visibility = DurationMode ? Visibility.Collapsed : Visibility.Visible;
        AnimationDurationNumberBox.Visibility = DurationMode ? Visibility.Visible : Visibility.Collapsed;
    }

    private void OnImageUnitChanged(object sender, SelectionChangedEventArgs e)
    {
        if (ImageWidthNumberBox is null || ImageHeightNumberBox is null
            || ImageUnitComboBox.SelectedItem is not ComboBoxItem { Tag: string unit } || unit == _imageUnit) return;
        var width = OdbPostprocessOutputOptions.ConvertImageDimension(EditingDimension(ImageWidthNumberBox), unit);
        var height = OdbPostprocessOutputOptions.ConvertImageDimension(EditingDimension(ImageHeightNumberBox), unit);
        ApplyImageDimensions(unit, width, height);
    }

    private static double EditingDimension(Controls.WorkbenchNumberBox input) =>
        input.ParseEditingValue(CaptureNumberText(input)) ?? double.NaN;

    private int ImageDimensionForSave(Controls.WorkbenchNumberBox input)
    {
        var value = EditingDimension(input);
        if (!double.IsFinite(value))
            throw new InvalidDataException($"请填写 {input.Minimum:0} 至 {input.Maximum:0} {_imageUnit} 的图像宽度和高度。");
        return (int)Math.Round(value);
    }

    private void ApplyImageDimensions(string unit, double width, double height)
    {
        _imageUnit = unit;
        var (minimum, maximum) = OdbPostprocessOutputOptions.ImageLimits(unit);
        void SetDimension(Controls.WorkbenchNumberBox input, double value)
        {
            // Move the outer bound first so the intermediate range remains valid.
            if (maximum > input.Maximum) input.Maximum = maximum;
            input.Minimum = minimum;
            input.Maximum = maximum;
            input.Value = value;
            // Assigning the same committed number leaves any pending edit in the native textbox.
            if (double.IsFinite(value) && EditingDimension(input) != value)
                input.RestoreEditingText(input.NumberFormatter.FormatDouble(value));
        }
        SetDimension(ImageWidthNumberBox, width);
        SetDimension(ImageHeightNumberBox, height);
    }

    private static string PostprocessStatusDisplay(string status) => status switch
    {
        "queued" => "排队中",
        "starting" => "正在启动 Abaqus",
        "running" => "正在运行",
        "cancelling" => "正在停止",
        "succeeded" => "已完成",
        "cancelled" => "已取消",
        "failed" => "失败",
        _ => status,
    };

    private async Task StartCompatibilityCheckAsync()
    {
        if (GroupQueueBlocksOtherOperations || _discoveryBusy || _compatibilityBusy || _postprocessBusy || UpgradeBlocksEditing)
        {
            return;
        }

        var selectedRows = SelectedOdbRows();
        if (selectedRows.Length == 0)
        {
            ShowError("请至少选择一个要检查的 ODB。", "无法开始兼容性检查");
            return;
        }

        if (CurrentSourceRoot is not { } root)
        {
            ShowError("请先发现 ODB 或还原路径。", "无法开始兼容性检查");
            return;
        }

        _activeOperationId = null;
        _activeAttemptId = null;
        _lastOperationVersion = -1;
        _cancelRequested = false;
        _activePathKeys.Clear();
        foreach (var row in selectedRows)
        {
            _activePathKeys.Add(PathKey(row.Path));
            row.MarkPending();
        }

        CompatibilityProgress.IsIndeterminate = true;
        CompatibilityProgress.Minimum = 0;
        CompatibilityProgress.Maximum = Math.Max(1, selectedRows.Length);
        CompatibilityProgress.Value = 0;
        CompatibilityProgressText.Text = $"0 / {selectedRows.Length}";
        CompatibilityStatusText.Text = "正在创建兼容性检查…";
        SetCompatibilityBusy(true);
        ReportPageStatus(
            $"正在创建兼容性检查 · {selectedRows.Length} 个 ODB");

        var paths = selectedRows.Select(row => row.Path).ToArray();
        var forceRescan = ForceRescanCheckBox.IsChecked is true;
        var inputKey = OdbPostprocessDraftRecovery.Fingerprint(new { root, paths, forceRescan });
        var requestId = _compatibilityInputKey == inputKey && Guid.TryParse(_compatibilityRequestId, out var previous)
            ? previous : Guid.NewGuid();
        _compatibilityRequestId = requestId.ToString("D");
        _compatibilityInputKey = inputKey;
        try
        {
            var initial = await App.Current.ControlPlane.StartOdbCompatibilityCheckAsync(root, paths, forceRescan, requestId);
            await ObserveCompatibilityAsync(initial);
        }
        catch (ControlPlaneException error) when (_activeOperationId is null
            && error.StatusCode is >= 400 and < 500 and not 408)
        {
            _compatibilityRequestId = null;
            _compatibilityInputKey = null;
            CompatibilityStatusText.Text = "兼容性检查请求未受理";
            MarkUnfinishedRows("请求未受理", error.Message);
            ShowError(error.ToDisplayMessage(), "兼容性检查请求未受理");
        }
        catch (Exception error)
        {
            CompatibilityUnconfirmed(error);
        }
        finally
        {
            ReleaseCompatibilityMonitoring();
        }
    }

    private async void OnCancelCompatibilityClicked(object sender, RoutedEventArgs e)
    {
        var operationId = _activeOperationId;
        if (!_compatibilityBusy || string.IsNullOrWhiteSpace(operationId) || _cancelRequested)
        {
            return;
        }

        _cancelRequested = true;
        CompatibilityStatusText.Text = "正在请求取消，请稍候…";
        ReportPageStatus("正在取消兼容性检查…");
        RefreshInteractionState();
        try
        {
            var snapshot = await App.Current.ControlPlane.CancelOperationAsync(operationId);
            if (_activeOperationId == operationId) ApplyOperationSnapshot(snapshot);
        }
        catch (Exception exception)
        {
            if (_activeOperationId != operationId) return;
            _cancelRequested = false;
            ShowWarning(exception.Message, "取消请求尚未确认");
            RefreshInteractionState();
        }
    }

    private void ApplyOperationSnapshot(OdbCompatibilityOperationSnapshot snapshot)
    {
        if (_compatibilityNeedsLookup || _compatibilityRequestId is null || snapshot.Request?.ClientRequestId != _compatibilityRequestId
            || !_compatibilityBusy || _activeOperationId != snapshot.OperationId)
        {
            return;
        }

        if (snapshot.Version < _lastOperationVersion)
        {
            return;
        }

        if (!string.IsNullOrWhiteSpace(_activeAttemptId)
            && !string.IsNullOrWhiteSpace(snapshot.AttemptId)
            && !string.Equals(_activeAttemptId, snapshot.AttemptId, StringComparison.Ordinal))
        {
            return;
        }

        if (string.IsNullOrWhiteSpace(_activeAttemptId)
            && !string.IsNullOrWhiteSpace(snapshot.AttemptId))
        {
            _activeAttemptId = snapshot.AttemptId;
        }

        _lastOperationVersion = snapshot.Version;
        foreach (var result in snapshot.Results)
        {
            if (FindRow(result.Path) is { } row)
            {
                row.ApplyCompatibilityResult(result);
            }
        }

        if (!snapshot.IsTerminal
            && !string.IsNullOrWhiteSpace(snapshot.Progress.CurrentItem)
            && FindRow(snapshot.Progress.CurrentItem) is { } currentRow
            && currentRow.CompatibilityStatus is "pending" or "running")
        {
            currentRow.MarkRunning();
        }

        var maximum = Math.Max(1, snapshot.Progress.Total);
        CompatibilityProgress.IsIndeterminate = snapshot.Progress.Total == 0 && !snapshot.IsTerminal;
        CompatibilityProgress.Maximum = maximum;
        CompatibilityProgress.Value = Math.Clamp(snapshot.Progress.Completed, 0, maximum);
        CompatibilityProgressText.Text = $"{snapshot.Progress.Completed} / {snapshot.Progress.Total}";

        var currentItem = string.IsNullOrWhiteSpace(snapshot.Progress.CurrentItem)
            ? string.Empty
            : $" · {Path.GetFileName(snapshot.Progress.CurrentItem)}";
        CompatibilityStatusText.Text =
            $"{OperationStatusDisplay(snapshot.Status)}{currentItem} · {FormatOperationId(snapshot.OperationId)}";
        ReportPageStatus(
            $"兼容性检查 · {snapshot.Progress.Completed} / {snapshot.Progress.Total} · {OperationStatusDisplay(snapshot.Status)}");
        RefreshInteractionState();
    }

    private void CompleteCompatibilityOperation(OdbCompatibilityOperationSnapshot snapshot)
    {
        switch (snapshot.Status)
        {
            case "succeeded":
                MarkUnfinishedRows("无结果", "控制面未返回此 ODB 的兼容性结果。");
                CompatibilityStatusText.Text =
                    $"兼容性检查完成 · {snapshot.Results.Count} 个结果 · {FormatOperationId(snapshot.OperationId)}";
                var needsReview = snapshot.Results.Count(result => result.Status != "valid");
                App.Current.MainWindow.ShowFeedback("兼容性检查完成",
                    $"已返回 {snapshot.Results.Count} / {snapshot.Progress.Total} 项，{needsReview} 项需核对。",
                    needsReview > 0 || snapshot.Results.Count != snapshot.Progress.Total
                        ? InfoBarSeverity.Warning : InfoBarSeverity.Success);
                break;
            case "cancelled":
                MarkUnfinishedRows("未完成", "兼容性检查已取消。");
                CompatibilityStatusText.Text = $"兼容性检查已取消 · {FormatOperationId(snapshot.OperationId)}";
                ShowWarning("已保留取消前返回的兼容性结果。", "兼容性检查已取消");
                ReportPageStatus("兼容性检查已取消");
                break;
            case "failed" when snapshot.Error?.Code == "COMPATIBILITY_CHECK_INTERRUPTED":
                MarkUnfinishedRows("未确认", snapshot.Error.Message);
                CompatibilityStatusText.Text = $"原后台已退出 · 执行结果未确认 · {FormatOperationId(snapshot.OperationId)}";
                ShowWarning(snapshot.Error.Message, "可重新检查所选文件");
                break;
            case "failed":
                var errorMessage = FormatOperationError(snapshot.Error);
                MarkUnfinishedRows("检查失败", errorMessage);
                CompatibilityStatusText.Text = $"兼容性检查失败 · {FormatOperationId(snapshot.OperationId)}";
                ShowError(errorMessage, "兼容性检查失败");
                break;
        }
    }

    private OdbFileRow? FindRow(string path)
    {
        if (_odbByPath.TryGetValue(PathKey(path), out var row))
        {
            return row;
        }

        // A late response for another directory must not find a same-named model here.
        if (Path.IsPathFullyQualified(path)) return null;
        if (DisplayedRoot is { } root)
        {
            var rootedPath = Path.Combine(root, path);
            if (_odbByPath.TryGetValue(PathKey(rootedPath), out row))
            {
                return row;
            }
        }

        var fileName = Path.GetFileName(path);
        if (fileName != path) return null;
        var matchingRows = _odbItems
            .Where(candidate => string.Equals(candidate.Name, fileName, StringComparison.OrdinalIgnoreCase))
            .Take(2)
            .ToArray();
        if (matchingRows.Length == 1)
        {
            return matchingRows[0];
        }

        return null;
    }

    private void MarkUnfinishedRows(string statusDisplay, string message)
    {
        foreach (var pathKey in _activePathKeys)
        {
            if (_odbByPath.TryGetValue(pathKey, out var row)
                && row.CompatibilityStatus is "pending" or "running")
            {
                row.MarkIncomplete(statusDisplay, message);
            }
        }
    }

    private void SetDiscoveryBusy(bool busy)
    {
        _discoveryBusy = busy;
        DiscoveryProgress.IsActive = busy;
        DiscoveryProgress.Visibility = busy ? Visibility.Visible : Visibility.Collapsed;
        RefreshInteractionState();
    }

    private void SetCompatibilityBusy(bool busy)
    {
        _compatibilityBusy = busy;
        RefreshInteractionState();
    }

    private void SetPostprocessBusy(bool busy)
    {
        _postprocessBusy = busy;
        RefreshInteractionState();
    }

    private void RefreshInteractionState()
    {
        if (_queueUnconfirmed || _groupQueueCommandBusy) ClearLiveParallelism();
        var canEditRoot = !_discoveryBusy && !_updatingSelection && !_compatibilityBusy && !_postprocessBusy && !UpgradeBlocksEditing && !DraftPending && !_draftActionBusy && !_groupQueueCommandBusy;
        var pending = HasPendingRoot;
        var idle = canEditRoot && !pending;
        var partial = _recoveredRowsRoot is not null && !pending;
        DiscoverButtonText.Text = _discoveryBusy ? "正在发现" : partial ? "恢复完整列表" : "发现 ODB";
        var canStartOtherOperation = idle && !GroupQueueBlocksOtherOperations;
        RefreshDraftActions();
        var hasItems = _odbItems.Count > 0;
        var visibleCount = VisibleOdbRows().Count;
        var selectedVisible = OdbList.SelectedItems.Count;
        var selectedRows = SelectedOdbRows();
        var selectedCount = selectedRows.Length;

        BrowseButton.IsEnabled = canEditRoot && !GroupQueueBlocksOtherOperations;
        var showPendingRoot = pending && !_discoveryBusy;
        PendingRootPanel.Visibility = showPendingRoot ? Visibility.Visible : Visibility.Collapsed;
        OutputChoicePanel.Visibility = showPendingRoot ? Visibility.Collapsed : Visibility.Visible;
        if (pending) PendingRootText.Text = $"尚未切换，当前列表来自 {DisplayedRoot}";
        RestoreRootButton.IsEnabled = BrowseButton.IsEnabled;
        GroupOrderButton.IsEnabled = idle && _odbItems.Any(row => row.ComparisonGroups.Count > 0);
        CreateGroupsButton.IsEnabled = idle && _lastDiscoveryRoot is not null
            && !_unreadableWorkspaces.Contains(PathKey(_lastDiscoveryRoot));
        ImportLegacyButton.Visibility = _legacyWorkspace is not null && _lastDiscoveryRoot is not null ? Visibility.Visible : Visibility.Collapsed;
        ImportLegacyButton.IsEnabled = canStartOtherOperation && CreateGroupsButton.IsEnabled;
        GroupExecutionOrderButton.IsEnabled = CreateGroupsButton.IsEnabled
            && _runScopeChoices?.Where(scope => scope.Kind == OdbRunScopeKind.NamedGroup).Skip(1).Any() == true;
        ManageGroupsButton.IsEnabled = CreateGroupsButton.IsEnabled
            && (GroupOrderButton.IsEnabled || _groupMemberOrder.Count != 0 || _legendOverridesByGroup.Count != 0);
        DiscoverButton.IsEnabled = BrowseButton.IsEnabled;
        RootTextBox.IsEnabled = BrowseButton.IsEnabled;
        RecursiveCheckBox.IsEnabled = BrowseButton.IsEnabled;
        OdbList.IsEnabled = idle;
        ModelFilterTextBox.IsEnabled = !pending && !_discoveryBusy && !_updatingSelection && !_draftActionBusy;
        SelectAllButton.IsEnabled = idle && selectedVisible < visibleCount;
        SelectNoneButton.IsEnabled = idle && selectedVisible > 0;
        InvertSelectionButton.IsEnabled = idle && visibleCount > 0;
        ForceRescanCheckBox.IsEnabled = idle && hasItems;
        CompatibilityCheckButton.IsEnabled = _compatibilityNeedsLookup || (canStartOtherOperation && selectedCount > 0);
        CompatibilityCheckButton.Content = _compatibilityNeedsLookup ? "查询原检查" : "检查兼容性";
        UpgradeButton.IsEnabled = canStartOtherOperation && selectedCount > 0
            && selectedRows.All(row => row.CompatibilityStatus == "upgrade_required");
        RecoverUpgradeButton.IsEnabled = !GroupQueueBlocksOtherOperations && !_updatingSelection && !_discoveryBusy && !_compatibilityBusy && !_postprocessBusy && !_upgradeBusy;
        UpgradeButton.Visibility = UpgradeBlocksEditing ? Visibility.Collapsed : Visibility.Visible;
        CancelUpgradeButton.Visibility = UpgradeBlocksEditing ? Visibility.Visible : Visibility.Collapsed;
        CancelUpgradeButton.IsEnabled = !string.IsNullOrWhiteSpace(_upgradeOperationId)
            && !_upgradeCancelRequested;
        AnalyzeButton.IsEnabled = canStartOtherOperation && selectedCount > 0;
        var retryCount = selectedRows.Count(row => row.NeedsStructureRetry);
        RetryStructureButton.Visibility = canStartOtherOperation && retryCount > 0 ? Visibility.Visible : Visibility.Collapsed;
        if (retryCount > 0) RetryStructureButton.Content = $"继续读取未完成项（{retryCount}）";
        StructureBrowserButton.IsEnabled = canStartOtherOperation && selectedRows.Length == 1
            && selectedRows[0].ScanDetails is { Error.Length: 0 };
        StructureBrowserButton.Content = selectedRows.Length == 1 && selectedRows[0].ScanDetails?.StructureCatalog.ParametersOnly == true
            ? "补全结构并浏览可用输出…" : "浏览实例、集合与可用输出…";
        ApplyGroupButton.IsEnabled = CreateGroupsButton.IsEnabled && selectedVisible > 0;
        LegendButton.IsEnabled = CreateGroupsButton.IsEnabled
            && (selectedCount > 0 || _groupMemberOrder.Count != 0 || _legendOverridesByGroup.Count != 0);
        ConfigureButton.Content = selectedCount > 1 ? "对照提取参数…" : "编辑提取参数";
        ConfigureButton.IsEnabled = CreateGroupsButton.IsEnabled && selectedRows.Length > 0
            && selectedRows.All(row => row.ScanDetails is { Error.Length: 0 } && row.PostprocessJob is not null);
        var runScope = partial
            ? new OdbScopedRunPlan([], [], "当前只显示本次操作的文件。请点“恢复完整列表”载入分组和参数。")
            : ResolveRunScope(selectedRows);
        RunScopePreviewText.Text = runScope.ToolbarSummary;
        AutomationProperties.SetHelpText(RunScopePreviewText, runScope.Summary);
        ToolTipService.SetToolTip(RunScopePreviewText, runScope.Summary);
        RunOrderPreviewButton.Visibility = runScope.Groups.Count > 1 ? Visibility.Visible : Visibility.Collapsed;
        RunScopeComboBox.IsEnabled = idle;
        RunPostprocessButton.IsEnabled = idle && runScope.CanRun;
        OpenResultsButton.IsEnabled = !pending && !_discoveryBusy && !_updatingSelection && !_postprocessBusy && !string.IsNullOrWhiteSpace(RootTextBox.Text);
        ParallelWorkersNumberBox.IsEnabled = idle;
        var editWorkspace = idle && !partial;
        GroupNameTextBox.IsEnabled = editWorkspace;
        GroupOperationComboBox.IsEnabled = editWorkspace;
        OutputSelectionButton.IsEnabled = CreateGroupsButton.IsEnabled;
        FullTimehistoryCheckBox.IsEnabled = editWorkspace;
        RebarMethodComboBox.IsEnabled = editWorkspace;
        ExpectedRebarCountNumberBox.IsEnabled = editWorkspace;
        ImageUnitComboBox.IsEnabled = editWorkspace && HasImages;
        ImageWidthNumberBox.IsEnabled = editWorkspace && HasImages;
        ImageHeightNumberBox.IsEnabled = editWorkspace && HasImages;
        AnimationFpsNumberBox.IsEnabled = editWorkspace && HasAnimations;
        AnimationTimingModeComboBox.IsEnabled = editWorkspace && HasAnimations;
        AnimationDurationNumberBox.IsEnabled = editWorkspace && HasAnimations;
        RebarToleranceNumberBox.IsEnabled = editWorkspace;
        WhiteBackgroundCheckBox.IsEnabled = editWorkspace && HasStaticImages;
        TransparentBackgroundCheckBox.IsEnabled = editWorkspace && HasStaticImages;
        ReuseMatchingGroupImagesCheckBox.IsEnabled = editWorkspace && HasImages;
        ParallelFieldRenderingCheckBox.IsEnabled =
            editWorkspace && (_outputSelection is null || _outputSelection.AnimationFields.Length >= 2);
        CancelCompatibilityButton.IsEnabled =
            _compatibilityBusy
            && !_compatibilityNeedsLookup
            && !_cancelRequested
            && !string.IsNullOrWhiteSpace(_activeOperationId);
        CancelCompatibilityButton.Visibility = _compatibilityBusy
            ? Visibility.Visible
            : Visibility.Collapsed;
        CancelPostprocessButton.IsEnabled = _postprocessBusy && !_postprocessRecoveryBusy && !_postprocessCancelInFlight
            && _postprocessTracking.CanCancel;
        RecoverPostprocessButton.Visibility = _postprocessTracking.NeedsRecovery ? Visibility.Visible : Visibility.Collapsed;
        RecoverPostprocessButton.IsEnabled = _postprocessTracking.NeedsRecovery && !_postprocessRecoveryBusy
            && _postprocessMonitoringSource is null && !_postprocessCancelInFlight;
        UpdateGroupQueueControls();
        SelectionCountText.Text = $"已选择 {selectedCount} / {_odbItems.Count}";
        if (!string.IsNullOrWhiteSpace(ModelFilterTextBox.Text))
            SelectionCountText.Text += $" · 筛选可见 {visibleCount}（已选 {selectedVisible}）";
        SelectedPlanText.Text = selectedRows.Length switch
        {
            0 => "选择 ODB 后可编辑参数",
            1 => selectedRows[0].SingleSelectionSummary,
            _ => $"已选择 {selectedRows.Length} 个 ODB · 已就绪 {selectedRows.Count(row => row.HasPostprocessConfiguration)} 个",
        };
    }

    private void ResetCompatibilityPresentation()
    {
        _activeOperationId = null;
        _activeAttemptId = null;
        _lastOperationVersion = -1;
        _activePathKeys.Clear();
        _cancelRequested = false;
        CompatibilityProgress.IsIndeterminate = false;
        CompatibilityProgress.Maximum = 1;
        CompatibilityProgress.Value = 0;
        CompatibilityProgressText.Text = "0 / 0";
        CompatibilityStatusText.Text = "尚未运行兼容性检查";
    }

    private void ShowError(string message, string title = "操作失败")
    {
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Error);
    }

    private void ShowWarning(string message, string title)
    {
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Warning);
    }

    private void ShowSuccess(string message, string title) =>
        App.Current.MainWindow.ShowFeedback(title, message, InfoBarSeverity.Success);

    private static string PathKey(string path)
    {
        try
        {
            return Path.GetFullPath(path.Trim()).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        }
        catch (Exception exception) when (exception is ArgumentException or NotSupportedException or PathTooLongException)
        {
            return path.Trim().Replace(Path.AltDirectorySeparatorChar, Path.DirectorySeparatorChar);
        }
    }

    private static string OperationStatusDisplay(string status)
    {
        return status switch
        {
            "queued" => "排队中",
            "starting" => "正在启动 Abaqus",
            "running" => "正在检查",
            "cancelling" => "正在取消",
            "succeeded" => "已完成",
            "cancelled" => "已取消",
            "failed" => "失败",
            _ => status,
        };
    }

    private static string FormatOperationError(OdbCompatibilityOperationError? error)
    {
        if (error is null || string.IsNullOrWhiteSpace(error.Message))
        {
            return "兼容性检查未能完成，控制面没有返回详细原因。";
        }

        return string.IsNullOrWhiteSpace(error.TraceId)
            ? error.Message
            : $"{error.Message}（跟踪 ID：{error.TraceId}）";
    }

    private static string FormatDiscoveryId(string discoveryId)
    {
        if (string.IsNullOrWhiteSpace(discoveryId))
        {
            return "发现记录不可用";
        }

        return discoveryId.Length <= 12 ? discoveryId : $"发现 {discoveryId[..8]}";
    }

    private static string FormatOperationId(string operationId)
    {
        if (string.IsNullOrWhiteSpace(operationId))
        {
            return "操作记录不可用";
        }

        return operationId.Length <= 12 ? operationId : $"操作 {operationId[..8]}";
    }
}
