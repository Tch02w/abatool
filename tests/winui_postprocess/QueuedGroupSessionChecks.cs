using AbaqusTools.WinUI.Services;

internal static class QueuedGroupSessionChecks
{
    private static OdbPostprocessGroupQueueSnapshot Queue(long version, string id = "parent",
        string target = "b", string status = "queued", double max = 100, bool force = false,
        string[]? paths = null, string parentStatus = "running")
    {
        paths ??= ["one", "two"];
        OdbPostprocessGroupDraft plan = new()
        {
            Name = "same name", Members = paths,
            LegendOverrides = new Dictionary<string, OdbLegendOverride> { ["PILE_U_MAG"] = new() { Maximum = max } },
        };
        return new()
        {
            OperationId = id, Version = version, CurrentGroupId = "a", Status = parentStatus,
            Groups = [
                new() { GroupId = "a", Status = "running" },
                new()
                {
                    GroupId = target, Status = status, Name = plan.Name, Members = plan.Members,
                    Run = new() { ClientRequestId = "fixed", ForceRescan = force, Groups = [plan] },
                },
            ],
        };
    }

    internal static async Task RunAsync()
    {
        var selection = new OdbQueuedGroupSession();
        var first = Queue(1);
        if (selection.Resolve(first) != "a") throw new Exception("No saved entry must follow the active group.");
        static string Label(OdbPostprocessGroupQueueItem row, int number) => $"{number}. {row.Status}";
        var active = selection.UpdateChoices(first, Label);
        var pending = selection.Choices[1];
        var changes = 0;
        var notifications = 0;
        selection.Choices.CollectionChanged += (_, _) => changes++;
        pending.PropertyChanged += (_, args) => { if (args.PropertyName == "Label") notifications++; };
        selection.UpdateChoices(Queue(2), Label);
        selection.UpdateChoices(Queue(3, status: "running"), Label);
        if (changes != 0 || notifications != 1 || pending.Label != "2. running"
            || selection.Choices[1] != pending || selection.Choices[0] != active)
            throw new Exception("A status-only update invalidated a queue item or notified unchanged labels.");
        selection.UpdateChoices(Queue(4, id: "new"), Label);
        if (selection.Choices[0] == active || selection.Choices[1] == pending)
            throw new Exception("A different queue reused the previous menu items.");
        selection.Select(first, "b");
        var saved = new Dictionary<string, string>();
        selection.Capture(saved);
        var reopened = new OdbQueuedGroupSession();
        reopened.Restore(saved);
        if (reopened.Resolve(Queue(2, status: "succeeded")) != "b"
            || reopened.Resolve(Queue(2, id: "another")) != "a"
            || reopened.Resolve(Queue(2, target: "replacement")) != "a")
            throw new Exception("Selection must survive status changes without crossing queue or group identity.");

        var sent = new List<long>();
        var entry = first.Groups[1];
        var result = await OdbQueuedGroupSession.SavePendingAsync(first, entry, Queue(2), version =>
        {
            sent.Add(version);
            if (version == 2)
                throw new ControlPlaneException("changed", "POSTPROCESS_QUEUE_CONFLICT", statusCode: 409);
            return Task.FromResult(Queue(4));
        }, () => Task.FromResult(Queue(3)));
        if (result.Version != 4 || !sent.SequenceEqual([2L, 3L]))
            throw new Exception("An unchanged queued draft should survive another group's transition.");
        foreach (var conflict in new[] {
            Queue(2, max: 150), Queue(2, force: true), Queue(2, paths: ["two", "one"]),
            Queue(2, target: "another"), Queue(2, id: "other"), Queue(2, status: "running"),
            Queue(2, parentStatus: "suspended"), Queue(2, parentStatus: "cancelling"),
        })
        {
            try
            {
                await OdbQueuedGroupSession.SavePendingAsync(first, entry, conflict,
                    _ => throw new Exception("A changed entry was overwritten."), () => throw new Exception());
                throw new Exception("Expected a pending edit conflict.");
            }
            catch (InvalidOperationException) { }
        }
        foreach (var error in new Exception[] {
            new TimeoutException(), new ControlPlaneException("other", "OTHER", statusCode: 409),
            new ControlPlaneException("stale", "POSTPROCESS_QUEUE_CONFLICT", statusCode: 409),
        })
        {
            var requests = 0;
            try
            {
                await OdbQueuedGroupSession.SavePendingAsync(first, entry, first,
                    _ => { requests++; throw error; }, () => Task.FromResult(Queue(1)));
                throw new Exception("Unverified command accepted.");
            }
            catch (Exception e) when (ReferenceEquals(e, error)) { }
            if (requests != 1) throw new Exception("An ambiguous or same-version failure was retried.");
        }
        Console.WriteLine("Pending group recovery, conflict detection and bounded retry checks passed.");
    }
}
