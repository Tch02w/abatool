namespace AbaqusTools.WinUI.Services;

internal enum OdbMergeCommand { None, Manual, Batch }

internal static class OdbMergeExecution
{
    // These exact responses are returned before the batch is admitted. Transport
    // errors and failures polling an accepted operation must still use recovery.
    internal static bool RestartPlanRejected(int? status, string? code) => (status, code) switch
    {
        (409, "RESTART_PLAN_CHANGED" or "NOT_A_RESTART_JOB" or "AMBIGUOUS_RESTART_JOB") => true,
        (404, "RESTART_JOB_NOT_FOUND") or (500, "JOB_QUEUE_STATE_UNREADABLE") => true,
        (400, "INVALID_ODB_BATCH_PLAN") => true,
        _ => false,
    };

    internal static string RestartPreviewHint(string? code, string reason) => code switch
    {
        "RESTART_PLAN_CHANGED" => "重启动计划已变化。点「重新预览」核对最新来源和步骤。",
        "JOB_QUEUE_STATE_UNREADABLE" => "无法读取本地作业队列。恢复队列后点「重新预览」。",
        "RESTART_JOB_NOT_FOUND" => "找不到目标作业。请回到「重启动链」选择当前作业。",
        "NOT_A_RESTART_JOB" => "目标已不属于重启动作业。请回到「重启动链」重新选择。",
        "AMBIGUOUS_RESTART_JOB" => "作业标识不唯一。请回到「重启动链」重新选择。",
        _ => reason,
    };

    internal static bool SameRestartTarget(RestartResultPlan previous, RestartResultPlan next) =>
        !string.IsNullOrWhiteSpace(previous.TargetItemId) &&
        previous.TargetItemId == next.TargetItemId && previous.TargetJobId == next.TargetJobId;

    internal static bool CanStop(bool batchBusy, bool manualBusy, string? manualId, bool cancelRequested) =>
        !cancelRequested && (batchBusy || (manualBusy && !string.IsNullOrWhiteSpace(manualId)));

    internal static OdbMergeCommand Resolve(int modeIndex, bool busy, bool planReady, bool hasChainPlan)
    {
        if (busy || !planReady) return OdbMergeCommand.None;
        return modeIndex switch
        {
            0 when hasChainPlan => OdbMergeCommand.Batch,
            1 when !hasChainPlan => OdbMergeCommand.Manual,
            _ => OdbMergeCommand.None,
        };
    }
}
