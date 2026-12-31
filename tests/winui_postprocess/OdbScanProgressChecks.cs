using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using System.Text.Json;

internal static class OdbScanProgressChecks
{
    public static void Run()
    {
        static void Check(bool ok, string detail)
        {
            if (!ok) throw new InvalidOperationException(detail);
        }
        static OdbFileRow Row(string path) => new(new() { Name = "same.odb", Path = path, RelativePath = path });
        static OdbPostprocessScanItem Item(string path) => new()
        {
            Path = path, Steps = ["Load"], AssemblyNodeSets = ["LoadSet"],
            AssemblyElementSets = ["Pile", "Concrete", "Soil", "Rebar"],
            Suggested = new() { StartStep = "Load", EndStep = "Load", LoadDirection = "1",
                LoadSet = "LoadSet", PileDisplaySet = "Pile", PileConcreteSet = "Concrete",
                SoilSet = "Soil", RebarSet = "Rebar" }
        };
        var a = Row(@"G:\fixture\A\same.odb");
        var b = Row(@"G:\fixture\B\same.odb");
        var c = Row(@"G:\fixture\C\same.odb");
        var draft = Item(a.Path).Suggested;
        draft.LoadDirection = "3";
        a.UpdatePostprocessJob(draft);
        var progress = new OdbScanProgress([a, b, c]);
        Check(progress.DisplayPhase("旧版进度") == "旧版进度", "Older control planes provide a batch phase");
        var live = JsonSerializer.Deserialize<OdbPostprocessProgress>(
            """{"percent":0,"scanDetail":"正在核对 ODB 来源"}""")!;
        Check(progress.DisplayPhase("等待执行", live.ScanDetail) == "已读取 0 / 3 · 正在核对 ODB 来源",
            "Report work before the first scan row arrives");
        progress.Apply([new() { Sequence = 1, Path = b.Path, Status = "running" }]);
        Check(b.PostprocessStatusDisplay == "正在分析" && a.PostprocessStatusDisplay == "等待分析",
            "Waiting and running paths must differ even for identical file names");
        progress.Apply([new() { Sequence = 2, Path = a.Path, Status = "cached", Item = Item(a.Path) }]);
        Check(progress.DisplayPhase("旧版进度") == "已读取 1 / 3 · 正在读取 same.odb",
            "Show the running operation instead of reporting the last cache hit as running");
        Check(progress.DisplayPhase("读取中", "正在保存缓存") == "已读取 1 / 3 · 正在保存缓存",
            "Do not count a file that's still being saved as finished");
        Check(a.HasPostprocessConfiguration && a.PostprocessJob?.LoadDirection == "3"
            && a.PostprocessSummary.Contains("缓存") && a.CompatibilityStatusDisplay == "未检查",
            "An early cache hit must retain the edited direction and keep compatibility independent");
        progress.Apply([new() { Sequence = 1, Path = a.Path, Status = "running" }]);
        Check(a.HasPostprocessConfiguration && a.PostprocessStatusDisplay != "正在分析", "Late update");
        progress.Apply([new() { Sequence = 3, Path = b.Path, Status = "failed", Message = "读取失败" }]);
        progress.FinishIncomplete("已取消", "取消");
        Check(a.HasPostprocessConfiguration && !a.NeedsStructureRetry && b.NeedsStructureRetry
            && b.PostprocessSummary == "读取失败" && c.NeedsStructureRetry, "Keep good rows on cancellation");
        var retry = new OdbScanProgress([b, c]);
        retry.Apply([new() { Sequence = 1, Path = b.Path, Status = "succeeded", Item = Item(b.Path) }]);
        Check(b.HasPostprocessConfiguration && !b.NeedsStructureRetry, "Successful retry");
        retry.Apply([new() { Sequence = 2, Path = b.Path, Status = "failed", Message = "源已变化" }]);
        Check(b.ScanDetails is null && !b.HasPostprocessConfiguration && b.NeedsStructureRetry,
            "Final revalidation must revoke an earlier success");
        var mismatched = new OdbScanChange { Sequence = 3, Path = c.Path, Status = "succeeded", Item = Item(a.Path) };
        Check(!mismatched.IsValid && !(new OdbScanChange { Sequence = 1, Status = "cached", Path = c.Path }).IsValid,
            "Reject cross-path results and success without a structure");
        retry.Apply([new() { Sequence = 4, Path = c.Path, Status = "succeeded", Item = Item(c.Path) }]);
        retry.FinishSuccess([Item(c.Path)]);
        Check(c.HasPostprocessConfiguration && b.NeedsStructureRetry && !c.NeedsStructureRetry,
            "An incomplete success receipt must mark missing rows");
        var request = new OdbPostprocessScanCreateRequest { ClientRequestId = "one", Paths = [a.Path], Root = @"G:\fixture" };
        var full = JsonSerializer.SerializeToElement(request);
        Check(!full.TryGetProperty("outputSelection", out _) && !full.TryGetProperty("parametersOnly", out _)
            && !full.TryGetProperty("acceptFrameCounts", out _), "Browser must request a complete catalog");
        var editor = JsonSerializer.SerializeToElement(new OdbPostprocessScanCreateRequest
        {
            ClientRequestId = "editor", Root = request.Root, Paths = request.Paths, ParametersOnly = true,
        });
        Check(editor.GetProperty("parametersOnly").GetBoolean() && editor.GetProperty("acceptFrameCounts").GetBoolean()
            && !editor.TryGetProperty("outputSelection", out _), "Default output can use parameter counts");
        var plots = JsonSerializer.SerializeToElement(new OdbPostprocessScanCreateRequest
        {
            ClientRequestId = "plots", Root = request.Root, Paths = request.Paths, ParametersOnly = true,
            OutputSelection = new() { Data = [], StaticFields = ["PILE_U_MAG"], AnimationFields = ["PILE_CON_S_MISES"] },
        });
        Check(plots.GetProperty("parametersOnly").GetBoolean() && plots.GetProperty("acceptFrameCounts").GetBoolean()
            && plots.GetProperty("outputSelection").GetProperty("animationFields")[0].GetString() == "PILE_CON_S_MISES",
            "Quick editing must retain requested image variables");
        var quick = JsonSerializer.Deserialize<OdbPostprocessScanItem>(
            """{"structureCatalog":{"scope":"parameters","schemaVersion":1,"steps":[{"name":"Load","frames":[{"index":0,"value":0}]}]}}""")!;
        Check(quick.StructureCatalog.ParametersOnly && quick.StructureCatalog.Steps.Single().Frames.Count == 1,
            "A parameter catalog contains real frames but no checked fields");
        Check(!Item(a.Path).StructureCatalog.ParametersOnly, "Legacy scans must not be marked partial");
        a.ApplyPostprocessScan(Item(a.Path));
        Check(a.PostprocessJob?.LoadDirection == "3", "Completing the catalog must retain edited parameters");
        var countRequest = new OdbPostprocessScanCreateRequest
        {
            ClientRequestId = "two", Root = @"G:\fixture", Paths = [a.Path],
            OutputSelection = new() { Data = ["U3"], StaticFields = [], AnimationFields = [] },
        };
        Check(JsonSerializer.SerializeToElement(countRequest).GetProperty("acceptFrameCounts").GetBoolean(),
            "New scans should accept counts");
        var counted = JsonSerializer.Deserialize<OdbStepDescriptor>("""{"name":"Load","frameCount":75000}""")!;
        Check(counted.FrameCount == 75000 && counted.Frames.Count == 0 &&
            quick.StructureCatalog.Steps.Single().FrameCount == 1, "Accept counts without synthesizing timestamps");
        Check(!full.TryGetProperty("acceptAssemblyCounts", out _) && !plots.TryGetProperty("acceptAssemblyCounts", out _),
            "Never send the optional assembly mode to an old service or a complete browser scan");
        var assemblyRequest = JsonSerializer.SerializeToElement(new OdbPostprocessScanCreateRequest
        {
            ClientRequestId = "assembly", Root = request.Root, Paths = request.Paths, ParametersOnly = true,
            OutputSelection = countRequest.OutputSelection, AcceptAssemblyCounts = true,
        });
        Check(assemblyRequest.GetProperty("acceptAssemblyCounts").GetBoolean()
            && assemblyRequest.GetProperty("acceptFrameCounts").GetBoolean(), "Editor can opt into assembly counts");
        var partial = JsonSerializer.Deserialize<OdbStructureCatalog>(
            """{"schemaVersion":1,"scope":"assembly","frameAvailability":"counts_only","steps":[{"name":"Load","frameCount":12}]}""")!;
        Check(partial.ParametersOnly && partial.Steps.Single().FrameCount == 12 && partial.Steps.Single().Frames.Count == 0,
            "Assembly counts require a full read before browsing");
        Console.WriteLine("21 incremental ODB structure checks passed");
    }
}
