using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    private OdbGroupRemovalUndo? _lastGroupRemoval;

    private void OnOdbContextRequested(UIElement sender, ContextRequestedEventArgs args)
    {
        if (!CreateGroupsButton.IsEnabled || !OdbList.IsEnabled) return;
        var hasPosition = args.TryGetPosition(OdbList, out var position);
        var container = FindRowContainer(args.OriginalSource as DependencyObject);
        if (container is null && !hasPosition && FocusManager.GetFocusedElement(XamlRoot) is DependencyObject focused)
            container = FindRowContainer(focused);
        if (container?.Content is not OdbFileRow clicked) return;
        var rows = ContextRowsFor(clicked);
        if (rows.Length == 0) return;
        args.Handled = true;

        var menu = new MenuFlyout();
        menu.Items.Add(new MenuFlyoutItem { Text = $"操作对象：{rows.Length} 个模型", IsEnabled = false });
        menu.Items.Add(new MenuFlyoutSeparator());
        var add = new MenuFlyoutSubItem { Text = "添加到分组" };
        var create = new MenuFlyoutItem { Text = "新建分组并加入…" };
        create.Click += async (_, _) => await CreateGroupWithMembersAsync(rows);
        add.Items.Add(create);
        var names = KnownGroupNames();
        if (names.Length > 0) add.Items.Add(new MenuFlyoutSeparator());
        var counts = OdbComparisonGroups.MembershipCounts(rows);
        var remove = new MenuFlyoutSubItem { Text = "从已有分组移除", IsEnabled = counts.Count > 0 };
        foreach (var name in names)
        {
            var count = counts.GetValueOrDefault(name);
            var caption = $"{name}　({count}/{rows.Length})";
            var join = new MenuFlyoutItem { Text = caption, IsEnabled = count < rows.Length };
            join.Click += (_, _) => TryApplyGroupMembership(rows, [name], "add");
            add.Items.Add(join);
            if (count == 0) continue;
            var leave = new MenuFlyoutItem { Text = caption };
            leave.Click += (_, _) => TryApplyGroupMembership(rows, [name], "remove");
            remove.Items.Add(leave);
        }
        var clear = new MenuFlyoutItem { Text = "从所有分组移除", IsEnabled = counts.Count > 0 };
        clear.Click += (_, _) => TryApplyGroupMembership(rows, [], "clear");
        menu.Items.Add(add);
        menu.Items.Add(remove);
        menu.Items.Add(clear);
        menu.Items.Add(new MenuFlyoutSeparator());
        var undo = new MenuFlyoutItem { Text = "撤销上次移除", IsEnabled = CanUndoGroupRemoval(names) };
        undo.Click += (_, _) => UndoGroupRemoval();
        menu.Items.Add(undo);
        if (hasPosition) menu.ShowAt(OdbList, position);
        else menu.ShowAt(container);
    }

    private bool CanUndoGroupRemoval(string[] names) =>
        _lastGroupRemoval is { } removal && removal.CanRestore(_lastDiscoveryRoot, _odbByPath,
            names.ToHashSet(StringComparer.OrdinalIgnoreCase));

    private void UndoGroupRemoval()
    {
        if (_lastGroupRemoval is not { } removal || !CanUndoGroupRemoval(KnownGroupNames()))
        {
            ShowWarning("模型或分组已更新，请核对当前成员。", "无法撤销上次移除");
            return;
        }
        if (TrySaveMembershipEdits(removal.Reverse(), "undo"))
            ShowSuccess($"已恢复 {removal.Original.Count} 个 ODB 原有的分组。", "已撤销上次移除");
    }

    private ListViewItem? FindRowContainer(DependencyObject? source)
    {
        for (var node = source; node is not null && node != OdbList; node = VisualTreeHelper.GetParent(node))
            if (node is ListViewItem item && OdbList.IndexFromContainer(item) >= 0) return item;
        return null;
    }

    private async Task CreateGroupWithMembersAsync(OdbFileRow[] rows)
    {
        var nameBox = new TextBox { Header = "组名" };
        var panel = new StackPanel { MinWidth = 280, Spacing = 8 };
        panel.Children.Add(nameBox);
        var dialog = new ContentDialog { XamlRoot = XamlRoot, Content = panel, Title = $"新建分组并加入 {rows.Length} 个模型",
            PrimaryButtonText = "创建并加入", CloseButtonText = "取消" };
        dialog.PrimaryButtonClick += (_, click) =>
        {
            var name = nameBox.Text.Trim();
            if (name.Length == 0 || name.Contains('\t') || KnownGroupNames().Contains(name, StringComparer.OrdinalIgnoreCase))
            {
                nameBox.Description = "请填写一个未使用的组名，组名中不能含制表符。";
                click.Cancel = true;
            }
            else click.Cancel = !TryApplyGroupMembership(rows, [name], "add");
        };
        const string kind = "新建分组并加入";
        const string target = "所选模型";
        var result = await ShowRecoverableDialogAsync(dialog, panel, kind, target, rows.Select(row => row.Path).ToArray(),
            new() { ["组名"] = nameBox });
        if (result == ContentDialogResult.Primary) await CompleteDialogDraftAsync(kind, target);
    }
}
