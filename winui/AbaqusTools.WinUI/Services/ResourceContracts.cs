using System.Text.Json.Serialization;

namespace AbaqusTools.WinUI.Services;

public sealed class LocalResourceSnapshot
{
    [JsonPropertyName("schemaVersion")]
    public int SchemaVersion { get; init; }

    [JsonPropertyName("capturedAt")]
    public DateTimeOffset CapturedAt { get; init; }

    [JsonPropertyName("resourceId")]
    public string ResourceId { get; init; } = string.Empty;

    [JsonPropertyName("name")]
    public string Name { get; init; } = string.Empty;

    [JsonPropertyName("status")]
    public string Status { get; init; } = string.Empty;

    [JsonPropertyName("logicalCpus")]
    public int LogicalCpus { get; init; }

    [JsonPropertyName("physicalCpus")]
    public int PhysicalCpus { get; init; }

    [JsonPropertyName("jobCpuLimit")]
    public int JobCpuLimit { get; init; }

    [JsonPropertyName("jobCpuPolicyNote")]
    public string JobCpuPolicyNote { get; init; } = string.Empty;

    [JsonPropertyName("busyCpus")]
    public int BusyCpus { get; init; }

    [JsonPropertyName("cpuPercent")]
    public double CpuPercent { get; init; }

    [JsonPropertyName("memoryUsedBytes")]
    public long MemoryUsedBytes { get; init; }

    [JsonPropertyName("memoryTotalBytes")]
    public long MemoryTotalBytes { get; init; }

    [JsonPropertyName("memoryPercent")]
    public double MemoryPercent { get; init; }

    [JsonPropertyName("runningJobs")]
    public int? RunningJobs { get; init; }

    [JsonPropertyName("waitingJobs")]
    public int? WaitingJobs { get; init; }

    [JsonPropertyName("totalJobs")]
    public int? TotalJobs { get; init; }

    [JsonPropertyName("queueError")]
    public string? QueueError { get; init; }

    [JsonPropertyName("activeJobs")]
    public IReadOnlyList<string> ActiveJobs { get; init; } = [];

    [JsonIgnore]
    public bool HasQueueCounts => string.IsNullOrWhiteSpace(QueueError)
        && RunningJobs is >= 0 && WaitingJobs is >= 0 && TotalJobs is >= 0
        && RunningJobs == ActiveJobs?.Count && WaitingJobs <= TotalJobs - RunningJobs;

    [JsonIgnore]
    public string QueueStatus => HasQueueCounts
        ? $"队列 {TotalJobs} · 运行 {RunningJobs} · 等待 {WaitingJobs}"
        : "队列暂不可读";

    [JsonIgnore]
    public string QueueHint => HasQueueCounts ? "" : string.IsNullOrWhiteSpace(QueueError)
        ? "队列统计不完整，稍后自动重试。" : QueueError;

    [JsonPropertyName("abaqusCommand")]
    public string AbaqusCommand { get; init; } = string.Empty;

    [JsonPropertyName("abaqusRelease")]
    public string AbaqusRelease { get; init; } = string.Empty;

    [JsonPropertyName("abaqusAvailable")]
    public bool AbaqusAvailable { get; init; }

    [JsonIgnore]
    public string CpuDisplay => $"{BusyCpus} / {LogicalCpus} 线程（{CpuPercent:0.#}%）";

    [JsonIgnore]
    public string MemoryDisplay =>
        $"{MemoryUsedBytes / 1073741824d:0.0} / {MemoryTotalBytes / 1073741824d:0.0} GB（{MemoryPercent:0.#}%）";

    [JsonIgnore]
    public string AbaqusDisplay => AbaqusAvailable
        ? string.IsNullOrWhiteSpace(AbaqusRelease)
            ? $"{AbaqusCommand} · 可用"
            : $"Abaqus {AbaqusRelease} · 可用"
        : $"{AbaqusCommand} · 未发现";
}
