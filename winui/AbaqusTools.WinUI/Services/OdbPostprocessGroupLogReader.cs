namespace AbaqusTools.WinUI.Services;

/// <summary>Only parent status polls accelerate. A slow worker must not keep the UI polling rapidly.</summary>
internal sealed class GroupQueuePollSchedule
{
    private (string Queue, string Group)? _target;
    private long _started;

    internal TimeSpan Interval(OdbPostprocessGroupQueueSnapshot queue, long nowMilliseconds)
    {
        if (!queue.IsCancelling && !queue.IsTransitioning)
        {
            _target = null;
            return TimeSpan.FromSeconds(1);
        }
        var target = (queue.OperationId, queue.CurrentGroupId);
        if (_target != target)
        {
            _target = target;
            _started = nowMilliseconds;
        }
        return nowMilliseconds - _started < 2000 ? TimeSpan.FromMilliseconds(100) : TimeSpan.FromSeconds(1);
    }
}

/// <summary>Live child logs are optional. Only the parent can establish completion or allow a new run.</summary>
internal sealed class OdbPostprocessGroupLogReader
{
    private sealed record Target(string QueueId, long Version, string GroupId, string ChildId);
    private Target? _pending;

    public static OdbPostprocessGroupQueueItem? TargetGroup(OdbPostprocessGroupQueueSnapshot queue) =>
        queue.CurrentGroupId.Length > 0
            ? queue.Groups.FirstOrDefault(item => item.GroupId == queue.CurrentGroupId)
            : queue.Groups.LastOrDefault(item => !string.IsNullOrEmpty(item.ChildOperationId));

    public static string Receipt(OdbPostprocessGroupQueueItem group) =>
        $"「{group.Name}」{group.Message}" +
        (group.SharingWarnings > 0 ? $" · {group.SharingWarnings} 个模型荷载分担有缺项" : "") +
        (group.ChildSummary is { } summary
            ? $"{Environment.NewLine}已保存的进度 · {summary.DisplayText()}" : "");

    // Called on the UI thread without awaiting in the parent polling loop.
    // A new target supersedes the old one, even when its HTTP request is slow.
    public async Task ReadAsync(OdbPostprocessGroupQueueSnapshot queue,
        Func<string, CancellationToken, Task<OdbPostprocessOperationSnapshot>> read,
        Func<OdbPostprocessGroupQueueSnapshot?> confirmedQueue,
        Action<OdbPostprocessGroupQueueItem, OdbPostprocessOperationSnapshot?> show)
    {
        if (queue.IsCancelling || queue.IsTransitioning) return;
        var group = TargetGroup(queue);
        if (group?.ChildOperationId is not { Length: > 0 } childId) return;
        var target = new Target(queue.OperationId, queue.Version, group.GroupId, childId);
        if (_pending == target) return;
        _pending = target;
        try
        {
            OdbPostprocessOperationSnapshot? child = null;
            try
            {
                using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(4));
                var candidate = await read(childId, deadline.Token);
                if (candidate.OperationId == childId && candidate.Request.ClientRequestId == "pgq:" + group.GroupId)
                    child = candidate;
            }
            catch (Exception)
            {
                // Restarted backends have no previous in-memory children.
                // Leave the parent timer, commands and shutdown tracking intact.
            }
            var current = confirmedQueue();
            if (!ReferenceEquals(_pending, target) || current?.OperationId != target.QueueId
                || current.Version != target.Version || TargetGroup(current) is not { } active
                || active.GroupId != target.GroupId || active.ChildOperationId != target.ChildId) return;
            show(active, child);
        }
        finally
        {
            if (ReferenceEquals(_pending, target)) _pending = null;
        }
    }
}
