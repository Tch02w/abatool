using AbaqusTools.WinUI.Services;

try
{
    if (args.Contains("--verify-failure-exit"))
    {
        throw new InvalidOperationException("Intentional test-runner failure-exit verification");
    }
    if (args.Length == 2 && args[0] == "--export-checks")
    {
        await ResultFileExportChecks.RunAsync(args[1]);
        return;
    }

    await RefreshLoadsAfterSelectionAsync();
    await IndexSuccessLoadsAfterBothBusyStatesAsync();
    await IndexFailureAndCancellationDoNotLoadAsync();
    await FailedRefreshClearsStateAsync();
    await FailedApplyClearsStateAsync();
    await SupersededRefreshDoesNotPublishAsync();
    await SupersededFailureDoesNotClearNewResultsAsync();
    await RecoveryDoesNotLoadBeforeIndexSuccessAsync();
    await NonTerminalIndexCannotRefreshAsync();
    RecordRequestsAreInvalidated();
    await FilterDispatchAsync();
    await ResultBrowserLocationChecks.RunAsync();
    await ExplicitResultRoutesAsync();
    CheckPublishedVisits();
    CheckResultFilters();
    CheckTablePreview();
    CheckRecyclePaths();
    Console.WriteLine("10 result-browser asynchronous lifecycle checks and table preview checks passed");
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

static void CheckResultFilters()
{
    var page = new ResultRecordsResponse
    {
        Source = "index", TotalCount = 6, FilteredCount = 4, HasMore = true,
        SectionCounts = new Dictionary<string, int> { ["common"] = 4, ["data"] = 2, ["all"] = 6, ["contours"] = 0 },
    };
    var options = ResultFilters.Options(page);
    Check(options.First().ToString() == "常用 (4)" && options.Last().ToString() == "全部 (6)",
        "recommended overlaps other sections, total must come from the server");
    Check(options.Single(o => o.Key == "contours").ToString() == "云图 (0)"
        && options.Single(o => o.Key == "info").ToString() == "说明与日志", "missing counts differ from zero");
    Check(ResultFilters.CountText(page) == "匹配 4 / 6" && !ResultFilters.CanShowAll(page),
        "use all matching records, not just the current page");
    foreach (var source in new[] { "index", "shared_asset" })
    {
        var filtered = new ResultRecordsResponse { Source = source, TotalCount = 6 };
        Check(ResultFilters.CountText(filtered) == "匹配 0 / 6" && ResultFilters.CanShowAll(filtered),
            "allow clearing filters for an empty match in a populated scope");
        Check(!ResultFilters.CanShowAll(new() { Source = source }), "empty scope has nothing to reveal");
    }
    var direct = new ResultRecordsResponse { Source = "direct", FilteredCount = 6, TotalCount = 6 };
    Check(ResultFilters.CountText(direct) == "6 个结果" && !ResultFilters.CanShowAll(direct)
        && ResultFilters.Options(direct).SequenceEqual(ResultFilters.Options(null)), "direct mode has no section filter");
    Check(!ResultFilters.CanShowAll(null) && !ResultFilters.CanShowAll(new() { Source = "direct", TotalCount = 6 }),
        "clear and direct modes never offer resetting index filters");
}

static void CheckPublishedVisits()
{
    var root = Path.Combine(Path.GetTempPath(), "提取结果");
    var first = Path.Combine(root, "组", "批一");
    var second = Path.Combine(root, "组", "批二");
    var a = Path.Combine(first, "甲");
    var b = Path.Combine(first, "乙");
    var c = Path.Combine(second, "丙");
    var location = new ResultBrowserLocation { DraftRoot = root };
    location.Apply(location.BeginRead(), root);
    ResultScopeNode Scope(string path, string batch, string kind = "odb", string state = "missing") =>
        new() { Path = path, Kind = kind, TimeDirectory = batch, IndexState = state };
    Check(!location.TakeMissingIndex(Scope(a, first)), "Ordinary result browsing must stay read-only");
    Check(location.BeginPublishedVisit(root, [a]) == a, "One published model should open directly");
    Check(!location.TakeMissingIndex(Scope(a, first, state: "available"))
        && !location.TakeMissingIndex(Scope(a, first, "shared_asset"))
        && !location.TakeMissingIndex(Scope(first, second, "batch"))
        && !location.TakeMissingIndex(Scope(b, first)), "Unrelated or already indexed scopes requested a write");
    location.DirectBookmark = new(root, a, a);
    Check(!location.TakeMissingIndex(Scope(a, first)), "Direct browsing must not trigger indexing");
    location.DirectBookmark = null;
    Check(location.TakeMissingIndex(Scope(a, first)) && !location.TakeMissingIndex(Scope(first, first, "batch")),
        "Failed or cancelled automatic indexing must not loop");
    Check(location.BeginPublishedVisit(root, [a, b, c]) is null, "Multiple models require a user selection");
    Check(location.TakeMissingIndex(Scope(first, first, "batch")) && !location.TakeMissingIndex(Scope(b, first)),
        "A batch selection must consume all its published members");
    location.DraftRoot = Path.Combine(root, "待打开");
    location.Apply(location.BeginRead(root, a), root);
    Check(location.HasPendingRoot && location.TakeMissingIndex(Scope(c, second)),
        "Reloading one index must preserve other published batches under the loaded root");
    location.BeginPublishedVisit(root, [a]);
    location.BeginRead();
    Check(!location.TakeMissingIndex(Scope(a, first)), "Manual reads must forget the receipt before discovery");
    location.BeginPublishedVisit(root, [a]);
    location.EndPublishedVisit();
    Check(!location.TakeMissingIndex(Scope(a, first)), "Navigating back must not automatically replay the receipt");
    location.BeginPublishedVisit(location.DraftRoot, [a]);
    Check(!location.TakeMissingIndex(Scope(a, first)), "A different loaded root must not receive the index");
    string Request(bool createOnly) => System.Text.Json.JsonSerializer.Serialize(new ResultIndexBuildRequest
    {
        Root = root, TimeDirectory = first, ClientRequestId = "id", OnlyIfMissing = createOnly,
    });
    Check(!Request(false).Contains("onlyIfMissing") && Request(true).Contains("\"onlyIfMissing\":true"),
        "Only automatic requests should carry the new create-only flag");
    Console.WriteLine("Published result routing and create-only indexing checks passed");
}

static void CheckRecyclePaths()
{
    var root = Path.Combine(Path.GetTempPath(), "result-recycle-" + Guid.NewGuid().ToString("N"));
    Directory.CreateDirectory(root);
    var export = Path.Combine(root, "curve.csv");
    var model = Path.Combine(root, "source.odb");
    File.WriteAllText(export, "time,force");
    File.WriteAllText(model, "fixture");
    try
    {
        Check(ResultFileRecycle.ValidatePath(root, export) == export, "Export should be accepted");
        foreach (var path in new[] { model, root, Path.Combine(root, "..", "outside.csv"), Path.Combine(root, "missing.csv") })
        {
            var rejected = false;
            try { ResultFileRecycle.ValidatePath(root, path); }
            catch (IOException) { rejected = true; }
            Check(rejected, $"Unsafe recycle path accepted: {path}");
        }
        Check(File.Exists(export) && File.Exists(model), "Path validation changed source files");
        Console.WriteLine("6 result recycle path checks passed");
    }
    finally
    {
        File.Delete(export);
        File.Delete(model);
        Directory.Delete(root);
    }
}

static TaskCompletionSource<string> PendingDiscovery() =>
    new(TaskCreationOptions.RunContinuationsAsynchronously);

static async Task ExplicitResultRoutesAsync()
{
    var loads = new ResultBrowserLoadCoordinator();
    var location = new ResultBrowserLocation { DraftRoot = "known" };
    var blocked = 0;
    var fileBusy = false;
    Task Read(string root, Task<string> reply)
    {
        var read = location.BeginRead(root);
        return loads.RefreshScopesAsync(() => reply, location.ClearLoadedRoot, value => location.Apply(read, value),
            () => Task.CompletedTask, error => throw error, () => { });
    }
    Task Route(string target) => loads.OpenRootAsync(target, () => fileBusy, () => blocked++, root =>
    {
        location.DraftRoot = root;
        return Read(root, Task.FromResult(root));
    });
    var beforeLoaded = Route("GJA");
    var latest = Route("GJB");
    Check(!beforeLoaded.IsCompleted && !latest.IsCompleted && !loads.CanAutoReadRoot, "First Loaded must restore fields before explicit routing");
    location.DraftRoot = "restored known";
    loads.CompleteInitialIndexCheck();
    await Task.WhenAll(beforeLoaded, latest);
    Check(location.RequireLoadedRoot() == "GJB" && location.DraftRoot == "GJB", "Restored draft or an older route displaced the target");

    loads.LeavePage();
    var oldReply = PendingDiscovery();
    var attachmentRefresh = Read("known", oldReply.Task);
    await Route("GJB");
    oldReply.SetResult("known");
    await attachmentRefresh;
    Check(location.RequireLoadedRoot() == "GJB" && location.DraftRoot == "GJB", "Cached page published a stale explorer response");
    await Route("GJA");
    Check(location.RequireLoadedRoot() == "GJA", "A route to the already visible page must still perform a read");
    fileBusy = true;
    await Route("forbidden");
    fileBusy = false;
    loads.BeginIndex();
    await Route("forbidden");
    loads.EndIndex();
    Check(blocked == 2 && location.RequireLoadedRoot() == "GJA", "Active file or index operations must retain their source");

    var coldPage = new ResultBrowserLoadCoordinator();
    var left = coldPage.OpenRootAsync("abandoned", () => false, () => { }, _ => throw new Exception("Left page opened a pending route"));
    coldPage.LeavePage();
    await left;
    coldPage.CompleteInitialIndexCheck();
    Check(coldPage.CanAutoReadRoot, "A departed cold route must allow a normal draft restore on return");
    Console.WriteLine("6 native result route lifecycle regressions passed");
}

static void CheckTablePreview()
{
    Check(ResultTableTarget.TryParse(" 500003 ", "by", out var last, out _) && last == new ResultTableTarget(500003, 77)
        && last.PageOffset(12) == 499992, "Long table target and mixed case Excel letters");
    Check(ResultTableTarget.TryParse("50", "", out var first, out _) && first.Column is null
        && first.PageOffset(50) == 0 && first.Validate(0, 50, 4) is null, "Optional column and last visible row");
    Check(ResultTableTarget.TryParse("51", "027", out var second, out _) && second.Column == 27
        && second.PageOffset(50) == 50 && second.Validate(50, 1, 27) is null, "First row after page boundary");
    Check(ResultTableTarget.TryParse("1048576", "XFD", out var corner, out _) && corner.Column == 16384,
        "Excel worksheet boundary");
    Check(last.Validate(499992, 10, 77) is not null && last.Validate(499992, 11, 76) is not null
        && last.Validate(499992, 11, 77) is null, "Short final page and narrower table");
    foreach (var bad in new[] { "", "0", "-1", "+1", "1.0", "3e4", "9223372036854775807", "500,003" })
        Check(!ResultTableTarget.TryParse(bad, "A", out _, out _), $"Invalid row {bad}");
    foreach (var bad in new[] { "0", "A1", "1.5", "一", "x z", "-5", "ZZZZZZZZZ", "2147483648" })
        Check(!ResultTableTarget.TryParse("25", bad, out _, out _), $"Invalid column {bad}");
    Check(first.Validate(0, 50, 0) is not null, "Cannot mark a page containing only blank records");
    Console.WriteLine("22 result cell navigation checks passed");
    var empty = new ResultTablePreview([], []);
    Check(empty.ColumnCount == 0 && !empty.HasNext && empty.ToClipboardText() == "", "Empty preview");
    var headerOnly = new ResultTablePreview(["时间"], []);
    Check(headerOnly.RowCount == 0 && headerOnly.ToClipboardText() == "时间", "Header-only preview");
    var wideRow = Enumerable.Range(1, 17).Select(i => i.ToString()).ToArray();
    var table = new ResultTablePreview(["编号", ""], [wideRow, ["001", "A\tB", "含\"引号", "两\n行"]]);
    Check(table.ColumnCount == 17 && table.EndColumn == 8 && !table.HasPrevious, "Initial columns");
    Check(table.Header(0) == "编号" && table.Header(1) == "列 2" && table.Header(16) == "列 17", "Column names");
    table.Next();
    Check(table.FirstColumn == 8 && table.EndColumn == 16 && table.HasNext && table.HasPrevious, "Middle columns");
    table.Next();
    table.Next();
    Check(table.FirstColumn == 16 && table.EndColumn == 17 && !table.HasNext && table.Cell(1, 16) == "", "Last ragged column");
    var nextPage = new ResultTablePreview([], [wideRow], table.FirstColumn);
    Check(nextPage.FirstColumn == 16 && nextPage.Cell(0, 16) == wideRow[16], "Keep column group when paging rows");
    var shorter = new ResultTablePreview([], [wideRow.Take(10).ToArray()], nextPage.FirstColumn);
    Check(shorter.FirstColumn == 8 && shorter.EndColumn == 10, "Clamp to final visible group of narrower pages");
    var expected = "编号" + new string('\t', 16) + Environment.NewLine + string.Join("\t", wideRow)
        + Environment.NewLine + "001\t\"A\tB\"\t\"含\"\"引号\"\t\"两\n行\"" + new string('\t', 13);
    Check(table.ToClipboardText() == expected, "Copy includes all original columns and escapes tabs, quotes and newlines");
    table.Previous();
    table.Previous();
    table.Previous();
    Check(table.FirstColumn == 0 && !table.HasPrevious, "Return to first column");
}

static async Task RefreshLoadsAfterSelectionAsync()
{
    var view = new ResultView();
    var discovery = PendingDiscovery();
    var refresh = view.RefreshAsync(() => discovery.Task);
    Check(view.Loads.IsRefreshingScopes, "Discovery must retain its busy state until awaited work ends");
    Check(view.Scope is null && view.Records.Count == 0 && view.Preview is null,
        "A refresh must immediately invalidate the prior scope, rows and preview");
    Check(view.RecordLoads == 0, "Discovery cannot load records before it completes");
    discovery.SetResult("new-time");
    await refresh;
    Check(view.RecordLoads == 1 && view.Records.Single() == "new-time.csv",
        "Programmatic selection during refresh must be followed by exactly one real load");
    Check(view.BusyChanges.SequenceEqual(new[] { true, false }),
        "Scope busy state must be released before loading records");
}

static async Task IndexSuccessLoadsAfterBothBusyStatesAsync()
{
    var view = new ResultView();
    view.Loads.BeginIndex();
    var discovery = PendingDiscovery();
    var completion = view.Loads.CompleteIndexAsync("succeeded", () =>
    {
        Check(!view.Loads.IsIndexing, "Index success must release the index guard before refresh");
        return view.RefreshAsync(() => discovery.Task);
    });
    Check(view.Loads.IsRefreshingScopes && view.RecordLoads == 0,
        "Index success must await directory discovery before loading records");
    discovery.SetResult("indexed-time");
    await completion;
    Check(view.RecordLoads == 1 && view.Records.Single() == "indexed-time.csv",
        "Successful indexing must load records after both guards are released");
}

static async Task IndexFailureAndCancellationDoNotLoadAsync()
{
    foreach (var status in new[] { "failed", "cancelled" })
    {
        var view = new ResultView();
        view.Loads.BeginIndex();
        var refreshes = 0;
        await view.Loads.CompleteIndexAsync(status, () =>
        {
            refreshes++;
            return view.RefreshAsync(() => Task.FromResult("unexpected"));
        });
        Check(refreshes == 0 && view.RecordLoads == 0, $"{status} must not refresh or load new results");
        Check(!view.Loads.IsIndexing, $"{status} must release busy state");
    }
}

static async Task FailedRefreshClearsStateAsync()
{
    var view = new ResultView();
    var oldRequest = view.Loads.InvalidateRecords();
    var error = new IOException("result directory is unavailable");
    await view.RefreshAsync(() => Task.FromException<string>(error));
    Check(view.Scope is null && view.Records.Count == 0 && view.Preview is null,
        "Discovery failure must leave no old directory, records or preview");
    Check(view.Failures.Single() == error && view.RecordLoads == 0,
        "Discovery failure must be reported without triggering record reads");
    Check(!view.Loads.IsRefreshingScopes && !view.Loads.IsCurrentRecordRequest(oldRequest),
        "Failed refresh must release busy state and reject old record responses");
}

static async Task FailedApplyClearsStateAsync()
{
    var view = new ResultView();
    await view.RefreshAsync(() => Task.FromResult("partially-applied"), failApply: true);
    Check(view.Scope is null && view.Records.Count == 0 && view.Preview is null,
        "A tree-application exception must clear partially applied state");
    Check(view.Failures.Count == 1 && view.RecordLoads == 0 && !view.Loads.IsRefreshingScopes,
        "Apply failure cannot load records or leave the page busy");
}

static async Task SupersededRefreshDoesNotPublishAsync()
{
    var view = new ResultView();
    var oldDiscovery = PendingDiscovery();
    var newDiscovery = PendingDiscovery();
    var oldRefresh = view.RefreshAsync(() => oldDiscovery.Task);
    var newRefresh = view.RefreshAsync(() => newDiscovery.Task);
    oldDiscovery.SetResult("old-time");
    await oldRefresh;
    Check(view.Loads.IsRefreshingScopes && view.Scope is null && view.RecordLoads == 0,
        "Old completion must neither publish its tree nor release the new request's busy state");
    newDiscovery.SetResult("new-time");
    await newRefresh;
    Check(view.Scope == "new-time" && view.RecordLoads == 1,
        "Only the newest directory request may publish and load results");
}

static async Task SupersededFailureDoesNotClearNewResultsAsync()
{
    var view = new ResultView();
    var oldDiscovery = PendingDiscovery();
    var oldRefresh = view.RefreshAsync(() => oldDiscovery.Task);
    await view.RefreshAsync(() => Task.FromResult("new-time"));
    oldDiscovery.SetException(new IOException("old failure"));
    await oldRefresh;
    Check(view.Scope == "new-time" && view.Records.Single() == "new-time.csv"
        && view.Failures.Count == 0 && view.RecordLoads == 1,
        "Late failure must not clear or report against the new directory's results");
}

static async Task RecoveryDoesNotLoadBeforeIndexSuccessAsync()
{
    var view = new ResultView();
    view.Loads.BeginIndex();
    await view.RefreshAsync(() => Task.FromResult("recovering-time"));
    Check(view.Scope == "recovering-time" && view.RecordLoads == 0,
        "Recovering an active index may show the tree but must defer record loading");
    await view.Loads.CompleteIndexAsync("cancelled",
        () => view.RefreshAsync(() => Task.FromResult("unexpected")));
    Check(view.RecordLoads == 0, "Cancelled index recovery must not load results");
}

static async Task NonTerminalIndexCannotRefreshAsync()
{
    var loads = new ResultBrowserLoadCoordinator();
    loads.BeginIndex();
    var refreshed = false;
    try
    {
        await loads.CompleteIndexAsync("running", () =>
        {
            refreshed = true;
            return Task.CompletedTask;
        });
        throw new Exception("A nonterminal completion must be rejected");
    }
    catch (InvalidOperationException)
    {
        Check(loads.IsIndexing && !refreshed, "Nonterminal state must retain the index guard");
    }
}

static async Task FilterDispatchAsync()
{
    var loads = new ResultBrowserLoadCoordinator();
    var ui = new PendingUiTurn();
    var original = SynchronizationContext.Current;
    var pending = new List<Task<bool>>();
    try
    {
        SynchronizationContext.SetSynchronizationContext(ui);
        for (var i = 0; i < 24; i++)
            pending.Add(loads.WaitForFilterAsync(loads.InvalidateRecords()));
        Check(pending.All(task => !task.IsCompleted), "Changes must yield before issuing a record read");
    }
    finally { SynchronizationContext.SetSynchronizationContext(original); }

    ui.Dispatch();
    var send = await Task.WhenAll(pending).WaitAsync(TimeSpan.FromSeconds(2));
    Check(send[^1] && send.Count(value => value) == 1, "Only the last category should issue a request");
    var stale = loads.InvalidateRecords();
    loads.BeginIndex();
    Check(!await loads.WaitForFilterAsync(stale), "Index refresh invalidates a queued filter");
    loads.EndIndex();
    Check(await loads.WaitForFilterAsync(loads.InvalidateRecords()), "A later choice is not lost");
    Console.WriteLine("Result filter dispatch and invalidation passed");
}

static void RecordRequestsAreInvalidated()
{
    var loads = new ResultBrowserLoadCoordinator();
    var recoveryContext = loads.ContextRevision;
    var first = loads.InvalidateRecords();
    var second = loads.InvalidateRecords();
    Check(!loads.IsCurrentRecordRequest(first) && loads.IsCurrentRecordRequest(second),
        "A later filter/selection request must invalidate the former record response");
    loads.BeginIndex();
    var formerIndex = loads.IndexRevision;
    Check(!loads.IsCurrentRecordRequest(second) && !loads.CanLoadRecords,
        "Beginning an index must invalidate pending record responses and block new reads");
    Check(loads.ContextRevision != recoveryContext,
        "Beginning an index must invalidate a pending recovery lookup");
    loads.EndIndex();
    loads.BeginIndex();
    Check(!loads.IsCurrentIndexRequest(formerIndex),
        "A later index must reject progress and cleanup from the former owner");
}

sealed class PendingUiTurn : SynchronizationContext
{
    private readonly Queue<Action> _callbacks = new();
    public override void Post(SendOrPostCallback callback, object? state) =>
        _callbacks.Enqueue(() => callback(state));

    public void Dispatch()
    {
        while (_callbacks.TryDequeue(out var callback)) callback();
    }
}

// The actual production coordinator is linked into this executable. These callbacks
// represent the page's view effects; they intentionally exercise selection reentrancy.
sealed class ResultView
{
    public ResultBrowserLoadCoordinator Loads { get; } = new();
    public string? Scope { get; private set; } = "old-time";
    public List<string> Records { get; } = ["old.csv"];
    public string? Preview { get; private set; } = "old preview";
    public int RecordLoads { get; private set; }
    public List<Exception> Failures { get; } = [];
    public List<bool> BusyChanges { get; } = [];

    public Task RefreshAsync(Func<Task<string>> discover, bool failApply = false) =>
        Loads.RefreshScopesAsync(discover,
            () =>
            {
                Scope = null;
                Records.Clear();
                Preview = null;
            },
            scope =>
            {
                Scope = scope;
                if (failApply) throw new InvalidOperationException("tree application failed");
                // Equivalent to the page's SelectionChanged event during tree rebuild.
                if (Loads.CanLoadRecords) LoadRecords();
            },
            () =>
            {
                if (!Loads.CanLoadRecords)
                    throw new InvalidOperationException("Record callback ran with a busy guard");
                LoadRecords();
                return Task.CompletedTask;
            },
            Failures.Add,
            () => BusyChanges.Add(Loads.IsRefreshingScopes));

    private void LoadRecords()
    {
        if (Scope is null) throw new InvalidOperationException("No selected scope");
        RecordLoads++;
        Records.Add(Scope + ".csv");
    }
}
