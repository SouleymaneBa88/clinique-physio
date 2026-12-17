using System.Globalization;
using Avalonia.Data.Converters;
using Avalonia.Media.Imaging;

namespace Clinique.Desktop.Views;

/// <summary>Affiche l'image PNG du code QR, produite par Clinique.Core.</summary>
public sealed class BytesToBitmap : IValueConverter
{
    public static readonly BytesToBitmap Instance = new();

    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        value is byte[] png ? new Bitmap(new MemoryStream(png)) : null;

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture) =>
        throw new NotSupportedException();
}
