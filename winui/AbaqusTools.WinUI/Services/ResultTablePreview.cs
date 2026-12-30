using System.Globalization;
using System.Text;

namespace AbaqusTools.WinUI.Services;

// Both coordinates are one-based in the UI. The API accepts page-aligned offsets.
internal readonly record struct ResultTableTarget(long Row, int? Column)
{
    public long PageOffset(int size) => (Row - 1) / size * size;

    public static bool TryParse(string row, string column, out ResultTableTarget target, out string error)
    {
        target = default;
        if (!long.TryParse(row.Trim(), NumberStyles.None, CultureInfo.InvariantCulture, out var number)
            || number < 1 || number > long.MaxValue - 100)
        {
            error = "行号应为从 1 开始的整数。";
            return false;
        }

        int? index = null;
        var text = column.Trim();
        if (text.Length > 0)
        {
            if (int.TryParse(text, NumberStyles.None, CultureInfo.InvariantCulture, out var value) && value > 0)
                index = value;
            else
            {
                value = 0;
                foreach (char c in text)
                {
                    int digit = char.ToUpperInvariant(c) - 'A' + 1;
                    if (!char.IsAsciiLetter(c) || value > (int.MaxValue - digit) / 26)
                    {
                        error = "列请输入正整数或英文字母，例如 27 或 AA。";
                        return false;
                    }
                    value = value * 26 + digit;
                }
                index = value;
            }
        }
        target = new(number, index);
        error = "";
        return true;
    }

    public string? Validate(long offset, int rowCount, int columnCount)
    {
        if (Row <= offset || Row - offset > rowCount) return $"表中没有第 {Row} 行。";
        if (columnCount == 0) return "目标页没有可显示的列。";
        if (Column > columnCount) return $"第 {Row} 行所在页有 {columnCount} 列，无法定位到第 {Column} 列。";
        return null;
    }
}

// Keep original cell strings (including leading zeroes and embedded line breaks).
// Only a window of columns needs XAML elements, even for very wide spreadsheets.
internal sealed class ResultTablePreview(IReadOnlyList<string> headers, IReadOnlyList<IReadOnlyList<string>> rows, int firstColumn = 0)
{
    public const int ColumnsPerView = 8;
    public int ColumnCount { get; } = Math.Max(headers.Count, rows.Count == 0 ? 0 : rows.Max(row => row.Count));
    public int RowCount => rows.Count;
    public int FirstColumn => Math.Max(0, Math.Min(firstColumn, ColumnCount - 1)) / ColumnsPerView * ColumnsPerView;
    public int EndColumn => Math.Min(FirstColumn + ColumnsPerView, ColumnCount);
    public bool HasPrevious => FirstColumn > 0;
    public bool HasNext => EndColumn < ColumnCount;
    public void Next() { if (HasNext) firstColumn = EndColumn; }
    public void Previous() => firstColumn = Math.Max(FirstColumn - ColumnsPerView, 0);
    public string Header(int col) => col < headers.Count && headers[col].Length > 0 ? headers[col] : $"列 {col + 1}";
    public string Cell(int row, int col) => col < rows[row].Count ? rows[row][col] : "";

    public string ToClipboardText()
    {
        var text = new StringBuilder();
        void AddRow(Func<int, string> value)
        {
            for (var col = 0; col < ColumnCount; col++)
            {
                if (col > 0) text.Append('\t');
                var cell = value(col);
                if (cell.IndexOfAny(['\t', '\r', '\n', '"']) < 0) text.Append(cell);
                else text.Append('"').Append(cell.Replace("\"", "\"\"")).Append('"');
            }
        }
        AddRow(col => col < headers.Count ? headers[col] : "");
        for (int row = 0; row < RowCount; row++)
        {
            text.AppendLine();
            AddRow(col => Cell(row, col));
        }
        return text.ToString();
    }
}
