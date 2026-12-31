using System.Text.Json;
using AbaqusTools.WinUI.Models;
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
        var model = new OdbFileRow(new() { Path = Path.GetFullPath("a/x.odb") });
        var other = new OdbFileRow(new() { Path = Path.GetFullPath("b/x.odb") });
        var models = new[] { model, other }.ToDictionary(row => row.Path, StringComparer.OrdinalIgnoreCase);
        var rows = new OdbLiveMemberRows();
        var original = (model.PostprocessSummary, model.PostprocessStatusDisplay, model.ReadinessIssue);
        var updates = new List<string?>();
        model.PropertyChanged += (_, e) => updates.Add(e.PropertyName);
        void Apply(long elapsed, long done, long? eta)
        {
            var payload = JsonSerializer.Serialize(new
            {
                phase = "提取与渲染",
                activeMembers = new object[]
                {
                    new { path = model.Path.ToUpperInvariant(), task = "renderWorker", elapsedMs = elapsed,
                        framesDone = done, framesTotal = 1111, remainingMs = eta },
                    new { path = other.Path, task = "numericWorker", elapsedMs = 2_000 },
                    new { path = "x.odb", task = "numericLookup", elapsedMs = 111_000 },
                },
            });
            rows.Apply(JsonSerializer.Deserialize<OdbParallelismSnapshot>(payload), key => models.GetValueOrDefault(key));
        }
        Apply(65_000, 678, 9729);
        Check(model.RowStatus == "绘制云图" && model.RowElapsed == "已用 01:05" && model.RowDetail == "678/1111 帧"
            && model.RowEstimate == "绘帧约剩 00:10" && model.RowTooltip.Contains("本阶段已用"), "member details");
        Check(other.RowStatus == "提取数值" && other.RowEstimate == "" && other.RowElapsed == "已用 00:02",
            "same basename in separate directories");
        Check((model.PostprocessSummary, model.PostprocessStatusDisplay, model.ReadinessIssue) == original,
            "progress must not overwrite saved state");
        updates.Clear();
        Apply(65_900, 678, 9729);
        Check(updates.Count == 0, "unchanged text is not rebound");
        Apply(66_000, 678, null);
        Check(!updates.Contains(nameof(OdbFileRow.RowStatus)) && model.RowEstimate == "", "no stale estimate or sidebar refresh");
        Apply(3_605_000, 1111, 1234);
        Check(model.RowElapsed == "已用 1:00:05" && model.RowEstimate == "", "all frames still await verification");
        rows.Apply(new(), _ => null);
        Check(model.RowStatus == original.PostprocessStatusDisplay && model.RowDetail == original.PostprocessSummary
            && model.RowElapsed == "" && other.RowElapsed == "", "legacy or terminal sample clears both overlays");
        Console.WriteLine("Live parallelism checks passed");
    }
}
