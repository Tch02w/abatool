using System.ComponentModel;
using System.Runtime.CompilerServices;
using AbaqusTools.WinUI.Services;

namespace AbaqusTools.WinUI.Models;

public sealed class OdbFileRow : INotifyPropertyChanged
{
    private string _compatibilityStatus = "unknown";
    private string _compatibilityStatusDisplay = "未检查";
    private string _compatibilityMessage = "尚未运行兼容性检查。";
    private string _postprocessStatusDisplay = "未分析";
    private string _postprocessSummary = "读取结构后可配置提取参数";
    private OdbPostprocessScanItem? _scanDetails;
    private string _comparisonGroup = "";
    private IReadOnlyList<string> _comparisonGroups = [];
    private bool _hasPostprocessConfiguration;
    private string? _firstParameterIssue;
    private bool _hasEditedPostprocessJob;
    private Dictionary<string, string?>? _legacyInputs;

    public OdbFileRow(OdbDiscoveryItem item)
    {
        Path = item.Path;
        RelativePath = item.RelativePath;
        Name = item.Name;
        FileNameOrder = item.FileNameOrder;
        SizeBytes = item.SizeBytes;
        SizeDisplay = item.SizeDisplay;
        ModifiedAt = item.ModifiedAt;
        ModifiedDisplay = item.ModifiedDisplay;
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    public OdbFileRow WithDiscovery(OdbDiscoveryItem item)
    {
        if (!string.Equals(System.IO.Path.GetFullPath(Path), System.IO.Path.GetFullPath(item.Path), StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Cannot restore configuration to a different ODB.", nameof(item));
        var refreshed = new OdbFileRow(item)
        {
            _comparisonGroups = _comparisonGroups,
            _comparisonGroup = _comparisonGroup,
            PostprocessJob = PostprocessJob?.Clone(),
            _hasEditedPostprocessJob = _hasEditedPostprocessJob,
            _legacyInputs = _legacyInputs,
            OutputSelection = OutputSelection,
        };
        if (item.SizeBytes == SizeBytes && item.ModifiedAt == ModifiedAt)
        {
            refreshed.ScanDetails = ScanDetails;
            refreshed.NeedsStructureRetry = NeedsStructureRetry;
            refreshed.HasPostprocessConfiguration = HasPostprocessConfiguration;
            refreshed._firstParameterIssue = _firstParameterIssue;
            refreshed.PostprocessStatusDisplay = PostprocessStatusDisplay;
            refreshed.PostprocessSummary = _postprocessSummary;
            refreshed.CompatibilityStatus = CompatibilityStatus;
            refreshed.CompatibilityStatusDisplay = CompatibilityStatusDisplay;
            refreshed.CompatibilityMessage = CompatibilityMessage;
        }
        else
        {
            refreshed.MarkStructureAnalysisIncomplete("ODB 文件已变化，请重新读取结构；已编辑参数仍保留。");
        }
        return refreshed;
    }

    public string Path { get; }

    public string RelativePath { get; }

    public string Name { get; }
    public int? FileNameOrder { get; }

    public long SizeBytes { get; }

    public string SizeDisplay { get; }

    public DateTimeOffset ModifiedAt { get; }

    public string ModifiedDisplay { get; }

    // A progress message or a solver warning can replace or precede the row summary.
    // Keep the actual blocker independent of both, without revalidating on every UI refresh.
    internal string? ReadinessIssue
    {
        get
        {
            if (HasPostprocessConfiguration && PostprocessJob is not null) return null;
            if (ScanDetails is null)
                return PostprocessStatusDisplay == "未分析" ? "请先读取 ODB 结构" : _postprocessSummary;
            if (!string.IsNullOrWhiteSpace(ScanDetails.Error)) return $"结构读取失败，{ScanDetails.Error}";
            return _firstParameterIssue ?? "请检查提取参数";
        }
    }

    public string SingleSelectionSummary
    {
        get
        {
            var metadata = ModifiedAt == DateTimeOffset.MinValue
                ? "文件大小与修改时间不可用"
                : $"{SizeDisplay} · 修改时间 {ModifiedDisplay}";
            var plan = ReadinessIssue ?? PostprocessSummary;
            return string.Join(Environment.NewLine, Name, metadata, plan);
        }
    }

    public OdbPostprocessScanItem? ScanDetails
    {
        get => _scanDetails;
        private set
        {
            var previous = _scanDetails?.AnalysisWarning;
            _scanDetails = value;
            if (previous != value?.AnalysisWarning)
                PropertyChanged?.Invoke(this, new(nameof(PostprocessSummary)));
        }
    }
    public bool NeedsStructureRetry { get; private set; }

    public OdbPostprocessJobDraft? PostprocessJob { get; private set; }

    public string ComparisonGroup
    {
        get => _comparisonGroup;
        set => SetGroups(OdbComparisonGroups.ParseNames(value));
    }

    public IReadOnlyList<string> ComparisonGroups => _comparisonGroups;

    internal void SetGroups(IEnumerable<string> names)
    {
        var updated = names.Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        if (_comparisonGroups.SequenceEqual(updated, StringComparer.Ordinal)) return;
        _comparisonGroups = Array.AsReadOnly(updated);
        _comparisonGroup = OdbComparisonGroups.FormatNames(updated);
        PropertyChanged?.Invoke(this, new(nameof(ComparisonGroups)));
        PropertyChanged?.Invoke(this, new(nameof(ComparisonGroup)));
        PropertyChanged?.Invoke(this, new(nameof(ComparisonGroupDisplay)));
    }

    public string ComparisonGroupDisplay => string.IsNullOrWhiteSpace(ComparisonGroup) ? "独立模型" : ComparisonGroup;

    public string PostprocessStatusDisplay
    {
        get => _postprocessStatusDisplay;
        private set => SetField(ref _postprocessStatusDisplay, value);
    }

    public string PostprocessSummary
    {
        get => string.IsNullOrWhiteSpace(ScanDetails?.AnalysisWarning)
            ? _postprocessSummary : $"{ScanDetails.AnalysisWarning} · {_postprocessSummary}";
        private set => SetField(ref _postprocessSummary, value);
    }

    public bool HasPostprocessConfiguration
    {
        get => _hasPostprocessConfiguration;
        private set => SetField(ref _hasPostprocessConfiguration, value);
    }

    public string CompatibilityStatus
    {
        get => _compatibilityStatus;
        private set => SetField(ref _compatibilityStatus, value);
    }

    public string CompatibilityStatusDisplay
    {
        get => _compatibilityStatusDisplay;
        private set => SetField(ref _compatibilityStatusDisplay, value);
    }

    public string CompatibilityMessage
    {
        get => _compatibilityMessage;
        private set => SetField(ref _compatibilityMessage, value);
    }

    public void MarkPending()
    {
        SetCompatibility("pending", "等待检查", "已加入兼容性检查队列。", 0);
    }

    public void MarkRunning()
    {
        SetCompatibility("running", "正在检查", "Abaqus 正在读取此 ODB。", 0);
    }

    public void MarkIncomplete(string statusDisplay, string message)
    {
        SetCompatibility("incomplete", statusDisplay, message, 0);
    }

    public void ApplyCompatibilityResult(OdbCompatibilityResult result)
    {
        var normalizedStatus = (result.Status ?? string.Empty).Trim().ToLowerInvariant();
        var (statusDisplay, fallbackMessage) = normalizedStatus switch
        {
            "valid" => ("有效", "ODB 可由本机 Abaqus 正常读取。"),
            "upgrade_required" => ("需要升级", "ODB 来自较早版本，需要升级后读取。"),
            "newer_release" => ("版本高于本机", "ODB 由更高版本 Abaqus 创建，本机无法读取。"),
            "invalid" => ("无效", "文件不是有效的 ODB，或 Abaqus 无法读取。"),
            "missing" => ("文件缺失", "检查时未找到该 ODB 文件。"),
            "empty" => ("空文件", "ODB 文件大小为零。"),
            _ => ("未知状态", "控制面返回了 WinUI 尚未识别的兼容性状态。"),
        };
        var message = string.IsNullOrWhiteSpace(result.Message)
            ? fallbackMessage
            : result.Message.Trim();
        SetCompatibility(normalizedStatus, statusDisplay, message, result.StepCount ?? 0);
    }

    public void MarkStructureAnalysisPending()
    {
        ScanDetails = null;
        HasPostprocessConfiguration = false;
        NeedsStructureRetry = false;
        PostprocessStatusDisplay = "等待分析";
        PostprocessSummary = "已加入 ODB 结构读取队列";
    }

    public void MarkStructureAnalysisRunning()
    {
        PostprocessStatusDisplay = "正在分析";
        PostprocessSummary = "Abaqus 正在读取分析步、帧和集合";
    }

    public void ApplyPostprocessScan(OdbPostprocessScanItem scan, bool cached = false)
    {
        ScanDetails = scan;
        NeedsStructureRetry = !string.IsNullOrWhiteSpace(scan.Error);
        if (NeedsStructureRetry)
        {
            RefreshConfigurationState();
            return;
        }
        var draft = _hasEditedPostprocessJob && PostprocessJob is not null
            ? PostprocessJob.Clone() : scan.Suggested.Clone();
        if (_legacyInputs is not null && string.IsNullOrWhiteSpace(scan.Error))
            OdbPostprocessParameterComparison.ApplyLegacyInputs(_legacyInputs, draft, scan.Suggested);
        draft.Path = Path;
        PostprocessJob = draft;
        RefreshConfigurationState();
        if (cached) PostprocessSummary = $"缓存命中 · {_postprocessSummary}";
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(PostprocessJob)));
    }

    public void MarkPostprocessIncomplete(string status, string message)
    {
        PostprocessStatusDisplay = status;
        PostprocessSummary = message;
    }

    public void MarkStructureAnalysisIncomplete(string message, string status = "无结构结果", bool retry = false)
    {
        ScanDetails = null;
        HasPostprocessConfiguration = false;
        NeedsStructureRetry = retry;
        MarkPostprocessIncomplete(status, message);
    }

    public void UpdatePostprocessJob(OdbPostprocessJobDraft draft)
    {
        draft = draft.Clone();
        draft.Path = Path;
        PostprocessJob = draft;
        _legacyInputs = null;
        _hasEditedPostprocessJob = true;
        RefreshConfigurationState();
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(nameof(PostprocessJob)));
    }

