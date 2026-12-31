using AbaqusTools.WinUI.Services;
using System.Xml.Linq;
using PixelRect = AbaqusTools.WinUI.Services.WindowLayoutConstraints.PixelRect;

try
{
    if (args.Contains("--verify-failure-exit"))
    {
        throw new InvalidOperationException("Intentional test-runner failure-exit verification");
    }

    Check(WindowLayoutConstraints.MinimumClientWidth == 1242,
        "The resource-page columns must dominate the navigation and responsive form width");
    Check(WindowLayoutConstraints.MinimumClientHeight() == 664,
        "Height must reserve shell chrome and two useful table viewports, not a full scrolling page");
    Check(WindowLayoutConstraints.MinimumClientWidthFor(false) == 1002,
        "Hiding the explorer must release its width while preserving page and navigation minima");
    Check(WindowLayoutConstraints.MinimumOuterSize(1.25, 16, 16, 2560, 1440, explorerVisible: false)
        == new WindowLayoutConstraints.PixelSize(1273, 850),
        "Hidden explorer minima must still include nonclient extents and round at current DPI");
    Check(WindowLayoutConstraints.ClampToMinimum(1018, 680,
        WindowLayoutConstraints.MinimumOuterSize(1, 16, 16, 1920, 1080, explorerVisible: true))
        == new WindowLayoutConstraints.PixelSize(1258, 680),
        "Showing the explorer in a narrow restored window must expand only the required dimension");
    var normal = Size(1, 1920, 1080);
    Check(normal == new WindowLayoutConstraints.PixelSize(1258, 680),
        "100% DPI must include measured nonclient dimensions once");
    Check(Size(1.25, 2560, 1440) == new WindowLayoutConstraints.PixelSize(1573, 850),
        "125% DPI must round each physical minimum up");
    Check(Size(1.5, 1366, 768) == new WindowLayoutConstraints.PixelSize(1366, 768),
        "Small high-DPI screens must cap both minimum extents to the current work area");
    Check(Size(1, 1200, 1080) == new WindowLayoutConstraints.PixelSize(1200, 680)
        && Size(1, 1920, 600) == new WindowLayoutConstraints.PixelSize(1258, 600),
        "Work-area caps must apply independently, preserving the other dimension");
    Check(WindowLayoutConstraints.ClampToMinimum(800, 500, normal) == normal,
        "A restored startup window smaller than both limits must be enlarged");
    Check(WindowLayoutConstraints.ClampToMinimum(1400, 800, normal)
        == new WindowLayoutConstraints.PixelSize(1400, 800),
        "A valid user window size must not be changed");
    Check(WindowLayoutConstraints.ClampToMinimum(1400, 500, normal)
        == new WindowLayoutConstraints.PixelSize(1400, 680),
        "A resize correction must not shrink the unaffected dimension");
    Check(Size(2, 3840, 2160) == new WindowLayoutConstraints.PixelSize(2516, 1360)
        && Size(1, 1920, 1080) == normal,
        "Cross-monitor recomputation must use DIPs rather than scaling an earlier pixel minimum");
    Check(WindowLayoutConstraints.MinimumOuterSize(1, 16, 16, 1920, 1080, 72).Height == 704,
        "A measured taller navigation header must retain the same page viewport");
    foreach (var scale in new[] { 0d, -1d, double.NaN, double.PositiveInfinity })
    {
        Rejects(() => Size(scale, 1920, 1080));
    }
    Rejects(() => Size(1, 0, 1080));
    Rejects(() => WindowLayoutConstraints.MinimumOuterSize(1, -1, 16, 1920, 1080));
    Check(WindowLayoutConstraints.ResultPaneHeights(453, 98, 114, 192) == (453, 192),
        "A short window must fit the pager, one readable record, the preview and the entire footer");
    Check(WindowLayoutConstraints.ResultPaneHeights(400, 175, 114, 192) == (481, 192),
        "Index warnings and export details must produce reachable scrolling instead of clipped actions");
    Check(WindowLayoutConstraints.ResultPaneHeights(880, 130, 114, 192) == (880, 300),
        "Tall windows keep the original 3:2 split between files and preview");
    Check(WindowLayoutConstraints.ResultPaneHeights(220, 50, 0, 192) == (242, 192),
        "An expanded preview does not reserve a hidden list");
    VerifyRestoredBounds();
    VerifyLayoutSources();
    Console.WriteLine("Window layout checks passed (sidebar visibility, result list and preview, DIP formulas, DPI, work-area caps, multi-monitor restore, source dimensions)");
}
catch (Exception exception)
{
    Console.Error.WriteLine(exception);
    Environment.ExitCode = 1;
}

static WindowLayoutConstraints.PixelSize Size(double scale, int workWidth, int workHeight) =>
    WindowLayoutConstraints.MinimumOuterSize(scale, 16, 16, workWidth, workHeight);

