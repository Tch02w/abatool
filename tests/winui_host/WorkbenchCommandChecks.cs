using AbaqusTools.WinUI.Services;

internal static class WorkbenchCommandChecks
{
    public static async Task RunAsync()
    {
        var state = new WorkbenchCommandState();
        var count = 0;
        void Check(bool value, string label) { if (!value) throw new Exception(label); count++; }
        QueueRevisionChecks.Run(Check);
        RemoteServersSnapshot Remote(string profile, string status = "connected", bool busy = false) => new()
        { Connection = new() { ProfileName = profile, Status = status, IsBusy = busy },
            Profiles = [new() { ProfileName = profile }] };
        Check(!state.CanStartQueue && !state.CanStopQueue && !state.CanUseRemote, "Unknown state enabled commands");
        var before = state.QueueRevision;
        state.ApplyQueue(new() { Active = false });
        Check(state.CanStartQueue && !state.CanStopQueue && state.CanEditQueueOptions, "Idle queue commands");
        Check(!state.QueueObservationIsCurrent(before), "Old observation accepted after newer snapshot");
        before = state.QueueRevision;
        state.SetQueueBusy(true);
        Check(!state.CanStartQueue && !state.CanStopQueue && !state.CanEditQueueOptions, "Mutation did not lock queue commands");
        Check(!state.QueueObservationIsCurrent(before), "Pre-mutation read could overwrite mutation");
        state.ApplyQueue(new() { Active = true, ActiveItemIds = ["running", "running-2"] });
        Check(!state.CanStopQueue, "Snapshot unlocked pending mutation");
        state.SetQueueBusy(false);
        Check(state.CanStopQueue && !state.CanStartQueue && !state.CanTerminateSelected, "Active queue commands");
        state.SelectQueueItems(["finished"]);
        Check(!state.CanTerminateSelected, "Completed selection allowed termination");
        state.SelectQueueItems(["finished", "running"]);
        Check(state.CanTerminateSelected && state.SelectedActiveIds.SequenceEqual(["running"]), "Termination included non-running item");
        state.ApplyQueue(new() { Active = false, ActiveItemIds = ["running"] });
        Check(state.CanStartQueue && !state.CanStopQueue && state.CanTerminateSelected, "Stopped scheduling hid running job termination");
        state.InvalidateQueue();
        Check(!state.CanStartQueue && !state.CanTerminateSelected, "Read failure left stale actions enabled");
        state.ApplyQueue(new() { Active = false });
        Check(state.CanStartQueue && !state.CanTerminateSelected, "Recovery did not clear finished active IDs");

        state.ApplyRemote(Remote("alpha"));
        Check(state.CanUseRemote && state.CanUseSelectedRemote("alpha") && !state.CanUseSelectedRemote("beta"), "Server identity mismatch");
        var remoteBefore = state.RemoteRevision;
        state.SetResourceBusy(true);
        Check(!state.CanUseRemote && !state.CanRefreshLocal && !state.RemoteObservationIsCurrent(remoteBefore), "Transfer/action busy guard");
        state.ApplyRemote(Remote("alpha"));
        Check(!state.CanUseRemote, "Snapshot unlocked local remote action");
        state.SetResourceBusy(false);
        remoteBefore = state.RemoteRevision;
        state.SetRemoteRefreshBusy(true);
        Check(!state.CanUseRemote && state.CanRefreshLocal && !state.ResourceBusy,
            "Background SSH refresh blocked unrelated local/profile interaction");
        Check(!state.RemoteObservationIsCurrent(remoteBefore), "Background refresh failed to invalidate older observation");
        state.SetRemoteRefreshBusy(false);
        state.ApplyRemote(Remote("alpha", busy: true));
        Check(!state.CanUseRemote, "Published SSH activity ignored");
        state.ApplyRemote(Remote("alpha", "confirmationRequired"));
        Check(!state.CanUseRemote && state.CanRefreshLocal, "Fingerprint confirmation treated as connected");
        state.ApplyRemote(Remote("alpha", "disconnected"));
        Check(!state.CanUseSelectedRemote("alpha"), "Disconnected refresh would fall back to local action");
        state.ApplyRemote(Remote("beta"));
        Check(state.CanUseRemote && !state.CanUseSelectedRemote("alpha"), "Connection changed while menu awaited page");
        state.InvalidateRemote();
        Check(!state.CanUseRemote && state.CanRefreshLocal, "Remote observation failure broke local refresh or enabled disconnect");
        state.ApplyRemote(Remote("beta"));
        await CheckLocalRefreshAsync(state, Check);
        before = state.QueueRevision; remoteBefore = state.RemoteRevision;
        state.SetLocked(true);
        Check(!state.CanStartQueue && !state.CanUseRemote && !state.CanRefreshLocal
            && !state.QueueObservationIsCurrent(before) && !state.RemoteObservationIsCurrent(remoteBefore), "Close/reset did not lock both sources");
        state.SetLocked(false);
        Check(state.CanStartQueue && state.CanUseRemote && state.CanRefreshLocal, "Cancelled close did not restore commands");
        var notifications = 0;
        state.Changed += () => notifications++;
        state.SetResourceBusy(false); state.SetQueueBusy(false); state.SetLocked(false);
        Check(notifications == 0, "Unchanged busy flags recursively notified UI listeners");
        before = state.QueueRevision;
        for (var index = 0; index < 100; index++)
            state.ApplyQueue(new() { Active = false, MaxParallel = index + 1,
                SchedulerMessage = $"observation {index}", Queue = new() { CapturedAt = DateTimeOffset.UtcNow } });
        Check(notifications == 0, "Unchanged queue actions notified the toolbar on every poll");
        Check(state.QueueRevision == before + 100 && !state.QueueObservationIsCurrent(before),
            "Suppressing unchanged UI notifications accepted an older observation");
        state.ApplyQueue(new() { Active = true, ActiveItemIds = ["running", "running-2"] });
        Check(notifications == 1 && state.CanStopQueue && state.CanTerminateSelected,
            "Changed running state did not notify queue controls");
        state.ApplyQueue(new() { Active = true, ActiveItemIds = ["running-2", "running"] });
        Check(notifications == 1 && state.SelectedActiveIds.SequenceEqual(["running"]),
            "Reordered active IDs unnecessarily notified controls or changed the target");
        state.ApplyQueue(new() { Active = true, ActiveItemIds = ["running-2"] });
        Check(notifications == 2 && !state.CanTerminateSelected,
            "A completed selected job left its termination command enabled");
        before = state.QueueRevision;
        state.InvalidateQueue(); state.InvalidateQueue();
        Check(notifications == 3 && !state.CanStopQueue,
            "Repeated unavailable observations re-notified an already unavailable queue");
        Check(state.QueueRevision == before + 2 && !state.QueueObservationIsCurrent(before),
            "Unavailable observations lost their stale-response fence");
        state.ApplyQueue(new() { Active = true, ActiveItemIds = ["running-2"] });
        Check(notifications == 4 && state.CanStopQueue,
            "Recovery to the same runtime state did not restore queue controls");
        var entire = new WorkbenchCommandState();
        Check(!entire.CanTerminateEntireQueue, "Unknown queue enabled whole-queue termination");
        entire.ApplyQueue(new() { Queue = new() { QueueItems = [new() { IsExternal = true, Status = "待运行" },
            new() { Status = "待确认" }, new() { Status = "已完成" }] } });
        Check(!entire.CanTerminateEntireQueue, "External and protected rows enabled whole-queue termination");
        entire.ApplyQueue(new() { Queue = new() { QueueItems = [new() { Status = "等待前置" }] } });
        Check(entire.CanTerminateEntireQueue && !entire.CanTerminateSelected,
            "Pending jobs must allow a scope preview without an active selection");
        entire.ApplyQueue(new() { Active = true });
        Check(entire.CanTerminateEntireQueue, "Active scheduling alone must allow stop confirmation");
        entire.ApplyQueue(new() { ActiveItemIds = ["live"] });
        Check(entire.CanTerminateEntireQueue, "Stopped dispatch still has a running attempt");
        entire.SetQueueBusy(true);
        Check(!entire.CanTerminateEntireQueue, "Concurrent queue mutation enabled destructive confirmation");
        entire.SetQueueBusy(false); entire.SetLocked(true);
        Check(!entire.CanTerminateEntireQueue, "Closing workspace enabled destructive confirmation");

        QueueTerminationTarget Target(string id, string name, string attempt, string path, bool archive = false) =>
            new() { ItemId = id, JobName = name, AttemptId = attempt, InpPath = path, ArchiveOnly = archive };
        var preview = new QueueTerminationPreview { SchemaVersion = 1, ConfirmationId = "confirmed-scope",
            SchedulingActive = true, Pending = [Target("pending-a", "同名", "", @"G:\方案甲\同名.inp"),
                Target("pending-d", "同名", "", "G:/方案甲/同名.inp")],
            Running = [Target("running-b", "同名", "try-b", @"G:\方案乙\同名.inp"),
                Target("archive-c", "归档作业", "try-c", @"G:\归档作业.inp", true)],
            UntouchedCount = 3 };
        preview.Validate();
        var details = preview.Describe();
        Check(preview.HasWork && details.Contains(@"同名 · G:\方案乙\同名.inp") && !details.Contains("running-b"),
            "Distinct INP paths must disambiguate jobs with matching names");
        Check(details.Contains(@"G:\方案甲\同名.inp · 作业标识 pending-a") && details.Contains("G:/方案甲/同名.inp · 作业标识 pending-d"),
            "Same INP path in multiple formal rows requires the item IDs as well");
        Check(details.Contains("请求取消正在进行的归档（1）") && details.Contains("其余 3 个") && !details.Contains("archive-c"),
            "Confirmation summary lost archive or protected counts");
        var missingAttempt = new QueueTerminationPreview { SchemaVersion = 1, ConfirmationId = "bad",
            SchedulingActive = false, Pending = [], Running = [Target("id", "运行", "", "")], UntouchedCount = 0 };
        try { missingAttempt.Validate(); throw new Exception("Unbound active attempt accepted"); }
        catch (ControlPlaneException) { count++; }
        Console.WriteLine($"{count} shared command-state checks passed.");
    }

