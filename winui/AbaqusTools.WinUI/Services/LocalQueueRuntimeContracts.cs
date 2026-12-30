using System.Text.Json.Serialization;

namespace AbaqusTools.WinUI.Services;

internal sealed class LocalQueueControlRequest
{
    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; } = 1;

    [JsonPropertyName("action")]
    public string Action { get; init; } = string.Empty;

    [JsonPropertyName("maxParallel")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public int? MaxParallel { get; init; }

    [JsonPropertyName("existingResultPolicy")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ExistingResultPolicy { get; init; }

    [JsonPropertyName("itemIds")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public IReadOnlyList<string>? ItemIds { get; init; }

    [JsonPropertyName("attemptId")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? AttemptId { get; init; }

    [JsonPropertyName("archiveOperationId")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ArchiveOperationId { get; init; }

    [JsonPropertyName("confirmationId")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public string? ConfirmationId { get; init; }
}

public sealed class QueueTerminationTarget
{
    public required string ItemId { get; init; }
    public required string AttemptId { get; init; }
    public required string JobName { get; init; }
    public required string InpPath { get; init; }
    public bool ArchiveOnly { get; init; }
}

public sealed class QueueTerminationPreview
{
    public required int SchemaVersion { get; init; }
    public required string ConfirmationId { get; init; }
    public required bool SchedulingActive { get; init; }
    public required IReadOnlyList<QueueTerminationTarget> Pending { get; init; }
    public required IReadOnlyList<QueueTerminationTarget> Running { get; init; }
    public required int UntouchedCount { get; init; }

    public void Validate()
    {
        var ids = new HashSet<string>(StringComparer.Ordinal);
        if (SchemaVersion != 1 || string.IsNullOrWhiteSpace(ConfirmationId) || UntouchedCount < 0
            || Pending is null || Running is null || Pending.Concat(Running).Any(target =>
                target is null || string.IsNullOrWhiteSpace(target.ItemId) || string.IsNullOrWhiteSpace(target.JobName)
                || target.InpPath is null || !ids.Add(target.ItemId)) || Running.Any(target => string.IsNullOrWhiteSpace(target.AttemptId)))
            throw new ControlPlaneException("无法核对整队终止的作业范围，请重新读取队列。");
    }

    public bool HasWork => SchedulingActive || Pending.Count > 0 || Running.Count > 0;

    public string Describe()
    {
        var lines = new List<string>();
        if (SchedulingActive) lines.Add("将停止后续调度。");
        static string PathKey(QueueTerminationTarget item) => item.InpPath.Trim().Replace('/', '\\');
        var repeatedNames = Pending.Concat(Running).GroupBy(item => item.JobName, StringComparer.OrdinalIgnoreCase)
            .Where(group => group.Count() > 1).ToDictionary(group => group.Key,
                group => group.ToLookup(PathKey, StringComparer.OrdinalIgnoreCase), StringComparer.OrdinalIgnoreCase);
        string TargetLabel(QueueTerminationTarget item)
        {
            if (!repeatedNames.TryGetValue(item.JobName, out var paths)) return item.JobName;
            if (string.IsNullOrWhiteSpace(item.InpPath)) return $"{item.JobName} · 输入路径不可用 · 作业标识 {item.ItemId}";
            var label = $"{item.JobName} · {item.InpPath}";
            return paths[PathKey(item)].Count() > 1 ? $"{label} · 作业标识 {item.ItemId}" : label;
        }
        void AddGroup(string label, IEnumerable<QueueTerminationTarget> targets)
        {
            var names = targets.Select(TargetLabel).ToArray();
            if (names.Length > 0) lines.Add($"{label}（{names.Length}）{Environment.NewLine}{string.Join(Environment.NewLine, names)}");
        }
        AddGroup("取消待运行或等待前置的作业", Pending);
        AddGroup("请求终止运行中的作业", Running.Where(item => !item.ArchiveOnly));
        AddGroup("请求取消正在进行的归档", Running.Where(item => item.ArchiveOnly));
        if (UntouchedCount > 0) lines.Add($"其余 {UntouchedCount} 个正式作业保持原状态。");
        return string.Join(Environment.NewLine + Environment.NewLine, lines);
    }
}

public sealed class QueueTerminationReceipt
{
    public required int SchemaVersion { get; init; }
    public required string ConfirmationId { get; init; }
    public required string Status { get; init; }
    public required int PendingCancelled { get; init; }
    public required int TerminationRequested { get; init; }
    public required int UntouchedCount { get; init; }
}

internal sealed record LocalQueueCommandState(bool Active, IReadOnlyList<string> ActiveItemIds,
    bool HasPendingTerminationTargets)
{
    public static LocalQueueCommandState FromRuntime(LocalQueueRuntimeSnapshot value) =>
        new(value.Active, value.ActiveItemIds, value.Queue.QueueItems.Any(
            item => !item.IsExternal && item.Status is "待运行" or "等待前置"));
}

internal sealed class LocalQueueCommandResponse
{
    public int SchemaVersion { get; init; }
    public bool RefreshPending { get; init; }
    public bool? Active { get; init; }
    public IReadOnlyList<string>? ActiveItemIds { get; init; }
    public bool? HasPendingTerminationTargets { get; init; }

    public LocalQueueCommandState? Read()
    {
        if (SchemaVersion == 1 && RefreshPending) return null;
        if (SchemaVersion != 1 || Active is not bool active || HasPendingTerminationTargets is not bool pending
            || ActiveItemIds is null || ActiveItemIds.Any(string.IsNullOrWhiteSpace))
            throw new ControlPlaneException("控制面返回了无效的队列菜单状态。");
        return new(active, ActiveItemIds, pending);
    }
}

// Only the original validated GET result can supply a conditional read.
public abstract class ConditionalResponse
{
    internal System.Net.Http.Headers.EntityTagHeaderValue? ResponseTag { get; set; }
}

public abstract class JobOverviewResponse : ConditionalResponse
{
    internal string? OverviewLogFor { get; set; }
}

public sealed class LocalQueueRuntimeSnapshot : JobOverviewResponse
{
    [JsonPropertyName("revision")]
    public string Revision { get; init; } = "";

    [JsonPropertyName("baseRevision")]
    public string? BaseRevision { get; init; }

    [JsonPropertyName("unchanged")]
    public bool Unchanged { get; init; }

    [JsonPropertyName("candidateOrder")]
    public string[]? CandidateOrder { get; init; }

    [JsonPropertyName("queueOrder")]
    public string[]? QueueOrder { get; init; }

    // Stage both lists before changing anything. A missing ID or stale baseline
    // must never remove rows, change selection, or overwrite the current view.
    internal bool TryApplyChanges(string requested, IReadOnlyList<JobQueueItem> candidates,
        IReadOnlyList<JobQueueItem> formal)
    {
        if (SchemaVersion != 1 || string.IsNullOrEmpty(Revision)
            || !System.Text.RegularExpressions.Regex.IsMatch(Revision, @"^[0-9a-f]{32}-[1-9][0-9]{0,18}$"))
            return false;
        if (Unchanged) return Revision == requested && BaseRevision is null;
        if (Queue is not { SchemaVersion: 1, Candidates: not null, QueueItems: not null }) return false;
        if (BaseRevision is null)
            return CandidateOrder is null && QueueOrder is null && ValidFull(Queue.Candidates, Queue.CandidateCount)
                && ValidFull(Queue.QueueItems, Queue.QueueCount);
        // A patch can only advance one revision in the same backend process.
        if (BaseRevision != requested || requested.Length < 34
            || !Revision.AsSpan(0, 33).SequenceEqual(requested.AsSpan(0, 33))
            || !long.TryParse(requested.AsSpan(33), out var before)
            || !long.TryParse(Revision.AsSpan(33), out var after) || after - 1 != before)
            return false;
        var nextCandidates = Merge(candidates, Queue.Candidates, CandidateOrder, Queue.CandidateCount);
        var nextItems = Merge(formal, Queue.QueueItems, QueueOrder, Queue.QueueCount);
        if (nextCandidates is null || nextItems is null) return false;
        Queue.Candidates = nextCandidates;
        Queue.QueueItems = nextItems;
        return true;
    }

    private static bool ValidFull(IReadOnlyList<JobQueueItem> rows, int count)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        return rows.Count == count && rows.All(row => row is not null && !string.IsNullOrWhiteSpace(row.ItemId)
            && seen.Add(row.ItemId) && row.Index == seen.Count);
    }

    private static IReadOnlyList<JobQueueItem>? Merge(IReadOnlyList<JobQueueItem> previous,
        IReadOnlyList<JobQueueItem> updates, string[]? order, int count)
    {
        if ((order?.Length ?? previous.Count) != count) return null;
        if (order is null && updates.Count == 0) return previous.ToArray();
        var rows = previous.ToDictionary(row => row.ItemId, StringComparer.Ordinal);
        var changed = new HashSet<string>(StringComparer.Ordinal);
        foreach (var row in updates)
        {
            if (row is null || string.IsNullOrWhiteSpace(row.ItemId) || !changed.Add(row.ItemId)) return null;
            rows[row.ItemId] = row;
        }
        var result = new JobQueueItem[count];
        for (var index = 0; index < count; index++)
        {
            var id = order is null ? previous[index].ItemId : order[index];
            if (string.IsNullOrWhiteSpace(id) || !rows.Remove(id, out var row)) return null;
            if (changed.Remove(id) && row.Index != index + 1) return null;
            result[index] = row.WithIndex(index + 1);
        }
        return changed.Count == 0 ? result : null;
    }

    [JsonPropertyName("refreshPending")]
    public bool RefreshPending { get; init; }

    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; }

    [JsonPropertyName("active")]
    public bool Active { get; init; }

    [JsonPropertyName("stopRequested")]
    public bool StopRequested { get; init; }

    [JsonPropertyName("schedulerMessage")]
    public string SchedulerMessage { get; init; } = string.Empty;

    [JsonPropertyName("maxParallel")]
    public int MaxParallel { get; init; }

    [JsonPropertyName("existingResultPolicy")]
    public string ExistingResultPolicy { get; init; } = string.Empty;

    [JsonPropertyName("startedAt")]
    public DateTimeOffset? StartedAt { get; init; }

    [JsonPropertyName("activeItemIds")]
    public IReadOnlyList<string> ActiveItemIds { get; init; } = [];

    [JsonPropertyName("operations")]
    public IReadOnlyList<LocalJobRuntimeOperation> Operations { get; init; } = [];

    [JsonPropertyName("queue")]
    public JobQueueSnapshot Queue { get; init; } = new();
}

public sealed class LocalJobRuntimeOperation
{
    [JsonPropertyName("attemptId")]
    public string AttemptId { get; init; } = string.Empty;
    [JsonPropertyName("itemId")]
    public string ItemId { get; init; } = string.Empty;

    [JsonPropertyName("jobName")]
    public string JobName { get; init; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; init; } = string.Empty;

    [JsonPropertyName("phase")]
    public string Phase { get; init; } = string.Empty;

    [JsonPropertyName("message")]
    public string Message { get; init; } = string.Empty;

    [JsonPropertyName("detail")]
    public string Detail { get; init; } = string.Empty;

    [JsonPropertyName("progress")]
    public int Progress { get; init; }

    [JsonPropertyName("startedAt")]
    public DateTimeOffset StartedAt { get; init; }

    [JsonPropertyName("finishedAt")]
    public DateTimeOffset? FinishedAt { get; init; }

    [JsonPropertyName("active")]
    public bool Active { get; init; }

    [JsonPropertyName("paused")]
    public bool Paused { get; init; }

    [JsonPropertyName("archiveOnly")]
    public bool ArchiveOnly { get; init; }

    [JsonPropertyName("archiveOperationId")]
    public string ArchiveOperationId { get; init; } = string.Empty;

    [JsonIgnore]
    public bool IsArchiving => ArchiveOnly || Phase is "archiving" or "archive_cancelling";

    [JsonPropertyName("logs")]
    public IReadOnlyList<string> Logs { get; init; } = [];

    [JsonPropertyName("logsOmitted")]
    public bool LogsOmitted { get; init; }
}
