using AbaqusTools.WinUI.Services;

internal static class PostprocessGroupLogChecks
{
    private static OdbPostprocessGroupQueueSnapshot Queue(long version, string groupId, string status = "running") => new()
    {
        OperationId = "parent", Version = version, Status = status,
        CurrentGroupId = status == "succeeded" ? "" : groupId,
        Groups = [new()
        {
            GroupId = groupId, ChildOperationId = "op-" + groupId, Name = groupId, Message = "已记录",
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
