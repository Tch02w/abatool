using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace AbaqusTools.WinUI.Services;

public sealed class OdbPostprocessWorkspace
{
    public int Version { get; set; } = 1;
    public OdbPostprocessOutputOptions Output { get; set; } = new();
    public List<OdbPostprocessSavedRow> Rows { get; set; } = [];
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public List<OdbPostprocessSavedRow>? UnavailableRows { get; set; }
    [JsonIgnore]
    public IEnumerable<OdbPostprocessSavedRow> AllRows => Rows.Concat(UnavailableRows ?? []);
    // Earlier WinUI workspaces interleaved independent models with named groups.
    // A new directory starts with an empty catalog and runs its named groups first.
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public List<string>? GroupCreationOrder { get; set; }
    [JsonIgnore]
    public List<string> GroupExecutionOrder { get; set; } = [];

    // An omitted preference keeps existing workspaces' recovery fingerprints valid.
    [JsonInclude, JsonPropertyName(nameof(GroupExecutionOrder)), JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    internal List<string>? SavedGroupExecutionOrder
    {
        get => GroupExecutionOrder.Count == 0 ? null : GroupExecutionOrder;
        set => GroupExecutionOrder = value ?? throw new JsonException("对比组执行顺序无效。");
    }
    public Dictionary<string, List<string>> GroupMemberOrder { get; set; } = [];
    public Dictionary<string, Dictionary<string, OdbLegendOverride>> Legends { get; set; } = [];

    // Leave ordinary workspaces byte-compatible with version 1 and its recovery fingerprints.
    internal OdbPostprocessWorkspace PrepareForSave()
    {
        var catalog = GroupMemberOrder.Keys.Concat(Legends.Keys).Concat(GroupCreationOrder ?? []).Concat(GroupExecutionOrder);
        if (Version == 1 && (AllRows.Any(row => row.GroupNames is not null) || catalog.Any(OdbComparisonGroups.ContainsSeparator)))
            Version = 2;
        return this;
    }
}

public sealed class OdbPostprocessOutputOptions
{
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public OdbOutputSelection? OutputSelection { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool AllFramesForCurves { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public double? SoilSectionCoordinate { get; set; }

    internal static bool TryParseSectionCoordinate(string text, out double? coordinate)
    {
        coordinate = null;
        if (string.IsNullOrWhiteSpace(text)) return true;
        if (!double.TryParse(text, NumberStyles.Float, CultureInfo.InvariantCulture, out var value)
            || !double.IsFinite(value)) return false;
        coordinate = value;
        return true;
    }

    public int ParallelWorkers { get; set; } = 2;
    public bool FullTimehistory { get; set; }
    public string RebarMethod { get; set; } = "element_cut";
    public int ExpectedRebarCount { get; set; }
    public string ImageUnit { get; set; } = "px";
    public int ImageWidth { get; set; } = 1500;
    public int ImageHeight { get; set; } = 1000;
    public int AnimationFps { get; set; } = 25;
    public string AnimationTimingMode { get; set; } = "fps";
    public double AnimationDurationSeconds { get; set; } = 4;
    public double RebarTolerance { get; set; } = 0.0001;
    public bool WhiteBackground { get; set; } = true;
    public bool TransparentBackground { get; set; } = true;
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool ReuseMatchingGroupImages { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool ParallelFieldRendering { get; set; }

    internal static (int Minimum, int Maximum) ImageLimits(string unit) =>
        unit == "mm" ? (30, 500) : (320, 4096);

    internal static double ConvertImageDimension(double value, string targetUnit)
    {
        if (!double.IsFinite(value)) return double.NaN;
        var (minimum, maximum) = ImageLimits(targetUnit);
        var converted = targetUnit == "mm" ? value * 25.4 / 96 : value * 96 / 25.4;
        return Math.Clamp(Math.Round(converted), minimum, maximum);
    }

    public void Validate()
    {
        OutputSelection?.Validate();
        if (SoilSectionCoordinate is double y && !double.IsFinite(y))
            throw new InvalidDataException("土体 XZ 切面的 Y 坐标必须是有限数值。");
        if (AllFramesForCurves && OutputSelection?.SupportsFullCurve != true)
            throw new InvalidDataException("全程曲线仅适用于荷载分担、加载点与接触历程数据。");
        var (min, max) = ImageLimits(ImageUnit);
        // Saved workspaces may come from a larger machine; clamp on restore.
        if (ParallelWorkers < 1 || ExpectedRebarCount is < 0 or > 10000
            || RebarMethod is not ("element_cut" or "legacy_interpolation")
            || ImageUnit is not ("px" or "mm")
            || ImageWidth < min || ImageWidth > max || ImageHeight < min || ImageHeight > max
            || AnimationFps is < 1 or > 60 || AnimationTimingMode is not ("fps" or "duration")
            || !double.IsFinite(AnimationDurationSeconds) || AnimationDurationSeconds < 0.01
            || !double.IsFinite(RebarTolerance)
            || RebarTolerance < 0 || RebarTolerance > 100)
            throw new InvalidDataException("后处理输出设置无效。");
    }
}

public sealed class OdbPostprocessSavedRow
{
    public string Path { get; set; } = "";
    public string Group { get; set; } = "";
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string[]? GroupNames { get; set; }
    [JsonIgnore]
    public IReadOnlyList<string> Membership => GroupNames ?? OdbComparisonGroups.ReadLegacyNames(Group);

    internal void SetGroups(IEnumerable<string> names)
    {
        var items = names.Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        GroupNames = items.Any(OdbComparisonGroups.ContainsSeparator) ? items : null;
        Group = GroupNames is null ? string.Join("；", items) : "";
    }
    public bool Selected { get; set; }
    public OdbPostprocessJobDraft? Draft { get; set; }
    // Null entries mean "use the next structure scan's suggested value".
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public Dictionary<string, string?>? LegacyInputs { get; set; }

    internal void SetEditedDraft(OdbPostprocessJobDraft draft)
    {
        Draft = draft;
        LegacyInputs = null;
    }

    internal OdbPostprocessSavedRow Copy() => new()
    {
        Path = Path, Selected = Selected, Group = Group, GroupNames = GroupNames?.ToArray(), Draft = Draft?.Clone(),
        LegacyInputs = LegacyInputs is null ? null : new(LegacyInputs),
    };
}

/// <summary>Only editable drafts are persisted; never persist structure validity.</summary>
public sealed class OdbPostprocessWorkspaceStore(string directory)
{
    private static readonly JsonSerializerOptions JsonOptions = new() { RespectNullableAnnotations = true };
    private string FilePath(string root)
    {
        var key = System.IO.Path.GetFullPath(root).TrimEnd('\\', '/').ToUpperInvariant();
        var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(key)));
        return System.IO.Path.Combine(directory, hash + ".json");
    }

    public OdbPostprocessWorkspace? Load(string root)
    {
        var path = FilePath(root);
        if (!File.Exists(path)) return null;
        var state = JsonSerializer.Deserialize<OdbPostprocessWorkspace>(File.ReadAllText(path), JsonOptions)
            ?? throw new InvalidDataException("后处理配置为空。");
        Validate(state);
        return state;
    }

    internal static void Validate(OdbPostprocessWorkspace state, bool forWrite = false)
    {
        if (state.Version is not (1 or 2) || state.Rows is null || state.Legends is null || state.Output is null
            || state.GroupMemberOrder is null || state.GroupExecutionOrder is null
            || state.GroupExecutionOrder.Any(string.IsNullOrWhiteSpace)
            || state.GroupCreationOrder?.Any(string.IsNullOrWhiteSpace) == true
            || state.GroupMemberOrder.Any(pair => pair.Value is null || pair.Value.Any(string.IsNullOrWhiteSpace))
            || state.AllRows.Any(row => row is null || string.IsNullOrWhiteSpace(row.Path) || row.Group is null)
            || state.Legends.Any(group => group.Value is null || group.Value.Any(field => field.Value is null)))
            throw new InvalidDataException("后处理配置版本或内容无效。");
        state.Output.Validate();
        if (forWrite) state.PrepareForSave();
        var paths = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var row in state.AllRows)
        {
            if (row.GroupNames is { } names && (state.Version != 2 || row.Group.Length != 0
                || names.Any(n => string.IsNullOrWhiteSpace(n) || n != n.Trim())
                || names.Distinct(StringComparer.OrdinalIgnoreCase).Count() != names.Length))
                throw new InvalidDataException("模型的对比组成员列表无效。");
            if (!paths.Add(System.IO.Path.GetFullPath(row.Path)))
                throw new InvalidDataException("后处理配置包含重复的 ODB 路径。");
            if (row.LegacyInputs is not null)
                OdbPostprocessParameterComparison.ApplyLegacyInputs(row.LegacyInputs, new(), new());
        }
    }

    public void Save(string root, OdbPostprocessWorkspace state) => Write(root, state, false);

    internal bool TryCreate(string root, OdbPostprocessWorkspace state)
    {
        try { Write(root, state, false, createOnly: true); return true; }
        catch (IOException) when (File.Exists(FilePath(root))) { return false; }
    }

    internal string? Write(string root, OdbPostprocessWorkspace state, bool keepPrevious, bool createOnly = false)
    {
        Validate(state, forWrite: true);
        var json = JsonSerializer.Serialize(state, JsonOptions);
        Directory.CreateDirectory(directory);
        var path = FilePath(root);
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            File.WriteAllText(temporary, json);
            if (keepPrevious && File.Exists(path))
            {
                var backup = path + "." + Guid.NewGuid().ToString("N") + ".before-pyside.bak";
                File.Replace(temporary, path, backup);
                return backup;
            }
            File.Move(temporary, path, overwrite: !keepPrevious && !createOnly);
            return null;
        }
        finally
        {
            if (File.Exists(temporary)) File.Delete(temporary);
        }
    }
}
