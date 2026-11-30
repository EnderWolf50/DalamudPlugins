using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

internal sealed record StringLiteral(
    string File, int Line, int Col, string Kind, string Text, string[]? Holes,
    string? Call, int? ArgIndex, string? ObjectCreation, string? AssignTarget,
    string? Attribute, bool Constant, bool Comparison, bool Concatenated, string? Member)
{
    public static IEnumerable<StringLiteral> Extract(string file, string source)
    {
        var rows = new SortedDictionary<(int Line, int Col), StringLiteral>();
        foreach (var tree in ConditionalSources.Parse(source))
        {
            foreach (var node in tree.GetRoot().DescendantNodes().OfType<ExpressionSyntax>())
            {
                var literal = node switch
                {
                    InterpolatedStringExpressionSyntax interpolated => ReadInterpolation(file, interpolated),
                    LiteralExpressionSyntax value when value.IsKind(SyntaxKind.StringLiteralExpression)
                        || value.IsKind(SyntaxKind.Utf8StringLiteralExpression) =>
                        Describe(file, value, LiteralKind(value.Token), value.Token.ValueText),
                    _ => null
                };
                if (literal is not null)
                    rows.TryAdd((literal.Line, literal.Col), literal);
            }
        }

        return rows.Values;
    }

    private static string LiteralKind(SyntaxToken token) => token.Kind() switch
    {
        SyntaxKind.Utf8StringLiteralToken or SyntaxKind.Utf8SingleLineRawStringLiteralToken
            or SyntaxKind.Utf8MultiLineRawStringLiteralToken => "utf8",
        SyntaxKind.SingleLineRawStringLiteralToken or SyntaxKind.MultiLineRawStringLiteralToken => "raw",
        _ => token.Text.StartsWith('@') ? "verbatim" : "regular"
    };

    private static StringLiteral ReadInterpolation(string file, InterpolatedStringExpressionSyntax node)
    {
        var raw = node.StringStartToken.IsKind(SyntaxKind.InterpolatedSingleLineRawStringStartToken)
            || node.StringStartToken.IsKind(SyntaxKind.InterpolatedMultiLineRawStringStartToken);
        var verbatim = node.StringStartToken.IsKind(SyntaxKind.InterpolatedVerbatimStringStartToken);
        var template = new StringBuilder();
        var holes = new List<string>();
        foreach (var part in node.Contents)
        {
            if (part is InterpolatedStringTextSyntax text)
            {
                template.Append(TemplateText(text.TextToken, raw, verbatim));
            }
            else if (part is InterpolationSyntax hole)
            {
                template.Append('{').Append(holes.Count);
                if (hole.AlignmentClause is { } alignment)
                    template.Append(',').Append(alignment.Value.ToString());
                if (hole.FormatClause is { } format)
                    template.Append(':').Append(format.FormatStringToken.ValueText);
                template.Append('}');
                holes.Add(hole.Expression.ToString());
            }
        }

        return Describe(file, node, "interpolated", template.ToString(), holes.ToArray());
    }

    private static string TemplateText(SyntaxToken token, bool raw, bool verbatim)
    {
        if (raw)
            return token.ValueText.Replace("{", "{{").Replace("}", "}}");
        if (verbatim || !token.Text.Contains('\\'))
            return token.ValueText;

        // A brace produced by a C# escape still needs to be escaped for string.Format.
        var literal = token.Text.Replace("{{", "{").Replace("}}", "}");
        return SyntaxFactory.ParseToken("\"" + literal + "\"").ValueText.Replace("{", "{{").Replace("}", "}}");
    }

    private static StringLiteral Describe(string file, ExpressionSyntax node, string kind, string text, string[]? holes = null)
    {
        var position = node.SyntaxTree.GetLineSpan(node.Span).StartLinePosition;
        var context = new Context();
        for (SyntaxNode value = node; value.Parent is { } parent; value = parent)
        {
            if (!context.Read(value, parent))
                break;
        }

        return new StringLiteral(file, position.Line + 1, position.Character + 1, kind, text, holes,
            context.Call, context.ArgIndex, context.ObjectCreation, context.AssignTarget, context.Attribute,
            context.Constant, context.Comparison, context.Concatenated, EnclosingMember(node));
    }

    private sealed class Context
    {
        public string? Call { get; private set; }
        public int? ArgIndex { get; private set; }
        public string? ObjectCreation { get; private set; }
        public string? AssignTarget { get; private set; }
        public string? Attribute { get; private set; }
        public bool Constant { get; private set; }
        public bool Comparison { get; private set; }
        public bool Concatenated { get; private set; }

        public bool Read(SyntaxNode value, SyntaxNode parent)
        {
            switch (parent)
            {
                case BinaryExpressionSyntax binary when binary.IsKind(SyntaxKind.AddExpression):
                    Concatenated = true;
                    break;
                case BinaryExpressionSyntax binary when binary.IsKind(SyntaxKind.EqualsExpression)
                    || binary.IsKind(SyntaxKind.NotEqualsExpression):
                    Comparison = true;
                    break;
                case CaseSwitchLabelSyntax:
                case ConstantPatternSyntax:
                case RelationalPatternSyntax:
                    Comparison = true;
                    Constant = true;
                    return false;
                case AssignmentExpressionSyntax assignment when assignment.Right == value:
                    AssignTarget ??= SimpleName(assignment.Left);
                    break;
                case AttributeArgumentSyntax argument when argument.Parent?.Parent is AttributeSyntax attribute:
                    AssignTarget ??= argument.NameEquals?.Name.Identifier.ValueText;
                    Attribute = SimpleName(attribute.Name);
                    Constant = true;
                    return false;
                case ArgumentSyntax argument when argument.Parent?.Parent is InvocationExpressionSyntax invocation:
                    Call = CallName(invocation.Expression);
                    ArgIndex = ((ArgumentListSyntax)argument.Parent).Arguments.IndexOf(argument);
                    return false;
                case ArgumentSyntax argument when argument.Parent?.Parent is ConstructorInitializerSyntax initializer:
                    Call = initializer.ThisOrBaseKeyword.ValueText;
                    ArgIndex = initializer.ArgumentList.Arguments.IndexOf(argument);
                    return false;
                case BaseObjectCreationExpressionSyntax creation:
                    ObjectCreation = CreatedType(creation);
                    return false;
                case EqualsValueClauseSyntax equals:
                    AssignTarget ??= equals.Parent switch
                    {
                        VariableDeclaratorSyntax variable => variable.Identifier.ValueText,
                        PropertyDeclarationSyntax property => property.Identifier.ValueText,
                        _ => null
                    };
                    Constant = equals.Parent is ParameterSyntax
                        || equals.Parent is VariableDeclaratorSyntax { Parent.Parent: FieldDeclarationSyntax field }
                            && field.Modifiers.Any(SyntaxKind.ConstKeyword)
                        || equals.Parent is VariableDeclaratorSyntax { Parent.Parent: LocalDeclarationStatementSyntax local }
                            && local.Modifiers.Any(SyntaxKind.ConstKeyword);
                    return false;
                case ConditionalExpressionSyntax conditional when conditional.Condition == value:
                case SwitchExpressionSyntax expression when expression.GoverningExpression == value:
                case InvocationExpressionSyntax:
                case ElementAccessExpressionSyntax:
                case AnonymousFunctionExpressionSyntax:
                case StatementSyntax:
                case MemberDeclarationSyntax:
                    return false;
            }

            return true;
        }
    }

    private static string? CreatedType(BaseObjectCreationExpressionSyntax creation) => creation switch
    {
        ObjectCreationExpressionSyntax explicitCreation => explicitCreation.Type.ToString(),
        _ => creation.Parent switch
        {
            EqualsValueClauseSyntax { Parent: VariableDeclaratorSyntax { Parent: VariableDeclarationSyntax declaration } }
                => declaration.Type.ToString(),
            EqualsValueClauseSyntax { Parent: PropertyDeclarationSyntax property } => property.Type.ToString(),
            CastExpressionSyntax cast => cast.Type.ToString(),
            _ => null
        }
    };

    private static string? CallName(SyntaxNode expression) => expression switch
    {
        MemberAccessExpressionSyntax access => JoinName(CallName(access.Expression), access.Name.Identifier.ValueText),
        MemberBindingExpressionSyntax binding => JoinName(
            binding.Ancestors().OfType<ConditionalAccessExpressionSyntax>()
                .FirstOrDefault(access => access.WhenNotNull.Span.Contains(binding.Span)) is { } conditional
                ? CallName(conditional.Expression) : null, binding.Name.Identifier.ValueText),
        AliasQualifiedNameSyntax alias => alias.Name.Identifier.ValueText,
        SimpleNameSyntax name => name.Identifier.ValueText,
        ThisExpressionSyntax => "this",
        BaseExpressionSyntax => "base",
        _ => null
    };

    private static string JoinName(string? qualifier, string name) => qualifier is null ? name : qualifier + "." + name;

    private static string? SimpleName(SyntaxNode node) => node switch
    {
        SimpleNameSyntax name => name.Identifier.ValueText,
        MemberAccessExpressionSyntax access => access.Name.Identifier.ValueText,
        QualifiedNameSyntax name => name.Right.Identifier.ValueText,
        AliasQualifiedNameSyntax name => name.Name.Identifier.ValueText,
        _ => null
    };

    private static string? EnclosingMember(ExpressionSyntax node)
    {
        var ancestors = node.Ancestors().ToArray();
        var type = string.Join('.', ancestors.OfType<BaseTypeDeclarationSyntax>()
            .Reverse().Select(declaration => declaration.Identifier.ValueText));
        var declaration = ancestors.OfType<MemberDeclarationSyntax>().FirstOrDefault();
        var member = declaration switch
        {
            BaseFieldDeclarationSyntax field => field.Declaration.Variables
                .FirstOrDefault(variable => variable.Span.Contains(node.Span))?.Identifier.ValueText,
            MethodDeclarationSyntax method => method.Identifier.ValueText,
            ConstructorDeclarationSyntax constructor => constructor.Identifier.ValueText,
            DestructorDeclarationSyntax destructor => "~" + destructor.Identifier.ValueText,
            PropertyDeclarationSyntax property => property.Identifier.ValueText,
            EventDeclarationSyntax @event => @event.Identifier.ValueText,
            EnumMemberDeclarationSyntax enumMember => enumMember.Identifier.ValueText,
            IndexerDeclarationSyntax => "this",
            OperatorDeclarationSyntax op => "operator " + op.OperatorToken.ValueText,
            ConversionOperatorDeclarationSyntax conversion => conversion.ImplicitOrExplicitKeyword.ValueText + " operator " + conversion.Type,
            DelegateDeclarationSyntax @delegate => @delegate.Identifier.ValueText,
            _ => null
        };

        if (type.Length == 0)
            return member;
        return member is null ? type : JoinName(type, member);
    }
}
