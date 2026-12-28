using AbaqusTools.WinUI.Models;
using AbaqusTools.WinUI.Services;

internal static class OdbModelFilterChecks
{
    public static void Run()
    {
        static void Check(bool ok)
        {
            if (!ok) throw new InvalidOperationException("Unexpected ODB filter or hidden selection");
        }
        static OdbFileRow Row(string folder, string name) => new(new()
        {
            Path = Path.Combine(folder, name), RelativePath = Path.Combine(folder, name), Name = name
        });
        var a = Row("方案甲", "same.odb");
        var b = Row("方案乙", "same.odb");
        var c = Row("方案乙", "Only-C.odb");
        a.SetGroups(["参照", "SET-A"]);
        c.SetGroups(["SET-A"]);
        OdbFileRow[] all = [a, b, c];
        var filter = new OdbModelFilter();
        Check(filter.Update(all, "  set-A ") && filter.Visible.SequenceEqual([a, c]));
        filter.RememberHidden([a, b]);
        Check(filter.EntireSelection(all, [a]).SequenceEqual([a, b]));
        Check(filter.EntireSelection(all, [c]).SequenceEqual([b, c]));
        Check(filter.Update(all, " 方案乙 ") && filter.Visible.SequenceEqual([b, c]));
        filter.RememberHidden([b, c]);
        Check(filter.EntireSelection(all, [c]).SequenceEqual([c]));
        Check(filter.Update(all, "sAme") && filter.Visible.SequenceEqual([a, b]));
        Check(filter.Update(all, "set-a"));
        a.SetGroups([]);
        Check(filter.Update(all, "set-a") && filter.Visible.SequenceEqual([c]));
        filter.RememberHidden([a, c]);
        Check(filter.Update(all, "不存在") && filter.Visible.Count == 0);
        filter.RememberHidden([a, c]);
        Check(filter.EntireSelection(all, []).SequenceEqual([a, c]));
        Check(filter.Update(all, "") && filter.Visible.SequenceEqual(all));
        filter.RememberHidden([a, c]);
        Check(filter.EntireSelection(all, []).Length == 0);
        Console.WriteLine("ODB keyword filtering, same-name paths, group updates and hidden selections passed");
    }
}
