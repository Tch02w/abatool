using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media;

namespace AbaqusTools.WinUI.Controls;

/// <summary>Both excerpts belong to one read. Switching ends never reopens the file.</summary>
internal sealed class ResultTextPreview
{
    private readonly TextBox _box;
    private readonly Button _button;
    private string _head = "";
    private string? _tail;
    private bool _atEnd;

    public ResultTextPreview(TextBox box, Button button)
    {
        _box = box;
        _button = button;
        _button.Click += (_, _) =>
        {
            if (_tail is not null) Display(!_atEnd);
        };
    }

    public void Clear()
    {
        _head = "";
        _tail = null;
        _button.Visibility = Visibility.Collapsed;
    }

    public void Show(string text, bool truncated, string? tail)
    {
        _tail = truncated && !string.IsNullOrEmpty(tail) ? tail : null;
        _head = truncated ? text + "\r\n\r\n— 预览已按大小截断 —" : text;
        _button.Visibility = _tail is null ? Visibility.Collapsed : Visibility.Visible;
        Display(false);
    }

    private void Display(bool atEnd)
    {
        _atEnd = atEnd;
        _button.Content = atEnd ? "返回开头" : "查看末尾";
        _box.Text = atEnd ? "— 仅显示文件末尾，前文已省略 —\r\n\r\n" + _tail : _head;
        _box.Select(0, 0);
        _box.UpdateLayout();
        if (FindScroll(_box) is { } scroll)
            scroll.ChangeView(0, atEnd ? scroll.ScrollableHeight : 0, null, disableAnimation: true);
    }

    internal static ScrollViewer? FindScroll(DependencyObject node)
    {
        for (var i = 0; i < VisualTreeHelper.GetChildrenCount(node); i++)
        {
            var child = VisualTreeHelper.GetChild(node, i);
            if (child is ScrollViewer viewer) return viewer;
            if (FindScroll(child) is { } nested) return nested;
        }
        return null;
    }
}
