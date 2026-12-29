using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;

namespace AbaqusTools.WinUI.Controls;

// Each grid owns its visible cells in row-major order. No detached pages are retained.
internal static class ResultTableCells
{
    public static void Clear(Grid headers, Grid cells)
    {
        headers.Children.Clear();
        headers.ColumnDefinitions.Clear();
        cells.Children.Clear();
        cells.ColumnDefinitions.Clear();
        cells.RowDefinitions.Clear();
    }

    public static void Draw(Grid headers, Grid cells, ResultTablePreview table, long rowOffset)
    {
        var width = table.EndColumn - table.FirstColumn;
        if (headers.ColumnDefinitions.Count != width)
        {
            Clear(headers, cells);
            for (var c = 0; c < width; c++)
            {
                headers.ColumnDefinitions.Add(new ColumnDefinition());
                cells.ColumnDefinitions.Add(new ColumnDefinition());
                AddCell(headers, 0, c, true);
            }
        }

        while (cells.RowDefinitions.Count > table.RowCount)
        {
            for (var c = 0; c < width; c++) cells.Children.RemoveAt(cells.Children.Count - 1);
            cells.RowDefinitions.RemoveAt(cells.RowDefinitions.Count - 1);
        }
        while (cells.RowDefinitions.Count < table.RowCount)
        {
            var row = cells.RowDefinitions.Count;
            cells.RowDefinitions.Add(new RowDefinition { Height = GridLength.Auto });
            for (var c = 0; c < width; c++) AddCell(cells, row, c, false);
        }

        for (var c = 0; c < width; c++)
        {
            var source = table.FirstColumn + c;
            var header = table.Header(source);
            SetValue((TextBlock)headers.Children[c], header);
            var chars = header.Length;
            for (var r = 0; r < table.RowCount; r++)
            {
                var text = (TextBlock)cells.Children[r * width + c];
                var value = table.Cell(r, source);
                SetValue(text, value);
                AutomationProperties.SetName(text, $"第 {rowOffset + r + 1} 行，{header}：{value}");
                chars = Math.Max(chars, value.Length);
            }
            var length = new GridLength(Math.Clamp(chars * 9d + 24, 96, 260));
            if (!headers.ColumnDefinitions[c].Width.Equals(length))
            {
                headers.ColumnDefinitions[c].Width = length;
                cells.ColumnDefinitions[c].Width = length;
            }
        }
    }

    private static void SetValue(TextBlock text, string value)
    {
        if (!string.IsNullOrEmpty(text.SelectedText)) text.Select(text.ContentStart, text.ContentStart);
        if (text.Text == value) return;
        text.Text = value;
        ToolTipService.SetToolTip(text, value.Length == 0 ? null : value);
    }

    private static void AddCell(Grid grid, int row, int column, bool header)
    {
        var text = new TextBlock
        {
            Margin = new Thickness(8, 4, 8, 4), IsTextSelectionEnabled = true,
            TextTrimming = TextTrimming.CharacterEllipsis, MaxLines = 2, TextWrapping = TextWrapping.Wrap,
        };
        if (header) text.FontWeight = Microsoft.UI.Text.FontWeights.SemiBold;
        Grid.SetRow(text, row);
        Grid.SetColumn(text, column);
        grid.Children.Add(text);
    }
}
