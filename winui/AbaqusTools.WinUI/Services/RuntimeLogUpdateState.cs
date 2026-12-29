namespace AbaqusTools.WinUI.Services;

/// <summary>Coalesces log snapshots while a reader selects text or reads older lines.</summary>
internal sealed class RuntimeLogUpdateState(string initialText)
{
    private string? _jobKey;
    private string _displayedText = initialText;
    private string? _pendingText;

    public bool HasPendingText => _pendingText is not null;
    // Incremental producers must append to the newest snapshot, even while the view is frozen.
    public string LatestText => _pendingText ?? _displayedText;

    // A metadata-only poll for this job must not erase the last text or a
    // pending update. On a switch, retire the previous job's text immediately.
    public RuntimeLogTextUpdate? BeginRead(string jobKey) =>
        string.Equals(_jobKey, jobKey, StringComparison.Ordinal)
            ? null : SetSnapshot(jobKey, "正在读取运行日志…", interacting: false);

    public RuntimeLogTextUpdate? SetSnapshot(string? jobKey, string text, bool interacting)
    {
        var changedJob = !string.Equals(_jobKey, jobKey, StringComparison.Ordinal);
        _jobKey = jobKey;
        if (changedJob)
        {
            _pendingText = null;
            _displayedText = text;
            return new RuntimeLogTextUpdate(text, ResetView: true);
        }

        if (string.Equals(_displayedText, text, StringComparison.Ordinal))
        {
            _pendingText = null;
            return null;
        }

        _pendingText = text;
        return Flush(interacting);
    }

    public RuntimeLogTextUpdate? Flush(bool interacting)
    {
        if (interacting || _pendingText is null)
        {
            return null;
        }

        _displayedText = _pendingText;
        _pendingText = null;
        return new RuntimeLogTextUpdate(_displayedText, ResetView: false);
    }

    // Once a bounded log rolls over, restoring the pixel offset alone shows unrelated lines.
    public static bool ShouldDefer(bool pointerDown, int selectionLength, double verticalOffset, double scrollableHeight) =>
        pointerDown || selectionLength > 0 || !ShouldFollowTail(verticalOffset, scrollableHeight);

    public static bool ShouldFollowTail(double verticalOffset, double scrollableHeight) =>
        scrollableHeight - verticalOffset <= 1.0;
}

internal sealed record RuntimeLogTextUpdate(string Text, bool ResetView);
