using System.Globalization;
using System.Text.Json.Serialization;

namespace AbaqusTools.WinUI.Services;

// Only the identity and the expected targets survive a restart. The operation
// journal owns the plans, progress and results. A bookmark cannot submit work.
internal sealed record OdbBatchDestination(string ItemId, string JobId, string Name, string Output)
{
    public static OdbBatchDestination From(RestartResultPlan plan) =>
        new(plan.TargetItemId, plan.TargetJobId, plan.TargetJobName, plan.FinalOutputOdb);

    public bool Matches(RestartResultPlan plan, bool allowNumbering)
    {
        if (ItemId != plan.TargetItemId || JobId != plan.TargetJobId || Name != plan.TargetJobName) return false;
        if (string.Equals(Output, plan.FinalOutputOdb, StringComparison.OrdinalIgnoreCase)) return true;
        // Graph creation reserves paths again. A competing file can change the
        // numeric suffix between preview and admission, never the target folder.
        return allowNumbering && (IsLaterOutput(Output, plan.FinalOutputOdb)
            || IsLaterOutput(plan.FinalOutputOdb, Output));
    }

    // Same sibling-number convention as odb_merge_core._is_later_output.
    private static bool IsLaterOutput(string planned, string actual)
    {
        if (!string.Equals(Path.GetDirectoryName(planned), Path.GetDirectoryName(actual),
                StringComparison.OrdinalIgnoreCase) || !string.Equals(Path.GetExtension(actual), ".odb",
                StringComparison.OrdinalIgnoreCase)) return false;
        var stem = Path.GetFileNameWithoutExtension(planned);
        var suffix = stem.LastIndexOf('_');
        var counter = 1;
        if (suffix > 0 && stem[..suffix].EndsWith("_joined", StringComparison.OrdinalIgnoreCase)
            && int.TryParse(stem.AsSpan(suffix + 1), NumberStyles.None, CultureInfo.InvariantCulture, out var number))
        {
            stem = stem[..suffix];
            counter = number;
        }
        var candidate = Path.GetFileNameWithoutExtension(actual);
        if (!candidate.StartsWith(stem + "_", StringComparison.OrdinalIgnoreCase)) return false;
        var digits = candidate[(stem.Length + 1)..];
        return int.TryParse(digits, NumberStyles.None, CultureInfo.InvariantCulture, out var next)
            && next > counter && digits == next.ToString("D3", CultureInfo.InvariantCulture);
    }

    public static bool MatchesOutput(RestartResultPlan plan, OdbResultBatchTarget result)
    {
        return result.TargetJobName == plan.TargetJobName &&
            (string.Equals(plan.FinalOutputOdb, result.OutputOdb, StringComparison.OrdinalIgnoreCase)
             || IsLaterOutput(plan.FinalOutputOdb, result.OutputOdb));
    }
}