    private static async Task CheckLocalRefreshAsync(WorkbenchCommandState state, Action<bool, string> check)
    {
        var gate = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        int reads = 0, feedback = 0, changes = 0;
        void Changed() => changes++;
        async Task ReadAsync()
        {
            reads++;
            await gate.Task;
            if (state.LocalRefreshBusy) feedback++;
        }
        state.Changed += Changed;
        var poll = state.RefreshLocalAsync(ReadAsync, notify: false);
        await state.RefreshLocalAsync(ReadAsync, notify: false);
        check(state.CanRefreshLocal && changes == 0 && reads == 1, "Background polling changed or blocked the button");
        var click = state.RefreshLocalAsync(ReadAsync, notify: true);
        check(!state.CanRefreshLocal && state.CanUseRemote, "Local refresh incorrectly blocked remote commands");
        await state.RefreshLocalAsync(ReadAsync, notify: true);
        await state.RefreshLocalAsync(ReadAsync, notify: false);
        check(!click.IsCompleted && changes == 1 && reads == 1, "Click did not join the active local sample");
        gate.SetResult();
        await Task.WhenAll(poll, click);
        check(state.CanRefreshLocal && changes == 2 && feedback == 1, "Joined refresh did not finish exactly once");
        await state.RefreshLocalAsync(ReadAsync, notify: false);
        check(changes == 2 && feedback == 1 && reads == 2, "Quiet poll reused stale data or notified the toolbar");
        await state.RefreshLocalAsync(ReadAsync, notify: true);
        check(changes == 4 && feedback == 2 && reads == 3, "Manual refresh did not load a new sample");
        try
        {
            await state.RefreshLocalAsync(() => Task.FromException(new IOException("offline")), notify: true);
            throw new Exception("Local refresh swallowed a read failure");
        }
        catch (IOException) { }
        check(state.CanRefreshLocal && changes == 6, "Failed refresh left local commands disabled");
        using var cancelled = new CancellationTokenSource();
        cancelled.Cancel();
        try
        {
            await state.RefreshLocalAsync(() => Task.FromCanceled(cancelled.Token), notify: true);
            throw new Exception("Local refresh swallowed cancellation");
        }
        catch (OperationCanceledException) { }
        check(state.CanRefreshLocal && changes == 8, "Cancelled refresh left local commands disabled");
        state.Changed -= Changed;
    }

