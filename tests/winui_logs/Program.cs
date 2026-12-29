using AbaqusTools.WinUI.Services;

try
{
    if (args.Contains("--verify-failure-exit"))
    {
        throw new InvalidOperationException("Intentional test-runner failure-exit verification");
    }

    UnchangedSnapshotsDoNotWrite();
    SelectedTextSurvivesNewLogs();
    ChangedHeaderAndTruncatedLogsKeepCopyText();
    DragStartDefersWithoutAnExistingSelection();
    PendingSnapshotsAreCoalesced();
    SwitchingJobsDiscardsPendingOldLogs();
    IdenticalTextForAnotherJobResetsSelection();
    RevertedSnapshotClearsPendingUpdate();
    ScrollPolicyPreservesReadingPosition();
    ReadingHistorySurvivesRepeatedRollovers();
    SelectionAndScrollAreIndependent();
    NewAttemptDiscardsPendingHistory();
    PostprocessAppendsAndGroupChangesRespectSelection();
    ExplicitJumpFlushesLatestGroup();
    MetadataOnlyPreservesReading();
    ChangingScopeRetiresPreviousLog();
    Console.WriteLine("16 runtime-log interaction behavior checks passed");
    StaIncrementChecks.Run();
}
catch (Exception exception)
{
    Console.Error.WriteLine(exception);
    Environment.ExitCode = 1;
}

static void Check(bool condition, string message)
{
    if (!condition) throw new InvalidOperationException(message);
}

static void MetadataOnlyPreservesReading()
{
    var state = new RuntimeLogUpdateState("");
    state.SetSnapshot("local:A\n1", "old", false);
    state.SetSnapshot("local:A\n1", "new", true);
    Check(state.BeginRead("local:A\n1") is null && state.HasPendingText
        && state.Flush(false)?.Text == "new", "Metadata must not discard the selected job's pending update.");
}

static void ChangingScopeRetiresPreviousLog()
{
    var state = new RuntimeLogUpdateState("");
    state.SetSnapshot("local:A\n1", "local attempt 1", false);
    state.SetSnapshot("local:A\n1", "pending from 1", true);
    Check(state.BeginRead("local:A\n2") is { ResetView: true } && !state.HasPendingText,
        "A new attempt must clear the previous attempt even while a selection is active.");
    state.SetSnapshot("local:A\n2", "local attempt 2", false);
    Check(state.BeginRead("remote:A") is { ResetView: true } && !state.LatestText.Contains("local")
        && state.SetSnapshot("remote:A", "remote", false)?.Text == "remote",
        "Changing source must not display a previous local job's log as remote output.");
}

static void UnchangedSnapshotsDoNotWrite()
{
    var view = new LogView();
    view.Snapshot("local:A", "line 1\r\nline 2");
    view.Select(0, 6);
    for (var count = 0; count < 20; count++)
        view.Snapshot("local:A", "line 1\r\nline 2");
    Check(view.Writes == 1 && view.Copy() == "line 1" && !view.State.HasPendingText,
        "Unchanged polling snapshots must not assign Text or disturb copy selection");
}

static void SelectedTextSurvivesNewLogs()
{
    var view = new LogView();
    view.Snapshot("local:A", "old line\r\nselected line");
    view.Select(10, 13);
    view.Snapshot("local:A", "old line\r\nselected line\r\nnew line");
    Check(view.Writes == 1 && view.Copy() == "selected line" && view.State.HasPendingText,
        "New log content must stay pending while text is selected");
    view.PointerDown = false;
    view.Flush();
    Check(view.Copy() == "selected line" && view.Writes == 1,
        "Pointer release must not flush while a selection remains for keyboard/context-menu copy");
    view.Select(0, 0);
    view.Flush();
    Check(view.Writes == 2 && view.Text.EndsWith("new line", StringComparison.Ordinal)
        && !view.State.HasPendingText,
        "Clearing the selection must apply the pending log once");
}

