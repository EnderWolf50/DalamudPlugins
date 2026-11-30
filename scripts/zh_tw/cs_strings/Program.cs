using System.Diagnostics;
using System.Text;
using System.Text.Json;

const string usage = "Usage: dotnet run --project scripts/zh_tw/cs_strings -- <repoDir> <out.jsonl> [--include-submodules]";
if (args is ["--help"] or ["-h"])
{
    Console.WriteLine(usage);
    return 0;
}

if (args.Length is < 2 or > 3 || args.Length == 3 && args[2] != "--include-submodules")
{
    Console.Error.WriteLine(usage);
    return 2;
}

var repo = Path.GetFullPath(args[0]);
var output = Path.GetFullPath(args[1]);
var files = TrackedSources(repo, args.Length == 3).Distinct(StringComparer.Ordinal)
    .Order(StringComparer.Ordinal).ToArray();
var jsonOptions = new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
using var writer = new StreamWriter(output) { NewLine = "\n" };
foreach (var file in files)
{
    var path = Path.Combine(repo, file);
    if (!File.Exists(path))
        continue;

    var source = File.ReadAllText(path);
    foreach (var literal in StringLiteral.Extract(file, source))
        writer.WriteLine(JsonSerializer.Serialize(literal, jsonOptions));
}

return 0;

static IEnumerable<string> TrackedSources(string repo, bool includeSubmodules, string prefix = "")
{
    var submodules = File.Exists(Path.Combine(repo, ".gitmodules"))
        ? Git(repo, ["config", "--null", "--file", ".gitmodules", "--get-regexp", @"^submodule\..*\.path$"], allowNoMatch: true)
            .Select(entry => entry[(entry.IndexOf('\n') + 1)..].TrimEnd('/')).ToArray()
        : [];

    foreach (var file in Git(repo, ["ls-files", "-z", "--", "*.cs"]))
    {
        if (!IsGenerated(file) && !submodules.Any(path => file == path || file.StartsWith(path + "/", StringComparison.Ordinal)))
            yield return prefix + file;
    }

    if (!includeSubmodules)
        yield break;

    foreach (var submodule in submodules.Where(path => !IsGenerated(path + "/")))
    {
        var directory = Path.Combine(repo, submodule);
        var git = Path.Combine(directory, ".git");
        if (!Directory.Exists(git) && !File.Exists(git))
            continue;

        foreach (var file in TrackedSources(directory, includeSubmodules, prefix + submodule + "/"))
            yield return file;
    }
}

static bool IsGenerated(string file) =>
    file.EndsWith(".Designer.cs", StringComparison.OrdinalIgnoreCase)
    || file.Split('/').SkipLast(1).Any(segment =>
        segment.Equals("bin", StringComparison.OrdinalIgnoreCase) || segment.Equals("obj", StringComparison.OrdinalIgnoreCase));

static string[] Git(string repo, string[] arguments, bool allowNoMatch = false)
{
    var start = new ProcessStartInfo("git")
    {
        UseShellExecute = false,
        RedirectStandardOutput = true,
        StandardOutputEncoding = Encoding.UTF8
    };
    foreach (var argument in new[] { "-C", repo }.Concat(arguments))
        start.ArgumentList.Add(argument);

    using var process = Process.Start(start)!;
    var output = process.StandardOutput.ReadToEnd();
    process.WaitForExit();
    if (process.ExitCode != 0 && !(allowNoMatch && process.ExitCode == 1))
        throw new InvalidOperationException($"git {arguments[0]} failed in {repo} with exit code {process.ExitCode}.");

    return output.Split('\0', StringSplitOptions.RemoveEmptyEntries);
}
