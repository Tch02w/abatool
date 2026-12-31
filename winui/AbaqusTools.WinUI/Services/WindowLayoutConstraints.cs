namespace AbaqusTools.WinUI.Services;

/// <summary>Layout dimensions are DIPs; presenter limits and work areas are physical pixels.</summary>
public static class WindowLayoutConstraints
{
    public const double ExplorerWidth = 280;
    public const double ExplorerRailWidth = 40;
    // The longer ODB tab needs 132 DIPs. Reserve the top bar's insets and overflow
    // allowance as well, so NavigationView keeps all eight items in its primary list.
    public const int NavigationItemWidth = 112;
    public const double NavigationWidth = 7 * NavigationItemWidth + 132 + 72;
    public const double ResourcePageWidth = ExplorerWidth + 2 * 20 + 600 + 12 + 310;
    public const double SingleColumnFormWidth = ExplorerWidth + 2 * 20 + 2 * 13 + 108 + 10 + 160;
    public static double MinimumClientWidth => MinimumClientWidthFor(explorerVisible: true);
    public static double MinimumClientWidthFor(bool explorerVisible) => Math.Max(NavigationWidth,
        Math.Max(ResourcePageWidth, SingleColumnFormWidth)
            - (explorerVisible ? 0 : ExplorerWidth - ExplorerRailWidth));

    // Reserve the fixed shell and a useful viewport, not the full height of scrollable pages.
    // Each queue pane has three control rows (40), three gaps (10), a table header (34),
    // one visible data row (40), and the card's padding/border (2 * 13).
    public const double QueuePaneViewportHeight = 3 * 40 + 3 * 10 + 34 + 40 + 2 * 13;
    public const double PageViewportHeight = 16 + 20 + 10 + 2 * QueuePaneViewportHeight;
    public const double DefaultNavigationHeight = 48;

    public static double MinimumClientHeight(double navigationHeight = DefaultNavigationHeight) =>
        38 + Math.Max(DefaultNavigationHeight, navigationHeight) + 32 + PageViewportHeight;

    // WinUI can allocate the full star share to the file list before applying the
    // preview minimum. Reserve the footer first, then divide the remaining space 3:2.
    public static (double Pane, double Preview) ResultPaneHeights(
        double viewportHeight, double fixedHeight, double listMinimum, double previewMinimum)
    {
        var available = Math.Max(viewportHeight - fixedHeight, listMinimum + previewMinimum);
        var preview = Math.Max(previewMinimum, Math.Min(Math.Floor(available * 0.4), available - listMinimum));
        return (fixedHeight + available, preview);
    }

    public static PixelSize MinimumOuterSize(
        double scale, double frameWidthDip, double frameHeightDip,
        int workAreaWidth, int workAreaHeight,
        double navigationHeight = DefaultNavigationHeight, bool explorerVisible = true)
    {
        if (!double.IsFinite(scale) || scale <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(scale));
        }
        if (workAreaWidth <= 0 || workAreaHeight <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(workAreaWidth));
        }
        if (!double.IsFinite(frameWidthDip) || frameWidthDip < 0
            || !double.IsFinite(frameHeightDip) || frameHeightDip < 0
            || !double.IsFinite(navigationHeight) || navigationHeight < 0)
        {
            throw new ArgumentOutOfRangeException(nameof(frameWidthDip));
        }

        return new PixelSize(
            BoundedPixels((MinimumClientWidthFor(explorerVisible) + frameWidthDip) * scale, workAreaWidth),
            BoundedPixels((MinimumClientHeight(navigationHeight) + frameHeightDip) * scale, workAreaHeight));
    }

    public static PixelSize ClampToMinimum(int width, int height, PixelSize minimum) =>
        new(Math.Max(width, minimum.Width), Math.Max(height, minimum.Height));

    // Both rectangles use virtual desktop coordinates. Size must be final before
    // clamping the origin, especially for a stale draft near a work-area edge.
    public static PixelRect FitToWorkArea(PixelRect saved, PixelRect area, PixelSize minimum)
    {
        if (area.Width <= 0 || area.Height <= 0)
            throw new ArgumentOutOfRangeException(nameof(area));
        var size = ClampToMinimum(saved.Width, saved.Height, minimum);
        var width = Math.Min(size.Width, area.Width);
        var height = Math.Min(size.Height, area.Height);
        return new PixelRect(
            (int)Math.Clamp(saved.X, area.X, (long)area.X + area.Width - width),
            (int)Math.Clamp(saved.Y, area.Y, (long)area.Y + area.Height - height),
            width, height);
    }

    private static int BoundedPixels(double value, int workAreaExtent) =>
        (int)Math.Min(workAreaExtent, Math.Ceiling(value));

    public readonly record struct PixelSize(int Width, int Height);
    public readonly record struct PixelRect(int X, int Y, int Width, int Height);
}
