using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Windows.ApplicationModel.DataTransfer;

namespace AbaqusTools.WinUI.Controls;

public sealed partial class ResultPreviewTable : UserControl
{
    private ResultTablePreview? _table;
    private bool _truncated;
    private long _rowOffset;

    public ResultPreviewTable() => InitializeComponent();

    public void Show(ResultPreviewResponse preview, bool keepColumns = false)
    {
        _table = new(preview.Headers, preview.Rows, keepColumns ? _table?.FirstColumn ?? 0 : 0);
        _truncated = preview.Truncated;
        _rowOffset = preview.RowOffset;
        Draw(resetRows: true);
        if (_table.ColumnCount == 0 && preview.SelectedWorksheet is not null)
            Summary.Text = "工作表为空。";
    }

    public void Clear()
    {
        _table = null;
        ResultTableCells.Clear(HeaderGrid, CellsGrid);
    }

    private void OnPrevious(object sender, RoutedEventArgs e) { _table?.Previous(); Draw(false); }
    private void OnNext(object sender, RoutedEventArgs e) { _table?.Next(); Draw(false); }

    private void OnCopy(object sender, RoutedEventArgs e)
    {
        if (_table is null) return;
        try
        {
            var data = new DataPackage();
            data.SetText(_table.ToClipboardText());
            Clipboard.SetContent(data);
            App.Current.MainWindow.ShowFeedback("预览已复制", $"{_table.RowCount} 行数据，{_table.ColumnCount} 列", InfoBarSeverity.Success);
        }
        catch (Exception error) { App.Current.MainWindow.ShowFeedback("无法写入剪贴板", error.Message, InfoBarSeverity.Error); }
    }

    private void Draw(bool resetRows)
    {
        if (_table is not { } table) return;
        var paged = table.ColumnCount > ResultTablePreview.ColumnsPerView;
        PreviousColumns.Visibility = NextColumns.Visibility = paged ? Visibility.Visible : Visibility.Collapsed;
        PreviousColumns.IsEnabled = table.HasPrevious;
        NextColumns.IsEnabled = table.HasNext;
        CopyTable.IsEnabled = table.ColumnCount > 0;
        var rows = _rowOffset == 0
            ? $"预览{(_truncated ? "前 " : " ")}{table.RowCount} 行数据"
            : table.RowCount == 1 ? $"第 {_rowOffset + 1} 行" : $"第 {_rowOffset + 1}–{_rowOffset + table.RowCount} 行";
        if (_rowOffset > 0 && !_truncated) rows += "（末页）";
        ResultTableCells.Draw(HeaderGrid, CellsGrid, table, _rowOffset);
        ColumnsScroll.ChangeView(0, null, null, true);
        if (resetRows) RowsScroll.ChangeView(null, 0, null, true);
        Summary.Text = table.ColumnCount == 0 ? "表格为空。" :
            rows + (paged ? $" · 第 {table.FirstColumn + 1}–{table.EndColumn} 列，共 {table.ColumnCount} 列" : $" · {table.ColumnCount} 列");
    }
}
