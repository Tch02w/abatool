using System.Text.Json;
using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;

internal static class LegacyWorkspaceChecks
{
    internal static void Run(OdbPostprocessScanItem scan)
    {
        var root = Directory.CreateTempSubdirectory("legacy-workspace-");
        try { Verify(root.FullName, scan); }
        finally { root.Delete(recursive: true); }
    }

    private static void Verify(string root, OdbPostprocessScanItem scan)
    {
        void Check(bool success, string description)
        {
            if (!success) throw new InvalidOperationException(description);
        }
        var a = Path.Combine(root, "a.odb");
        var b = Path.Combine(root, "b.odb");
        var missing = Path.Combine(root, "offline", "m.odb");
        var first = new OdbPostprocessWorkspace
        {
            GroupCreationOrder = ["Native", "Old"],
            GroupMemberOrder = new() { ["Native"] = [a], ["OLD"] = [b] },
            Rows = [new() { Path = a, Selected = true, Group = "Native", Draft = scan.Suggested.Clone() },
                    new() { Path = b, Selected = true, Group = "Old" }],
            Output = new() { AnimationFps = 17, AnimationTimingMode = "duration", AnimationDurationSeconds = 3.7 },
        };
        first.Rows[0].Draft!.ReinforcementMode = "none";
        var payload = JsonSerializer.SerializeToElement(new
        {
            root, groups = new[] {
                new { name = "Old", members = new[] { missing, a }, legendOverrides = new Dictionary<string, OdbLegendOverride> { ["U"] = new() { Maximum = 110 } } },
                new { name = "Second", members = new[] { a }, legendOverrides = new Dictionary<string, OdbLegendOverride>() },
                new { name = "Empty", members = Array.Empty<string>(), legendOverrides = new Dictionary<string, OdbLegendOverride>() },
            },
            rows = new[] { new { path = a, selected = false, parameters = new Dictionary<string, string?> {
                ["loadDirection"] = null, ["rebarDiameterMm"] = "24.5", ["longitudinalMaterial"] = "other" } } },
            output = new { imageUnit = "mm", imageWidth = 150, whiteBackground = false },
        });
        var store = new OdbPostprocessWorkspaceStore(Path.Combine(root, "state"));
        Check(store.TryCreate(root, first), "Initial settings were not created");
        var initial = OdbPostprocessDraftRecovery.Fingerprint(first);
        var candidate = store.Load(root)!;
        var source = OdbLegacyPostprocessWorkspace.Read(payload, root)!;
        source.ApplyTo(candidate, [b, a]);
        Check(!store.TryCreate(root, candidate) && OdbPostprocessDraftRecovery.Fingerprint(store.Load(root)) == initial,
            "Preview or automatic migration overwrote existing native settings");
        Check(candidate.GroupCreationOrder!.SequenceEqual(["Old", "Second", "Empty", "Native"])
            && candidate.GroupExecutionOrder.SequenceEqual(candidate.GroupCreationOrder!)
            && candidate.GroupMemberOrder["Old"].SequenceEqual([missing, a]), "Order or empty group lost");
        Check(candidate.Rows.Count == 2 && candidate.UnavailableRows?.Single().Path == missing
            && candidate.Rows[0].Group == "" && candidate.Rows[1].Group == "Old；Second；Native"
            && !candidate.Rows[1].Selected, "Current and unavailable memberships or selection changed");
        Check(candidate.Legends["Old"]["U"].Maximum == 110 && candidate.Output is { ImageUnit:"mm", ImageWidth:150,
            ImageHeight:265, WhiteBackground:false, AnimationTimingMode:"duration", AnimationDurationSeconds:3.7, AnimationFps:17 },
            "Partial output settings erased a native animation setting or reinterpreted the old dimensions");
        var backup = store.Write(root, candidate, keepPrevious:true);
        Check(backup is not null && OdbPostprocessDraftRecovery.Fingerprint(JsonSerializer.Deserialize<OdbPostprocessWorkspace>(File.ReadAllText(backup))) == initial,
            "Original version did not survive explicit import");
        var saved = store.Load(root)!;
        var item = new OdbFileRow(new() { Path = a });
        item.RestoreSettings(saved.Rows[1]);
        Check(!item.HasPostprocessConfiguration, "Import marked a model ready without its structure");
        item.ApplyPostprocessScan(scan);
        Check(item.HasPostprocessConfiguration && item.PostprocessJob is { ReinforcementMode:"none", RebarDiameterMm:24.5,
            LongitudinalMaterial:"other" } && item.PostprocessJob.LoadDirection == scan.Suggested.LoadDirection,
            "Typed, automatic or native-only model parameters changed");
        var edited = item.PostprocessJob!.Clone();
        edited.LoadDirection = "1+3"; item.UpdatePostprocessJob(edited); item.ApplyPostprocessScan(scan);
        Check(item.SaveSettings(true).LegacyInputs is null && item.PostprocessJob!.LoadDirection == "1+3", "Re-scan undid a new manual edit");
        var invalid = saved.Rows[1].Copy(); invalid.LegacyInputs = new() { ["frameMode"]="manual", ["manualSequenceExpression"]="x" };
        item.RestoreSettings(invalid); item.ApplyPostprocessScan(scan);
        Check(!item.HasPostprocessConfiguration && item.PostprocessSummary.Contains("帧序号"), "Invalid imported frames became runnable");
        OdbComparisonGroups.ChangeGroup(saved, "Old", "Renamed");
        Check(saved.UnavailableRows!.Single().Group == "Renamed", "An offline member retained a stale group name");
        try { OdbLegacyPostprocessWorkspace.Read(payload, Path.Combine(root, "other")); throw new Exception("Wrong project imported"); }
        catch (InvalidDataException) { }
        Console.WriteLine("Legacy workspace preview, automatic import, model validation, backup and offline group checks passed");
    }
}
