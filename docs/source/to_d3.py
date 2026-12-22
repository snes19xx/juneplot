"""Turn a documentation snippet from Python to d3, so both languages come from one source."""

import ast
import inspect
import json

ON_FIRST_LINE = ("x", "y", "start", "end")
WORDS = {True: "true", False: "false", None: "null"}


def to_d3(source):
    """The d3 version of a snippet. Raises ValueError on Python it has no rule for."""
    lines, last = [], 0
    source = inspect.cleandoc(source)
    for node in ast.parse(source).body:
        if last and node.lineno > last + 1:
            lines.append("")
        last = node.end_lineno
        lines.append(_statement(node))
    return "\n".join(lines)


def _statement(node):
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return 'import * as june from "juneplot";'
    if isinstance(node, ast.Assign):
        return f"const {node.targets[0].id} = {_value(node.value)};"
    if isinstance(node, ast.Expr):
        return f"{_value(node.value)};"
    raise ValueError(f"no rule for {ast.unparse(node)}")


def _value(node):
    if isinstance(node, ast.Constant):
        return WORDS[node.value] if node.value is None or isinstance(node.value, bool) else json.dumps(node.value, ensure_ascii=False)
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.UnaryOp):
        return f"-{_value(node.operand)}"
    if isinstance(node, (ast.List, ast.Tuple)):
        return f"[{', '.join(map(_value, node.elts))}]"
    if isinstance(node, ast.Dict):
        return "{" + ", ".join(f"{_key(k.value)}: {_value(v)}" for k, v in zip(node.keys, node.values)) + "}"
    if isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Compare):
        test = node.slice
        ops = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "===", ast.NotEq: "!=="}
        return (f"{node.value.id}.filter((d) => d.{test.left.slice.value} {ops[type(test.ops[0])]} "
                f"{_value(test.comparators[0])})")
    if isinstance(node, ast.Call):
        return _call(node)
    raise ValueError(f"no rule for {ast.unparse(node)}")


def _key(name):
    return name if name.isidentifier() else json.dumps(name, ensure_ascii=False)


def _call(node):
    name = ast.unparse(node.func)
    if name == "list":
        return f"d3.range({', '.join(map(_value, node.args[0].args))})"
    args = [_value(a) for a in node.args]
    if not node.keywords:
        return f"{name}({', '.join(args)})"
    first = [k for k in node.keywords if k.arg in ON_FIRST_LINE]
    rest = [k for k in node.keywords if k.arg not in ON_FIRST_LINE]
    pair = lambda k: f"{k.arg}: {_value(k.value)}"  # noqa: E731
    head = f"{name}({', '.join([*args, ''])}{{{', '.join(map(pair, first))}"
    if not rest:
        return head + "})"
    return head + ("," if first else "") + "".join(f"\n  {pair(k)}," for k in rest) + "\n})"


def inline(source):
    """A fragment of prose code in d3: 'stack=True' is 'stack: true', '(True, "top")' is '[true, "top"]'.
    Returns it unchanged when the two languages agree."""
    if source.endswith("=") and source[:-1].isidentifier():
        return f"{source[:-1]}:"
    try:
        tree = ast.parse(f"f({source})", mode="eval").body
    except SyntaxError:
        return source
    if tree.keywords:
        return ", ".join([*map(_value, tree.args), *(f"{k.arg}: {_value(k.value)}" for k in tree.keywords)])
    try:
        if len(tree.args) == 1 and isinstance(tree.args[0], ast.Call) and tree.args[0].keywords:
            call = tree.args[0]
            args = [_value(a) for a in call.args]
            options = ", ".join(f"{k.arg}: {_value(k.value)}" for k in call.keywords)
            return f"{ast.unparse(call.func)}({', '.join([*args, f'{{{options}}}'])})"
        return ", ".join(map(_value, tree.args))
    except (ValueError, AttributeError, KeyError):
        return source
