using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private async Task CheckOdbProgressAsync()
    {
        var resources = new ResourceDictionary { Source = new Uri("ms-appx:///Controls/OdbMemberResources.xaml") };
        foreach (var theme in new[] { ElementTheme.Light, ElementTheme.Dark })
        foreach (var width in new[] { 518, 900 })
        {
            _root.Children.Clear();
            var list = new ListView
            {
                ItemTemplate = (DataTemplate)resources["OdbMemberTemplate"],
                ItemContainerStyle = (Style)resources["OdbMemberStyle"],
                SelectionMode = ListViewSelectionMode.Multiple,
                RequestedTheme = theme, Width = width, Height = 240,
            };
            var path = Path.GetFullPath("demo/model.odb");
            var row = new OdbFileRow(new() { Path = path, RelativePath = "demo/model.odb", Name = "model.odb" });
            list.Items.Add(row);
            list.SelectedItems.Add(row);
            _root.Children.Add(list);
            await DispatchAsync();
            _root.UpdateLayout();
            var item = (ListViewItem)list.ContainerFromItem(row);
            var height = item.ActualHeight;
            double Top(TextBlock cell) => cell.TransformToVisual(item).TransformPoint(default).Y;
            var firstLine = Top(Descendants<TextBlock>(item).First(t => t.Text == row.Name));
            bool Aligned(TextBlock cell) => Math.Abs(Top(cell) - firstLine) < 0.5;
            var live = new OdbLiveMemberRows();
            string label = $"{theme} {width} DIP";
            for (var i = 0; i < 3; i++)
            {
                live.Apply(new()
                {
                    Phase = "提取与渲染",
                    ActiveMembers = [new()
                    {
                        Path = path, Task = "renderWorker", ElapsedMs = 73000 + i * 1000,
                        FramesDone = 1000 + i, FramesTotal = 1111, RemainingMs = i == 1 ? 9500 : null,
                    }],
                }, key => key == path ? row : null);
                await DispatchAsync();
                _root.UpdateLayout();
                var text = Descendants<TextBlock>(item).Where(t => t.Visibility == Visibility.Visible).ToArray();
                string[] expected = ["绘制云图", $"已用 01:1{3 + i}", $"{1000 + i}/1111 帧"];
                Check(expected.All(value => text.Any(t => t.Text == value && !t.IsTextTrimmed))
                    && text.Any(t => t.Text == "绘帧约剩 00:10" && !t.IsTextTrimmed) == (i == 1),
                    $"{label} live frame progress and optional estimate {i}");
                Check(new[] { "未检查", "绘制云图", $"{1000 + i}/1111 帧" }.All(value =>
                    text.Any(t => t.Text == value && Aligned(t))), $"{label} fixed first line during progress {i}");
                Check(item.ActualHeight == height && item.IsSelected && ReferenceEquals(list.ContainerFromItem(row), item),
                    $"{label} stable row during progress {i}");
            }
            foreach (var (task, caption) in new[]
            {
                ("prescanLookup", "核对预扫缓存"), ("prescanFields", "读取场值"),
                ("prescanData", "读取数据"), ("prescanStore", "保存预扫缓存"),
                ("fileLockWait", "等待文件锁"), ("fileSync", "写入磁盘"),
            })
            {
                live.Apply(new()
                {
                    Phase = "预扫描",
                    ActiveMembers = [new() { Path = path, Task = task, ElapsedMs = 9000 }],
                }, key => key == path ? row : null);
                await DispatchAsync();
                _root.UpdateLayout();
                var cell = Descendants<TextBlock>(item).Single(t => t.Text == caption && t.Visibility == Visibility.Visible);
                Check(!cell.IsTextTrimmed && Aligned(cell) && item.IsSelected && item.ActualHeight == height
                    && row.RowDetail == row.PostprocessSummary && row.RowEstimate == "",
                    $"{label} {task} trimmed={cell.IsTextTrimmed} top={Top(cell)} height={item.ActualHeight} restores summary");
            }
            live.Apply(null, _ => null);
            await DispatchAsync();
            _root.UpdateLayout();
            Check(Descendants<TextBlock>(item).Any(t => t.Text == "未分析" && Aligned(t)) && item.ActualHeight == height && item.IsSelected,
                $"{label} restore scan state after progress");
        }
        _root.Children.Clear();
    }
}
