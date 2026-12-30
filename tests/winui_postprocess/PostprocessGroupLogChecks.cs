using AbaqusTools.WinUI.Services;

internal static class PostprocessGroupLogChecks
{
    private static OdbPostprocessGroupQueueSnapshot Queue(long version, string groupId, string status = "running",
        string groupStatus = "running") => new()
    {
        OperationId = "parent", Version = version, Status = status,
        CurrentGroupId = status == "succeeded" ? "" : groupId,
        Groups = [new()
        {
            GroupId = groupId, Status = groupStatus, ChildOperationId = "op-" + groupId, Name = groupId, Message = "已记录",
            ChildSummary = new()
            {
                LogPosition = 513, LastLogAt = DateTimeOffset.UtcNow, LogSummary = "已发布成员结果",
                Phase = "提取与渲染", Percent = 76,
            },
        }],
    };

    private static OdbPostprocessOperationSnapshot Child(string groupId) => new()
    {
        OperationId = "op-" + groupId, Request = new() { ClientRequestId = "pgq:" + groupId },
        Logs = ["current group " + groupId],
    };

    internal static async Task RunAsync()
    {
        var reader = new OdbPostprocessGroupLogReader();
        var schedule = new GroupQueuePollSchedule();
        var cancelling = Queue(2, "A", groupStatus: "cancelling");
        var fast = TimeSpan.FromMilliseconds(100);
        var normal = TimeSpan.FromSeconds(1);
        if (schedule.Interval(Queue(1, "A"), 50) != normal || schedule.Interval(cancelling, 100) != fast
            || schedule.Interval(Queue(3, "A", groupStatus: "cancelling"), 2099) != fast
            || schedule.Interval(Queue(4, "A", "cancelling"), 2100) != normal
            || schedule.Interval(Queue(5, "B", "cancelling"), 2200) != fast
            || schedule.Interval(Queue(6, ""), 2210) != fast
            || schedule.Interval(Queue(6, "C"), 2250) != normal
            || Queue(7, "A", "suspended", "cancelling").IsCancelling)
            throw new InvalidOperationException("Cancel polling window was not bounded per active group.");
        var logRequests = 0;
        await reader.ReadAsync(cancelling, (_, _) => { logRequests++; return Task.FromResult(Child("A")); },
            () => cancelling, (_, _) => throw new InvalidOperationException("Cancellation phase overwritten."));
        if (logRequests != 0) throw new InvalidOperationException("Fast polls must not fetch child logs.");
        var displayed = new List<string>();
        OdbPostprocessGroupQueueSnapshot? current = null;
        void Show(OdbPostprocessGroupQueueItem group, OdbPostprocessOperationSnapshot? child) =>
            displayed.Add(child is null ? OdbPostprocessGroupLogReader.Receipt(group) : child.Logs.Single());

        foreach (var status in new[] { "succeeded", "suspended", "running" })
        {
            current = Queue(1, "A", status);
            await reader.ReadAsync(current, (_, _) => throw new ControlPlaneException("child missing"), () => current, Show);
            if (!displayed.Last().Contains("第 513 条") || !displayed.Last().Contains("已发布成员结果")
                || current.Status != status) throw new InvalidOperationException("Child error lost the parent receipt.");
        }
        var delayed = new TaskCompletionSource<OdbPostprocessOperationSnapshot>(TaskCreationOptions.RunContinuationsAsynchronously);
        var old = reader.ReadAsync(current!, (_, _) => delayed.Task, () => current, Show);
        if (old.IsCompleted) throw new InvalidOperationException("The fixture must hold the first child read.");
        var duplicate = false;
        await reader.ReadAsync(current!, (_, _) => { duplicate = true; return delayed.Task; }, () => current, Show);
        if (duplicate) throw new InvalidOperationException("Overlapping log polls were not coalesced.");
        current = Queue(2, "B");
        await reader.ReadAsync(current, (_, _) => Task.FromResult(Child("B")), () => current, Show);
        delayed.SetResult(Child("A"));
        await old;
        if (displayed.Count != 4 || displayed.Last() != "current group B")
            throw new InvalidOperationException("Late child response overwrote a newer group's log.");

        await reader.ReadAsync(current, (_, _) => Task.FromResult(Child("A")), () => current, Show);
        if (!displayed.Last().Contains("「B」")) throw new InvalidOperationException("Unrelated child log shown.");
        var lost = new TaskCompletionSource<OdbPostprocessOperationSnapshot>(TaskCreationOptions.RunContinuationsAsynchronously);
        var pending = reader.ReadAsync(current, (_, _) => lost.Task, () => current, Show);
        current = null;
        lost.SetException(new IOException("disconnected"));
        await pending;
        if (displayed.Count != 5) throw new InvalidOperationException("Unconfirmed parent accepted stale child details.");
        Console.WriteLine("Group queue log fallback, late response, request identity and unconfirmed-parent checks passed.");
    }
}
