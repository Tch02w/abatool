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
        if (queue.CurrentGroupId.Length > 0) return queue.CurrentGroupId;
        var problem = queue.Groups.FirstOrDefault(item => item.Status is "failed" or "interrupted")
            ?? queue.Groups.FirstOrDefault(item => item.Status == "cancelled" || item.SharingWarnings > 0);
        return problem?.GroupId ?? queue.Groups[0].GroupId;
    }

    // Other groups may finish while the editor is open. Never substitute a different
    // entry, overwrite concurrent changes to the same plan, or retry an unknown POST.
    public static async Task<OdbPostprocessGroupQueueSnapshot> SavePendingAsync(
        OdbPostprocessGroupQueueSnapshot original, OdbPostprocessGroupQueueItem entry,
        OdbPostprocessGroupQueueSnapshot current,
        Func<long, Task<OdbPostprocessGroupQueueSnapshot>> send,
        Func<Task<OdbPostprocessGroupQueueSnapshot>> refresh)
    {
        var edit = new OdbPendingGroupEdit(original, entry);
        void Verify(OdbPostprocessGroupQueueSnapshot latest)
        {
            if (edit.BlockReason(latest) is { } reason)
                throw new InvalidOperationException($"“{entry.Name}”{reason}");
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

/// <summary>The open dialog and optimistic save must agree about the exact group being edited.</summary>
internal sealed class OdbPendingGroupEdit(OdbPostprocessGroupQueueSnapshot original, OdbPostprocessGroupQueueItem entry)
{
    private string? _initialFingerprint;

    // A parent revision also advances when unrelated groups make progress.
    // Only a change to this plan, its identity or its eligibility blocks saving.
    public string? BlockReason(OdbPostprocessGroupQueueSnapshot? latest)
    {
        if (latest is null || latest.Version < original.Version)
            return "队列状态待确认。请关闭窗口并刷新队列状态。";
        if (latest.OperationId != original.OperationId || latest.ClientRequestId != original.ClientRequestId
            || latest.Groups.FirstOrDefault(item => item.GroupId == entry.GroupId) is not { } target
            || target.GroupKey != entry.GroupKey)
            return "队列或目标组已变化。请关闭窗口并重新选择。";
        if (target.Status != "queued")
            return target.Status switch
            {
                "running" => "该组已开始执行，本次修改未保存。",
                "succeeded" => "该组已完成，本次修改未保存。",
                "skipped" => "该组已跳过，本次修改未保存。",
                "cancelled" or "cancelling" => "该组已取消或正在取消，本次修改未保存。",
                "failed" or "interrupted" => "该组执行失败或中断，本次修改未保存。",
                _ => "该组已不在等待中，本次修改未保存。",
            };
        if (latest.Status is not ("queued" or "running"))
            return "队列已暂停或停止，本次修改未保存。";
        if (entry.Status != "queued" || entry.Run is null || target.Run is null
            || (!ReferenceEquals(entry.Run, target.Run)
                && (_initialFingerprint ??= OdbPostprocessDraftRecovery.Fingerprint(entry.Run))
                    != OdbPostprocessDraftRecovery.Fingerprint(target.Run)))
            return "该组设置已变化。请关闭窗口并重新编辑。";
        return null;
    }
}
