namespace AbaqusTools.WinUI.Services;

public sealed class OdbResultGraphNode
{
    public string NodeId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string ParentNodeId { get; set; } = string.Empty;
    public string OdbPath { get; set; } = string.Empty;
    public string InpPath { get; set; } = string.Empty;
}

public sealed class OdbResultGraphSnapshot
{
    public int SchemaVersion { get; init; }
    public int Revision { get; init; }
    public string OutputDirectory { get; init; } = string.Empty;
    public IReadOnlyList<OdbResultGraphNode> Nodes { get; init; } = [];

    internal bool HasEdits(string outputDirectory, IReadOnlyList<OdbResultGraphNode> editedNodes)
    {
        if (OutputDirectory != outputDirectory || Nodes.Count != editedNodes.Count) return true;
        for (var index = 0; index < Nodes.Count; index++)
        {
            var saved = Nodes[index];
            var edited = editedNodes[index];
            if (saved.NodeId != edited.NodeId || saved.ParentNodeId != edited.ParentNodeId
                || saved.Name != edited.Name || saved.OdbPath != edited.OdbPath || saved.InpPath != edited.InpPath)
                return true;
        }
        return false;
    }
}

public sealed class OdbResultBatchPlan
{
    public int SchemaVersion { get; init; }
    public int GraphRevision { get; init; }
    public bool Valid { get; init; }
    public IReadOnlyList<string> Issues { get; init; } = [];
    public IReadOnlyList<RestartResultPlan> Plans { get; init; } = [];

    // Valid plans reserve a unique path per independent stage. Keep each
    // ancestry unchanged for submission and number only the visible rows.
    internal static IReadOnlyList<OdbResultStageRow> DisplaySteps(IReadOnlyList<RestartResultPlan> plans) =>
        plans.SelectMany(plan => plan.Steps)
            .GroupBy(step => step.OutputOdb, StringComparer.OrdinalIgnoreCase)
            .Select((group, index) =>
            {
                var step = group.First();
                var count = group.Count();
                var suffix = count > 1 ? $"（{count} 个目标共用）" : string.Empty;
                return new OdbResultStageRow($"步骤 {index + 1} · 生成 {step.JobName} 的完整结果{suffix}", step.Detail);
            }).ToArray();
}

public sealed record OdbResultStageRow(string Title, string Detail);