static void ChangedHeaderAndTruncatedLogsKeepCopyText()
{
    var view = new LogView();
    const string original = "进度：9%\r\n历史中文日志\r\nlatest";
    view.Snapshot("local:A", original);
    var start = original.IndexOf("历史", StringComparison.Ordinal);
    view.Select(start, "历史中文日志".Length);
    view.Snapshot("local:A", "进度：100%\r\nlatest\r\nfinished");
    Check(view.Copy() == "历史中文日志" && view.Text == original,
        "Changing headers and tail-window truncation must not replace selected old text");
    view.Select(0, 0);
    view.Flush();
    Check(view.Text == "进度：100%\r\nlatest\r\nfinished",
        "After reading, replace with the latest full snapshot without stitching discarded logs");
}

static void DragStartDefersWithoutAnExistingSelection()
{
    var view = new LogView();
    view.Snapshot("remote:A", "old");
    view.PointerDown = true;
    view.Snapshot("remote:A", "new");
    Check(view.Text == "old" && view.State.HasPendingText,
        "A pointer-down before the first selected character must also defer updates");
    view.PointerDown = false;
    view.Flush();
    Check(view.Text == "new", "A completed click with no selection may release the pending snapshot");
}

static void PendingSnapshotsAreCoalesced()
{
    var view = new LogView();
    view.Snapshot("remote:A", "initial");
    view.Select(0, 7);
    for (var count = 1; count <= 100; count++)
        view.Snapshot("remote:A", $"snapshot {count}");
    Check(view.Copy() == "initial" && view.Writes == 1,
        "Multiple polls must retain a stable selection without writing intermediate snapshots");
    view.Select(0, 0);
    view.Flush();
    view.Flush();
    Check(view.Text == "snapshot 100" && view.Writes == 2,
        "Only the newest pending full snapshot should be applied, exactly once");
}

static void SwitchingJobsDiscardsPendingOldLogs()
{
    var view = new LogView();
    view.Snapshot("local:A", "A old");
    view.Select(0, 1);
    view.Snapshot("local:A", "A pending");
    view.Snapshot("local:B", "B log");
    view.Flush();
    Check(view.Text == "B log" && view.SelectionLength == 0 && !view.State.HasPendingText,
        "A job switch must clear the old selection and discard pending text from the former job");
    view.Snapshot(null, "No job");
    Check(view.Text == "No job" && view.LastResetView,
        "Removing the selected job must reset the log view rather than retaining another job's content");
}

static void IdenticalTextForAnotherJobResetsSelection()
{
    var view = new LogView();
    view.Snapshot("local:A", "running");
    view.Select(0, 7);
    view.Snapshot("remote:A", "running");
    Check(view.Writes == 2 && view.SelectionLength == 0 && view.LastResetView,
        "Local/remote job identity changes must reset context even when their text happens to match");
}

static void RevertedSnapshotClearsPendingUpdate()
{
    var view = new LogView();
    view.Snapshot("local:A", "visible");
    view.Select(0, 7);
    view.Snapshot("local:A", "pending");
    view.Snapshot("local:A", "visible");
    view.Select(0, 0);
    view.Flush();
    Check(view.Writes == 1 && view.Text == "visible" && !view.State.HasPendingText,
        "A snapshot matching the current display supersedes stale deferred text without a write");
}

static void ScrollPolicyPreservesReadingPosition()
{
    Check(!RuntimeLogUpdateState.ShouldFollowTail(120, 900),
        "Reading earlier lines must not force the view to the bottom");
    Check(RuntimeLogUpdateState.ShouldFollowTail(899.5, 900),
        "A reader at the bottom should follow new output despite subpixel rounding");
    Check(RuntimeLogUpdateState.ShouldFollowTail(0, 0),
        "A log that initially fits in the viewport should follow appended output");
}

static void ReadingHistorySurvivesRepeatedRollovers()
{
    var view = new LogView();
    view.Snapshot("local:A", "保留当前正在阅读的行");
    view.DistanceFromBottom = 400;
    for (int n = 1; n <= 10_000; n++) view.Snapshot("local:A", $"新窗口 {n}");
    Check(view.Writes == 1 && view.Text == "保留当前正在阅读的行" && view.State.HasPendingText,
        "Discarded log lines must remain readable without selecting text.");
    view.DistanceFromBottom = 0.5;
    view.Flush();
    view.Flush();
    Check(view.Writes == 2 && view.Text == "新窗口 10000" && !view.State.HasPendingText,
        "Returning to the tail should flush only the newest snapshot, once.");
}

