using System.Text.Json;
using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;

internal static class LegacyWorkspaceChecks
{
    internal static void Run(OdbPostprocessScanItem scan)
    {
        var root = Directory.CreateTempSubdirectory("legacy-workspace-");
        try { Verify(root.FullName, scan); VerifyLiteralNames(root.FullName); }
        finally { root.Delete(recursive: true); }
    }

    private static void VerifyLiteralNames(string root)
    {
        static void Check(bool value, string message)
        {
            if (!value) throw new InvalidOperationException(message);
        }
        var a = Path.Combine(root, "first.odb");
        var b = Path.Combine(root, "offline.odb");
        string[] names = ["土层A;土层B", "土层A；土层B", "土层A", "土层B", "带\"引号\"；空组"];
        var text = OdbComparisonGroups.FormatNames(names);
        Check(OdbComparisonGroups.ParseNames(text).SequenceEqual(names), "Quoted names failed to round trip.");
        Check(OdbComparisonGroups.PlanNewGroups(text + "；土层A", []).DuplicateNames.SequenceEqual(["土层A"]),
            "Duplicate checking merged literal group names.");
        foreach (var invalid in new[] { "A；\"B;C", "\"A；B\"C", "A；\"\"" })
        {
            try { OdbComparisonGroups.ParseNames(invalid); throw new InvalidOperationException("Malformed list accepted."); }
            catch (ArgumentException) { }
        }
        var priorRow = new OdbPostprocessSavedRow { Path = a, Group = "土层A；土层B；\"旧组\"" };
        var state = new OdbPostprocessWorkspace { Rows = [priorRow] };
        var store = new OdbPostprocessWorkspaceStore(Path.Combine(root, "punctuation"));
        store.Save(root, state);
        var v1 = File.ReadAllText(Directory.GetFiles(Path.Combine(root, "punctuation"), "*.json").Single());
        Check(!v1.Contains("GroupNames") && state.Version == 1 &&
            priorRow.Membership.SequenceEqual(["土层A", "土层B", "\"旧组\""]), "Version 1 names or serialization changed.");
        var payload = JsonSerializer.SerializeToElement(new
        {
            root, groups = names.Select((name, i) => new { name,
                members = i switch { 0 => new[] { a, b }, 1 or 2 => new[] { a }, 3 => new[] { b }, _ => Array.Empty<string>() },
                legendOverrides = new Dictionary<string, OdbLegendOverride> { ["U"] = new() { Minimum = 0, Maximum = i + 1 } } }),
            rows = Array.Empty<object>(), output = new { },
        });
        OdbLegacyPostprocessWorkspace.Read(payload, root)!.ApplyTo(state, [a]);
        store.Save(root, state);
        var loaded = store.Load(root)!;
        var online = new OdbFileRow(new() { Path = a });
        online.RestoreSettings(loaded.Rows.Single());
        var offline = new OdbFileRow(new() { Path = b });
        offline.RestoreSettings(loaded.UnavailableRows!.Single().Copy());
        var groups = OdbComparisonGroups.ForExecution([online, offline]).ToDictionary(g => g.Name);
        Check(loaded.Version == 2 && groups[names[0]].Members.SequenceEqual([online, offline]) &&
            groups[names[1]].Members.SequenceEqual([online]) && groups[names[2]].Members.SequenceEqual([online]) &&
            groups[names[3]].Members.SequenceEqual([offline]) && !groups.ContainsKey(names[4]) &&
            groups.ContainsKey("\"旧组\""), "A literal group was split or a historical group was lost.");
        Check(OdbComparisonGroups.ForBrowser([online, offline], loaded.GroupCreationOrder!).Count() == 6 &&
            loaded.Legends[names[0]]["U"].Maximum == 1 && loaded.Legends[names[1]]["U"].Maximum == 2,
            "Empty group or distinct legends lost.");
        OdbComparisonGroups.ChangeGroup(loaded, names[0], "新；组");
        OdbComparisonGroups.ChangeGroup(loaded, names[1], null);
        store.Save(root, loaded);
        loaded = store.Load(root)!;
        Check(loaded.Rows.Single().Membership.SequenceEqual(["新；组", "土层A", "\"旧组\""]) &&
            loaded.UnavailableRows!.Single().Membership.SequenceEqual(["新；组", "土层B"]) &&
            loaded.Legends["新；组"]["U"].Maximum == 1 && !loaded.Legends.ContainsKey(names[1]),
            "Rename or deletion changed another group or left an offline member behind.");
        var empty = new OdbPostprocessWorkspace { GroupMemberOrder = new() { ["新；空组"] = [] } };
        store.Save(root, empty);
        Check(store.Load(root)!.Version == 2, "An empty literal group remained writable by a version 1 client.");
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
