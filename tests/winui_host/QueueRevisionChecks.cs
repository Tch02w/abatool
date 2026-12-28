using AbaqusTools.WinUI.Services;

internal static class QueueRevisionChecks
{
    public static void Run(Action<bool, string> check)
    {
        const string first = "11111111111111111111111111111111-1";
        const string next = "11111111111111111111111111111111-2";
        JobQueueItem Row(string id, int index) => new() { ItemId = id, Index = index };
        var a = Row("a", 1);
        var b = Row("b", 2);
        var stable = Row("stable", 1);
        LocalQueueRuntimeSnapshot Delta(string[]? order, params JobQueueItem[] rows) => new()
        {
            SchemaVersion = 1, Revision = next, BaseRevision = first, QueueOrder = order,
            Queue = new() { SchemaVersion = 1, QueueCount = 2, CandidateCount = 1, QueueItems = rows },
        };
        var patch = Delta(["b", "c"], Row("c", 2));
        check(patch.TryApplyChanges(first, [stable], [a, b]), "valid add/remove patch rejected");
        check(patch.Queue.QueueItems.Select(row => row.ItemId).SequenceEqual(["b", "c"])
              && patch.Queue.QueueItems[0].Index == 1 && b.Index == 2
              && ReferenceEquals(patch.Queue.Candidates[0], stable), "queue order or baseline changed");
        var single = Delta(null, Row("b", 2));
        check(single.TryApplyChanges(first, [stable], [a, b])
              && ReferenceEquals(single.Queue.QueueItems[0], a), "unchanged row not reused");
        check(!Delta(null).TryApplyChanges(next, [stable], [a, b]), "wrong baseline accepted");
        foreach (var revision in new[] { first[..^1] + "3", "22222222222222222222222222222222-2" })
        {
            var skipped = new LocalQueueRuntimeSnapshot
            {
                SchemaVersion = 1, Revision = revision, BaseRevision = first, Queue = new() { SchemaVersion = 1 },
            };
            check(!skipped.TryApplyChanges(first, [], []), "nonconsecutive revision accepted");
        }
        foreach (var bad in new[] {
            Delta(["a", "a"]), Delta(["a", "missing"]), Delta(["a", "b"], Row("b", 1)),
            Delta(null, Row("bad", 1)), Delta(null, a, a), Delta([]) })
            check(!bad.TryApplyChanges(first, [stable], [a, b]), "invalid patch accepted");
    }
}
