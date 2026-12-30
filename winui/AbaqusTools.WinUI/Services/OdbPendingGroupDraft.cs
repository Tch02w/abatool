using System.Collections.ObjectModel;
using System.ComponentModel;

namespace AbaqusTools.WinUI.Services;

// A member and its settings move as one unit, even if multiple folders contain the same file name.
public sealed class OdbPendingMember : INotifyPropertyChanged
{
    private bool _included;

    internal OdbPendingMember(string root, OdbPostprocessJobDraft job, bool included)
    {
        Job = job.Clone();
        RelativePath = Path.GetRelativePath(root, job.Path);
        _included = included;
    }

    public string RelativePath { get; }
    public string FullPath => Job.Path;
    internal OdbPostprocessJobDraft Job { get; private set; }

    internal void ReplaceJob(OdbPostprocessJobDraft job)
    {
        if (!string.Equals(FullPath, job.Path, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException("提取参数与所选 ODB 不匹配。");
        Job = job.Clone();
    }

    public bool Included
    {
        get => _included;
        set
        {
            if (_included == value) return;
            _included = value;
            PropertyChanged?.Invoke(this, new(nameof(Included)));
        }
    }

    public event PropertyChangedEventHandler? PropertyChanged;
}

internal sealed class OdbPendingGroupDraft
{
    private readonly OdbPostprocessRunCreateRequest _plan;
    public ObservableCollection<OdbPendingMember> Members { get; } = [];
    public int IncludedCount => Members.Count(row => row.Included);

    public OdbPendingGroupDraft(OdbPostprocessRunCreateRequest plan, IEnumerable<OdbPostprocessJobDraft> candidates)
    {
        _plan = plan;
        var group = plan.Groups.Single();
        var jobs = plan.Jobs.ToDictionary(job => job.Path, StringComparer.OrdinalIgnoreCase);
        foreach (var path in group.Members)
        {
            if (!jobs.Remove(path, out var job))
                throw new InvalidDataException("等待组成员重复或缺少提取参数，请刷新队列状态。");
            Members.Add(new(plan.Root, job, true));
        }
        if (Members.Count == 0 || jobs.Count != 0 || (group.Standalone && Members.Count != 1))
            throw new InvalidDataException("等待组的成员与参数数量不匹配，请刷新队列状态。");
        if (group.Standalone) return;
        var seen = new HashSet<string>(group.Members, StringComparer.OrdinalIgnoreCase);
        foreach (var job in candidates)
            if (seen.Add(job.Path)) Members.Add(new(plan.Root, job, false));
    }

    public bool CanMove(int index, int delta) => delta is -1 or 1 && index >= 0 && index < Members.Count
        && index + delta >= 0 && index + delta < Members.Count;

    public void Move(int index, int delta)
    {
        if (CanMove(index, delta)) Members.Move(index, index + delta);
    }

    // Empty selection belongs to the explicit skip confirmation, never an empty run.
    public OdbPostprocessRunCreateRequest? BuildRequest(string root, string groupId)
    {
        var jobs = Members.Where(row => row.Included).Select(row => row.Job.Clone()).ToArray();
        if (jobs.Length == 0) return null;
        var group = _plan.Groups.Single() with { Id = groupId, Members = jobs.Select(job => job.Path).ToArray() };
        return _plan with { ClientRequestId = Guid.NewGuid().ToString("D"), Root = root, Jobs = jobs, Groups = [group] };
    }
}