static void SelectionAndScrollAreIndependent()
{
    var view = new LogView();
    view.Snapshot("remote:B", "older");
    view.Select(0, 5);
    view.DistanceFromBottom = 120;
    view.Snapshot("remote:B", "newer");
    view.Select(0, 0);
    view.Flush();
    Check(view.Text == "older", "Clearing selection above the tail must not scroll away.");
    view.Select(0, 5);
    view.DistanceFromBottom = 0;
    view.Flush();
    Check(view.Copy() == "older", "Scrolling to the bottom alone must not clear a selection.");
    view.Select(0, 0);
    view.Flush();
    Check(view.Text == "newer", "Clearing selection at the tail resumes live follow.");
}

static void NewAttemptDiscardsPendingHistory()
{
    var view = new LogView();
    view.Snapshot("local:A\nattempt1", "first");
    view.DistanceFromBottom = 50;
    view.Snapshot("local:A\nattempt1", "old result");
    view.Snapshot("local:A\nattempt2", "new attempt");
    Check(view.LastResetView && view.Text == "new attempt" && !view.State.HasPendingText,
        "A requeued job must never inherit the previous attempt's deferred logs.");
}

static void PostprocessAppendsAndGroupChangesRespectSelection()
{
    var view = new LogView();
    view.Snapshot(null, "scan\r\n");
    view.Select(0, 4);
    view.Snapshot(null, view.State.LatestText + "render\r\n");
    view.Snapshot(null, view.State.LatestText + "result directory\r\n");
    Check(view.State.LatestText == "scan\r\nrender\r\nresult directory\r\n" && view.Copy() == "scan",
        "Appends must consume pending text, without overwriting a selected line.");
    view.Select(0, 0);
    view.Flush();
    Check(view.Text == "scan\r\nrender\r\nresult directory\r\n" && !view.State.HasPendingText,
        "The final update must include every pending append and the result directory.");
}

static void ExplicitJumpFlushesLatestGroup()
{
    var view = new LogView();
    view.Snapshot(null, "group 1");
    view.Select(0, 7);
    view.DistanceFromBottom = 100;
    view.Snapshot(null, "group 2");
    view.Snapshot(null, "group 3");
    Check(view.Copy() == "group 1" && view.State.HasPendingText,
        "Starting another group in the same queue must preserve the selected text.");
    Check(view.State.Flush(interacting: false)?.Text == "group 3" && !view.State.HasPendingText,
        "Jump to latest must show only the newest group even while the reader is above the tail.");
}

// Model the destructive Text assignment that caused the bug: an assignment clears
// native text selection. The production state must avoid issuing it while copying.
sealed class LogView
{
    public RuntimeLogUpdateState State { get; } = new("placeholder");
    public string Text { get; private set; } = "placeholder";
    public int SelectionStart { get; private set; }
    public int SelectionLength { get; private set; }
    public bool PointerDown { get; set; }
    public double DistanceFromBottom { get; set; }
    private bool Defer => RuntimeLogUpdateState.ShouldDefer(PointerDown, SelectionLength, 0, DistanceFromBottom);
    public int Writes { get; private set; }
    public bool LastResetView { get; private set; }

    public void Select(int start, int length)
    {
        SelectionStart = start;
        SelectionLength = length;
    }

    public string Copy() => Text.Substring(SelectionStart, SelectionLength);

    public void Snapshot(string? key, string text) =>
        Apply(State.SetSnapshot(key, text, Defer));

    public void Flush() => Apply(State.Flush(Defer));

    private void Apply(RuntimeLogTextUpdate? update)
    {
        if (update is null) return;
        Text = update.Text;
        SelectionStart = 0;
        SelectionLength = 0;
        LastResetView = update.ResetView;
        Writes++;
    }
}
