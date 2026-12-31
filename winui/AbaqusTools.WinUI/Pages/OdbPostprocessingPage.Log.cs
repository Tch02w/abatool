using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Input;
using Microsoft.UI.Xaml.Media;

namespace AbaqusTools.WinUI.Pages;

public sealed partial class OdbPostprocessingPage
{
    // A queue can advance automatically. Keep the reader's selection across
    // that transition, and reset only on an explicit new run or recovery.
    private RuntimeLogUpdateState _postprocessLog = new("");
    private int _receivedLogCount;
    private ScrollViewer? _postprocessScroll;
    private bool _logPointerDown;
    private bool _writingLog;
    private bool _flushQueued;

    private void InitializePostprocessLog()
    {
        var box = PostprocessLogTextBox;
        box.Loaded += (_, _) =>
        {
            if (_postprocessScroll is not null) _postprocessScroll.ViewChanged -= OnPostprocessLogScrolled;
            _postprocessScroll = FindLogScroll(box);
            if (_postprocessScroll is not null) _postprocessScroll.ViewChanged += OnPostprocessLogScrolled;
            if (_postprocessLog.HasPendingText) QueueLogFlush();
            else if (box.SelectionLength == 0 && _postprocessScroll is { } scroll)
                scroll.ChangeView(null, scroll.ScrollableHeight, null, disableAnimation: true);
        };
        box.Unloaded += (_, _) => _logPointerDown = false;
        box.SelectionChanged += (_, _) => QueueLogFlush();
        box.AddHandler(PointerPressedEvent, new PointerEventHandler((_, _) => _logPointerDown = true), true);
        foreach (var e in new[] { PointerReleasedEvent, PointerCanceledEvent, PointerCaptureLostEvent })
            box.AddHandler(e, new PointerEventHandler((_, _) =>
            {
                _logPointerDown = false;
                QueueLogFlush();
            }), true);
    }

    private static ScrollViewer? FindLogScroll(DependencyObject parent)
    {
        for (int i = 0; i < VisualTreeHelper.GetChildrenCount(parent); i++)
        {
            var child = VisualTreeHelper.GetChild(parent, i);
            if (child is ScrollViewer scroll) return scroll;
            if (FindLogScroll(child) is { } nested) return nested;
        }
        return null;
    }

    private void ResetPostprocessLog()
    {
        _postprocessLog = new("");
        _receivedLogCount = 0;
        _childLogId = null;
        _liveGroupChild = null;
        _childLogVersion = -1;
        _logPointerDown = false;
        ApplyPostprocessLog(new("", ResetView: true));
    }

    private bool ReadingPostprocessLog => RuntimeLogUpdateState.ShouldDefer(
        _logPointerDown, PostprocessLogTextBox.SelectionLength,
        _postprocessScroll?.VerticalOffset ?? 0, _postprocessScroll?.ScrollableHeight ?? 0);

    private void SetPostprocessLog(string text) =>
        ApplyPostprocessLog(_postprocessLog.SetSnapshot(null, text, ReadingPostprocessLog));

    private void OnPostprocessLogScrolled(object? sender, ScrollViewerViewChangedEventArgs args)
    {
        if (!args.IsIntermediate) QueueLogFlush();
    }

    private void QueueLogFlush()
    {
        if (_writingLog || _flushQueued || !_postprocessLog.HasPendingText) return;
        _flushQueued = DispatcherQueue.TryEnqueue(() =>
        {
            _flushQueued = false;
            if (IsLoaded && !_writingLog) ApplyPostprocessLog(_postprocessLog.Flush(ReadingPostprocessLog));
        });
    }

    private void OnShowLatestPostprocessLog(object sender, RoutedEventArgs args)
    {
        PostprocessLogExpander.IsExpanded = true;
        if (_postprocessLog.Flush(interacting: false) is { } latest)
            ApplyPostprocessLog(latest with { ResetView = true });
    }

    private void ApplyPostprocessLog(RuntimeLogTextUpdate? update)
    {
        ShowLatestPostprocessLogButton.Visibility = _postprocessLog.HasPendingText
            ? Visibility.Visible : Visibility.Collapsed;
        if (update is null) return;
        _writingLog = true;
        try
        {
            var box = PostprocessLogTextBox;
            var horizontal = _postprocessScroll?.HorizontalOffset ?? 0;
            box.Text = update.Text;
            box.Select(box.Text.Length, 0);
            if (!box.IsLoaded) return;
            box.UpdateLayout();
            if (_postprocessScroll is { } scroll)
                scroll.ChangeView(update.ResetView ? 0 : horizontal, scroll.ScrollableHeight, null, disableAnimation: true);
        }
        finally { _writingLog = false; }
    }
}
