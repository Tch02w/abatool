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

/// <summary>The percentage belongs to the running group. Only the parent can confirm overall success.</summary>
internal sealed record GroupQueueDisplay(string Phase, string Status, int? Percent)
{
    internal static GroupQueueDisplay From(OdbPostprocessGroupQueueSnapshot queue, OdbPostprocessOperationSnapshot? live = null)
    {
        var status = QueueStatus(queue.Status);
        if (queue.IsTerminal)
        {
            var counts = queue.Groups.CountBy(item => item.Status).ToDictionary();
            if (counts.Count == 1 && counts.TryGetValue(queue.Status, out var total))
            {
                var single = $"{total} 组{status}";
                return new(single, single, queue.Status == "succeeded" ? 100 : null);
            }
            var parts = counts.Select(pair => $"{(pair.Key == "succeeded" ? "成功" : QueueStatus(pair.Key))} {pair.Value} 组");
            var outcome = $"{status} · {string.Join(" · ", parts)}";
            return new(outcome, outcome, queue.Status == "succeeded" ? 100 : null);
        }
        if (queue.IsCancelling)
        {
            var stopping = queue.Status == "cancelling" ? "正在停止队列" : "正在取消当前组";
            return new($"{stopping} · 等待进程退出", stopping, null);
        }
        if (queue.IsTransitioning)
            status = queue.Groups.Any(item => item.Status == "queued") ? "正在准备下一组" : "正在汇总结果";
        if (!queue.IsActive || queue.CurrentGroupId.Length == 0) return new(status, status, null);

        var index = 0;
        foreach (var item in queue.Groups)
        {
            index++;
            if (item.GroupId != queue.CurrentGroupId) continue;
            var prefix = $"第 {index}/{queue.Groups.Count} 组";
            if (live?.OperationId != item.ChildOperationId) live = null;
            if (live is { IsTerminal: true })
                return new($"{prefix} · {item.Name} · 正在核对结果", $"{prefix} · 正在核对结果", null);
            var phase = live?.Progress.Phase ?? item.ChildSummary?.Phase;
            if (string.IsNullOrWhiteSpace(phase)) phase = QueueStatus(item.Status);
            if (!phase.StartsWith($"对比组 {item.Name} · ", StringComparison.Ordinal)
                && !phase.StartsWith($"{item.Name} · ", StringComparison.Ordinal))
                phase = $"{item.Name} · {phase}";
            var percent = live?.Progress.Percent ?? item.ChildSummary?.Percent;
            if (percent.HasValue) percent = Math.Clamp(percent.Value, 0, 100);
            var amount = percent.HasValue ? $" · {percent}%" : "";
            return new($"{prefix} · {phase}", $"{prefix}{amount} · {status}", percent);
        }
        return new(status, status, null);
    }

    internal static string QueueStatus(string state) => state switch {
        "queued" => "等待中", "running" => "运行中", "cancelling" => "正在取消", "suspended" => "已暂停，等待确认",
        "succeeded" => "已完成", "partial" => "部分完成", "failed" => "失败", "cancelled" => "已取消", "skipped" => "已跳过",
        "interrupted" => "已中断，需核对原执行", _ => state };
}

/// <summary>Live child logs are optional. Only the parent can establish completion or allow a new run.</summary>
internal sealed class OdbPostprocessGroupLogReader
{
    private sealed record Target(string QueueId, long Version, string GroupId, string ChildId);
    private Target? _pending;

    public static OdbPostprocessGroupQueueItem? TargetGroup(OdbPostprocessGroupQueueSnapshot queue, string? selection = null)
    {
        var groupId = queue.IsTerminal && selection is not null ? selection : queue.CurrentGroupId;
        return groupId.Length > 0
            ? queue.Groups.FirstOrDefault(item => item.GroupId == groupId)
            : queue.Groups.LastOrDefault(item => !string.IsNullOrEmpty(item.ChildOperationId));
    }

    public static string Receipt(OdbPostprocessGroupQueueItem group, bool showCheckpoint = true) =>
        $"「{group.Name}」{group.Message}" +
        (group.SharingWarnings > 0 ? $" · {group.SharingWarnings} 个模型荷载分担有缺项" : "") +
        (showCheckpoint && group.ChildSummary is { } summary
            ? $"{Environment.NewLine}已保存的进度 · {summary.DisplayText()}" : "");

    // Called on the UI thread without awaiting in the parent polling loop.
    // A new target supersedes the old one, even when its HTTP request is slow.
    public async Task ReadAsync(OdbPostprocessGroupQueueSnapshot queue,
        Func<string, CancellationToken, Task<OdbPostprocessOperationSnapshot>> read,
        Func<OdbPostprocessGroupQueueSnapshot?> confirmedQueue,
        Action<OdbPostprocessGroupQueueItem, OdbPostprocessOperationSnapshot?> show,
        string? selection = null)
    {
        if (queue.IsCancelling || queue.IsTransitioning) return;
        var group = TargetGroup(queue, selection);
        if (group?.ChildOperationId is not { Length: > 0 } childId)
        {
            _pending = null;
            if (queue.IsTerminal && group is not null) show(group, null);
            return;
        }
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
                || current.Version != target.Version || TargetGroup(current, selection) is not { } active
                || active.GroupId != target.GroupId || active.ChildOperationId != target.ChildId) return;
            show(active, child);
        }
        finally
        {
            if (ReferenceEquals(_pending, target)) _pending = null;
        }
    }
}
