using System.Net;
using System.Reflection;
using System.Text.Json;
using AbaqusTools.WinUI.Services;

internal static class ReadinessChecks
{
    private static FieldInfo Field(string name) =>
        typeof(ControlPlaneHost).GetField(name, BindingFlags.Instance | BindingFlags.NonPublic)!;

    public static async Task RunAsync(string folder)
    {
        if (ControlPlaneHost.DescribeStartupFailure("PermissionError: private-marker") != "文件或目录访问被拒绝"
            || ControlPlaneHost.DescribeStartupFailure("unrecognized private-marker") is not null)
            throw new Exception("Startup diagnostic must only retain a category");
        var host = new ControlPlaneHost();
        var handler = new ProbeHandler();
        ((HttpClient)Field("_httpClient").GetValue(host)!).Dispose();
        Field("_httpClient").SetValue(host, new HttpClient(handler));
        var descriptor = new ControlPlaneDescriptor
        {
            SchemaVersion = 1, ApiVersion = "v1", InstanceId = "fresh", Pid = Environment.ProcessId,
            Host = "127.0.0.1", Port = 12345, BaseUrl = "http://127.0.0.1:12345", Token = "probe-only",
        };
        var path = Path.Combine(folder, "probe.json");
        await File.WriteAllTextAsync(path, JsonSerializer.Serialize(descriptor));
        Field("_descriptorPath").SetValue(host, path);
        try
        {
            // Never launch an actual backend when exercising negative handshake cases.
            var probe = typeof(ControlPlaneHost).GetMethod("IsHealthyAsync", BindingFlags.Instance | BindingFlags.NonPublic)!;
            Task<bool> CheckAsync(CancellationToken token = default) =>
                (Task<bool>)probe.Invoke(host, [descriptor, token])!;

            foreach (var reply in new[]
            {
                "null", "{", ProbeHandler.Valid.Replace("\"schemaVersion\":1", "\"schemaVersion\":2"),
                ProbeHandler.Valid.Replace("\"v1\"", "\"v2\""), ProbeHandler.Valid.Replace("\"ok\"", "\"offline\""),
                ProbeHandler.Valid.Replace("\"fresh\"", "\"old\""),
                ProbeHandler.Valid.Replace(ProbeHandler.Features, "null"),
                ProbeHandler.Valid.Replace(ProbeHandler.Features, "[]"),
                ProbeHandler.Valid.Replace("odb.resultGraph", "private-marker"),
                ProbeHandler.Valid.Replace("jobQueue.scanExternalJobs", "private-marker"),
            })
            {
                handler.Reply = reply;
                if (await CheckAsync()) throw new Exception("Unexpected healthy response");
                var diagnostic = (string)Field("_lastReadinessDiagnostic").GetValue(host)!;
                if (string.IsNullOrWhiteSpace(diagnostic) || diagnostic.Contains("private-marker"))
                    throw new Exception("Missing or unfiltered diagnostic");
            }

            handler.Reply = ProbeHandler.Valid;
            handler.Status = HttpStatusCode.Accepted;
            if (await CheckAsync()) throw new Exception("Accepted request treated as ready");
            handler.Status = HttpStatusCode.OK;
            handler.Reply = "wait";
            using var cancelled = new CancellationTokenSource();
            Field("_descriptor").SetValue(host, descriptor);
            var pending = host.EnsureReadyAsync(cancelled.Token);
            cancelled.Cancel();
            try { await pending; throw new Exception("Caller cancellation swallowed"); }
            catch (OperationCanceledException) when (cancelled.IsCancellationRequested) { }
            if (host.State != ControlPlaneState.Disconnected) throw new Exception("Cancelled startup still attached");
            if (await CheckAsync() || Field("_lastReadinessDiagnostic").GetValue(host) is not "healthz 等待超时")
                throw new Exception("Health timeout not identified");

            // A cached descriptor can go stale while the on-disk descriptor already points at a new backend.
            var stale = JsonSerializer.Deserialize<ControlPlaneDescriptor>(
                JsonSerializer.Serialize(descriptor).Replace("\"fresh\"", "\"stale\""))!;
            Field("_descriptor").SetValue(host, stale);
            handler.Reply = ProbeHandler.Valid;
            var before = handler.Calls;
            using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(5));
            var fresh = await host.EnsureReadyAsync(deadline.Token);
            if (fresh.InstanceId != "fresh" || handler.Calls != before + 2 || host.State != ControlPlaneState.Ready)
                throw new Exception("Did not re-read the replacement descriptor");
            var guard = typeof(ControlPlaneHost).GetMethod("CheckPostprocessSupport",
                BindingFlags.Instance | BindingFlags.NonPublic)!;
            var last = new OdbPostprocessRunCreateRequest { Jobs = [new(), new() { FrameMode = "last" }] };
            void CheckLast(ControlPlaneDescriptor target, bool expected)
            {
                guard.Invoke(host, [target, new OdbPostprocessRunCreateRequest { Jobs = [new()] }]);
                foreach (var body in new object[] { last, new Dictionary<string, object> { ["run"] = last } })
                {
                    try
                    {
                        guard.Invoke(host, [target, body]);
                        if (!expected) throw new Exception("Last frame sent to an incompatible backend");
                    }
                    catch (TargetInvocationException ex) when (!expected &&
                        ex.InnerException is ControlPlaneException { Code: "INVALID_FRAME_MODE" }) { }
                }
            }
            var area = new OdbOutputSelection { Data = ["H_CAREA"], StaticFields = [], AnimationFields = [] };
            var areaRun = new OdbPostprocessRunCreateRequest { Jobs = [new()], OutputSelection = area };
            var scanGuard = typeof(ControlPlaneHost).GetMethod("CheckContactAreaSupport",
                BindingFlags.Instance | BindingFlags.NonPublic)!;
            void CheckArea(ControlPlaneDescriptor target, bool expected)
            {
                foreach (var body in new object[] { area, areaRun, new Dictionary<string, object> { ["run"] = areaRun } })
                {
                    try
                    {
                        (body == area ? scanGuard : guard).Invoke(host, [target, body]);
                        if (!expected) throw new Exception("CAREA sent to an incompatible backend");
                    }
                    catch (TargetInvocationException ex) when (!expected &&
                        ex.InnerException is ControlPlaneException { Code: "INVALID_OUTPUT_SELECTION" }) { }
                }
            }
            CheckArea(fresh, false);
            CheckLast(fresh, false);
            handler.Reply = ProbeHandler.Valid.Replace("odb.resultGraph", "odb.resultGraph\",\"odb.postprocess.last-frame-v1\",\"odb.postprocess.contact-area-v1");
            if (!await CheckAsync()) throw new Exception("Compatible backend rejected");
            CheckLast(fresh, true);
            CheckLast(stale, false);
            CheckArea(fresh, true);
            CheckArea(stale, false);
            handler.Reply = ProbeHandler.Valid;
            if (!await CheckAsync()) throw new Exception("Basic backend rejected");
            CheckLast(fresh, false);
            CheckArea(fresh, false);
            Console.WriteLine("Contact area scan, direct and nested requests follow the current backend capability.");
            Console.WriteLine("Last-frame direct and nested requests follow the current backend capability.");
            Console.WriteLine("Readiness validation and descriptor recovery passed.");
        }
        finally { await host.DetachForCloseAsync(); }
    }

    private sealed class ProbeHandler : HttpMessageHandler
    {
        public const string Features = """["jobQueue.scanExternalJobs","odb.resultGraph"]""";
        public const string Valid = """{"schemaVersion":1,"apiVersion":"v1","instanceId":"fresh","status":"ok","capabilities":"""
            + Features + "}";
        public string Reply { get; set; } = Valid;
        public HttpStatusCode Status { get; set; } = HttpStatusCode.OK;
        public int Calls { get; private set; }

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            if (request.Method != HttpMethod.Get || request.RequestUri?.AbsolutePath != "/healthz"
                || request.Headers.Authorization?.ToString() != "Bearer probe-only")
                throw new Exception("Unexpected request");
            Calls++;
            if (Reply == "wait") await Task.Delay(Timeout.Infinite, token);
            return new HttpResponseMessage(Status) { Content = new StringContent(Reply) };
        }
    }
}
