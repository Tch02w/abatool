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

    private static async Task CheckQueueDisplayAsync()
    {
        var first = Queue(1, "A", groupStatus: "succeeded").Groups.Single();
        var second = Queue(1, "B", groupStatus: "failed").Groups.Single();
        var mixed = new OdbPostprocessGroupQueueSnapshot
        {
            OperationId = "mixed", Version = 3, Status = "partial", Groups = [first, second],
        };
        var selection = new OdbQueuedGroupSession();
        if (selection.Resolve(mixed) != "B")
            throw new Exception("Partial queue did not select the failed group by default.");
        selection.Select(mixed, "A");
        if (selection.Resolve(mixed) != "A") throw new Exception("Failed group replaced manual selection.");
        var display = GroupQueueDisplay.From(mixed, new() { Status = "succeeded" });
        if (display.Phase != "部分完成 · 成功 1 组 · 失败 1 组" || display.Status != display.Phase || display.Percent != null)
            throw new Exception("Partial parent inherited the last worker percentage or lost outcome counts.");
        var active = new OdbPostprocessGroupQueueSnapshot
        {
            OperationId = "mixed", Version = 2, Status = "running", CurrentGroupId = "B",
            Groups = [first, Queue(1, "B").Groups.Single()],
        };
        var live = GroupQueueDisplay.From(active, new()
        {
            OperationId = "op-B", Status = "running", Progress = new() { Phase = "对比组 B · 正在准备预扫描", Percent = 2 },
        });
        var confirming = GroupQueueDisplay.From(active, new() { OperationId = "op-B", Status = "failed" });
        if (confirming.Status != "第 2/2 组 · 正在核对结果" || confirming.Percent != null
            || GroupQueueDisplay.From(active, new() { OperationId = "op-A", Status = "failed" }).Percent != 76
            || GroupQueueDisplay.From(Queue(3, "A", "failed", "failed")).Status != "1 组失败")
            throw new Exception("An unconfirmed/old worker status conflicted with parent progress.");
        if (live.Phase != "第 2/2 组 · 对比组 B · 正在准备预扫描" || live.Percent != 2
            || live.Status != "第 2/2 组 · 2% · 运行中" || GroupQueueDisplay.From(active).Percent != 76
            || OdbPostprocessGroupLogReader.TargetGroup(active, "A")?.GroupId != "B")
            throw new Exception("Worker phase/percentage did not follow current group.");
        if (GroupQueueDisplay.From(Queue(1, "A", "succeeded", "succeeded")).Percent != 100
            || GroupQueueDisplay.From(Queue(1, "A", "cancelled", "cancelled")).Percent != null
            || GroupQueueDisplay.From(Queue(1, "A", "failed", "failed")).Percent != null
            || GroupQueueDisplay.From(Queue(1, "A", "suspended", "interrupted")).Percent != null
            || GroupQueueDisplay.From(Queue(1, "A", groupStatus: "cancelling")).Status != "正在取消当前组"
            || GroupQueueDisplay.From(Queue(1, "")).Status != "正在汇总结果")
            throw new Exception("Parent outcome or transition was presented as worker progress.");

        var reader = new OdbPostprocessGroupLogReader();
        var seen = new List<string>();
        void Show(OdbPostprocessGroupQueueItem item, OdbPostprocessOperationSnapshot? op) =>
            seen.Add($"{item.GroupId}:{op?.OperationId}");
        var delayed = new TaskCompletionSource<OdbPostprocessOperationSnapshot>();
        var old = reader.ReadAsync(mixed, (_, _) => delayed.Task, () => mixed, Show, "B");
        await reader.ReadAsync(mixed, (_, _) => Task.FromResult(Child("A")), () => mixed, Show, "A");
        delayed.SetResult(Child("B"));
        await old;
        var skipped = new OdbPostprocessGroupQueueSnapshot
        {
            OperationId = "skipped", Version = 1, Status = "partial",
            Groups = [first, new() { GroupId = "C", Status = "skipped" }],
        };
        await reader.ReadAsync(skipped, (_, _) => throw new Exception("No worker"), () => skipped, Show, "C");
        if (!seen.SequenceEqual(["A:op-A", "C:"]))
            throw new Exception("A late or unrelated worker replaced the selected terminal receipt.");
    }

    internal static async Task RunAsync()
    {
        await CheckQueueDisplayAsync();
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
