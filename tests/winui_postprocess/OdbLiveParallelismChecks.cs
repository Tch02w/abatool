using AbaqusTools.WinUI.Services;

internal static class OdbLiveParallelismChecks
{
    public static void Run()
    {
        static void Check(bool passed, string message)
        {
            if (!passed) throw new InvalidOperationException(message);
        }
        static OdbPostprocessOperationSnapshot Sample(
            string id = "scan", string attempt = "a", string status = "running", long revision = 1,
            int limit = 2, int active = 1, long elapsed = 10, string kind = "odb.postprocess.scan") => new()
        {
            OperationId = id, AttemptId = attempt, Version = 2, Status = status, Kind = kind,
            Parallelism = new() { Revision = revision, Limit = limit, Maximum = 8, Active = active, ElapsedMs = elapsed },
        };
        var editor = new OdbLiveParallelism();
        foreach (var invalid in new[] { new OdbPostprocessOperationSnapshot { OperationId = "legacy", Status = "running" },
                     Sample(attempt: ""), Sample(status: "queued"), Sample(status: "cancelling"), Sample(status: "failed"),
                     Sample(kind: "odb.postprocess.region"), Sample(revision: 0), Sample(limit: 9) })
        {
            editor.Observe(invalid);
            Check(editor.Current is null && editor.BeginChange(3) is null, "legacy or unsupported operation");
        }
        editor.Observe(Sample());
        Check(editor.BeginChange(0) is null && editor.BeginChange(2) is null && editor.BeginChange(9) is null,
            "limit unchanged or out of range");
        var pending = editor.BeginChange(1)!;
        Check(editor.Busy && editor.BeginChange(3) is null, "duplicate update");
        Check(editor.Observe(Sample(active: 2, elapsed: 20)) && editor.Current?.Parallelism?.Active == 2,
            "same version with fresh occupancy");
        Check(!editor.Observe(Sample(elapsed: 15)), "old measurement");
        Check(editor.EndChange(pending) && !editor.Busy, "same attempt acknowledges request");
        Check(editor.Observe(Sample(revision: 2, limit: 1, active: 2)) && !editor.Observe(Sample(elapsed: 40)),
            "draining allowed, late poll cannot revert limit");
        pending = editor.BeginChange(4)!;
        editor.Observe(Sample(attempt: "retry"));
        Check(!editor.EndChange(pending) && !editor.Busy, "late reply after retry");
        var group = Sample(id: "group-A", kind: "odb.postprocess.run");
        editor.Observe(group);
        pending = editor.BeginChange(4)!;
        editor.Observe(Sample(id: "group-B", kind: "odb.postprocess.run"));
        Check(!editor.EndChange(pending) && editor.Current?.OperationId == "group-B", "late group reply");
        pending = editor.BeginChange(3)!;
        editor.Clear();
        Check(!editor.EndChange(pending) && editor.Current is null, "unloaded editor");
        Console.WriteLine("Live parallelism checks passed");
    }
}
