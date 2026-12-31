using AbaqusTools.WinUI.Models;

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

/// <summary>Display-only progress. A missing row restores the underlying scan or run result.</summary>
internal sealed class OdbLiveMemberRows
{
    private HashSet<OdbFileRow> _active = [];

    public void Apply(OdbParallelismSnapshot? sample, Func<string, OdbFileRow?> find)
    {
        HashSet<OdbFileRow> next = [];
        foreach (var item in sample?.ActiveMembers ?? [])
        {
            if (item is null || string.IsNullOrWhiteSpace(item.Path) || !Path.IsPathFullyQualified(item.Path) || item.ElapsedMs < 0
                || find(item.Path) is not { } row || !next.Add(row)) continue;
            var frames = item.Task == "renderWorker" && item.FramesTotal > 0
                && item.FramesDone >= 0 && item.FramesDone <= item.FramesTotal;
            var count = frames ? $"{item.FramesDone}/{item.FramesTotal} 帧" : "";
            var estimate = frames && item.FramesDone > 0 && item.FramesDone < item.FramesTotal
                && item.RemainingMs is > 0 and < long.MaxValue - 999
                ? $"绘帧约剩 {Clock(item.RemainingMs.Value + 999)}" : "";
            row.ShowProgress(Stage(item.Task, sample!.Phase), $"已用 {Clock(item.ElapsedMs)}", count, estimate);
        }
        foreach (var row in _active)
            if (!next.Contains(row)) row.ShowProgress();
        _active = next;
    }

    private static string Clock(long ms)
    {
        var total = ms / 1000;
        var minSec = $"{total / 60 % 60:00}:{total % 60:00}";
        return total < 3600 ? minSec : $"{total / 3600}:{minSec}";
    }

    private static string Stage(string task, string phase) => task switch
    {
        "scanBeforeRead" => "核对文件",
        "scanWorker" => "读取结构",
        "scanValidate" => "核对结构",
        "scanCacheWrite" => "保存结构缓存",
        "prescanLookup" => "核对预扫缓存",
        "prescanFields" => "读取场值",
        "prescanData" => "读取数据",
        "prescanStore" => "保存预扫缓存",
        "fileLockWait" => "等待文件锁",
        "fileSync" => "写入磁盘",
        "numericWait" => "等待数据锁",
        "numericLookup" => "核对已有数据",
        "numericWorker" => "提取数值",
        "derive" => "计算工程表",
        "numericFinalize" => "整理数据",
        "numericPublish" => "发布数值",
        "numericStore" => "保存数值缓存",
        "groupPublish" => "写入组记录",
        "renderLookup" => "核对已有图像",
        "renderWorker" => "绘制云图",
        "gifDrain" => "完成 GIF 编码",
        "renderFinalize" => "整理图像",
        "finalizeWait" => "等待整理",
        _ => phase is "预扫描" or "结构读取" or "提取与渲染" ? phase : "处理中",
    };
}
