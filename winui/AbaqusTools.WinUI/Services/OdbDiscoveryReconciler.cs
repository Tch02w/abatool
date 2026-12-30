using AbaqusTools.WinUI.Models;

namespace AbaqusTools.WinUI.Services;

public sealed record OdbDiscoveryRows(IReadOnlyList<OdbFileRow> Rows, IReadOnlyList<OdbFileRow> SelectedRows);

public static class OdbDiscoveryReconciler
{
    // A path being edited is not yet the owner of the selected models. In
    // particular, a relative path must never resolve against the process CWD.
    public static string? MatchingRoot(string? input, string? displayedRoot)
    {
        var owner = OdbPostprocessResultLocations.FullPath(displayedRoot);
        return owner is not null && string.Equals(owner, OdbPostprocessResultLocations.FullPath(input),
            StringComparison.OrdinalIgnoreCase) ? owner : null;
    }

    // Active and suspended queues remain accessible for cancellation and recovery.
    public static bool ShowQueue(OdbPostprocessGroupQueueSnapshot queue, string? displayedRoot) =>
        !queue.IsTerminal || displayedRoot is null || MatchingRoot(queue.Root, displayedRoot) is not null;

    public static OdbDiscoveryRows Reconcile(
        IEnumerable<OdbDiscoveryItem> items, IEnumerable<OdbFileRow> previous,
        IEnumerable<string> selectedPaths, bool sameRoot)
    {
        var known = previous.ToDictionary(row => Path.GetFullPath(row.Path), StringComparer.OrdinalIgnoreCase);
        var selected = selectedPaths.Select(Path.GetFullPath).ToHashSet(StringComparer.OrdinalIgnoreCase);
        var rows = items.Select(item => sameRoot && known.TryGetValue(Path.GetFullPath(item.Path), out var old)
            ? old.WithDiscovery(item) : new OdbFileRow(item)).ToArray();
        return new(rows, rows.Where(row => !sameRoot || selected.Contains(Path.GetFullPath(row.Path))).ToArray());
    }
}
