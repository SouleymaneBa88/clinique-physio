namespace Clinique.Core.Services;

/// <summary>Date du jour à la clinique, quel que soit le fuseau du poste.</summary>
public sealed class ClinicClock(TimeProvider time)
{
    private static readonly TimeZoneInfo Montreal = TimeZoneInfo.FindSystemTimeZoneById("America/Toronto");

    public DateOnly Today =>
        DateOnly.FromDateTime(TimeZoneInfo.ConvertTime(time.GetUtcNow(), Montreal).DateTime);
}
