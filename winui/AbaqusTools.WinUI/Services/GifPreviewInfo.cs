using System.Buffers.Binary;
using System.Globalization;

namespace AbaqusTools.WinUI.Services;

// Read only the GIF block structure and timing. The native image decoder still
// owns playback. Size-prefixed sub-blocks keep compressed pixels out of the parser.
internal static class GifPreviewInfo
{
    internal static string Read(Stream input, CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        Span<byte> header = stackalloc byte[13];
        input.ReadExactly(header);
        if (!header[..6].SequenceEqual("GIF89a"u8) && !header[..6].SequenceEqual("GIF87a"u8))
            return "";
        SkipPalette(input, header[10]);

        long count = 0, total = 0;
        int delay = 0, first = 0;
        bool uniform = true, valid = true;
        Span<byte> block = stackalloc byte[9];
        while (true)
        {
            token.ThrowIfCancellationRequested();
            switch (input.ReadByte())
            {
                case 0x21: // Extension
                    var label = input.ReadByte();
                    if (label == 0xf9) // Graphic Control Extension
                    {
                        if (input.ReadByte() != 4) return "";
                        input.ReadExactly(block[..4]);
                        if (input.ReadByte() != 0) return "";
                        delay = BinaryPrimitives.ReadUInt16LittleEndian(block[1..3]);
                    }
                    else
                    {
                        if (label == 0x01) delay = 0; // Plain text consumes the pending control.
                        SkipSubBlocks(input, token);
                    }
                    break;
                case 0x2c: // Image descriptor, optional local palette, LZW code size and data
                    input.ReadExactly(block);
                    SkipPalette(input, block[8]);
                    if (input.ReadByte() < 0) return "";
                    SkipSubBlocks(input, token);
                    if (count == 0) first = delay;
                    valid &= delay != 0;
                    uniform &= delay == first;
                    total += delay;
                    count++;
                    delay = 0;
                    break;
                case 0x3b: // Trailer
                    if (count < 2) return "";
                    if (!valid) return $"{count} 帧";
                    var seconds = (total / 100.0).ToString("0.##", CultureInfo.InvariantCulture);
                    var fps = 100.0 * count / total;
                    var rate = fps.ToString(fps < 0.01 ? "0.####" : "0.##", CultureInfo.InvariantCulture);
                    return $"{count} 帧 · {seconds} 秒 · {(uniform ? "" : "平均 ")}{rate} 帧/秒";
                default:
                    return ""; // Never present a partial count as the whole animation.
            }
        }
    }

    private static void SkipPalette(Stream input, byte flags)
    {
        if ((flags & 0x80) == 0) return;
        Span<byte> palette = stackalloc byte[3 * (2 << (flags & 7))];
        input.ReadExactly(palette);
    }

    private static void SkipSubBlocks(Stream input, CancellationToken token)
    {
        Span<byte> scratch = stackalloc byte[255];
        while (true)
        {
            token.ThrowIfCancellationRequested();
            var size = input.ReadByte();
            if (size == 0) return;
            if (size < 0) throw new EndOfStreamException();
            input.ReadExactly(scratch[..size]);
        }
    }
}
