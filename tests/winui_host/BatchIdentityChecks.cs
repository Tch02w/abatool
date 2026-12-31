using AbaqusTools.WinUI.Services;

internal static class BatchIdentityChecks
{
    public static async Task RunAsync(ControlPlaneHost host, string profile)
    {
        var request = Guid.NewGuid();
        var options = new OdbResultBatchOptions { IncludeHistory = true };
        var pending = new OdbResultBatchIdentity(request.ToString("D"));
        var preview = await host.PreviewOdbResultGraphPlansAsync(["left"]);
        var initial = new OdbBatchRecoveryStore(profile);
        await initial.BeginAsync(OdbBatchBookmark.Create(pending, false, preview.Plans, options));
        static object Source(string target) => new { kind = "graph", revision = 1, targetNodeIds = new[] { target } };
        try
        {
            await host.StartOdbResultBatchAsync(Source("left"), options, request);
            throw new Exception("The first acknowledgement should be unavailable.");
        }
        catch (ControlPlaneException e) when (e.Code == "TEST_ACK_UNAVAILABLE") { }

        var other = await host.StartOdbResultBatchAsync(Source("right"), options, Guid.NewGuid());
        var entries = (await host.ListOdbResultBatchesAsync()).Operations;
        if (entries.Count != 2 || entries[0].OperationId != other.OperationId)
            throw new Exception("The unrelated record must be first.");
        var reopened = new OdbBatchRecoveryStore(profile);
        var saved = reopened.Load() ?? throw new Exception("Missing bookmark before admission.");
        if (saved.Identity != pending) throw new Exception("Request changed on disk.");
        var first = saved.Identity.Find(entries) ?? throw new Exception("Missing original request.");
        if (first.OperationId == other.OperationId || first.Plans.Single().TargetJobId != "left" ||
            first.Status != "succeeded" || pending.Find([other]) is not null)
            throw new Exception("Recovery fell back to a different batch.");
        var known = pending with { OperationId = first.OperationId };
        await reopened.AcknowledgeAsync(first);
        var confirmed = new OdbBatchRecoveryStore(profile);
        var bound = confirmed.Load() ?? throw new Exception("Missing acknowledged bookmark.");
        if (bound.Identity != known || bound.Identity.Find(entries) != first)
            throw new Exception("Operation did not survive reopening.");
        await CheckStorageAsync(confirmed, profile, first, other);
        if (known.Find(entries) != first || known.Find([]) is not null)
            throw new Exception("Acknowledged request was not matched correctly.");
        ExpectConflict(pending, [first, first]);
        ExpectConflict(known with { OperationId = other.OperationId }, [first]);
        ExpectConflict(known with { ClientRequestId = other.ClientRequestId }, [first]);
        while (other.IsActive)
        {
            await Task.Delay(50);
            other = await host.GetOdbResultBatchAsync(other.OperationId);
        }
        if (other.Status != "succeeded") throw new Exception("The other job was interrupted.");
    }

    private static async Task CheckStorageAsync(OdbBatchRecoveryStore confirmed, string profile,
        OdbResultBatchSnapshot first, OdbResultBatchSnapshot other)
    {
        var path = Path.Combine(profile, "odb-merge-pending.json");
        var original = await File.ReadAllTextAsync(path);
        var known = confirmed.Current!;
        var target = known.Targets.Single();
        var numbered = target with { Output = Path.ChangeExtension(target.Output, null) + "_002.odb" };
        var different = target with { Output = Path.Combine(profile, "another", Path.GetFileName(target.Output)) };
        var pending = known with { Identity = known.Identity with { OperationId = null } };
        (pending with { Targets = [numbered] }).Verify(first);
        OdbResultBatchSnapshot WithResults(params OdbResultBatchTarget[] results) => new()
        {
            ClientRequestId = first.ClientRequestId, OperationId = first.OperationId,
            Plans = first.Plans, Options = first.Options, Results = results,
        };
        var later = new OdbResultBatchTarget(target.Name, numbered.Output);
        known.Verify(WithResults(later));
        foreach (var unexpected in new[]
        {
            WithResults(new OdbResultBatchTarget(target.Name, different.Output)),
            WithResults(new OdbResultBatchTarget("another", target.Output)),
            WithResults(new OdbResultBatchTarget(target.Name, numbered.Output.Replace("_002.odb", "_001.odb"))),
            WithResults(later, later),
        })
        {
            try { known.Verify(unexpected); }
            catch (InvalidDataException) { continue; }
            throw new Exception("Unrelated published output accepted.");
        }
        foreach (var mismatch in new[]
        {
            known with { Targets = [numbered] },
            pending with { Targets = [numbered], FromRestart = true },
            pending with { Targets = [different] },
            known with { Targets = [target with { ItemId = "another" }] },
            known with { Targets = [target with { JobId = "another" }] },
            known with { Targets = [target with { Name = "another" }] },
            known with { Targets = [target, target] },
            known with { CopyOriginal = !known.CopyOriginal },
            known with { IncludeHistory = !known.IncludeHistory },
            known with { CompressResult = !known.CompressResult },
        })
        {
            try { mismatch.Verify(first); }
            catch (InvalidDataException) { continue; }
            throw new Exception("A conflicting plan matched the stored batch.");
        }
        try { await confirmed.AcknowledgeAsync(other); throw new Exception("Wrong request accepted."); }
        catch (InvalidDataException) { }
        if (await File.ReadAllTextAsync(path) != original) throw new Exception("Original checkpoint changed.");
        var anotherProfile = new OdbBatchRecoveryStore(Path.Combine(profile, "another"));
        if (anotherProfile.Load() is not null) throw new Exception("Cross-profile recovery.");
        await confirmed.CompleteAsync();
        if (new OdbBatchRecoveryStore(profile).Load() is not null) throw new Exception("Completed bookmark leaked.");
        await confirmed.BeginAsync(pending);
        var preserved = await File.ReadAllTextAsync(path);
        var archived = await confirmed.ArchiveAsync();
        if (archived is null || await File.ReadAllTextAsync(archived) != preserved || confirmed.Load() is not null)
            throw new Exception("Exit did not preserve the exact pending record.");
        await confirmed.BeginAsync(pending);
        await File.WriteAllTextAsync(path, original);
        try { await confirmed.CompleteAsync(); throw new Exception("Changed record was erased."); }
        catch (IOException) { }
        const string broken = "{";
        await File.WriteAllTextAsync(path, broken);
        var corrupt = new OdbBatchRecoveryStore(profile);
        try { corrupt.Load(); throw new Exception("Corrupt bookmark treated as empty."); }
        catch (System.Text.Json.JsonException) { }
        try { await corrupt.BeginAsync(pending); throw new Exception("Corrupt bookmark overwritten."); }
        catch (System.Text.Json.JsonException) { }
        archived = await corrupt.ArchiveAsync();
        if (archived is null || await File.ReadAllTextAsync(archived) != broken || corrupt.Load() is not null)
            throw new Exception("Damaged record was not preserved before exit.");
    }

    private static void ExpectConflict(OdbResultBatchIdentity id, OdbResultBatchSnapshot[] entries)
    {
        try { id.Find(entries); }
        catch (ControlPlaneException) { return; }
        throw new Exception("Ambiguous or conflicting batch identity accepted.");
    }
}
