// Dumps every string cell of the Taiwan client's Excel sheets as TSV: sheet, row, column, text.
// Usage: dotnet run --project scripts/tw_sheet_dump -- "<game>\game\sqpack" .local/tw_strings.tsv
using Lumina;
using Lumina.Data;
using Lumina.Data.Files.Excel;
using Lumina.Data.Structs.Excel;
using Lumina.Excel;

var gd = new GameData(args[0], new LuminaOptions { PanicOnSheetChecksumMismatch = false, DefaultExcelLanguage = Language.TraditionalChinese });
using var w = new StreamWriter(args[1], false, new System.Text.UTF8Encoding(false));
int sheets = 0, cells = 0;
foreach (var name in gd.Excel.SheetNames)
{
    ExcelHeaderFile hdr;
    try { hdr = gd.GetFile<ExcelHeaderFile>($"exd/{name}.exh"); } catch { continue; }
    if (hdr == null) continue;
    var stringCols = hdr.ColumnDefinitions.Select((c, i) => (c, i)).Where(t => t.c.Type == ExcelColumnDataType.String).Select(t => t.i).ToArray();
    if (stringCols.Length == 0) continue;
    ExcelSheet<RawRow> sheet;
    try { sheet = gd.Excel.GetSheet<RawRow>(null, name); } catch (Exception e) { Console.WriteLine($"skip {name}: {e.GetType().Name}"); continue; }
    sheets++;
    foreach (var row in sheet)
    {
        foreach (var c in stringCols)
        {
            string text;
            try { text = row.ReadStringColumn(c).ExtractText(); } catch { continue; }
            if (string.IsNullOrEmpty(text)) continue;
            w.Write(name); w.Write('\t'); w.Write(row.RowId); w.Write('\t'); w.Write(c); w.Write('\t');
            w.WriteLine(text.Replace("\r", "\\r").Replace("\n", "\\n").Replace("\t", " "));
            cells++;
        }
    }
}
Console.WriteLine($"sheets={sheets} cells={cells}");
