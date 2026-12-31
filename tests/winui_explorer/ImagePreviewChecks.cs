using AbaqusTools.WinUI.Controls;
using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Automation.Peers;
using Microsoft.UI.Xaml.Automation.Provider;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.Storage.Streams;

namespace ExplorerControlChecks;

public sealed partial class TestApp
{
    private static async Task<InMemoryRandomAccessStream> GifStreamAsync(params ushort[] delays)
    {
        // One indexed pixel per frame. Each delay is expressed in hundredths of a second.
        var stream = new InMemoryRandomAccessStream();
        using var writer = new DataWriter(stream);
        writer.WriteBytes(Convert.FromHexString("47494638396101000100800000000000ffffff"));
        writer.WriteBytes(Convert.FromHexString("21ff0b4e45545343415045322e300301000000"));
        for (var i = 0; i < delays.Length; i++)
        {
            writer.WriteBytes([0x21, 0xf9, 4, 0, (byte)delays[i], (byte)(delays[i] >> 8), 0, 0]);
            writer.WriteBytes(Convert.FromHexString("2c0000000001000100000202"));
            writer.WriteBytes([(byte)(i % 2 == 0 ? 0x44 : 0x4c), 1, 0]);
        }
        writer.WriteByte(0x3b);
        await writer.StoreAsync();
        writer.DetachStream();
        stream.Seek(0);
        return stream;
    }

    private void CheckGifTimingBlocks()
    {
        // Delimiters may also occur in palettes, comments and compressed data.
        const string Header = "47494638396101000100800000000000ffffff";
        const string Delay = "21f9040004000000";
        const string Frame = "2c0000000001000100000202440100";
        const string Local = "2c0000000001000100802c213b3b212c02024c0100";
        const string Comment = "21fe032c213b012c00";
        const string Text = "21010c000000000100010001010001014100";
        static string Read(string hex, CancellationToken token = default)
        {
            using var stream = new MemoryStream(Convert.FromHexString(hex));
            return GifPreviewInfo.Read(stream, token);
        }
        var body = Header + Delay + Frame + Delay + Comment + Local;
        Check(Read(body + "3b") == "2 帧 · 0.08 秒 · 25 帧/秒", "local palette and comment do not add frames");
        Check(Read(Header + Delay + Frame + Frame + "3b") == "2 帧", "delay does not leak into adjacent images");
        Check(Read(Header + Delay + Frame + Delay + Text + Local + "3b") == "2 帧",
            "plain text consumes the preceding graphic control");
        Check(Read(body) == "" && Read(body + "003b") == "", "unfinished or unknown blocks hide partial counts");
        Check(Read(Header + Delay + Frame + "21f90300040000" + Local + "3b") == "",
            "malformed control does not invent a time");
        try
        {
            Read(body[..^4]);
            throw new InvalidOperationException("Incomplete compressed block was counted");
        }
        catch (EndOfStreamException)
        {
            Check(true, "incomplete payload rejected");
        }
        try
        {
            Read(body + "3b", new CancellationToken(canceled: true));
            throw new InvalidOperationException("Canceled preview was read");
        }
        catch (OperationCanceledException)
        {
            Check(true, "canceled file measurement exits before reading");
        }
    }

