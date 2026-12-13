"""Tentatives basées sur le code visible et les indices du tuteur."""

import ast
import random
import re


def syntax_attempt(code: str, error: SyntaxError, hint: str):
    if not error.lineno or not any(
        word in hint for word in (
            "syntax", "ligne", "line", "indent", "bloc", "block",
            "colon", "deux-points", "parenth", "symbol", "=="
        )
    ):
        return None

    lines = code.splitlines()
    index = error.lineno - 1
    if index >= len(lines):
        return None

    line = lines[index]
    if "expected ':'" in error.msg:
        lines[index] = line.rstrip() + ":"
    elif isinstance(error, IndentationError):
        lines[index] = "    " + line
    elif "was never closed" in error.msg and "(" in line:
        lines[index] = line.rstrip() + ")"
    elif (
        re.search(r"(?<![=!<>])=(?!=)", line)
        and line.lstrip().startswith(("if ", "elif "))
    ):
        lines[index] = re.sub(r"(?<![=!<>])=(?!=)", "==", line, count=1)
    else:
        return None

    return "\n".join(lines) + "\n"


def propose_attempt(code: str, hint: str, rng: random.Random):
    """Propose une hypothèse de correction à partir des indices."""
    hint = hint.lower()
    try:
        tree = ast.parse(code)
    except SyntaxError as error:
        return syntax_attempt(code, error, hint)

    changes = []
    for node in ast.walk(tree):
        # Modification des bornes de range()
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "range"
        ):
            if len(node.args) in (1, 2) and any(
                word in hint for word in (
                    "range", "borne", "bound", "last iteration",
                    "dernière itération", "last value"
                )
            ):
                stop = node.args[-1]
                if any(
                    word in hint for word in (
                        "index", "indices", "hors limites", "too far", "trop loin"
                    )
                ):
                    operator = ast.Sub()
                elif any(
                    word in hint for word in ("exclu", "include", "inclusive", "inclure")
                ):
                    operator = ast.Add()
                else:
                    operator = rng.choice([ast.Add(), ast.Sub()])

                changes.append((
                    node.args, len(node.args) - 1,
                    ast.BinOp(stop, operator, ast.Constant(1))
                ))

        # Modification d'une division entière
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
            if any(word in hint for word in ("division", "decimal", "décimal", "//")):
                changes.append((node, "op", ast.Div()))

        # Modification d'un opérateur logique
        if isinstance(node, ast.BoolOp) and any(
            word in hint for word in (
                "both conditions", "each condition", "les deux conditions",
                "and/or", "condition logique"
            )
        ):
            new_op = ast.And() if isinstance(node.op, ast.Or) else ast.Or()
            changes.append((node, "op", new_op))

        # Modification d'une condition de comparaison
        if isinstance(node, ast.Compare) and any(
            word in hint for word in (
                "exactly", "exactement", "égalité", "equal", "boundary", "seuil"
            )
        ):
            for index, operator in enumerate(node.ops):
                if isinstance(operator, (ast.Gt, ast.Lt)):
                    new_op = ast.GtE() if isinstance(operator, ast.Gt) else ast.LtE()
                    changes.append((node.ops, index, new_op))

    if not changes:
        return None

    target, field, value = rng.choice(changes)
    if isinstance(target, list):
        target[field] = value
    else:
        setattr(target, field, value)

    return ast.unparse(tree) + "\n"
