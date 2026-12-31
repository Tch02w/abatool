namespace AbaqusTools.WinUI.Services;

/// <summary>UI-thread edits on the stable rows maintained by QueueListUpdates.</summary>
internal sealed class CandidateSelectionBuffer
{
    private readonly Dictionary<string, JobQueueItem> _pending = new(StringComparer.Ordinal);
    public bool HasPending => _pending.Count > 0;

    public void Record(JobQueueItem item, bool selected)
    {
        _pending[item.ItemId] = item;
        item.SetPendingCheck(selected);
    }

    public async Task FlushAsync(
        Func<IReadOnlyList<string>, bool, Task<JobQueueCommandResponse>> save,
        Action<JobQueueSnapshot> applySnapshot)
    {
        try
        {
            while (HasPending)
            {
                // The API accepts one value per request. More clicks can arrive during the await,
                // including a change of mind about an ID that is already on its way to the server.
                var value = _pending.Values.First().CandidateChecked;
                var ids = _pending.Values.Where(row => row.CandidateChecked == value)
                    .Select(row => row.ItemId).ToArray();
                var response = await save(ids, value);
                var snapshot = response.Snapshot;
                applySnapshot(snapshot);
                var confirmed = snapshot.Candidates.ToDictionary(row => row.ItemId, row => row.Selected,
                    StringComparer.Ordinal);
                if (ids.Any(id => !confirmed.TryGetValue(id, out var actual) || actual != value)
                    || _pending.Keys.Any(id => !confirmed.ContainsKey(id)))
                    throw new InvalidOperationException("候选作业已发生变化，请核对最新勾选。");

                foreach (var row in _pending.Values.ToArray())
                {
                    if (row.CandidateChecked != confirmed[row.ItemId]) continue;
                    _pending.Remove(row.ItemId);
                    row.SetPendingCheck(null);
                }
            }
        }
        finally
        {
            // A failed or cancelled write discards only edits not yet confirmed by a snapshot.
            foreach (var row in _pending.Values) row.SetPendingCheck(null);
            _pending.Clear();
        }
    }
}
