using AbaqusTools.WinUI.Models;

namespace AbaqusTools.WinUI.Services;

/// <summary>One scan attempt. Rows can share a file name or be hidden by the current filter.</summary>
internal sealed class OdbScanProgress
{
    private readonly Dictionary<string, OdbFileRow> _rows;
    private readonly Dictionary<OdbFileRow, (long Sequence, string Status)> _latest = [];

    public OdbScanProgress(IEnumerable<OdbFileRow> rows)
    {
        _rows = rows.ToDictionary(row => Path.GetFullPath(row.Path), StringComparer.OrdinalIgnoreCase);
        foreach (var row in _rows.Values) row.MarkStructureAnalysisPending();
    }

    public int Completed => _latest.Values.Count(change => change.Status is "cached" or "succeeded");
    public int Count => _rows.Count;

    public string DisplayPhase(string fallback, string? scanDetail = null)
    {
        // Older backends return only a batch phase and no per-file events.
        if (_latest.Count == 0 && string.IsNullOrWhiteSpace(scanDetail)) return fallback;
        var phase = $"已读取 {Completed} / {Count}";
        var errors = _latest.Values.Count(change => change.Status == "failed");
        if (errors > 0) phase += $" · 失败 {errors}";
        if (!string.IsNullOrWhiteSpace(scanDetail)) return $"{phase} · {scanDetail}";
        var reading = _latest.Where(pair => pair.Value.Status == "running")
            .Select(pair => Path.GetFileName(pair.Key.Path)).ToArray();
        return reading.Length switch
        {
            0 => phase,
            1 => $"{phase} · 正在读取 {reading[0]}",
            _ => $"{phase} · 同时读取 {reading.Length} 项"
        };
    }

    public void Apply(IReadOnlyList<OdbScanChange> changes)
    {
        foreach (var change in changes)
        {
            if (!change.IsValid || !_rows.TryGetValue(Path.GetFullPath(change.Path), out var row))
                throw new InvalidDataException("结构进度与本次选择的 ODB 路径不符。");
            if (_latest.TryGetValue(row, out var last) && change.Sequence <= last.Sequence) continue;
            switch (change.Status)
            {
                case "running":
                    row.MarkStructureAnalysisRunning();
                    break;
                case "succeeded":
                case "cached":
                    row.ApplyPostprocessScan(change.Item!, change.Status == "cached");
                    break;
                case "failed" when change.Item is not null:
                    row.ApplyPostprocessScan(change.Item);
                    break;
                default:
                    row.MarkStructureAnalysisIncomplete(change.Message,
                        change.Status == "failed" ? "分析失败" : "未完成", retry: true);
                    break;
            }
            _latest[row] = (change.Sequence, change.Status);
        }
    }

    public int FinishSuccess(IReadOnlyList<OdbPostprocessScanItem> items)
    {
        var returned = new HashSet<OdbFileRow>();
        foreach (var item in items)
        {
            if (!Path.IsPathFullyQualified(item.Path)
                || !_rows.TryGetValue(Path.GetFullPath(item.Path), out var row) || !returned.Add(row))
                throw new InvalidDataException("结构结果的路径重复或不属于本次请求。");
            // The complete result is authoritative, including when connected to an older control plane.
            row.ApplyPostprocessScan(item, _latest.GetValueOrDefault(row).Status == "cached");
        }
        foreach (var row in _rows.Values)
            if (!returned.Contains(row)) row.MarkStructureAnalysisIncomplete("没有返回 ODB 结构结果。", retry: true);
        return Count - returned.Count;
    }

    public void FinishIncomplete(string status, string message)
    {
        foreach (var row in _rows.Values)
        {
            if (_latest.TryGetValue(row, out var change) && change.Status != "running") continue;
            row.MarkStructureAnalysisIncomplete(message, status, retry: true);
        }
    }
}
