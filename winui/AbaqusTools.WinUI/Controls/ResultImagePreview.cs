using AbaqusTools.WinUI.Services;
using Microsoft.UI.Xaml;
using Microsoft.UI.Xaml.Automation;
using Microsoft.UI.Xaml.Controls;
using Microsoft.UI.Xaml.Media.Imaging;
using Windows.Storage.Streams;

namespace AbaqusTools.WinUI.Controls;

internal sealed class ResultImagePreview
{
    private readonly Image _image;
    private readonly TextBlock _details;
    private readonly Button _playback;
    private readonly FontIcon _icon = new() { FontSize = 14 };
    private CancellationTokenSource? _pending;
    private BitmapImage? _bitmap;
    private WeakReference<BitmapImage>? _detached;
    private long? _playingToken;
    private bool _resume;

    internal ResultImagePreview(Image image, TextBlock details, Button playback)
    {
        _image = image;
        _details = details;
        _playback = playback;
        _playback.Content = _icon;
        _playback.Click += (_, _) =>
        {
            if (_bitmap is not { IsAnimatedBitmap: true } bitmap) return;
            if (bitmap.IsPlaying) bitmap.Stop();
            else bitmap.Play();
        };
        _image.Unloaded += (_, _) =>
        {
            if (_bitmap is not { IsPlaying: true } bitmap) return;
            _resume = true;
            bitmap.Stop();
        };
        _image.Loaded += (_, _) =>
        {
            if (_resume && _bitmap is { IsAnimatedBitmap: true } bitmap)
            {
                _resume = false;
                bitmap.Play();
            }
        };
    }

    internal void Clear()
    {
        _pending?.Cancel();
        _pending = null;
        if (_bitmap is { } bitmap)
        {
            if (_playingToken is long token)
                bitmap.UnregisterPropertyChangedCallback(BitmapImage.IsPlayingProperty, token);
            _playingToken = null;
            if (bitmap.IsPlaying) bitmap.Stop();
            _detached = new WeakReference<BitmapImage>(bitmap);
        }
        _resume = false;
        _bitmap = null;
        _image.Source = null;
        _playback.Visibility = Visibility.Collapsed;
        _details.Visibility = Visibility.Collapsed;
        _details.Text = "";
        _details.ClearValue(ToolTipService.ToolTipProperty);
    }

    internal async Task<BitmapImage> DecodeAsync(IRandomAccessStream stream)
    {
        // Only reuse a fully loaded image that has already left the visual tree.
        // A second selection during decode must get its own independent bitmap.
        var bitmap = _detached?.TryGetTarget(out var spare) == true
            ? spare : new BitmapImage { AutoPlay = false };
        _detached = null;
        try
        {
            await bitmap.SetSourceAsync(stream);
            if (bitmap.PixelWidth > 0 && bitmap.PixelHeight > 0) return bitmap;
        }
        catch (Exception error)
        {
            // Some native decoders provide an HRESULT but no displayable message.
            throw new InvalidDataException(DecodeError, error);
        }
        throw new InvalidDataException(DecodeError);
    }

    private const string DecodeError = "无法预览图片。请检查文件是否完整，或用其他程序确认图片格式。";

    internal async Task DisplayAsync(BitmapImage bitmap, IRandomAccessStream source)
    {
        if (_bitmap is not null) Clear();
        _bitmap = bitmap;
        _image.Source = bitmap;
        var dimensions = $"{bitmap.PixelWidth} × {bitmap.PixelHeight}";
        SetDetails(dimensions);
        if (!bitmap.IsAnimatedBitmap) return;

        _playingToken = bitmap.RegisterPropertyChangedCallback(BitmapImage.IsPlayingProperty, (_, _) => UpdateButton());
        _playback.Visibility = Visibility.Visible;
        UpdateButton();
        _resume = !_image.IsLoaded;
        if (!_resume) bitmap.Play();

        using var pending = new CancellationTokenSource();
        _pending = pending;
        try
        {
            using var metadata = source.CloneStream();
            metadata.Seek(0);
            var token = pending.Token;
            var timing = await Task.Run(() =>
            {
                using var input = new BufferedStream(metadata.AsStreamForRead(), 64 * 1024);
                return GifPreviewInfo.Read(input, token);
            }, token);
            if (!token.IsCancellationRequested && timing.Length > 0) SetDetails(dimensions + " · " + timing);
        }
        catch (OperationCanceledException) when (pending.IsCancellationRequested) { }
        catch (Exception error)
        {
            // Timing is optional. A metadata failure must not blank a decoded image.
            System.Diagnostics.Debug.WriteLine($"GIF timing unavailable: {error.Message}");
        }
        finally
        {
            if (ReferenceEquals(_pending, pending)) _pending = null;
        }
    }

    private void SetDetails(string text)
    {
        _details.Text = text;
        _details.Visibility = Visibility.Visible;
        ToolTipService.SetToolTip(_details, text + (_bitmap?.IsAnimatedBitmap == true
            ? "\n按文件记录的每帧时长计算单轮时间和帧率。缺少有效时长时省略对应读数。" : " 像素"));
    }

    private void UpdateButton()
    {
        var playing = _bitmap?.IsPlaying == true;
        _icon.Glyph = playing ? "\uE71A" : "\uE768";
        var label = playing ? "停止播放动画" : "播放动画";
        AutomationProperties.SetName(_playback, label);
        ToolTipService.SetToolTip(_playback, label);
    }
}
