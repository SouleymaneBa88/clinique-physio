namespace Clinique.Core.Models;

/// <summary>Réponse de /auth/login et /auth/refresh. MfaRequired : le code reste à saisir.</summary>
public sealed record Tokens(
    string AccessToken, string RefreshToken, bool MfaRequired, bool MfaConfigured);

/// <summary>Réponse de /auth/me.</summary>
public sealed record Account(string Email, string Role);

/// <summary>Réponse de /auth/mfa/setup.</summary>
public sealed record MfaSetup(string Secret, string OtpauthUri);

/// <summary>Réponse de /desk/schedule.</summary>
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
