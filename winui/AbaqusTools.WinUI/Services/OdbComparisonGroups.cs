using System.Globalization;
using System.Text;
using AbaqusTools.WinUI.Models;

namespace AbaqusTools.WinUI.Services;

public sealed record OdbExecutionGroup(string Name, IReadOnlyList<OdbFileRow> Members, bool Standalone);
public sealed record OdbBrowserGroup(string Name, IReadOnlyList<OdbFileRow> Members, bool Unassigned = false);

internal sealed record OdbMembershipEdit(OdbFileRow Row, IReadOnlyList<string> Before, IReadOnlyList<string> After);

internal sealed record OdbGroupRemovalUndo(string Root, IReadOnlyList<OdbMembershipEdit> Original)
{
    internal bool CanRestore(string? root, IReadOnlyDictionary<string, OdbFileRow> rows, HashSet<string> names) =>
        string.Equals(root, Root, StringComparison.OrdinalIgnoreCase) && Original.All(edit =>
            rows.TryGetValue(Path.GetFullPath(edit.Row.Path), out var current) && ReferenceEquals(current, edit.Row)
            && current.ComparisonGroups.SequenceEqual(edit.After, StringComparer.Ordinal)
            && edit.Before.All(names.Contains));

    internal OdbMembershipEdit[] Reverse() =>
        Original.Select(edit => new OdbMembershipEdit(edit.Row, edit.After, edit.Before)).ToArray();
}

public static class OdbComparisonGroups
{
    internal static bool TryParseLegendBound(string text, out double value) =>
        double.TryParse(text, out value) && double.IsFinite(value) && Math.Abs(value) <= 1e30;

    public static void ChangeGroup(IEnumerable<OdbFileRow> rows, string oldName, string? newName,
        IDictionary<string, IReadOnlyDictionary<string, OdbLegendOverride>> legends,
        IDictionary<string, List<string>> orders, List<string>? groupExecutionOrder = null) =>
        ChangeGroup(rows, row => row.ComparisonGroups, (row, names) => row.SetGroups(names),
            oldName, newName, legends, orders, groupExecutionOrder);

    public static void ChangeGroup(OdbPostprocessWorkspace workspace, string oldName, string? newName)
    {
        ChangeGroup(workspace.AllRows, row => row.Membership, (row, names) => row.SetGroups(names),
            oldName, newName, workspace.Legends, workspace.GroupMemberOrder, workspace.GroupExecutionOrder);
        if (workspace.GroupCreationOrder is { } created)
        {
            var index = created.FindIndex(name => name.Equals(oldName, StringComparison.OrdinalIgnoreCase));
            if (index >= 0)
            {
                if (newName is null) created.RemoveAt(index);
                else created[index] = newName.Trim();
            }
        }
    }

    private static void ChangeGroup<TRow, TLegend>(IEnumerable<TRow> rows, Func<TRow, IReadOnlyList<string>> read,
        Action<TRow, IEnumerable<string>> write, string oldName, string? newName, IDictionary<string, TLegend> legends,
        IDictionary<string, List<string>> orders, List<string>? groupExecutionOrder)
    {
        var items = rows.ToArray();
        var names = items.SelectMany(read).Concat(orders.Keys).Concat(legends.Keys)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var comparer = StringComparer.OrdinalIgnoreCase;
        if (!names.Contains(oldName)) throw new ArgumentException("对比组不存在。");
        if (newName is not null)
        {
            newName = newName.Trim();
            if (newName.Length == 0)
                throw new ArgumentException("请输入非空组名。");
            if (!comparer.Equals(oldName, newName)
                && names.Contains(newName))
                throw new ArgumentException("目标组名已存在，请使用其他名称；不会自动合并两组。");
        }
        foreach (var row in items)
        {
            var current = read(row);
            if (current.Contains(oldName, comparer))
                write(row, current.Select(name => comparer.Equals(name, oldName) ? newName : name).OfType<string>());
        }
        RenameKey(legends, oldName, newName);
        RenameKey(orders, oldName, newName);
        if (groupExecutionOrder is { Count: > 0 })
        {
            var updated = groupExecutionOrder.Select(name => name.Trim()).Where(names.Contains)
                .Select(name => comparer.Equals(name, oldName) ? newName : name)
                .OfType<string>().Distinct(comparer).ToArray();
            groupExecutionOrder.Clear();
            groupExecutionOrder.AddRange(updated);
        }
    }