    public static async Task RunResourceErrorApiAsync(ControlPlaneHost host)
    {
        var partial = await host.GetLocalResourceAsync(abaqusCommand: "abq2021.bat");
        if (partial.HasQueueCounts || partial.QueueStatus != "队列暂不可读" || !partial.QueueHint.Contains("joblist.json")
            || partial.TotalJobs is not null || partial.MemoryTotalBytes <= 0 || partial.JobCpuLimit != partial.LogicalCpus)
            throw new Exception("Lost hardware or supplied invalid counts during queue damage");
        foreach (var invalid in new LocalResourceSnapshot[]
        {
            new(),
            new() { TotalJobs = 0, WaitingJobs = 0, RunningJobs = 0, QueueError = "invalid" },
            new() { TotalJobs = 2, WaitingJobs = 0, RunningJobs = 1 },
            new() { TotalJobs = 1, WaitingJobs = 1, RunningJobs = 1, ActiveJobs = ["A"] },
            new() { TotalJobs = 0, WaitingJobs = -1, RunningJobs = 0 }
        })
            if (invalid.HasQueueCounts || invalid.QueueStatus.Contains('0') || string.IsNullOrEmpty(invalid.QueueHint))
                throw new Exception("Incomplete counts appeared authoritative");
        var empty = new LocalResourceSnapshot { TotalJobs = 0, WaitingJobs = 0, RunningJobs = 0 };
        if (!empty.HasQueueCounts || empty.QueueStatus != "队列 0 · 运行 0 · 等待 0" || empty.QueueHint != "")
            throw new Exception("Valid empty queue not recognized");
    }