static void VerifyRestoredBounds()
{
    var left = new PixelRect(-2560, 0, 2560, 1410);
    var portrait = new PixelRect(2560, -749, 1440, 2530);
    var minimum = Size(1, portrait.Width, portrait.Height);
    var saved = new PixelRect(-2200, 180, 1450, 890);
    Check(WindowLayoutConstraints.FitToWorkArea(saved, left, minimum) == saved,
        "A valid left-monitor position must retain its negative X coordinate");
    saved = new PixelRect(2600, -550, 1340, 940);
    Check(WindowLayoutConstraints.FitToWorkArea(saved, portrait, minimum) == saved,
        "A maximized window's normal bounds can be above the primary monitor");
    Check(WindowLayoutConstraints.FitToWorkArea(new(10000, 5000, 50, 30), portrait, minimum)
        == new PixelRect(2742, 1101, 1258, 680), "Fit after applying both minimum dimensions");
    Check(WindowLayoutConstraints.FitToWorkArea(new(2601, -680, 1980, 2850), portrait, minimum)
        == portrait, "Oversized drafts must avoid the taskbar");
    Check(WindowLayoutConstraints.FitToWorkArea(saved, portrait, Size(1.5, 1440, 2530))
        == new PixelRect(2560, -550, 1440, 1020), "Refit against the destination monitor's DPI");
    Check(WindowLayoutConstraints.FitToWorkArea(new(int.MaxValue, int.MinValue, 100, 900),
        new(48, 32, 1872, 1048), minimum) == new PixelRect(662, 32, 1258, 900),
        "Detached screens and nonzero work-area insets must leave the title bar accessible");
    Rejects(() => WindowLayoutConstraints.FitToWorkArea(saved, default, minimum));
}

static void Check(bool condition, string message)
{
    if (!condition) throw new InvalidOperationException(message);
}

static void Rejects(Action action)
{
    try { action(); }
    catch (ArgumentOutOfRangeException) { return; }
    throw new InvalidOperationException("Invalid size inputs must not be converted into presenter constraints");
}

static void VerifyLayoutSources()
{
    var root = new DirectoryInfo(Directory.GetCurrentDirectory());
    while (root is not null && !File.Exists(Path.Combine(root.FullName, "winui/AbaqusTools.WinUI/MainWindow.xaml")))
    {
        root = root.Parent;
    }
    Check(root is not null, "Run the layout checks from within the repository");
    var ui = Path.Combine(root!.FullName, "winui/AbaqusTools.WinUI");
    var shell = XDocument.Load(Path.Combine(ui, "MainWindow.xaml"));
    XNamespace xaml = "http://schemas.microsoft.com/winfx/2006/xaml";
    var explorer = shell.Descendants().Single(element => (string?)element.Attribute(xaml + "Name") == "ExplorerHost");
    Check((string?)explorer.Attribute("Width") == "280", "Explorer layout changed: re-evaluate the global minimum");
    var navigationItems = shell.Descendants().Where(element => element.Name.LocalName == "NavigationViewItem").ToList();
    Check(navigationItems.Count == 8 && navigationItems.All(element =>
        (int?)element.Attribute("MinWidth") == WindowLayoutConstraints.NavigationItemWidth),
        "Top navigation layout changed: re-evaluate the global minimum");
    var reserved = navigationItems.Sum(item => (string?)item.Attribute("Tag") == "odb-postprocessing"
        ? 132 : (int)item.Attribute("MinWidth")!) + 72;
    Check(reserved <= WindowLayoutConstraints.NavigationWidth && reserved <= 1002,
        "Include the long ODB title and overflow allowance when sizing a collapsed window");
    var resources = XDocument.Load(Path.Combine(ui, "Pages/ComputeResourcesPage.xaml"));
    var resourceGrid = resources.Descendants().Single(element => element.Name.LocalName == "Grid"
        && element.Elements().Any(child => child.Name.LocalName == "Grid.ColumnDefinitions"
            && child.Elements().Any(column => (string?)column.Attribute("MinWidth") == "600")));
    Check((string?)resourceGrid.Attribute("ColumnSpacing") == "12"
        && resourceGrid.Descendants().Any(column => (string?)column.Attribute("MinWidth") == "310"),
        "Resource-page fixed column requirements changed");
    var queue = XDocument.Load(Path.Combine(ui, "Pages/JobQueuePage.xaml"));
    var policy = queue.Descendants().Single(element => (string?)element.Attribute(xaml + "Name") == "ExistingResultPolicyComboBox");
    var parallel = queue.Descendants().Single(element => (string?)element.Attribute(xaml + "Name") == "ParallelLimitNumberBox");
    Check((string?)policy.Attribute("Height") == "40" && (string?)policy.Attribute("VerticalAlignment") == "Center"
        && (string?)parallel.Attribute("VerticalAlignment") == "Center", "Queue policy and numeric input must share the row's vertical center");
}