    private static void RenameKey<T>(IDictionary<string, T> values, string oldName, string? newName)
    {
        var key = values.Keys.FirstOrDefault(name => name.Equals(oldName, StringComparison.OrdinalIgnoreCase));
        if (key is not null)
        {
            var value = values[key];
            values.Remove(key);
            if (newName is not null) values[newName] = value;
        }
    }

    public static IReadOnlyList<OdbFileRow> OrderMembers(IEnumerable<OdbFileRow> members, IEnumerable<string> paths)
    {
        var remaining = members.ToDictionary(row => Path.GetFullPath(row.Path), StringComparer.OrdinalIgnoreCase);
        var ordered = new List<OdbFileRow>();
        foreach (var path in paths)
            if (remaining.Remove(Path.GetFullPath(path), out var row)) ordered.Add(row);
        ordered.AddRange(remaining.Values);
        return ordered;
    }

    private static readonly StringComparer FileNameFallback = StringComparer.Create(CultureInfo.InvariantCulture,
        CompareOptions.IgnoreCase | CompareOptions.NumericOrdering);

    public static IEnumerable<OdbFileRow> InFileNameOrder(IEnumerable<OdbFileRow> rows) =>
        rows.OrderBy(row => row.FileNameOrder ?? int.MaxValue).ThenBy(row => row.Name, FileNameFallback)
            .ThenBy(row => row.RelativePath, FileNameFallback);

    public static string[] OrderGroupNames(IEnumerable<string> availableNames, IEnumerable<string> savedOrder)
    {
        var comparer = StringComparer.OrdinalIgnoreCase;
        var names = availableNames.Distinct(comparer).ToArray();
        var remaining = names.ToDictionary(name => name, comparer);
        var ordered = new List<string>(names.Length);
        foreach (var configured in savedOrder)
            if (remaining.Remove(configured.Trim(), out var actual)) ordered.Add(actual);
        ordered.AddRange(names.Where(remaining.ContainsKey));
        return ordered.ToArray();
    }

    public static IReadOnlyList<OdbExecutionGroup> OrderExecutionGroups(
        IReadOnlyList<OdbExecutionGroup> groups, IReadOnlyList<string> savedOrder,
        IReadOnlyList<string>? creationOrder = null)
    {
        if ((creationOrder is null && savedOrder.Count == 0) || groups.Count < 2) return groups;
        var named = groups.Where(group => !group.Standalone).ToArray();
        if (named.Length == 0 || (creationOrder is null && named.Length < 2)) return groups;
        var byName = named.ToDictionary(group => group.Name, StringComparer.OrdinalIgnoreCase);
        var names = OrderGroupNames(named.Select(group => group.Name), savedOrder.Concat(creationOrder ?? []));
        if (creationOrder is not null)
            return names.Select(name => byName[name]).Concat(groups.Where(group => group.Standalone)).ToArray();
        // A standalone model keeps its slot even if a named group shares its display name.
        var ordered = groups.ToArray();
        var nextName = 0;
        for (var slot = 0; slot < ordered.Length; slot++)
            if (!ordered[slot].Standalone) ordered[slot] = byName[names[nextName++]];
        return ordered;
    }

    public static OdbExecutionGroup IndependentModel(OdbFileRow row, bool useFileStem) =>
        new(useFileStem ? Path.GetFileNameWithoutExtension(row.Name) : row.Name, [row], true);

