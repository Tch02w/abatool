using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private async void OnImportLegacyClicked(object sender, RoutedEventArgs args)
    {
        if (!ImportLegacyButton.IsEnabled || _legacyWorkspace is not { } legacy || _lastDiscoveryRoot is not { } root) return;
        _draftActionBusy = true;
        RefreshInteractionState();
        try
        {
            var currentRows = _odbItems.ToArray();
            var paths = currentRows.Select(r => r.Path).ToArray();
            var before = CaptureEditableWorkspace(CaptureOutputOptions());
            var beforeInputs = CaptureInputs(OutputDraftFields());
            var next = CaptureEditableWorkspace(CaptureOutputOptions());
            legacy.ApplyTo(next, paths);
            var saved = next.Rows.ToDictionary(r => r.Path, StringComparer.OrdinalIgnoreCase);
            var restored = currentRows.Select(row => row.CopyWithSettings(saved[row.Path])).ToArray();
            var modelPaths = legacy.Rows.Select(r => r.Path).Concat(legacy.Groups.SelectMany(g => g.Members))
                .ToHashSet(StringComparer.OrdinalIgnoreCase);
            var present = paths.Count(modelPaths.Contains);
            var groups = string.Join("、", legacy.Groups.Take(6).Select(g => g.Name));
            if (legacy.Groups.Count > 6) groups += "…";
            var dialog = new ContentDialog
            {
                XamlRoot = XamlRoot, Title = "导入旧版后处理设置？",
                Content = $"工程目录：{root}\n\n旧版有 {legacy.Groups.Count} 个对比组" +
                    (groups.Length == 0 ? "。" : $"（{groups}）。") +
                    $"当前找到 {present} 个相关模型，另有 {modelPaths.Count - present} 个可在重新发现时恢复。\n\n" +
                    "同名组将采用旧版的成员、执行顺序和色标。旧版已保存的模型勾选、参数和输出选项将一并导入；现有配置会先保留副本。请在导入后重新读取结构。",
                PrimaryButtonText = "导入", CloseButtonText = "取消", DefaultButton = ContentDialogButton.Close,
            };
            if (await dialog.ShowAsync() != ContentDialogResult.Primary || App.Current.Session.IsClosing) return;
            string? backup;
            try
            {
                await ApplyRecoveredWorkspaceAsync(next, null, restored);
                backup = CommitWorkspace(root, next, keepPrevious: true);
            }
            catch
            {
                await ApplyRecoveredWorkspaceAsync(before, beforeInputs, currentRows);
                throw;
            }
            UpdateExplorer();
            ShowSuccess("请重新读取模型结构。" + (backup is null ? "" : " 上一份 WinUI 配置：" + backup), "旧版后处理设置已导入");
        }
        catch (Exception error) { ShowWarning(error.Message, "未能导入旧版设置"); }
        finally { _draftActionBusy = false; RefreshInteractionState(); }
    }
}
