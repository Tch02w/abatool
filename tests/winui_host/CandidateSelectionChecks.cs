using AbaqusTools.WinUI.Services;

internal static class CandidateSelectionChecks
{
    public static async Task RunAsync(ControlPlaneHost host)
    {
        static void Check(bool condition, string message)
        {
            if (!condition) throw new Exception(message);
        }

        var rows = (await host.GetJobQueuesAsync()).Candidates.ToDictionary(item => item.ItemId);
        JobQueueItem Find(string name) => rows.Values.Single(item => item.JobName == name);
        var a = Find("A");
        var b = Find("B");
        var c = Find("C");
        var buffer = new CandidateSelectionBuffer();
        void Apply(JobQueueSnapshot snapshot)
        {
            foreach (var item in snapshot.Candidates) rows[item.ItemId].UpdateFrom(item);
        }

        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var requests = new List<(IReadOnlyList<string> Ids, bool Value)>();
        async Task<JobQueueCommandResponse> Save(IReadOnlyList<string> ids, bool value)
        {
            requests.Add((ids, value));
            await release.Task;
            return await host.SetJobQueueCandidateSelectionAsync(ids, value);
        }

        var aChecks = new List<bool>();
        a.PropertyChanged += (_, change) =>
        {
            if (change.PropertyName == nameof(JobQueueItem.CandidateChecked)) aChecks.Add(a.CandidateChecked);
        };
        buffer.Record(a, false);
        var pending = buffer.FlushAsync(Save, Apply);
        buffer.Record(b, false);
        buffer.Record(c, false);
        buffer.Record(a, true);
        buffer.Record(b, true);
        buffer.Record(b, false);
        Check(buffer.HasPending && requests.Count == 1 && !pending.IsCompleted,
            "A second write ran ahead of the pending request");
        Check(rows.Values.Count(row => row.CandidateChecked) == 1 && rows.Values.All(row => row.Selected),
            "The immediate checked count or the last confirmed snapshot was lost");
        release.SetResult();
        await pending;
        Check(!buffer.HasPending && a.Selected && !b.Selected && !c.Selected,
            "Rapid clicks did not converge on the latest value of each ID");
        Check(requests.Count == 3 && requests.Any(request => request.Value && request.Ids.SequenceEqual([a.ItemId]))
            && requests.Any(request => !request.Value && request.Ids.ToHashSet().SetEquals([b.ItemId, c.ItemId])),
            "Repeated clicks were not folded into batches with the same target value");
        Check(aChecks.SequenceEqual([false, true]), "An earlier response briefly reverted a newer check");

        // A reply is lost after one successful write. Keep the first change, roll back only
        // unacknowledged edits and allow a later full read to recover the committed change.
        release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        async Task<JobQueueCommandResponse> LoseSecondReply(IReadOnlyList<string> ids, bool value)
        {
            var response = await Save(ids, value);
            if (ids.Contains(c.ItemId)) throw new IOException("reply lost");
            return response;
        }
        buffer.Record(b, true);
        pending = buffer.FlushAsync(LoseSecondReply, Apply);
        buffer.Record(c, true);
        release.SetResult();
        try { await pending; throw new Exception("Missing response treated as success"); }
        catch (IOException error) when (error.Message == "reply lost") { }
        Check(!buffer.HasPending && b.Selected && b.CandidateChecked && !c.Selected && !c.CandidateChecked,
            "Failed write did not restore the most recent confirmed state");
        Apply(await host.GetJobQueuesAsync());
        Check(c.Selected && c.CandidateChecked, "A fresh read did not reconcile a lost response");

        buffer.Record(c, false);
        try
        {
            await buffer.FlushAsync((_, _) => Task.FromCanceled<JobQueueCommandResponse>(new CancellationToken(true)), Apply);
            throw new Exception("Cancelled write treated as success");
        }
        catch (OperationCanceledException) { }
        Check(!buffer.HasPending && c.CandidateChecked, "Cancellation left the pending check on screen");
        await host.RemoveJobQueueCandidatesAsync([c.ItemId]);
        buffer.Record(c, false);
        try { await buffer.FlushAsync(Save, Apply); throw new Exception("Removed candidate silently accepted"); }
        catch (InvalidOperationException error) when (error.Message.Contains("候选作业")) { }
        Check(!buffer.HasPending, "A stale ID blocked later selection writes");
        rows.Remove(c.ItemId);
        buffer.Record(b, false);
        await buffer.FlushAsync(Save, Apply);
        var confirmed = await host.ConfirmJobQueueCandidatesAsync(
            rows.Values.Where(row => row.Selected).Select(row => row.ItemId).ToArray());
        Check(confirmed.Snapshot.QueueItems.Single().JobName == "A"
            && confirmed.Snapshot.Candidates.Single().JobName == "B"
            && confirmed.Snapshot.SelectedCandidateCount == 0, "Wrong candidate confirmed after recovery");
    }
}