    internal OdbPostprocessSavedRow SaveSettings(bool selected)
    {
        var saved = new OdbPostprocessSavedRow
        {
            Path = Path, Selected = selected, Draft = PostprocessJob?.Clone(),
            LegacyInputs = _legacyInputs is null ? null : new(_legacyInputs),
        };
        saved.SetGroups(ComparisonGroups);
        return saved;
    }

    internal void RestoreSettings(OdbPostprocessSavedRow saved)
    {
        SetGroups(saved.Membership);
        PostprocessJob = saved.Draft?.Clone();
        if (PostprocessJob is not null) PostprocessJob.Path = Path;
        _hasEditedPostprocessJob = PostprocessJob is not null;
        _legacyInputs = saved.LegacyInputs;
        MarkStructureAnalysisIncomplete(_legacyInputs is null ? "已恢复参数草稿，请重新读取 ODB 结构。" : "已载入旧版设置，请读取 ODB 结构以核对提取参数。");
    }

    internal OdbFileRow CopyWithSettings(OdbPostprocessSavedRow saved)
    {
        var copy = new OdbFileRow(new() { Path = Path, RelativePath = RelativePath, Name = Name,
            SizeBytes = SizeBytes, ModifiedAt = ModifiedAt, FileNameOrder = FileNameOrder });
        copy.RestoreSettings(saved);
        return copy;
    }