    private async Task CheckImagePreviewAsync()
    {
        CheckGifTimingBlocks();
        var image = new Image();
        var label = new TextBlock();
        var button = new Button();
        var panel = new StackPanel { Children = { label, button, image } };
        var preview = new ResultImagePreview(image, label, button);
        try
        {
            async Task<BitmapImage> Show(params ushort[] delays)
            {
                preview.Clear();
                using var source = await GifStreamAsync(delays);
                var bitmap = await preview.DecodeAsync(source);
                await preview.DisplayAsync(bitmap, source);
                await DispatchAsync();
                return bitmap;
            }
            async Task SetAttachedAsync(bool attach)
            {
                // A low-priority dispatcher callback can precede the next layout pass.
                var completed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
                void OnChanged(object sender, RoutedEventArgs args) => completed.TrySetResult();
                if (attach) image.Loaded += OnChanged;
                else image.Unloaded += OnChanged;
                try
                {
                    if (attach) _root.Children.Add(panel);
                    else _root.Children.Remove(panel);
                    await completed.Task.WaitAsync(TimeSpan.FromSeconds(5));
                }
                finally
                {
                    if (attach) image.Loaded -= OnChanged;
                    else image.Unloaded -= OnChanged;
                }
                await DispatchAsync();
                Check(image.IsLoaded == attach, attach ? "preview image loaded" : "preview image unloaded");
            }
            async Task Toggle()
            {
                var peer = new ButtonAutomationPeer(button);
                ((IInvokeProvider)peer.GetPattern(PatternInterface.Invoke)).Invoke();
                await DispatchAsync();
                await DispatchAsync();
            }
            await SetAttachedAsync(true);
            var gif = await Show(4, 4, 4);
            Check(label.Text == "1 × 1 · 3 帧 · 0.12 秒 · 25 帧/秒" && button.Visibility == Visibility.Visible,
                $"GIF dimensions, frames, loop and rate: {label.Text}, animated {gif.IsAnimatedBitmap}");
            Check(gif.IsPlaying && AutomationProperties.GetName(button) == "停止播放动画", "GIF plays on selection");
            await Toggle();
            Check(!gif.IsPlaying && AutomationProperties.GetName(button) == "播放动画", "stop updates accessible action");
            await SetAttachedAsync(false);
            await SetAttachedAsync(true);
            Check(!gif.IsPlaying, "manual stop survives leaving the page");
            await Toggle();
            Check(gif.IsPlaying, "play restarts selected animation");
            await SetAttachedAsync(false);
            Check(!gif.IsPlaying, "unloaded animation stops");
            await SetAttachedAsync(true);
            Check(gif.IsPlaying, "previously playing animation resumes");
            preview.Clear();
            Check(!gif.IsPlaying && image.Source is null, "clearing stops the previous animation before decoding");
            var changed = await Show(3, 4, 3);
            Check(ReferenceEquals(changed, gif) && changed.IsPlaying, "detached animation can be reused while alive");
            Check(label.Text == "1 × 1 · 3 帧 · 0.1 秒 · 平均 30 帧/秒",
                "non-uniform frame timing: " + label.Text);
            await Show(4, 0);
            Check(label.Text == "1 × 1 · 2 帧", "unknown delay omits timing: " + label.Text);
            await Show(65535, 65535);
            Check(label.Text == "1 × 1 · 2 帧 · 1310.7 秒 · 0.0015 帧/秒", "long delays never round to zero: " + label.Text);
            preview.Clear();
            using (var broken = new InMemoryRandomAccessStream())
            {
                using var writer = new DataWriter(broken);
                writer.WriteBytes("GIF89a"u8.ToArray());
                await writer.StoreAsync();
                writer.DetachStream();
                broken.Seek(0);
                try
                {
                    await preview.DecodeAsync(broken);
                    throw new InvalidOperationException("Incomplete GIF unexpectedly decoded");
                }
                catch (InvalidDataException error)
                {
                    Check(error.Message.StartsWith("无法预览图片") && image.Source == null && label.Text.Length == 0,
                        "truncated image has a readable error and no stale dimensions");
                }
            }
            await Show(4);
            Check(button.Visibility == Visibility.Collapsed && label.Text == "1 × 1", "single frame hides playback");
            using var pending = await GifStreamAsync(4, 4);
            var stale = new BitmapImage { AutoPlay = false };
            await stale.SetSourceAsync(pending);
            preview.Clear();
            var loading = preview.DisplayAsync(stale, pending);
            var still = await Show(10);
            await loading;
            Check(!still.IsPlaying && label.Text == "1 × 1" && ReferenceEquals(image.Source, still),
                "switching files discards obsolete frame timings");
            preview.Clear();
            Check(image.Source == null && label.Visibility == Visibility.Collapsed
                && button.Visibility == Visibility.Collapsed && label.Text.Length == 0, "reset removes media state");
        }
        finally
        {
            preview.Clear();
            _root.Children.Remove(panel);
        }
    }
}
