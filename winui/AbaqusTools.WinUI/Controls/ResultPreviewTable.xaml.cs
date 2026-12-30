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

    private Border? _rowMark;
    private Border? _cellMark;
    internal ResultTableTarget? Target { get; private set; }
    internal bool HasCells => _table is { RowCount: > 0, ColumnCount: > 0 };

    internal void Show(ResultPreviewResponse preview, bool keepColumns = false, ResultTableTarget? target = null)
    {
        var column = target?.Column - 1 ?? (keepColumns ? _table?.FirstColumn ?? 0 : 0);
        var table = new ResultTablePreview(preview.Headers, preview.Rows, column);
        // Validate against the returned page before replacing any displayed cells.
        if (target?.Validate(preview.RowOffset, table.RowCount, table.ColumnCount) is string error)
            throw new InvalidDataException(error);
        Target = target;
        _table = table;
        _truncated = preview.Truncated;
        _rowOffset = preview.RowOffset;
        Draw(resetRows: true);
        if (_table.ColumnCount == 0 && preview.SelectedWorksheet is not null)
            Summary.Text = "工作表为空。";
    }

    public void Clear()
    {
        Target = null;
        ClearMarks();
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
        ClearMarks();
        ResultTableCells.Draw(HeaderGrid, CellsGrid, table, _rowOffset);
        ColumnsScroll.ChangeView(0, null, null, true);
        if (resetRows) RowsScroll.ChangeView(null, 0, null, true);
        Summary.Text = table.ColumnCount == 0 ? "表格为空。" :
            rows + (paged ? $" · 第 {table.FirstColumn + 1}–{table.EndColumn} 列，共 {table.ColumnCount} 列" : $" · {table.ColumnCount} 列");
        if (Target is { } target) MarkTarget(table, target, resetRows);
    }

    private void ClearMarks()
    {
        if (_cellMark is not null) CellsGrid.Children.Remove(_cellMark);
        if (_rowMark is not null) CellsGrid.Children.Remove(_rowMark);
        _rowMark = _cellMark = null;
    }

    private void MarkTarget(ResultTablePreview table, ResultTableTarget target, bool reveal)
    {
        int row = (int)(target.Row - _rowOffset - 1);
        int width = table.EndColumn - table.FirstColumn;
        int? column = target.Column - table.FirstColumn - 1;
        Border Mark(string template, int first, int span)
        {
            var mark = (Border)((DataTemplate)Resources[template]).LoadContent();
            Grid.SetRow(mark, row);
            Grid.SetColumn(mark, first);
            Grid.SetColumnSpan(mark, span);
            CellsGrid.Children.Add(mark);
            return mark;
        }
        _rowMark = Mark("TargetRowTemplate", 0, width);
        if (column is int c && c >= 0 && c < width)
            _cellMark = Mark("TargetCellTemplate", c, 1);
        Summary.Text += $" · 定位第 {target.Row} 行" + (_cellMark is null ? "" : $"第 {target.Column} 列");
        if (reveal) RevealTarget();
    }

    internal void RevealTarget()
    {
        var marker = _cellMark ?? _rowMark;
        if (marker is null) return;
        DispatcherQueue.TryEnqueue(() =>
        {
            if (marker != (_cellMark ?? _rowMark) || !IsLoaded) return;
            UpdateLayout();
            if (marker != (_cellMark ?? _rowMark)) return;
            var point = marker.TransformToVisual(CellsGrid).TransformPoint(default);
            var y = point.Y - (RowsScroll.ViewportHeight - marker.ActualHeight) / 2;
            RowsScroll.ChangeView(null, Math.Clamp(y, 0, RowsScroll.ScrollableHeight), null, true);
            if (_cellMark is null) return;
            var x = point.X - (ColumnsScroll.ViewportWidth - marker.ActualWidth) / 2;
            ColumnsScroll.ChangeView(Math.Clamp(x, 0, ColumnsScroll.ScrollableWidth), null, null, true);
        });
    }
}