    public static async Task RunPollApiAsync(ControlPlaneHost host, bool legacy)
    {
        var state = new WorkbenchCommandState();
        var local = await host.GetLocalResourceAsync();
        if (!local.HasQueueCounts || local.QueueStatus != "队列 1 · 运行 0 · 等待 1")
            throw new Exception("Incorrect queue counters for a waiting job");
        var overview = await host.GetLocalQueueRuntimeAsync(logFor: "sample");
        var before = state.QueueRevision;
        var observed = await host.GetLocalQueueCommandStateAsync() ?? throw new Exception("Missing command state");
        state.ApplyQueueCommands(observed);
        if (state.QueueObservationIsCurrent(before) || !state.CanStartQueue || !state.CanTerminateEntireQueue)
            throw new Exception("Pending queue not reflected");
        var next = await host.GetLocalQueueRuntimeAsync(logFor: "sample", previousOverview: overview);
        if (ReferenceEquals(overview, next) == legacy || next.Queue.QueueCount != 1)
            throw new Exception("Incorrect overview reuse");
        state.ApplyRemote(await host.GetRemoteServersAsync());
        var remote = await host.GetRemoteServersAsync(previous: state.RemoteObservation);
        if (ReferenceEquals(state.RemoteObservation, remote) == legacy) throw new Exception("Incorrect resource reuse");
        state.InvalidateRemote();
        if (state.RemoteObservation is not null || state.RemoteKnown) throw new Exception("Stale resource baseline");
        if (ReferenceEquals(remote, await host.GetRemoteServersAsync(previous: state.RemoteObservation)))
            throw new Exception("Invalid baseline survived");
        if (new LocalQueueCommandResponse { SchemaVersion = 1, RefreshPending = true }.Read() is not null)
            throw new Exception("Busy read treated as authoritative");
        foreach (var response in new LocalQueueCommandResponse[]
        {
            new() { SchemaVersion = 1 },
            new() { SchemaVersion = 2, RefreshPending = true },
            new() { SchemaVersion = 1, Active = false, ActiveItemIds = [" "], HasPendingTerminationTargets = true },
        })
        {
            try { response.Read(); throw new Exception("Accepted malformed menu state"); }
            catch (ControlPlaneException) { }
        }
    }

    public static async Task RunApiAsync(ControlPlaneHost host)
    {
        var state = new WorkbenchCommandState();
        state.ApplyQueue(await host.GetLocalQueueRuntimeAsync());
        if (!state.CanStartQueue || state.CanStopQueue) throw new Exception("Idle backend queue not reflected");
        var remote = await host.GetRemoteServersAsync();
        state.ApplyRemote(remote);
        if (!state.CanUseSelectedRemote(remote.Connection.ProfileName)) throw new Exception("Connected backend not reflected");
        state.SetResourceBusy(true);
        state.ApplyRemote(await host.GetRemoteServersAsync());
        if (state.CanUseRemote) throw new Exception("Read-only observation unlocked in-flight action");
        state.SetResourceBusy(false);
        if (!state.CanUseRemote) throw new Exception("Read-only observation lost connection");
        Console.WriteLine("4 production-client/live-HTTP command-state checks passed.");
    }

    public static async Task RunTargetApiAsync(ControlPlaneHost host)
    {
        var snapshot = await host.GetRemoteServersAsync();
        var profile = snapshot.Profiles.Single(p => p.ProfileName == snapshot.Connection.ProfileName);
        var wrong = new RemoteServerProfile { ProfileName = profile.ProfileName, Host = "changed.invalid",
            Username = profile.Username, Port = profile.Port, Authentication = profile.Authentication,
            HostFingerprint = profile.HostFingerprint, ComputeRoot = profile.ComputeRoot,
            AllowedRoots = profile.AllowedRoots, AbaqusCommand = profile.AbaqusCommand };
        foreach (var action in new Func<Task<RemoteServersSnapshot>>[] {
            () => host.RefreshRemoteServerForProfileAsync(wrong), () => host.DisconnectRemoteServerForProfileAsync(wrong) })
        {
            try { await action(); throw new Exception("Different server was accepted"); }
            catch (ControlPlaneException error) when (error.Code == "REMOTE_CONNECTION_CHANGED") { }
        }
        var stillConnected = await host.GetRemoteServersAsync();
        if (stillConnected.Connection.Status != "connected") throw new Exception("Rejected target was disconnected");
        var refreshed = await host.RefreshRemoteServerForProfileAsync(profile);
        if (refreshed.Connection.Status != "connected") throw new Exception("Matched refresh failed");
        var disconnected = await host.DisconnectRemoteServerForProfileAsync(profile);
        if (disconnected.Connection.Status != "disconnected") throw new Exception("Matched disconnect failed");
        Console.WriteLine("5 production-client/live-HTTP target identity checks passed.");
    }
}
