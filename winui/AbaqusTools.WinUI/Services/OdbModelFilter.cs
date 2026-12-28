using AbaqusTools.WinUI.Models;

namespace AbaqusTools.WinUI.Services;

internal sealed class OdbModelFilter
{
    private HashSet<OdbFileRow> _hiddenSelection = [];
    public IReadOnlyList<OdbFileRow> Visible { get; private set; } = [];

    public bool Update(IReadOnlyList<OdbFileRow> rows, string keyword)
    {
        var text = keyword.Trim();
        IReadOnlyList<OdbFileRow> next = text.Length == 0 ? rows : rows.Where(row =>
            row.Name.Contains(text, StringComparison.OrdinalIgnoreCase)
            || row.RelativePath.Contains(text, StringComparison.OrdinalIgnoreCase)
            || row.ComparisonGroupDisplay.Contains(text, StringComparison.OrdinalIgnoreCase)).ToArray();
        if (ReferenceEquals(next, Visible)) return false;
        var changed = !next.SequenceEqual(Visible);
        Visible = next;
        return changed;
    }

    public void RememberHidden(IEnumerable<OdbFileRow> selected)
    {
        _hiddenSelection = selected.ToHashSet();
        _hiddenSelection.ExceptWith(Visible);
    }

    public OdbFileRow[] EntireSelection(IReadOnlyList<OdbFileRow> rows, IEnumerable<OdbFileRow> visibleSelection)
    {
        if (_hiddenSelection.Count == 0) return visibleSelection.ToArray();
        var selected = visibleSelection.ToHashSet();
        selected.UnionWith(_hiddenSelection);
        return rows.Where(selected.Contains).ToArray();
    }
}
