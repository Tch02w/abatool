namespace AbaqusTools.WinUI.Services;

public sealed partial class ControlPlaneHost
{
    public async Task<OdbPostprocessOperationSnapshot> SetPostprocessParallelismAsync(
        OdbPostprocessOperationSnapshot current, int workers, CancellationToken cancellationToken = default)
    {
        var operationId = ValidateOperationId(current.OperationId);
        if (current.Status != "running" || current.Kind is not ("odb.postprocess.scan" or "odb.postprocess.run")
            || string.IsNullOrWhiteSpace(current.AttemptId)
            || current.Parallelism is not { Revision: > 0, Limit: > 0 } state
            || workers < 1 || workers > state.Maximum || workers == state.Limit)
            throw new ControlPlaneException("当前操作或并行上限已变化，请重新核对。");
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken, _shutdownSource.Token);
        var descriptor = await EnsureReadyAsync(linked.Token);
        var result = await SendJsonRequestAsync<OdbPostprocessOperationSnapshot>(
            descriptor, HttpMethod.Post,
            $"/api/v1/odb-postprocess-operations/{Uri.EscapeDataString(operationId)}/parallelism",
            new { schemaVersion = 1, attemptId = current.AttemptId, expectedRevision = state.Revision, parallelWorkers = workers },
            "ODB 运行时并行上限", linked.Token);
        ValidatePostprocessSnapshot(result, operationId);
        if (result.AttemptId != current.AttemptId || result.Kind != current.Kind
            || result.Parallelism is not { } updated || updated.Revision <= state.Revision
            || updated.Limit != workers || updated.Maximum < workers)
            throw new ControlPlaneException("尚未确认原操作的并行上限，请核对下一次刷新显示的数值。");
        return result;
    }
}
