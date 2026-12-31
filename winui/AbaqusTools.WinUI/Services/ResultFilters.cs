namespace AbaqusTools.WinUI.Services;

internal sealed record ResultSectionOption(string Key, string Label, int? Count = null)
{
    public override string ToString() => Count is int count ? $"{Label} ({count})" : Label;
}

internal static class ResultFilters
{
    private static readonly IReadOnlyList<ResultSectionOption> Sections =
    [
        new("common", "常用"),
        new("data", "数据"),
        new("plots", "曲线图"),
        new("contours", "云图"),
        new("animations", "动画"),
        new("info", "说明与日志"),
        new("all", "全部"),
    ];

    // Recommended files also belong to a primary section. Never sum the categories.
    internal static IReadOnlyList<ResultSectionOption> Options(ResultRecordsResponse? page) =>
        page is null || page.Source == "direct" ? Sections : Sections.Select(option =>
            page.SectionCounts.TryGetValue(option.Key, out var count)
                ? option with { Count = count } : option).ToArray();

    internal static string CountText(ResultRecordsResponse page) =>
        page.Source != "direct" && page.TotalCount > page.FilteredCount
            ? $"匹配 {page.FilteredCount} / {page.TotalCount}"
            : $"{page.FilteredCount} 个结果";

    internal static bool CanShowAll(ResultRecordsResponse? page) =>
        page is { Source: "index" or "shared_asset", TotalCount: > 0, FilteredCount: 0 };
}
