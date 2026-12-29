using System.Text.Json;

namespace AbaqusTools.WinUI.Services;

public sealed class WorkbenchWindowState
{
    public int X { get; set; }
    public int Y { get; set; }
    public int Width { get; set; } = 1280;
    public int Height { get; set; } = 800;
    public bool Maximized { get; set; } = true;
}

public sealed class WorkbenchSessionState
{
    public int SchemaVersion { get; set; } = 1;
    public string LastRoute { get; set; } = "new-job";
    public bool ExplorerVisible { get; set; } = true;
    public WorkbenchWindowState Window { get; set; } = new();
    public Dictionary<string, Dictionary<string, string>> Pages { get; set; } = [];
}

/// <summary>Only allowlisted UI draft values; no passwords, tokens or runtime truth.</summary>
public sealed class WorkbenchSessionStore
{
    private static readonly JsonSerializerOptions Options = new() { WriteIndented = true, RespectNullableAnnotations = true };
    private readonly string path;
    private readonly DraftWriteQueue _writes;
    private bool _unreadable;
    private string? _savedJson;

    public WorkbenchSessionStore(string path)
    {
        this.path = path;
        _writes = new(SaveJson);
    }

    public WorkbenchSessionState Load()
    {
        if (!File.Exists(path)) return new();
        try
        {
            var state = JsonSerializer.Deserialize<WorkbenchSessionState>(File.ReadAllText(path), Options)
                ?? throw new InvalidDataException("工作台草稿为空。");
            Validate(state);
            _savedJson = JsonSerializer.Serialize(state, Options);
            return state;
        }
        catch
        {
            _unreadable = true;
            throw;
        }
    }

    private static void Validate(WorkbenchSessionState state)
    {
        if (state.SchemaVersion != 1 || state.Pages is null || state.Window is null
            || state.Pages.Count > 8 || state.Window.Width <= 0 || state.Window.Height <= 0
            || state.Pages.Any(p => p.Value is null || p.Value.Count > 64
                || p.Value.Any(v => v.Value is null || v.Value.Length > 32768)))
            throw new InvalidDataException("工作台草稿格式无效或版本不受支持，原文件已保留。");
    }

    public void Save(WorkbenchSessionState state) => SaveAsync(state).GetAwaiter().GetResult();

    public Task SaveAsync(WorkbenchSessionState state) => _writes.Enqueue(Capture(state), checkpoint: false);

    internal Task SaveCheckpointAsync(WorkbenchSessionState state) => _writes.Enqueue(Capture(state), checkpoint: true);

    private string Capture(WorkbenchSessionState state)
    {
        if (_unreadable) throw new IOException($"原工作台草稿无法读取，未覆盖它。请先检查：{path}");
        Validate(state);
        // Capture on the UI thread. The writer must never read mutable controls/state.
        return JsonSerializer.Serialize(state, Options);
    }

    private void SaveJson(string json)
    {
        if (json == _savedJson && File.Exists(path)) return;
        var directory = Path.GetDirectoryName(path) ?? throw new IOException("草稿目录无效。");
        Directory.CreateDirectory(directory);
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                var bytes = System.Text.Encoding.UTF8.GetBytes(json);
                stream.Write(bytes);
                stream.Flush(flushToDisk: true);
            }
            File.Move(temporary, path, overwrite: true);
            _savedJson = json;
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }
}

/// <summary>Only adjacent checkpoints still waiting for the disk writer may share a write.</summary>
internal sealed class DraftWriteQueue(Action<string> write)
{
    private sealed class Pending(string json) { public string Json = json; }
    private readonly object _gate = new();
    private Task _tail = Task.CompletedTask;
    private Pending? _checkpoint;

    public Task Enqueue(string json, bool checkpoint)
    {
        lock (_gate)
        {
            if (checkpoint && _checkpoint is { } pending)
            {
                pending.Json = json;
                return _tail;
            }
            var batch = new Pending(json);
            _checkpoint = checkpoint ? batch : null;
            // Explicit saves are barriers. A failed write must not poison the next one.
            _tail = _tail.ContinueWith(_ =>
            {
                string captured;
                lock (_gate)
                {
                    if (ReferenceEquals(_checkpoint, batch)) _checkpoint = null;
                    captured = batch.Json;
                }
                write(captured);
            }, CancellationToken.None, TaskContinuationOptions.None, TaskScheduler.Default);
            return _tail;
        }
    }
}
