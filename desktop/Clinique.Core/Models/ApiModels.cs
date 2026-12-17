namespace Clinique.Core.Models;

public sealed record Tokens(
    string AccessToken, string RefreshToken, bool MfaRequired, bool MfaConfigured);

public sealed record Account(string Email, string Role);

public sealed record MfaSetup(string Secret, string OtpauthUri);

public sealed record DeskSchedule(DateOnly Date, IReadOnlyList<DeskAppointment> Appointments);

/// <summary>Start et End gardent le décalage de Montréal envoyé par l'API.</summary>
public sealed record DeskAppointment(
    Guid Id,
    DateTimeOffset Start,
    DateTimeOffset End,
    string Status,
    string PatientName,
    string PatientPhone,
    string TherapistName,
    string ServiceNameFr,
    string ServiceNameEn,
    string? Room);
