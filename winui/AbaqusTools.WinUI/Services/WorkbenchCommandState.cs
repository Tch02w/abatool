namespace AbaqusTools.WinUI.Services;

/// <summary>UI-thread state shared by menus, page buttons and their action guards.</summary>
public sealed class WorkbenchCommandState
{
    public event Action? Changed;
    public long QueueRevision { get; private set; }
    public long RemoteRevision { get; private set; }
    public bool QueueKnown { get; private set; }
    public bool QueueActive { get; private set; }
    public bool QueueBusy { get; private set; }
    public bool ResourceBusy { get; private set; }
    public bool RemoteRefreshBusy { get; private set; }
    public bool LocalRefreshBusy { get; private set; }
    public bool Locked { get; private set; }
    public bool RemoteKnown { get; private set; }
    internal RemoteServersSnapshot? RemoteObservation { get; private set; }
    public RemoteServerConnection Connection { get; private set; } = new();
    public RemoteServerProfile? ConnectedProfile { get; private set; }
    private HashSet<string> _activeIds = [];
    private HashSet<string> _selectedIds = [];
    private bool _hasPendingTerminationTargets;
    private Task _localSample = Task.CompletedTask;
    public bool CanStartQueue => !Locked && !QueueBusy && QueueKnown && !QueueActive;
    public bool CanStopQueue => !Locked && !QueueBusy && QueueKnown && QueueActive;
    public bool CanTerminateSelected => !Locked && !QueueBusy && QueueKnown && _activeIds.Overlaps(_selectedIds);
    public bool CanTerminateEntireQueue => !Locked && !QueueBusy && QueueKnown
        && (QueueActive || _activeIds.Count > 0 || _hasPendingTerminationTargets);
    public bool CanEditQueueOptions => !Locked && !QueueBusy && QueueKnown && !QueueActive;
    public bool CanUseRemote => !Locked && !ResourceBusy && !RemoteRefreshBusy && RemoteKnown
        && Connection.Status == "connected" && !Connection.IsBusy && ConnectedProfile is not null;
    public bool CanRefreshLocal => !Locked && !ResourceBusy && !LocalRefreshBusy;
    public bool CanUseSelectedRemote(string? profile) => CanUseRemote
        && string.Equals(profile, Connection.ProfileName, StringComparison.Ordinal);
    public IReadOnlyList<string> SelectedActiveIds => _selectedIds.Where(_activeIds.Contains).ToArray();

    public bool QueueObservationIsCurrent(long revision) => revision == QueueRevision && !QueueBusy;
    public bool RemoteObservationIsCurrent(long revision) => revision == RemoteRevision && !ResourceBusy && !RemoteRefreshBusy;
    public void ApplyQueue(LocalQueueRuntimeSnapshot value) => ApplyQueueCommands(LocalQueueCommandState.FromRuntime(value));

    internal void ApplyQueueCommands(LocalQueueCommandState value)
    {
        var activeIds = value.ActiveItemIds.ToHashSet(StringComparer.Ordinal);
        var hasPending = value.HasPendingTerminationTargets;
        var changed = !QueueKnown || QueueActive != value.Active || !_activeIds.SetEquals(activeIds)
            || hasPending != _hasPendingTerminationTargets;
        _hasPendingTerminationTargets = hasPending;
        QueueKnown = true; QueueActive = value.Active; _activeIds = activeIds;
        // Every accepted observation fences older responses, even if no command changed.
        QueueRevision++;
        if (changed) Changed?.Invoke();
    }
    public void ApplyRemote(RemoteServersSnapshot value)
    {
        RemoteObservation = value;
        RemoteKnown = true; Connection = value.Connection;
        ConnectedProfile = value.Profiles.FirstOrDefault(profile => profile.ProfileName == Connection.ProfileName);
        RemoteRevision++; Changed?.Invoke();
    }
    public void InvalidateQueue()
    {
        var changed = QueueKnown;
        QueueKnown = false; QueueRevision++;
        if (changed) Changed?.Invoke();
    }
    public void InvalidateRemote() { RemoteObservation = null; RemoteKnown = false; RemoteRevision++; Changed?.Invoke(); }
    public void SetQueueBusy(bool value)
    {
        if (QueueBusy == value) return;
        QueueBusy = value; QueueRevision++; Changed?.Invoke();
    }
    public void SetResourceBusy(bool value)
    {
        if (ResourceBusy == value) return;
        ResourceBusy = value; RemoteRevision++; Changed?.Invoke();
    }
    // Timer ticks share the UI thread with the button. A click joins a pending
    // sample and asks for feedback without scheduling another read or repaint.
    public async Task RefreshLocalAsync(Func<Task> readAndApply, bool notify)
    {
        if (notify)
        {
            if (!CanRefreshLocal) return;
            SetLocalRefreshBusy(true);
        }
        else if (LocalRefreshBusy || !_localSample.IsCompleted)
        {
            return;
        }
        try
        {
            if (_localSample.IsCompleted) _localSample = readAndApply();
            await _localSample;
        }
        finally
        {
            if (notify) SetLocalRefreshBusy(false);
        }
    }

    private void SetLocalRefreshBusy(bool value)
    {
        if (LocalRefreshBusy == value) return;
        LocalRefreshBusy = value; Changed?.Invoke();
    }
    public void SetRemoteRefreshBusy(bool value)
    {
        if (RemoteRefreshBusy == value) return;
        RemoteRefreshBusy = value; RemoteRevision++; Changed?.Invoke();
    }
    public void SetLocked(bool value)
    {
        if (Locked == value) return;
        Locked = value; QueueRevision++; RemoteRevision++; Changed?.Invoke();
    }
    public void SelectQueueItems(IEnumerable<string> ids)
    {
        var next = ids.ToHashSet(StringComparer.Ordinal);
        if (_selectedIds.SetEquals(next)) return;
        _selectedIds = next; Changed?.Invoke();
    }
}
