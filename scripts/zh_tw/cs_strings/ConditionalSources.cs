using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;

internal static class ConditionalSources
{
    private sealed record Branch(int Line, Branch? Parent, List<Branch> Siblings, bool IsElse);

    public static IEnumerable<SyntaxTree> Parse(string source)
    {
        var text = SourceText.From(source);
        var initial = CSharpSyntaxTree.ParseText(text);
        yield return initial;

        var branches = new List<Branch>();
        var parents = new Stack<Branch>();
        foreach (var directive in Directives(initial))
        {
            switch (directive)
            {
                case IfDirectiveTriviaSyntax:
                    AddBranch(directive, parents.TryPeek(out var parent) ? parent : null, []);
                    break;
                case ElifDirectiveTriviaSyntax or ElseDirectiveTriviaSyntax when parents.TryPop(out var previous):
                    AddBranch(directive, previous.Parent, previous.Siblings);
                    break;
                case EndIfDirectiveTriviaSyntax:
                    parents.TryPop(out _);
                    break;
            }
        }

        var seen = new HashSet<int>();
        MarkActive(initial);
        foreach (var branch in branches.Where(branch => !seen.Contains(branch.Line)))
        {
            // Select this branch and its ancestors while keeping every source line in place.
            var changes = new List<TextChange>();
            for (var selected = branch; selected is not null; selected = selected.Parent)
            {
                foreach (var (sibling, index) in selected.Siblings.Select((item, index) => (item, index)))
                {
                    if (sibling.IsElse)
                        continue;
                    var keyword = index == 0 ? "#if" : "#elif";
                    changes.Add(new TextChange(text.Lines[sibling.Line].Span,
                        keyword + (sibling == selected ? " true" : " false")));
                }
            }

            var tree = CSharpSyntaxTree.ParseText(text.WithChanges(changes.OrderBy(change => change.Span.Start)));
            MarkActive(tree);
            yield return tree;
        }

        void AddBranch(DirectiveTriviaSyntax directive, Branch? parent, List<Branch> siblings)
        {
            var branch = new Branch(Line(directive), parent, siblings, directive is ElseDirectiveTriviaSyntax);
            siblings.Add(branch);
            branches.Add(branch);
            parents.Push(branch);
        }

        void MarkActive(SyntaxTree tree)
        {
            foreach (var directive in Directives(tree).OfType<BranchingDirectiveTriviaSyntax>())
            {
                if (directive.IsActive && directive.BranchTaken)
                    seen.Add(Line(directive));
            }
        }
    }

    private static IEnumerable<DirectiveTriviaSyntax> Directives(SyntaxTree tree) =>
        tree.GetRoot().DescendantTrivia().Where(trivia => trivia.IsDirective)
            .Select(trivia => (DirectiveTriviaSyntax)trivia.GetStructure()!);

    private static int Line(DirectiveTriviaSyntax directive) =>
        directive.SyntaxTree.GetLineSpan(directive.Span).StartLinePosition.Line;
}
