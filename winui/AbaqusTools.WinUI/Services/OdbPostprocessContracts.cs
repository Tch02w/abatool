using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace AbaqusTools.WinUI.Services;

internal sealed class OdbPostprocessScanCreateRequest
{
    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; } = 1;

    [JsonPropertyName("clientRequestId")]
    public required string ClientRequestId { get; init; }

    [JsonPropertyName("root")]
    public required string Root { get; init; }

    [JsonPropertyName("paths")]
    public required IReadOnlyList<string> Paths { get; init; }

    [JsonPropertyName("parallelWorkers")]
    public int ParallelWorkers { get; init; }

    [JsonPropertyName("forceRescan")]
    public bool ForceRescan { get; init; }

    [JsonPropertyName("outputSelection")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public OdbOutputSelection? OutputSelection { get; init; }

    [JsonPropertyName("parametersOnly")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool ParametersOnly { get; init; }

    [JsonPropertyName("acceptFrameCounts")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool AcceptFrameCounts => ParametersOnly || OutputSelection is not null;

    [JsonPropertyName("acceptAssemblyCounts")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool AcceptAssemblyCounts { get; init; }
}

public sealed class OdbOutputSelection
{
    public static readonly (string Field, string Label)[] Fields =
    [
        ("PILE_U_MAG", "桩身位移大小"),
        ("PILE_CON_S_MISES", "桩身混凝土 Mises 应力"),
        ("PILE_STEEL_S_MISES", "钢管 / 型钢 Mises 应力"),
        ("PILE_CON_DAMAGET", "桩身混凝土拉伸损伤"),
        ("PILE_CON_DAMAGEC", "桩身混凝土压缩损伤"),
        ("SOIL_PEEQ_XZ", "土体等效塑性应变（XZ 切片）"),
        ("SOIL_PEMAG_XZ", "土体塑性应变大小（XZ 切片）"),
        ("SOIL_S33_XZ", "土体竖向应力 S33（XZ 切片）"),
        ("SOIL_S_MISES_XZ", "土体 Mises 应力（XZ 切片）"),
        ("REBAR_LONG_S_MISES_UNDEFORMED", "纵筋 Mises 应力（未变形）"),
        ("REBAR_LONG_S11_UNDEFORMED", "纵筋轴向应力 S11（未变形）"),
    ];

    public static readonly (string Key, string Label)[] Engineering =
    [
        ("AXIAL", "桩身轴力"), ("MOMENT", "桩身内力与弯矩"),
        ("REBAR", "纵筋分层内力"), ("LOAD_SHARING", "荷载分担"),
    ];
    public static readonly (string Key, string Label)[] Vectors =
    [
        ("U", "位移"), ("UR", "转角"), ("RF", "反力"), ("RM", "反力矩"),
    ];
    public static readonly (string Key, string Label)[] Histories =
    [
        ("CFN", "法向力"), ("CFS", "切向力"), ("CFT", "合力"),
    ];

    [JsonPropertyName("data")]
    public required string[] Data { get; init; }
    [JsonPropertyName("staticFields")]
    public required string[] StaticFields { get; init; }
    [JsonPropertyName("animationFields")]
    public required string[] AnimationFields { get; init; }

    internal bool RequestsSoilSection =>
        Data.Concat(StaticFields).Concat(AnimationFields).Any(key => key.StartsWith("SOIL_", StringComparison.Ordinal));

    internal bool RequestsRebar => Data.Contains("REBAR") ||
        Data.Concat(StaticFields).Concat(AnimationFields).Any(k => k.StartsWith("REBAR_", StringComparison.Ordinal));

    // Keep this in sync with the section worker and output_selection.needs_rebar_inputs.
    internal bool NeedsRebarInputs => RequestsRebar || Data.Any(k => k is "FULL" or "AXIAL" or "MOMENT");

    // These validated outputs use the complete timeline. No field ranges,
    // section cuts or images may be dropped to enable this shortcut.
    internal bool SupportsFullCurve => StaticFields.Length == 0 && AnimationFields.Length == 0
        && Data.Contains("LOAD_SHARING")
        && Data.All(k => k == "LOAD_SHARING" || k.StartsWith("H_", StringComparison.Ordinal)
            || Vectors.Any(v => k.Length == v.Key.Length + 1 && k.StartsWith(v.Key, StringComparison.Ordinal)
                && k[^1] is '1' or '2' or '3'));

    public void Validate()
    {
        var fields = Fields.Select(f => f.Field).ToHashSet();
        var data = fields.Concat(Engineering.Select(e => e.Key)).Append("FULL").Append("H_CAREA")
            .Concat(Vectors.SelectMany(v => "123".Select(axis => v.Key + axis)))
            .Concat(Histories.SelectMany(v => "123M".Select(axis => "H_" + v.Key + axis))).ToHashSet();
        static bool Valid(string[] keys, HashSet<string> allowed) =>
            keys is not null && keys.All(allowed.Contains) && keys.Distinct().Count() == keys.Length;
        if (!Valid(Data, data) || !Valid(StaticFields, fields) || !Valid(AnimationFields, fields)
            || Data.Contains("FULL") && Data.Length > 1)
            throw new InvalidDataException("输出变量无效、重复或与完整数据冲突。");
        if (Data.Length + StaticFields.Length + AnimationFields.Length == 0)
            throw new InvalidDataException("请至少选择一项数据、静图或动画。");
    }
}

public sealed record OdbPostprocessRunCreateRequest
{
    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; } = 1;

    [JsonPropertyName("clientRequestId")]
    public string ClientRequestId { get; init; } = Guid.NewGuid().ToString("D");

    [JsonPropertyName("root")]
    public string Root { get; init; } = string.Empty;

    [JsonPropertyName("parallelWorkers")]
    public int ParallelWorkers { get; init; } = 2;

    [JsonPropertyName("forceRescan")]
    public bool ForceRescan { get; init; }

    [JsonPropertyName("fullTimehistoryFreebody")]
    public bool FullTimehistoryFreebody { get; init; }

    [JsonPropertyName("rebarMethod")]
    public string RebarMethod { get; init; } = "element_cut";

    [JsonPropertyName("expectedLongitudinalRebarCount")]
    public int ExpectedLongitudinalRebarCount { get; init; }

    [JsonPropertyName("imageSizeUnit")]
    public string ImageSizeUnit { get; init; } = "px";

    [JsonPropertyName("imageWidth")]
    public int ImageWidth { get; init; } = 1500;

    [JsonPropertyName("imageHeight")]
    public int ImageHeight { get; init; } = 1000;

    [JsonPropertyName("exportWhiteBackgroundPng")]
    public bool ExportWhiteBackgroundPng { get; init; } = true;

    [JsonPropertyName("reuseMatchingGroupImages")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool ReuseMatchingGroupImages { get; init; }

    [JsonPropertyName("parallelFieldRendering")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool ParallelFieldRendering { get; init; }

    [JsonPropertyName("exportTransparentBackgroundPng")]
    public bool ExportTransparentBackgroundPng { get; init; } = true;

    [JsonPropertyName("animationFps")]
    public int AnimationFps { get; init; } = 25;

    [JsonPropertyName("animationDurationSeconds")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public double? AnimationDurationSeconds { get; init; }

    [JsonPropertyName("soilSectionCoordinate"), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public double? SoilSectionCoordinate { get; init; }

    [JsonPropertyName("rebarCutToleranceMm")]
    public double RebarCutToleranceMm { get; init; } = 0.0001;

    [JsonPropertyName("outputSelection")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public OdbOutputSelection? OutputSelection { get; init; }

    [JsonPropertyName("jobs")]
    public IReadOnlyList<OdbPostprocessJobDraft> Jobs { get; init; } = [];

    [JsonPropertyName("groups")]
    public IReadOnlyList<OdbPostprocessGroupDraft> Groups { get; init; } = [];
}

internal static class OdbFrameModes
{
    // Keep the original order for recovered dialogs. Persist codes, not labels or indices.
    public static IReadOnlyList<string> Codes { get; } = ["auto", "all", "manual", "last"];

    public static string Display(string mode) => mode switch
    {
        "auto" => "关键帧（自动）",
        "all" => "全部帧",
        "manual" => "手动帧序号",
        "last" => "仅末帧",
        _ => mode,
    };
}

public sealed class OdbPostprocessJobDraft
{
    [JsonPropertyName("path")]
    public string Path { get; set; } = string.Empty;

    [JsonPropertyName("startStep")]
    public string StartStep { get; set; } = string.Empty;

    [JsonPropertyName("endStep")]
    public string EndStep { get; set; } = string.Empty;

    [JsonPropertyName("frameMode")]
    public string FrameMode { get; set; } = "auto";

    [JsonPropertyName("manualSequenceExpression")]
    public string ManualSequenceExpression { get; set; } = string.Empty;

    [JsonPropertyName("loadDirection")]
    public string LoadDirection { get; set; } = string.Empty;

    [JsonPropertyName("loadSet")]
    public string LoadSet { get; set; } = string.Empty;

    [JsonPropertyName("pileType")]
    public string PileType { get; set; } = "RC";

    [JsonPropertyName("pileDisplaySet")]
    public string PileDisplaySet { get; set; } = string.Empty;

    [JsonPropertyName("pileConcreteSet")]
    public string PileConcreteSet { get; set; } = string.Empty;

    [JsonPropertyName("pileSteelSet")]
    public string PileSteelSet { get; set; } = string.Empty;

    [JsonPropertyName("soilSet")]
    public string SoilSet { get; set; } = string.Empty;

    [JsonPropertyName("rebarSet")]
    public string RebarSet { get; set; } = string.Empty;

    [JsonPropertyName("reinforcementMode")]
    public string ReinforcementMode { get; set; } = "required";

    [JsonPropertyName("longitudinalMaterial")]
    public string LongitudinalMaterial { get; set; } = "HRB400";

    [JsonPropertyName("rebarDiameterMm")]
    public double RebarDiameterMm { get; set; } = 32;

    [JsonPropertyName("prefractureSequenceIndex")]
    public int PrefractureSequenceIndex { get; set; } = -1;

    public OdbPostprocessJobDraft Clone() => (OdbPostprocessJobDraft)MemberwiseClone();
}

public sealed record OdbPostprocessGroupDraft
{
    [JsonPropertyName("id")]
    public string Id { get; init; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; init; } = string.Empty;

    [JsonPropertyName("members")]
    public IReadOnlyList<string> Members { get; init; } = [];

    [JsonPropertyName("standalone")]
    public bool Standalone { get; init; }

    [JsonPropertyName("legendOverrides")]
    public IReadOnlyDictionary<string, OdbLegendOverride> LegendOverrides { get; init; }
        = new Dictionary<string, OdbLegendOverride>();
}

public sealed class OdbLegendOverride
{
    [JsonPropertyName("mode")]
    public string Mode { get; init; } = "manual";

    [JsonPropertyName("min")]
    public double Minimum { get; init; }

    [JsonPropertyName("max")]
    public double Maximum { get; init; }
}

public sealed class OdbScanChange
{
    [JsonPropertyName("sequence")]
    public long Sequence { get; init; }

    [JsonPropertyName("path")]
    public string Path { get; init; } = "";

    [JsonPropertyName("status")]
    public string Status { get; init; } = "";

    [JsonPropertyName("message")]
    public string Message { get; init; } = "";

    [JsonPropertyName("item")]
    public OdbPostprocessScanItem? Item { get; init; }

    [JsonIgnore]
    internal bool IsValid => Sequence > 0 && !string.IsNullOrWhiteSpace(Path)
        && System.IO.Path.IsPathFullyQualified(Path)
        && (Item is null || string.Equals(Path, Item.Path, StringComparison.OrdinalIgnoreCase))
        && Status switch
        {
            "running" or "cancelled" => Item is null,
            "failed" => Item is null || !string.IsNullOrWhiteSpace(Item.Error),
            "succeeded" or "cached" => Item is { Suggested: not null, Error.Length: 0 },
            _ => false
        };
}

public sealed class OdbActiveMember
{
    [JsonPropertyName("path")] public string Path { get; init; } = "";
    [JsonPropertyName("task")] public string Task { get; init; } = "";
    [JsonPropertyName("elapsedMs")] public long ElapsedMs { get; init; }
    [JsonPropertyName("framesDone")] public long? FramesDone { get; init; }
    [JsonPropertyName("framesTotal")] public long? FramesTotal { get; init; }
    [JsonPropertyName("remainingMs")] public long? RemainingMs { get; init; }
}

public sealed class OdbParallelismSnapshot
{
    [JsonPropertyName("activeMembers")] public IReadOnlyList<OdbActiveMember> ActiveMembers { get; init; } = [];
    [JsonPropertyName("revision")] public long Revision { get; init; }
    [JsonPropertyName("limit")] public int Limit { get; init; }
    [JsonPropertyName("maximum")] public int Maximum { get; init; }
    [JsonPropertyName("phase")] public string Phase { get; init; } = "";
    [JsonPropertyName("active")] public int Active { get; init; }
    [JsonPropertyName("waiting")] public int Waiting { get; init; }
    [JsonPropertyName("processes")] public int Processes { get; init; }
    [JsonPropertyName("waitReason")] public string WaitReason { get; init; } = "";
    [JsonPropertyName("peakActive")] public int PeakActive { get; init; }
    [JsonPropertyName("completed")] public int Completed { get; init; }
    [JsonPropertyName("failed")] public int Failed { get; init; }
    [JsonPropertyName("elapsedMs")] public long ElapsedMs { get; init; }
    [JsonPropertyName("readBytes")] public long? ReadBytes { get; init; }
    [JsonPropertyName("peakWorkingSetBytes")] public long? PeakWorkingSetBytes { get; init; }
}

public sealed class OdbPostprocessOperationSnapshot
{
    private static readonly IReadOnlySet<string> TerminalStatuses =
        new HashSet<string>(StringComparer.Ordinal)
        {
            "succeeded",
            "cancelled",
            "failed",
        };

    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; }

    [JsonPropertyName("operationId")]
    public string OperationId { get; init; } = string.Empty;

    [JsonPropertyName("attemptId")]
    public string AttemptId { get; init; } = string.Empty;

    [JsonPropertyName("kind")]
    public string Kind { get; init; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; init; } = string.Empty;

    [JsonPropertyName("createdAt")]
    public DateTimeOffset CreatedAt { get; init; }

    [JsonPropertyName("updatedAt")]
    public DateTimeOffset UpdatedAt { get; init; }

    [JsonPropertyName("version")]
    public long Version { get; init; }

    [JsonPropertyName("request")]
    public OdbPostprocessOperationRequestSummary Request { get; init; } = new();

    [JsonPropertyName("progress")]
    public OdbPostprocessProgress Progress { get; init; } = new();

    [JsonPropertyName("parallelism")]
    public OdbParallelismSnapshot? Parallelism { get; init; }

    [JsonPropertyName("scanSequence")]
    public long ScanSequence { get; init; }

    [JsonPropertyName("scanChanges")]
    public IReadOnlyList<OdbScanChange> ScanChanges { get; init; } = [];

    [JsonPropertyName("logs")]
    public IReadOnlyList<string> Logs { get; init; } = [];

    [JsonPropertyName("logTimestamps")]
    public IReadOnlyList<DateTimeOffset> LogTimestamps { get; init; } = [];

    [JsonPropertyName("logOffset")]
    public int LogOffset { get; init; }

    public IEnumerable<string> DisplayLogLines(int start = 0)
    {
        for (var index = start; index < Logs.Count; index++)
        {
            var line = OperationLogText(Logs[index]);
            // Older backends can return only the raw message. Replaying it must not invent a time.
            if (index >= LogTimestamps.Count || HasTimePrefix(line))
                yield return line;
            else
                yield return $"[{LogTimestamps[index].ToLocalTime():HH:mm:ss}] {line}";
        }
    }

    private static string OperationLogText(string line)
    {
        // SCAN_START is a dispatch ordinal. SCAN_DONE counts returned rows,
        // including cache hits and rows that report a model-specific error.
        if (!line.StartsWith("SCAN_", StringComparison.Ordinal)
            && !line.StartsWith("CACHE_", StringComparison.Ordinal)
            && !line.StartsWith("INDEX_", StringComparison.Ordinal)) return line;
        return line.Split('|') switch
        {
            ["SCAN_DISCOVERED", var total] => $"结构读取 · 共 {total} 项",
            ["SCAN_START", var ordinal, var total, var name] => $"开始读取 · 第 {ordinal}/{total} 项 · {name}",
            ["SCAN_DONE", var count, var total, var name] => $"已返回 {count}/{total} 项 · {name}",
            ["SCAN_FINISHED", var count, var total] => $"结构读取结束 · 返回 {count}/{total} 项",
            ["CACHE_HIT", "initial", var name, _] => $"已复用结构缓存 · {name}",
            ["CACHE_MISS", "initial", var name] => $"未使用结构缓存 · {name}",
            ["INDEX_SHARED_DATA", var path] when !string.IsNullOrWhiteSpace(path) => $"已发布公共数值数据 · {path}",
            ["INDEX_INCREMENTAL", var path] when !string.IsNullOrWhiteSpace(path) => $"已发布成员结果 · {path}",
            _ => line,
        };
    }

    private static bool HasTimePrefix(string line)
    {
        var end = line.IndexOf(']');
        return line.StartsWith('[') && end > 1 && TimeOnly.TryParseExact(
            line.AsSpan(1, end - 1), ["HH:mm:ss", "HH:mm:ss.FFF"], CultureInfo.InvariantCulture,
            DateTimeStyles.None, out _);
    }

    [JsonPropertyName("result")]
    public OdbPostprocessResult? Result { get; init; }

    [JsonPropertyName("error")]
    public OdbCompatibilityOperationError? Error { get; init; }

    [JsonPropertyName("eventCursor")]
    public long EventCursor { get; init; }

    [JsonIgnore]
    public bool IsTerminal => TerminalStatuses.Contains(Status);
}

public sealed class OdbPostprocessOperationRequestSummary
{
    [JsonPropertyName("clientRequestId")]
    public string ClientRequestId { get; init; } = string.Empty;

    [JsonPropertyName("root")]
    public string Root { get; init; } = string.Empty;

    [JsonPropertyName("paths")]
    public IReadOnlyList<string> Paths { get; init; } = [];

    [JsonPropertyName("jobCount")]
    public int JobCount { get; init; }

    [JsonPropertyName("groupCount")]
    public int GroupCount { get; init; }

    [JsonPropertyName("parallelWorkers")]
    public int ParallelWorkers { get; init; }

    [JsonPropertyName("forceRescan")]
    public bool ForceRescan { get; init; }

    [JsonPropertyName("batchId")]
    public string BatchId { get; init; } = string.Empty;
}

public sealed class OdbPostprocessProgress
{
    [JsonPropertyName("scanDetail")]
    public string ScanDetail { get; init; } = string.Empty;

    [JsonPropertyName("percent")]
    public int Percent { get; init; }

    [JsonPropertyName("phase")]
    public string Phase { get; init; } = string.Empty;
}

public sealed class OdbPostprocessResult
{
    [JsonPropertyName("root")]
    public string Root { get; init; } = string.Empty;

    [JsonPropertyName("count")]
    public int Count { get; init; }

    [JsonPropertyName("cacheHits")]
    public int CacheHits { get; init; }

    [JsonPropertyName("parallelWorkers")]
    public int ParallelWorkers { get; init; }

    [JsonPropertyName("items")]
    public IReadOnlyList<OdbPostprocessScanItem> Items { get; init; } = [];

    [JsonPropertyName("batchId")]
    public string BatchId { get; init; } = string.Empty;

    [JsonPropertyName("resultRoots")]
    public IReadOnlyList<string> ResultRoots { get; init; } = [];

    [JsonPropertyName("outputCount")]
    public int OutputCount { get; init; }

    [JsonPropertyName("outputs")]
    public IReadOnlyList<string> Outputs { get; init; } = [];

    [JsonPropertyName("groups")]
    public IReadOnlyList<OdbPostprocessGroupResult> Groups { get; init; } = [];
}

public sealed class OdbPostprocessScanItem
{
    [JsonPropertyName("sourceStamp")]
    public string SourceStamp { get; init; } = "";

    [JsonPropertyName("analysisWarning")]
    public string AnalysisWarning { get; init; } = "";

    [JsonPropertyName("path")]
    public string Path { get; init; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; init; } = string.Empty;

    [JsonPropertyName("error")]
    public string Error { get; init; } = string.Empty;

    [JsonPropertyName("steps")]
    public IReadOnlyList<string> Steps { get; init; } = [];

    [JsonPropertyName("assemblyNodeSets")]
    public IReadOnlyList<string> AssemblyNodeSets { get; init; } = [];

    [JsonPropertyName("assemblyElementSets")]
    public IReadOnlyList<string> AssemblyElementSets { get; init; } = [];

    [JsonPropertyName("fieldOutputs")]
    public IReadOnlyList<string> FieldOutputs { get; init; } = [];

    [JsonPropertyName("historyOutputDetails")]
    public IReadOnlyList<JsonElement> HistoryOutputDetails { get; init; } = [];

    [JsonPropertyName("setDetails")]
    public JsonElement SetDetails { get; init; }

    [JsonPropertyName("structureCatalog")]
    public OdbStructureCatalog StructureCatalog { get; init; } = new();

    [JsonPropertyName("contentFingerprint")]
    public string ContentFingerprint { get; init; } = string.Empty;

    [JsonPropertyName("suggested")]
    public OdbPostprocessJobDraft Suggested { get; init; } = new();

    [JsonPropertyName("nameMetadata")]
    public OdbPostprocessNameMetadata NameMetadata { get; init; } = new();
}

public sealed class OdbPostprocessNameMetadata
{
    [JsonPropertyName("sampleId")]
    public string SampleId { get; init; } = string.Empty;

    [JsonPropertyName("family")]
    public string Family { get; init; } = string.Empty;

    [JsonPropertyName("scheme")]
    public string Scheme { get; init; } = string.Empty;

    [JsonPropertyName("reinforced")]
    public bool Reinforced { get; init; }

    [JsonPropertyName("condition")]
    public string Condition { get; init; } = string.Empty;

    [JsonPropertyName("parameterTags")]
    public IReadOnlyList<string> ParameterTags { get; init; } = [];

    [JsonPropertyName("isOld")]
    public bool IsOld { get; init; }

    [JsonPropertyName("upDisplacementMm")]
    public double? UpDisplacementMm { get; init; }

    [JsonPropertyName("lateralDisplacementMm")]
    public double? LateralDisplacementMm { get; init; }

    [JsonPropertyName("rebarDiameterMm")]
    public double? RebarDiameterMm { get; init; }
}

public sealed class OdbPostprocessGroupResult
{
    [JsonPropertyName("groupId")]
    public string GroupId { get; init; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; init; } = string.Empty;

    [JsonPropertyName("outputCount")]
    public int OutputCount { get; init; }

    [JsonPropertyName("outputs")]
    public IReadOnlyList<string> Outputs { get; init; } = [];
}

public sealed class OdbPostprocessOperationListResponse
{
    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; }

    [JsonPropertyName("operations")]
    public IReadOnlyList<OdbPostprocessOperationSnapshot> Operations { get; init; } = [];

    [JsonPropertyName("eventCursor")]
    public long EventCursor { get; init; }
}
