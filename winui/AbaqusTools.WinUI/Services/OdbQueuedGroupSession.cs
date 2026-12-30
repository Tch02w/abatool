using System.Collections.ObjectModel;
using System.ComponentModel;

namespace AbaqusTools.WinUI.Services;

public sealed class OdbQueuedGroupChoice(string id, string label) : INotifyPropertyChanged
{
    public string Id { get; } = id;
    public string Label { get; private set; } = label;
    public event PropertyChangedEventHandler? PropertyChanged;
    public override string ToString() => Label;

    internal void Update(string value)
    {
        if (Label == value) return;
        Label = value;
        PropertyChanged?.Invoke(this, new(nameof(Label)));
    }
}

/// <summary>Remember a queue entry, never the transient index or a reusable group name.</summary>
internal sealed class OdbQueuedGroupSession
{
    private string? _operation;
    private string? _group;
    private string? _displayedOperation;

    public ObservableCollection<OdbQueuedGroupChoice> Choices { get; } = [];

    // The server appends entries and keeps completed groups in place. A reset on
    // every status change would dismiss the popup and invalidate focused items.
    public OdbQueuedGroupChoice UpdateChoices(OdbPostprocessGroupQueueSnapshot queue,
        Func<OdbPostprocessGroupQueueItem, int, string> label)
    {
        if (_displayedOperation != queue.OperationId)
        {
            Choices.Clear();
            _displayedOperation = queue.OperationId;
        }
        var index = 0;
        foreach (var entry in queue.Groups)
        {
            var text = label(entry, index + 1);
            if (index < Choices.Count && Choices[index].Id == entry.GroupId)
                Choices[index].Update(text);
            else
            {
                var replacement = new OdbQueuedGroupChoice(entry.GroupId, text);
                if (index < Choices.Count) Choices[index] = replacement;
                else Choices.Add(replacement);
            }
            index++;
        }
        while (Choices.Count > index) Choices.RemoveAt(Choices.Count - 1);
        var chosen = Resolve(queue);
        return Choices.First(item => item.Id == chosen);
    }

    public void Restore(IReadOnlyDictionary<string, string> fields)
    {
        fields.TryGetValue("GroupQueueOperation", out _operation);
        fields.TryGetValue("GroupQueueSelection", out _group);
    }

    public void Capture(IDictionary<string, string> fields)
    {
        if (string.IsNullOrEmpty(_operation) || string.IsNullOrEmpty(_group)) return;
        fields["GroupQueueOperation"] = _operation;
        fields["GroupQueueSelection"] = _group;
    }

    public void Select(OdbPostprocessGroupQueueSnapshot queue, string groupId)
    {
        _operation = queue.OperationId;
        _group = groupId;
    }

    public string Resolve(OdbPostprocessGroupQueueSnapshot queue)
    {
        if (_operation == queue.OperationId && queue.Groups.Any(item => item.GroupId == _group)) return _group!;
        return queue.CurrentGroupId.Length > 0 ? queue.CurrentGroupId : queue.Groups[0].GroupId;
    }

    // Other groups may finish while the editor is open. Never substitute a different
    // entry, overwrite concurrent changes to the same plan, or retry an unknown POST.
    public static async Task<OdbPostprocessGroupQueueSnapshot> SavePendingAsync(
        OdbPostprocessGroupQueueSnapshot original, OdbPostprocessGroupQueueItem entry,
        OdbPostprocessGroupQueueSnapshot current,
        Func<long, Task<OdbPostprocessGroupQueueSnapshot>> send,
        Func<Task<OdbPostprocessGroupQueueSnapshot>> refresh)
    {
        void Verify(OdbPostprocessGroupQueueSnapshot latest)
        {
            if (latest.OperationId != original.OperationId || latest.ClientRequestId != original.ClientRequestId
                || latest.Version < original.Version || latest.Status is not ("queued" or "running")
                || latest.Groups.FirstOrDefault(item => item.GroupId == entry.GroupId) is not
                    { Status: "queued", Run: { } run } target
                || target.GroupKey != entry.GroupKey || entry.Status != "queued" || entry.Run is null
                || (!ReferenceEquals(entry.Run, run) && OdbPostprocessDraftRecovery.Fingerprint(entry.Run)
                    != OdbPostprocessDraftRecovery.Fingerprint(run)))
                throw new InvalidOperationException($"“{entry.Name}”已开始执行或设置已变化，请核对后重新编辑。");
        }

        Verify(current);
        try { return await send(current.Version); }
        catch (ControlPlaneException error) when (error is { StatusCode: 409, Code: "POSTPROCESS_QUEUE_CONFLICT" })
        {
            var latest = await refresh();
            if (latest.Version <= current.Version) throw;
            Verify(latest);
            return await send(latest.Version);
        }
    }
}
