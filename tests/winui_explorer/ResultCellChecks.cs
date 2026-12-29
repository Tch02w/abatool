using AbaqusTools.WinUI.Controls;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private async Task CheckResultCellsAsync()
    {
        var headers = new Grid();
        var cells = new Grid();
        var panel = new StackPanel { Children = { headers, cells } };
        _root.Children.Add(panel);
        try
        {
            ResultTableCells.Draw(headers, cells, new(["编号", "力"], [["001", "初始"], ["002", "1"]]), 0);
            await DispatchAsync();
            panel.UpdateLayout();
            var first = (TextBlock)cells.Children[0];
            var second = (TextBlock)cells.Children[1];
            var heading = (TextBlock)headers.Children[0];
            var column = cells.ColumnDefinitions[1];
            Check(first.Text == "001" && Grid.GetColumn(second) == 1 && Grid.GetRow((TextBlock)cells.Children[2]) == 1,
                "result cells keep their source text and coordinates");
            first.SelectAll();
            Check(first.SelectedText == "001", "result cell supports text selection");
            for (var i = 1; i <= 100; i++)
                ResultTableCells.Draw(headers, cells, new(["编号", "反力"], [["001", $"f{i}"], ["002", ""]]), i * 2);
            Check(ReferenceEquals(cells.Children[0], first) && ReferenceEquals(cells.Children[1], second)
                && ReferenceEquals(headers.Children[0], heading) && ReferenceEquals(cells.ColumnDefinitions[1], column)
                && cells.Children.Count == 4, "100 same-sized pages reuse cells, header and column");
            Check(string.IsNullOrEmpty(first.SelectedText) && second.Text == "f100"
                && AutomationProperties.GetName(second) == "第 201 行，反力：f100"
                && ToolTipService.GetToolTip(second) as string == "f100", "page change updates names and hints without carrying a selection");
            ResultTableCells.Draw(headers, cells, new(["编号", "力"], [["003"]]), 202);
            Check(cells.Children.Count == 2 && ReferenceEquals(cells.Children[0], first)
                && second.Text == "" && ToolTipService.GetToolTip(second) is null
                && AutomationProperties.GetName(second) == "第 203 行，力：", "short sparse row removes stale content and surplus cells");
            ResultTableCells.Draw(headers, cells, new(["编号", "力"], [["004", new string('x', 50)], ["005", "0"]]), 204);
            panel.UpdateLayout();
            Check(cells.Children.Count == 4 && ReferenceEquals(cells.Children[0], first)
                && column.Width.Value == 260 && headers.ColumnDefinitions[1].ActualWidth == column.ActualWidth
                && headers.ColumnDefinitions[1].Width.Equals(column.Width), "growing rows adjust both column grids");
            var wide = new ResultTablePreview([], [Enumerable.Range(1, 10).Select(i => $"v{i}").ToArray()]);
            ResultTableCells.Draw(headers, cells, wide, 0);
            wide.Next();
            ResultTableCells.Draw(headers, cells, wide, 0);
            Check(cells.Children.Count == 2 && headers.Children.Count == 2 && ((TextBlock)headers.Children[1]).Text == "列 10"
                && ((TextBlock)cells.Children[0]).Text == "v9", "last column group replaces the previous layout");
            ResultTableCells.Draw(headers, cells, new(["空表"], []), 0);
            Check(cells.Children.Count == 0 && cells.RowDefinitions.Count == 0 && headers.Children.Count == 1,
                "header-only sheet releases all data cells");
            ResultTableCells.Clear(headers, cells);
            Check(headers.Children.Count == 0 && cells.Children.Count == 0
                && headers.ColumnDefinitions.Count == 0 && cells.ColumnDefinitions.Count == 0, "closing preview clears both grids");
        }
        finally
        {
            _root.Children.Remove(panel);
        }
    }
}
