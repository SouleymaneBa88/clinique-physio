namespace Clinique.Core.Services;

/// <summary>Refus de l'API, ou serveur injoignable.</summary>
public sealed class ApiException(string code, Exception? inner = null) : Exception(code, inner)
{
    public const string Network = "network";
    public const string SessionEnded = "not_authenticated";

    public string Code { get; } = code;
}
