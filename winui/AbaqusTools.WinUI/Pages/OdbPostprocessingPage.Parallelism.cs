using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private readonly OdbLiveMemberRows _liveRows = new();
    private readonly OdbLiveParallelism _liveParallelism = new();

    private string? LiveGroupChildId()
    {
        if (_postprocessBusy || _queueUnconfirmed || _groupQueueCommandBusy
            || _groupQueue is not { Status: "running" } queue || _queueBookmark?.OperationId != queue.OperationId)
            return null;
        return queue.Groups.FirstOrDefault(group =>
            group.GroupId == queue.CurrentGroupId && group.Status == "running")?.ChildOperationId;
    }

    private bool IsLiveTarget(OdbPostprocessOperationSnapshot sample) =>
        IsLoaded && !_postprocessCancelInFlight && !App.Current.Session.IsClosing
        && sample.OperationId == (_postprocessBusy ? _activePostprocessOperationId : LiveGroupChildId());

    private void ClearLiveParallelism()
    {
        _liveParallelism.Clear();
        _liveRows.Apply(null, _ => null);
        LiveParallelPanel.Visibility = Visibility.Collapsed;
    }

    private void ShowLiveParallelism(OdbPostprocessOperationSnapshot snapshot)
    {
        if (!IsLiveTarget(snapshot)) return;
        var previous = _liveParallelism.Current;
        if (!_liveParallelism.Observe(snapshot)) return;
        if (_liveParallelism.Current?.Parallelism is not { } sample)
        {
            ClearLiveParallelism();
            return;
        }

        _liveRows.Apply(sample, path => _odbByPath.GetValueOrDefault(PathKey(path)));

        // Do not overwrite an uncommitted edit on every polling tick.
        if (!OdbLiveParallelism.SameAttempt(previous, snapshot))
        {
            LiveParallelNumberBox.Maximum = sample.Maximum;
            LiveParallelNumberBox.Value = sample.Limit;
        }
        else if (previous!.Parallelism!.Revision != sample.Revision)
        {
            var draft = LiveParallelNumberBox.ParseEditingValue(LiveParallelNumberBox.EditingText);
            LiveParallelNumberBox.Maximum = sample.Maximum;
            if (_liveParallelism.Busy || draft == previous.Parallelism.Limit) LiveParallelNumberBox.Value = sample.Limit;
        }

        LiveParallelUsage.Text = $"进程 {sample.Processes} / {sample.Limit} · 处理模型 {sample.Active} · 等待 {sample.Waiting}";
        var reason = string.IsNullOrWhiteSpace(sample.WaitReason) ? "" : $" · {sample.WaitReason}";
        LiveParallelReason.Text = $"{sample.Phase}{reason}";
        LiveParallelScope.Text = snapshot.Kind == "odb.postprocess.scan"
            ? $"仅本次结构读取生效，最多 {sample.Maximum}。调低时已启动的任务继续执行。"
            : $"仅本组生效，最多 {sample.Maximum}。后续组保留各自的入队设置。";
        LiveParallelNumberBox.IsEnabled = ApplyParallelButton.IsEnabled = !_liveParallelism.Busy;
        LiveParallelPanel.Visibility = Visibility.Visible;
    }

    private async void OnApplyParallelClicked(object sender, RoutedEventArgs args)
    {
        if (_liveParallelism.Current is not { Parallelism: { } state } target || !IsLiveTarget(target)) return;
        if (LiveParallelNumberBox.ParseEditingValue(LiveParallelNumberBox.EditingText) is not double value
            || value != Math.Truncate(value) || value < 1 || value > state.Maximum)
        {
            ShowWarning($"请输入 1 到 {state.Maximum} 之间的整数。", "并行上限无效");
            return;
        }
        if ((int)value == state.Limit)
        {
            App.Current.MainWindow.ShowFeedback("并行上限未变", $"当前上限已为 {state.Limit}。",
                Microsoft.UI.Xaml.Controls.InfoBarSeverity.Informational);
            return;
        }
        if (_liveParallelism.BeginChange((int)value) is not { } original) return;
        LiveParallelNumberBox.IsEnabled = ApplyParallelButton.IsEnabled = false;
        try
        {
            using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(10));
            var updated = await App.Current.ControlPlane.SetPostprocessParallelismAsync(original, (int)value, timeout.Token);
            if (!_liveParallelism.EndChange(original) || !IsLiveTarget(original)) return;
            LiveParallelNumberBox.IsEnabled = ApplyParallelButton.IsEnabled = true;
            // Only consume the new limit. Scan deltas and logs belong to the
            // regular polling cursor, which can still have earlier data in flight.
            ShowLiveParallelism(updated);
            if (_liveParallelism.Current?.Parallelism?.Revision == updated.Parallelism?.Revision)
                ShowSuccess($"上限已设为 {updated.Parallelism!.Limit}，已启动的任务继续执行。", "并行上限已更新");
        }
        catch (Exception error)
        {
            if (!_liveParallelism.EndChange(original) || !IsLiveTarget(original)) return;
            ClearLiveParallelism();
            ShowWarning(error is ControlPlaneException { StatusCode: 409 }
                ? "任务或并行上限已变化，请核对刷新后的数值。"
                : "未收到有效回执，请先核对刷新后的上限。系统不会自动重发。", "并行上限尚未确认");
        }
    }
}
