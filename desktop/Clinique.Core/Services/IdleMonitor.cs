namespace Clinique.Core.Services;

/// <summary>Signale un poste laissé ouvert (menace D1). La fenêtre appelle Touch et Check.</summary>
public sealed class IdleMonitor(TimeProvider time, TimeSpan limit)
{
    private DateTimeOffset _lastActivity = time.GetUtcNow();

    public event EventHandler? Expired;

    public void Touch() => _lastActivity = time.GetUtcNow();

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