    internal OdbOutputSelection? OutputSelection { get; private set; }

    internal void SetOutputSelection(OdbOutputSelection? selection)
    {
        var previous = OutputSelection;
        OutputSelection = selection;
        if (ScanDetails is not { Error: null or "" } || PostprocessJob is null) return;
        if ((previous?.NeedsRebarInputs ?? true) != (selection?.NeedsRebarInputs ?? true)
            || (previous?.RequestsRebar ?? false) != (selection?.RequestsRebar ?? false))
            RefreshConfigurationState();
    }

    private void RefreshConfigurationState()
    {
        HasPostprocessConfiguration = false;
        if (ScanDetails is not { } scan || !string.IsNullOrWhiteSpace(scan.Error))
        {
            PostprocessStatusDisplay = "分析失败";
            PostprocessSummary = ScanDetails?.Error ?? "请先读取 ODB 结构";
            return;
        }
        if (PostprocessJob is not { } draft) return;
        var issues = OdbPostprocessParameterComparison.ValidateDraft(Path, scan, draft, OutputSelection);
        _firstParameterIssue = issues.FirstOrDefault()?.Message;
        HasPostprocessConfiguration = issues.Count == 0;
        PostprocessStatusDisplay = HasPostprocessConfiguration ? (_hasEditedPostprocessJob ? "已配置" : "已就绪") : "待配置";
        PostprocessSummary = HasPostprocessConfiguration
            ? $"{draft.StartStep} → {draft.EndStep} · {FrameModeDisplay(draft.FrameMode)} · 方向 {draft.LoadDirection}"
            : string.Join("；", issues.Select(issue => issue.Message));
    }

    public void MarkProcessing(string status, string message)
    {
        PostprocessStatusDisplay = status;
        PostprocessSummary = message;
    }

    private static string FrameModeDisplay(string frameMode) => frameMode switch
    {
        "auto" => "关键帧（自动）",
        "all" => "全部帧",
        "manual" => "手动帧",
        _ => frameMode,
    };

    private void SetCompatibility(
        string status,
        string statusDisplay,
        string message,
        int stepCount)
    {
        CompatibilityStatus = status;
        CompatibilityStatusDisplay = statusDisplay;
        CompatibilityMessage = stepCount > 0
            ? $"{message} · {stepCount} 个分析步"
            : message;
    }

    private void SetField<T>(ref T field, T value, [CallerMemberName] string? propertyName = null)
    {
        if (EqualityComparer<T>.Default.Equals(field, value))
        {
            return;
        }

        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(propertyName));
    }
}
