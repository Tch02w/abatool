using System.Text.Json;

namespace AbaqusTools.WinUI.Services;

internal sealed class OdbLegacyPostprocessWorkspace
{
    private static readonly StringComparer Names = StringComparer.OrdinalIgnoreCase;
    private static readonly JsonSerializerOptions Wire = new(JsonSerializerDefaults.Web) { RespectNullableAnnotations = true };
    public required string Root { get; init; }
    public required List<Group> Groups { get; init; }
    public required List<Row> Rows { get; init; }
    public required OutputOptions Output { get; init; }
    internal sealed record Group(string Name, List<string> Members, Dictionary<string, OdbLegendOverride> LegendOverrides);
    internal sealed record Row(string Path, bool Selected, Dictionary<string, string?> Parameters);

    internal static OdbLegacyPostprocessWorkspace? Read(JsonElement? payload, string root)
    {
        if (payload is null) return null;
        var saved = payload.Value.Deserialize<OdbLegacyPostprocessWorkspace>(Wire);
        if (saved is null || !Names.Equals(OdbPostprocessDraftRecovery.RootKey(saved.Root), OdbPostprocessDraftRecovery.RootKey(root)))
            throw new InvalidDataException("旧版配置与当前发现的工程目录不一致。");
        return saved;
    }

    // The caller supplies a private snapshot. Nothing is published until the entire import validates.
    public void ApplyTo(OdbPostprocessWorkspace snapshot, IReadOnlyList<string> discovered)
    {
        var byPath = snapshot.AllRows.ToDictionary(row => Path.GetFullPath(row.Path), Names);
        OdbPostprocessSavedRow EnsureRow(string path)
        {
            var key = Path.GetFullPath(path);
            if (!byPath.TryGetValue(key, out var row))
                byPath.Add(key, row = new() { Path = path, Selected = true });
            return row;
        }
        var groupNames = Groups.Select(g => g.Name).ToArray();
        var importedNames = groupNames.ToHashSet(Names);
        var memberships = new Dictionary<string, List<string>>(Names);
        var orders = snapshot.GroupMemberOrder.Where(p => !importedNames.Contains(p.Key)).ToDictionary(Names);
        var legends = snapshot.Legends.Where(p => !importedNames.Contains(p.Key)).ToDictionary(Names);
        foreach (var group in Groups)
        {
            orders[group.Name] = [.. group.Members];
            legends[group.Name] = new(group.LegendOverrides);
            foreach (var path in group.Members)
            {
                var row = EnsureRow(path);
                if (!memberships.TryGetValue(row.Path, out var list))
                    memberships[row.Path] = list = [];
                list.Add(group.Name);
            }
        }
        foreach (var config in Rows)
        {
            var row = EnsureRow(config.Path);
            row.Selected = config.Selected;
            row.LegacyInputs = config.Parameters.Count == 0 ? null : new(config.Parameters);
        }
        var visible = discovered.Select(EnsureRow).ToList();
        var available = visible.Select(row => row.Path).ToHashSet(Names);
        foreach (var row in byPath.Values)
        {
            var nativeOnly = OdbComparisonGroups.ParseNames(row.Group).Where(name => !importedNames.Contains(name));
            row.Group = string.Join("；", (memberships.GetValueOrDefault(row.Path) ?? []).Concat(nativeOnly));
        }
        var catalog = orders.Keys.Concat(legends.Keys).Concat(byPath.Values.SelectMany(r => OdbComparisonGroups.ParseNames(r.Group)));
        snapshot.GroupMemberOrder = orders;
        snapshot.Legends = legends;
        snapshot.GroupCreationOrder = [.. OdbComparisonGroups.OrderGroupNames(catalog, groupNames.Concat(snapshot.GroupCreationOrder ?? []))];
        snapshot.GroupExecutionOrder = [.. OdbComparisonGroups.OrderGroupNames(snapshot.GroupCreationOrder, groupNames.Concat(snapshot.GroupExecutionOrder))];
        snapshot.Rows = visible;
        var unavailable = byPath.Values.Where(row => !available.Contains(row.Path)).ToList();
        snapshot.UnavailableRows = unavailable.Count == 0 ? null : unavailable;
        Output.ApplyTo(snapshot.Output);
        OdbPostprocessWorkspaceStore.Validate(snapshot);
    }

    internal sealed class OutputOptions
    {
        public int? ParallelWorkers { get; init; }
        public int? ExpectedRebarCount { get; init; }
        public string? RebarMethod { get; init; }
        public string? ImageUnit { get; init; }
        public int? ImageWidth { get; init; }
        public int? ImageHeight { get; init; }
        public double? RebarTolerance { get; init; }
        public bool? WhiteBackground { get; init; }
        public bool? TransparentBackground { get; init; }

        internal void ApplyTo(OdbPostprocessOutputOptions target)
        {
            if (ImageUnit is not null && ImageUnit != target.ImageUnit)
            {
                target.ImageWidth = (int)OdbPostprocessOutputOptions.ConvertImageDimension(target.ImageWidth, ImageUnit);
                target.ImageHeight = (int)OdbPostprocessOutputOptions.ConvertImageDimension(target.ImageHeight, ImageUnit);
                target.ImageUnit = ImageUnit;
            }
            target.ImageWidth = ImageWidth ?? target.ImageWidth;
            target.ImageHeight = ImageHeight ?? target.ImageHeight;
            target.ParallelWorkers = ParallelWorkers ?? target.ParallelWorkers;
            target.ExpectedRebarCount = ExpectedRebarCount ?? target.ExpectedRebarCount;
            target.RebarMethod = RebarMethod ?? target.RebarMethod;
            target.RebarTolerance = RebarTolerance ?? target.RebarTolerance;
            target.WhiteBackground = WhiteBackground ?? target.WhiteBackground;
            target.TransparentBackground = TransparentBackground ?? target.TransparentBackground;
            if ((WhiteBackground.HasValue || TransparentBackground.HasValue) && !target.WhiteBackground && !target.TransparentBackground)
                target.WhiteBackground = true;
        }
    }
}