internal sealed record OdbBatchBookmark(int Version, OdbResultBatchIdentity Identity, [property: JsonRequired] bool FromRestart,
    OdbBatchDestination[] Targets, [property: JsonRequired] bool IncludeHistory,
    [property: JsonRequired] bool CompressResult, [property: JsonRequired] bool CopyOriginal)
{
    public static OdbBatchBookmark Create(OdbResultBatchIdentity identity, bool fromRestart,
        IReadOnlyList<RestartResultPlan> plans, OdbResultBatchOptions options) =>
        new(1, identity, fromRestart, plans.Select(OdbBatchDestination.From).ToArray(),
            options.IncludeHistory, options.CompressResult, options.CopyOriginal);

    public void Validate()
    {
        if (Version != 1 || string.IsNullOrWhiteSpace(Identity.ClientRequestId)
            || Identity.ClientRequestId.Length > 128 || Identity.ClientRequestId.Any(char.IsControl)
            || (Identity.OperationId is { } id && !Guid.TryParseExact(id, "N", out _))
            || Targets is not { Length: > 0 } || (FromRestart && Targets.Length != 1)
            || Targets.Any(t => t is null || string.IsNullOrWhiteSpace(t.Name)
                || string.IsNullOrWhiteSpace(t.ItemId) || string.IsNullOrWhiteSpace(t.JobId)
                || !Path.IsPathFullyQualified(t.Output)
                || !string.Equals(Path.GetExtension(t.Output), ".odb", StringComparison.OrdinalIgnoreCase)))
            throw new InvalidDataException("合并恢复记录无效，已保留原文件。");
    }

    public void Verify(OdbResultBatchSnapshot snapshot)
    {
        if (Identity.ClientRequestId != snapshot.ClientRequestId
            || (Identity.OperationId is { } id && id != snapshot.OperationId)
            || IncludeHistory != snapshot.Options.IncludeHistory || CompressResult != snapshot.Options.CompressResult
            || CopyOriginal != snapshot.Options.CopyOriginal || Targets.Length != snapshot.Plans.Count
            || !Targets.Zip(snapshot.Plans).All(pair => pair.First.Matches(pair.Second,
                allowNumbering: !FromRestart && Identity.OperationId is null)))
            throw new InvalidDataException("合并批次的编号、目标、输出路径或选项不一致，已保留原恢复记录。");

        // The journal emits completed targets in plan order, omitting unfinished ones.
        var index = 0;
        foreach (var plan in snapshot.Plans)
        {
            if (index == snapshot.Results.Count) break;
            if (OdbBatchDestination.MatchesOutput(plan, snapshot.Results[index])) index++;
        }
        if (index != snapshot.Results.Count)
            throw new InvalidDataException("合并结果路径与计划目标不一致，未打开其他文件。");
    }

    public bool SameAs(OdbBatchBookmark other) =>
        this with { Targets = other.Targets } == other && Targets.SequenceEqual(other.Targets);
}

internal sealed class OdbBatchRecoveryStore(string profile)
{
    private readonly string _path = Path.Combine(profile, "odb-merge-pending.json");
    private RecoveryDraftFile<OdbBatchBookmark> Open() => new(_path, item => item.Validate());
    public OdbBatchBookmark? Current { get; private set; }

    private OdbBatchBookmark? Read()
    {
        // File.Exists would also return false for a directory or denied access.
        try
        {
            if ((File.GetAttributes(_path) & (FileAttributes.Directory | FileAttributes.ReparsePoint)) != 0)
                throw new IOException("合并恢复记录路径不是普通文件。");
        }
        catch (FileNotFoundException) { return null; }
        catch (DirectoryNotFoundException) { return null; }
        return Open().Load();
    }

    public OdbBatchBookmark? Load() => Current = Read();

    private async Task ReplaceAsync(OdbBatchBookmark? next)
    {
        var previous = Read();
        if (previous is null ? Current is not null : Current is null || !previous.SameAs(Current))
            throw new IOException("合并恢复记录已被更改。请重新打开工作台核对。");
        await Open().SaveAsync(next);
        Current = next;
    }

    public Task BeginAsync(OdbBatchBookmark bookmark)
    {
        if (Current is not null) throw new InvalidOperationException("请先核对未确认的合并任务。");
        return ReplaceAsync(bookmark);
    }

    public Task AcknowledgeAsync(OdbResultBatchSnapshot snapshot)
    {
        if (Current is not { } pending) return Task.CompletedTask;
        pending.Verify(snapshot);
        if (pending.Identity.OperationId is not null) return Task.CompletedTask;
        return ReplaceAsync(pending with
        {
            Identity = pending.Identity with { OperationId = snapshot.OperationId },
            Targets = snapshot.Plans.Select(OdbBatchDestination.From).ToArray(),
        });
    }

    public Task CompleteAsync() => Current is null ? Task.CompletedTask : ReplaceAsync(null);

    public async Task<string?> ArchiveAsync()
    {
        var file = Open();
        var path = Current is null ? await file.ArchiveAndClearAsync()
            : await file.ArchiveAndClearIfUnchangedAsync(Current);
        Current = null;
        return path;
    }
}
