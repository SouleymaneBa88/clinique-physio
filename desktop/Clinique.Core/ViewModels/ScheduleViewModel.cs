using System.Globalization;
using Clinique.Core.Models;
using Clinique.Core.Resources;
using Clinique.Core.Services;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;

namespace Clinique.Core.ViewModels;

/// <summary>
/// Horaire de la clinique pour l'accueil (B-FRD-01) : rendez-vous d'un jour, jour précédent ou suivant,
/// retour à aujourd'hui.
/// </summary>
public partial class ScheduleViewModel(IApiClient api, ClinicClock clock, Action onSessionEnded)
    : FormViewModel
{
    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(DayTitle))]
    private DateOnly _day = clock.Today;

    [ObservableProperty]
    [NotifyPropertyChangedFor(nameof(IsEmpty))]
    private IReadOnlyList<ScheduleRow>? _rows;

    public string DayTitle => Day.ToString("D", CultureInfo.CurrentUICulture);

    public bool IsEmpty => Rows is { Count: 0 };

    [RelayCommand]
    private Task LoadAsync() => RunAsync(async () =>
    {
        // Vidé d'abord : l'horaire d'un autre jour ne doit pas rester sous la nouvelle date.
        Rows = null;
        var schedule = await api.GetScheduleAsync(Day);
        Rows = [.. schedule.Appointments.Select(item => new ScheduleRow(item))];
    });

    [RelayCommand]
    private Task MoveAsync(string days)
    {
        Day = Day.AddDays(int.Parse(days, CultureInfo.InvariantCulture));
        return LoadAsync();
    }

    [RelayCommand]
    private Task GoToTodayAsync()
    {
        Day = clock.Today;
        return LoadAsync();
    }

    protected override void OnSessionEnded() => onSessionEnded();
}

/// <summary>Ligne affichée. L'heure est celle de Montréal, sans conversion vers le fuseau du poste.</summary>
public sealed class ScheduleRow(DeskAppointment item)
{
    public string Time { get; } = $"{item.Start:HH:mm} - {item.End:HH:mm}";
    public string Patient { get; } = item.PatientName;
    public string Phone { get; } = item.PatientPhone;
    public string Therapist { get; } = item.TherapistName;
    public string Service { get; } =
        CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "en" ? item.ServiceNameEn : item.ServiceNameFr;
    public string Room { get; } = item.Room ?? "";
    public string Status { get; } = Strings.Status(item.Status);
}
