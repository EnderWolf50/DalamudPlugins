// Reads files and emote rows from the installed game.
// gamefile <sqpack> get <game path> <out file>
// gamefile <sqpack> exists <game path>...
// gamefile <sqpack> emote <text in the command, name or timeline key>
using System.Runtime.CompilerServices;
using Lumina;
using Lumina.Data;
using Lumina.Excel.Sheets;

Console.OutputEncoding = new System.Text.UTF8Encoding(false);
// Dalamud's Lumina.dll carries version 0.0.0.0 while its Lumina.Excel.dll asks for 6.0.0.0.
AppDomain.CurrentDomain.AssemblyResolve += (_, a) => a.Name.StartsWith("Lumina,") ? typeof(GameData).Assembly : null;
var gd = new GameData(args[0], new LuminaOptions { PanicOnSheetChecksumMismatch = false, DefaultExcelLanguage = Language.TraditionalChinese });
switch (args[1])
{
    case "get":
        var file = gd.GetFile(args[2]);
        if (file == null) { Console.Error.WriteLine($"not in the game: {args[2]}"); return 1; }
        File.WriteAllBytes(args[3], file.Data);
        return 0;
    case "exists":
        foreach (var path in args.Skip(2)) if (gd.FileExists(path)) Console.WriteLine(path);
        return 0;
    case "emote":
        Emotes(gd, args[2]);
        return 0;
}
return 2;

[MethodImpl(MethodImplOptions.NoInlining)]
static void Emotes(GameData gd, string text)
{
    foreach (var e in gd.GetExcelSheet<Emote>())
    {
        var cmd = e.TextCommand.ValueNullable;
        var keys = e.ActionTimeline.Select(t => t.ValueNullable?.Key.ExtractText()).Where(k => !string.IsNullOrEmpty(k));
        var line = $"{e.RowId}\t{e.Name.ExtractText()}\t{cmd?.Command.ExtractText()} {cmd?.ShortCommand.ExtractText()} {cmd?.Alias.ExtractText()}\t{string.Join(" ", keys)}";
        if (line.Contains(text, StringComparison.OrdinalIgnoreCase)) Console.WriteLine(line);
    }
}
