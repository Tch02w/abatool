using AbaqusTools.WinUI.Services;

internal static class QueuedGroupSessionChecks
{
    private static OdbPostprocessGroupQueueSnapshot Queue(long version, string id = "parent",
        string target = "b", string status = "queued", double max = 100, bool force = false,
        string[]? paths = null, string parentStatus = "running", OdbOutputSelection? output = null, double? y = null)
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
                    SoilSectionCoordinate = y,
                    Run = new() { ClientRequestId = "fixed", ForceRescan = force, Groups = [plan],
                        OutputSelection = output, SoilSectionCoordinate = y },
                },
            ],
        };
    }

    private static void CheckMemberDraft()
    {
        var root = Path.GetFullPath("mock-queue");
        var a = Path.Combine(root, "first", "same.odb");
        var b = Path.Combine(root, "second", "same.odb");
        var c = Path.Combine(root, "third.odb");
        var plan = new OdbPostprocessRunCreateRequest
        {
            Root = root, ForceRescan = true, AnimationFps = 18,
            Jobs = [new() { Path = b, LoadDirection = "3" }, new() { Path = a, LoadDirection = "1" }],
            Groups = [new() { Name = "G", Id = "saved", Members = [a, b],
                LegendOverrides = new Dictionary<string, OdbLegendOverride> { ["PILE_U_MAG"] = new() { Maximum = 150 } } }],
        };
        var addition = new OdbPostprocessJobDraft { Path = c, LoadDirection = "1+3" };
        var draft = new OdbPendingGroupDraft(plan, [addition, new() { Path = b.ToUpperInvariant() }]);
        var rows = draft.Members;
        if (draft.IncludedCount != 2 || rows.Count != 3 || rows[2].Included
            || rows[0].RelativePath == rows[1].RelativePath || rows[0].FullPath != a || rows[1].FullPath != b)
            throw new Exception("The queued order, relative paths or optional candidates are incorrect.");
        var moved = rows[2];
        var changes = 0;
        moved.PropertyChanged += (_, _) => changes++;
        moved.Included = true;
        moved.Included = true;
        rows[0].Included = false;
        draft.Move(2, -1);
        draft.Move(1, -1);
        draft.Move(0, -1);
        draft.Move(-1, 1);
        draft.Move(2, 1);
        if (changes != 1 || rows[0] != moved || draft.IncludedCount != 2)
            throw new Exception("Selection must follow the member when reordering.");
        var edit = rows[2].Job.Clone();
        edit.RebarDiameterMm = 24;
        rows[2].ReplaceJob(edit);
        var request = draft.BuildRequest(root, "original")!;
        if (!request.Groups.Single().Members.SequenceEqual([c, b])
            || !request.Jobs.Select(j => j.Path).SequenceEqual([c, b])
            || !request.Jobs.Select(j => j.LoadDirection).SequenceEqual(["1+3", "3"])
            || request.Jobs[1].RebarDiameterMm != 24 || request.Groups[0].Id != "original"
            || request.Groups[0].LegendOverrides["PILE_U_MAG"].Maximum != 150
            || request.AnimationFps != 18 || !request.ForceRescan)
            throw new Exception("Reordering must preserve per-member settings and frozen output options.");
        edit.RebarDiameterMm = 19;
        moved.Job.LoadDirection = "1";
        if (plan.Jobs[0].RebarDiameterMm != 32 || addition.LoadDirection != "1+3" ||
            request.Jobs[0].LoadDirection != "1+3" || rows[2].Job.RebarDiameterMm != 24)
            throw new Exception("Pending edits leaked into another snapshot.");
        foreach (var row in rows) row.Included = false;
        if (draft.BuildRequest(root, "original") is not null)
            throw new Exception("An empty selection needs skip confirmation.");
        rows[1].Included = true;
        if (draft.BuildRequest(root, "original")!.Jobs.Single().Path != a)
            throw new Exception("Returning from skip must keep members available.");
        var restored = new OdbPendingGroupDraft(plan, [addition]).BuildRequest(root, "saved")!;
        if (!restored.Groups[0].Members.SequenceEqual([a, b]) || restored.Jobs[1].RebarDiameterMm != 32)
            throw new Exception("Reset must recover the saved order and parameters.");
        var solo = plan with { Groups = [plan.Groups[0] with { Standalone = true, Members = [a] }], Jobs = [plan.Jobs[1]] };
        if (new OdbPendingGroupDraft(solo, [addition]).Members.Count != 1)
            throw new Exception("A standalone model cannot absorb other candidates.");
        Console.WriteLine("Pending membership, per-path settings, reset and skip checks passed.");
    }

    private static async Task CheckSameCountConflictsAsync()
    {
        static OdbOutputSelection Fields(int axis = 1, string still = "PILE_CON_S_MISES", string gif = "PILE_U_MAG") =>
            new() { Data = [$"RF{axis}", "RF3", $"U{axis}", "U3"], StaticFields = [still], AnimationFields = [gif] };

        var soil = Fields(still: "SOIL_S33_XZ");
        var frozen = Queue(1, output: soil, y: 0);
        var soilEdit = new OdbPendingGroupEdit(frozen, frozen.Groups[1]);
        if (soilEdit.BlockReason(Queue(2, output: soil, y: 0)) is not null ||
            soilEdit.BlockReason(Queue(3, output: soil, y: -2.75))?.Contains("设置已变化", StringComparison.Ordinal) != true)
            throw new Exception("Changing only the soil section must invalidate a stale pending edit.");
        var original = Queue(1, output: Fields());
        var entry = original.Groups[1];
        var edit = new OdbPendingGroupEdit(original, entry);
        var current = Queue(2, output: Fields());
        if (edit.BlockReason(current) is not null)
            throw new Exception("Reloading the same output variables must not block a pending edit.");
        foreach (var replacement in new[] { Fields(axis: 2), Fields(still: "PILE_U_MAG"), Fields(gif: "PILE_CON_S_MISES") })
        {
            var changed = Queue(3, output: replacement);
            if (edit.BlockReason(changed)?.Contains("设置已变化", StringComparison.Ordinal) != true)
                throw new Exception("Equal counts concealed a change to the open group's variables.");

            int sends = 0;
            try
            {
                await OdbQueuedGroupSession.SavePendingAsync(original, entry, current, _ =>
                {
                    sends++;
                    throw new ControlPlaneException("changed", "POSTPROCESS_QUEUE_CONFLICT", statusCode: 409);
                }, () => Task.FromResult(changed));
                throw new Exception("A stale plan replaced another selection with the same counts.");
            }
            catch (InvalidOperationException error) when (error.Message.Contains("设置已变化", StringComparison.Ordinal))
            {
                if (sends != 1) throw new Exception("A stale plan was submitted again after refresh.");
            }
        }
        Console.WriteLine("Pending data, still and animation changes with equal counts block stale retries.");
    }

    internal static async Task RunAsync()
    {
        CheckMemberDraft();
        await CheckSameCountConflictsAsync();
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
        var edit = new OdbPendingGroupEdit(first, entry);
        if (edit.BlockReason(first) is not null || edit.BlockReason(Queue(2)) is not null)
            throw new Exception("Unrelated progress must leave the target editable.");
        foreach (var (observed, text) in new (OdbPostprocessGroupQueueSnapshot?, string)[]
        {
            (null, "待确认"), (Queue(0), "待确认"),
            (Queue(2, id: "different"), "队列或目标组"), (Queue(2, target: "other"), "队列或目标组"),
            (Queue(2, max: 150), "设置已变化"), (Queue(2, paths: ["two", "one"]), "设置已变化"),
            (Queue(2, force: true), "设置已变化"), (Queue(2, parentStatus: "suspended"), "暂停"),
            (Queue(2, parentStatus: "cancelling"), "停止"), (Queue(2, status: "running"), "开始执行"),
            (Queue(3, status: "skipped"), "已跳过"), (Queue(3, status: "interrupted"), "中断"),
            (Queue(3, status: "cancelled"), "取消"), (Queue(3, status: "failed"), "失败"),
            (Queue(3, status: "succeeded", parentStatus: "succeeded"), "已完成"),
        })
        {
            if (edit.BlockReason(observed)?.Contains(text, StringComparison.Ordinal) != true)
                throw new Exception($"Missing pending dialog status: {text}.");
        }
        Console.WriteLine("Pending dialog status and unrelated group progress checks passed.");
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
