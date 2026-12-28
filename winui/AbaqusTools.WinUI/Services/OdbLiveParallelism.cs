namespace AbaqusTools.WinUI.Services;

/// <summary>The live editor owns a single attempt, independently of the saved run settings.</summary>
internal sealed class OdbLiveParallelism
{
    public OdbPostprocessOperationSnapshot? Current { get; private set; }
    private OdbPostprocessOperationSnapshot? _pending;
    public bool Busy => _pending is not null;

    public void Clear()
    {
        Current = null;
        _pending = null;
    }

    public static bool SameAttempt(OdbPostprocessOperationSnapshot? left, OdbPostprocessOperationSnapshot right) =>
        left is not null && left.OperationId == right.OperationId && left.AttemptId == right.AttemptId && left.Kind == right.Kind;

    public bool Observe(OdbPostprocessOperationSnapshot next)
    {
        if (!SameAttempt(Current, next)) Clear();
        else if (next.Version < Current!.Version) return false;

        if (next.Status != "running" || next.Kind is not ("odb.postprocess.scan" or "odb.postprocess.run")
            || string.IsNullOrWhiteSpace(next.OperationId) || string.IsNullOrWhiteSpace(next.AttemptId)
            || next.Parallelism is not { Limit: > 0, Revision: > 0 } sample || sample.Maximum < sample.Limit)
        {
            Clear();
            return true;
        }
        // Occupancy can change without a new log or operation version. A slower
        // poll must not overwrite a newer limit returned by the update request.
        if (Current?.Parallelism is { } previous && (sample.Revision < previous.Revision
                || (sample.Revision == previous.Revision && sample.ElapsedMs < previous.ElapsedMs))) return false;
        Current = next;
        return true;
    }

    public OdbPostprocessOperationSnapshot? BeginChange(int workers)
    {
        if (Busy || Current?.Parallelism is not { } state || workers < 1
            || workers > state.Maximum || workers == state.Limit) return null;
        return _pending = Current;
    }

    public bool EndChange(OdbPostprocessOperationSnapshot original)
    {
        if (!ReferenceEquals(_pending, original)) return false;
        _pending = null;
        return true;
    }
}
