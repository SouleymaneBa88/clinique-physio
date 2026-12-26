namespace Clinique.Core.Services;

/// <summary>Signale un poste laissé ouvert (menace D1). La fenêtre appelle Touch et Check.</summary>
public sealed class IdleMonitor(TimeProvider time, TimeSpan limit)
{
    private DateTimeOffset _lastActivity = time.GetUtcNow();

    /// <summary>
    /// Levé quand la limite d'inactivité est dépassée ; MainViewModel verrouille alors le poste.
    /// </summary>
    public event EventHandler? Expired;

    /// <summary>Note une activité de la personne.</summary>
    public void Touch() => _lastActivity = time.GetUtcNow();

    /// <summary>Lève Expired si rien ne s'est passé depuis la limite, puis repart de zéro.</summary>
    public void Check()
    {
        if (time.GetUtcNow() - _lastActivity < limit)
        {
            return;
        }

        Touch();
        Expired?.Invoke(this, EventArgs.Empty);
    }
}