    public static IReadOnlyList<OdbExecutionGroup> ForExecution(IEnumerable<OdbFileRow> rows, bool useFileStems = false)
    {
        var memberships = new Dictionary<string, List<OdbFileRow>>(StringComparer.OrdinalIgnoreCase);
        var result = new List<OdbExecutionGroup>();
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var row in rows)
        {
            if (!seen.Add(Path.GetFullPath(row.Path))) continue;
            var names = row.ComparisonGroups;
            if (names.Count == 0)
            {
                result.Add(IndependentModel(row, useFileStems));
                continue;
            }
            foreach (var name in names)
            {
                if (!memberships.TryGetValue(name, out var members))
                {
                    memberships[name] = members = [];
                    result.Add(new(name, members, false));
                }
                members.Add(row);
            }
        }
        return result;
    }

    public static IReadOnlyDictionary<string, int> MembershipCounts(IEnumerable<OdbFileRow> rows)
    {
        var counts = new Dictionary<string, int>(StringComparer.OrdinalIgnoreCase);
        foreach (var row in rows)
            foreach (var name in row.ComparisonGroups)
                counts[name] = counts.GetValueOrDefault(name) + 1;
        return counts;
    }

    public static string[] UpdateMembership(IReadOnlyList<string> current, IReadOnlyList<string> requested, string operation)
    {
        IEnumerable<string> result = operation switch
        {
            "replace" => requested,
            "add" => current.Concat(requested).Distinct(StringComparer.OrdinalIgnoreCase),
            "remove" => current.Except(requested, StringComparer.OrdinalIgnoreCase),
            "clear" => [],
            _ => throw new ArgumentException("Unknown membership operation", nameof(operation)),
        };
        return result.ToArray();
    }

    internal static bool ContainsSeparator(string name) => name.IndexOfAny([';', '；']) >= 0;

    // Version 1 treated quotation marks literally and used either semicolon as a separator.
    internal static string[] ReadLegacyNames(string value) => value
        .Split([';', '；'], StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
        .Distinct(StringComparer.OrdinalIgnoreCase).ToArray();

    public static string FormatName(string name) => name.IndexOfAny([';', '；', '"', '\r', '\n']) < 0
        ? name : "\"" + name.Replace("\"", "\"\"") + "\"";

    public static string FormatNames(IEnumerable<string> names) => string.Join("；", names.Select(FormatName));
    public static string[] ParseNames(string text) => InputNames(text).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
    public static string UpdateMembership(string current, string requested, string operation) =>
        FormatNames(UpdateMembership(ParseNames(current), ParseNames(requested), operation));

    private static IEnumerable<string> InputNames(string text)
    {
        static bool Separator(char c) => c is ';' or '；' or '\r' or '\n';
        var index = 0;
        while (index < text.Length)
        {
            if (Separator(text[index]) || char.IsWhiteSpace(text[index])) { index++; continue; }
            string name;
            if (text[index] == '"')
            {
                var buffer = new StringBuilder();
                index++;
                while (true)
                {
                    if (index == text.Length) throw new ArgumentException("组名缺少结尾的英文双引号。");
                    var c = text[index++];
                    if (c != '"') { buffer.Append(c); continue; }
                    if (index == text.Length || text[index] != '"') break;
                    buffer.Append('"');
                    index++;
                }
                while (index < text.Length && !Separator(text[index]) && char.IsWhiteSpace(text[index])) index++;
                if (index < text.Length && !Separator(text[index]))
                    throw new ArgumentException("请在带引号的组名后使用分号或换行分隔。");
                name = buffer.ToString().Trim();
                if (name.Length == 0) throw new ArgumentException("请输入非空组名。");
            }
            else
            {
                var start = index;
                while (index < text.Length && !Separator(text[index])) index++;
                name = text[start..index].Trim();
            }
            yield return name;
        }
    }

    public static string[] CatalogNames(IEnumerable<OdbFileRow> rows, IEnumerable<string> savedNames) =>
        savedNames.Concat(rows.SelectMany(row => row.ComparisonGroups))
            .Distinct(StringComparer.OrdinalIgnoreCase).Order(StringComparer.OrdinalIgnoreCase).ToArray();

    public static (string[] NewNames, string[] DuplicateNames) PlanNewGroups(string text, IEnumerable<string> existing)
    {
        var known = existing.ToHashSet(StringComparer.OrdinalIgnoreCase);
        var added = new List<string>();
        var duplicates = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach (var name in InputNames(text))
        {
            if (name.Contains('\t')) throw new ArgumentException("请粘贴一列组名，每个名称单独占一行。");
            if (known.Add(name)) added.Add(name);
            else duplicates.Add(name);
        }
        return (added.ToArray(), duplicates.ToArray());
    }

    public static IEnumerable<OdbBrowserGroup> ForBrowser(IEnumerable<OdbFileRow> rows, IEnumerable<string> savedNames)
    {
        var named = new Dictionary<string, List<OdbFileRow>>(StringComparer.OrdinalIgnoreCase);
        var unassigned = new List<OdbFileRow>();
        foreach (var name in savedNames) named.TryAdd(name, []);
        foreach (var row in rows)
        {
            var names = row.ComparisonGroups;
            if (names.Count == 0) unassigned.Add(row);
            foreach (var name in names)
            {
                if (!named.TryGetValue(name, out var members)) named[name] = members = [];
                members.Add(row);
            }
        }
        foreach (var (name, members) in named.OrderBy(entry => entry.Key, StringComparer.OrdinalIgnoreCase))
            yield return new(name, members);
        if (unassigned.Count > 0)
            yield return new(named.ContainsKey("未分组") ? "未加入对比组的模型" : "未分组", unassigned, true);
    }
}
