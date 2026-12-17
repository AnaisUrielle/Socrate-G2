"""A2.2 AST detectors for classic beginner mistakes.

Execution tells us *that* a test fails, but for logic errors and infinite
loops it gives no line. These detectors walk the AST and return
"suspects": places that look like a well-known mistake. A3 can use the
pattern name to pick a targeted question.
"""
from __future__ import annotations

import ast
import difflib
from dataclasses import dataclass
from typing import Iterable, Optional


@dataclass(frozen=True)
class Suspect:
    line: int
    pattern: str  # stable id, e.g. "range_starts_at_1"
    detail: str   # for the engine only, never shown as-is to the student


# ---------- logic errors ----------

_RETURNING_METHODS = {  # str methods return a new value, they never modify in place
    "upper", "lower", "strip", "lstrip", "rstrip", "replace", "capitalize",
    "title", "split", "join", "format", "swapcase",
}


def logic_suspects(root: ast.AST, failing_values: frozenset = frozenset(),
                   expects_float: bool = False) -> list[Suspect]:
    """`failing_values`: numbers passed as arguments in the failing tests.
    `expects_float`: the tests expect a float result somewhere."""
    out: list[Suspect] = []
    for node in ast.walk(root):
        out += _range_suspects(node)
        if isinstance(node, ast.Compare) and len(node.ops) == 1 \
                and isinstance(node.ops[0], (ast.Gt, ast.Lt)):
            # "grade > 10" fails exactly for grade == 10: boundary mistake
            for side in (node.left, node.comparators[0]):
                if isinstance(side, ast.Constant) and side.value in failing_values \
                        and isinstance(side.value, (int, float)) and not isinstance(side.value, bool):
                    out.append(Suspect(node.lineno, "boundary_condition",
                                       f"strict comparison with {side.value}: is {side.value} itself included?"))
        if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or) and _opposite_bounds(node):
            out.append(Suspect(node.lineno, "or_instead_of_and",
                               "two bounds joined with 'or': the condition is almost always true"))
        if expects_float and isinstance(node, ast.BinOp) and isinstance(node.op, ast.FloorDiv):
            out.append(Suspect(node.lineno, "floor_division",
                               "// drops the decimal part, the tests expect a float"))
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) \
                and isinstance(node.value.func, ast.Attribute) \
                and node.value.func.attr in _RETURNING_METHODS:
            out.append(Suspect(node.lineno, "ignored_return_value",
                               f".{node.value.func.attr}() returns a new value that is not used"))
        if isinstance(node, (ast.For, ast.While)):
            out += _loop_body_suspects(node)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out += _function_suspects(node)
        if isinstance(node, ast.Compare):
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(right, ast.Constant) \
                        and right.value is not None:
                    out.append(Suspect(node.lineno, "is_instead_of_eq",
                                       "'is' compares identity, not value"))
    return dedupe(out)


def _range_suspects(node: ast.AST) -> list[Suspect]:
    if not (_is_call(node, "range") and node.args):
        return []
    out = []
    args = node.args
    if len(args) >= 2 and _is_const(args[0], 1) and _is_call(args[1], "len"):
        out.append(Suspect(node.lineno, "range_starts_at_1",
                           "range starts at 1: the first element (index 0) is skipped"))
    if len(args) == 2 and _is_const(args[0], 1) and isinstance(args[1], ast.Name):
        out.append(Suspect(node.lineno, "range_excludes_stop",
                           f"range(1, {args[1].id}) stops at {args[1].id} - 1"))
    stop = args[1] if len(args) >= 2 else args[0]
    if isinstance(stop, ast.BinOp) and _is_call(stop.left, "len") and _is_const(stop.right, 1):
        if isinstance(stop.op, ast.Sub):
            out.append(Suspect(node.lineno, "range_stops_early",
                               "range(len(x) - 1): the last element is skipped"))
        elif isinstance(stop.op, ast.Add):
            out.append(Suspect(node.lineno, "range_goes_too_far",
                               "range(len(x) + 1): one index past the end"))
    return out


def _loop_body_suspects(loop: ast.For | ast.While) -> list[Suspect]:
    out = []
    for stmt in loop.body:
        # return directly in the loop body: only one iteration
        if isinstance(stmt, ast.Return):
            out.append(Suspect(stmt.lineno, "return_in_loop",
                               "return inside the loop: it stops after the first iteration"))
        # if ... return A / else: return B inside a loop: also only one iteration
        if isinstance(stmt, ast.If) and stmt.orelse \
                and isinstance(stmt.body[-1], ast.Return) and isinstance(stmt.orelse[-1], ast.Return):
            out.append(Suspect(stmt.orelse[-1].lineno, "return_in_loop",
                               "both branches return: the loop never reaches its second iteration"))

    # accumulator reset on every iteration
    reset = {t.id: s.lineno for s in loop.body if isinstance(s, ast.Assign)
             and isinstance(s.value, ast.Constant)
             for t in s.targets if isinstance(t, ast.Name)}
    for sub in ast.walk(loop):
        if isinstance(sub, ast.AugAssign) and isinstance(sub.target, ast.Name) \
                and sub.target.id in reset:
            out.append(Suspect(reset[sub.target.id], "accumulator_reset_in_loop",
                               f"'{sub.target.id}' is reset on every iteration"))
    return out


def _function_suspects(func: ast.FunctionDef | ast.AsyncFunctionDef) -> list[Suspect]:
    out = []
    own = list(walk_own_body(func))
    returns_value = any(isinstance(n, ast.Return) and n.value is not None for n in own)
    prints = any(_is_call(n, "print") for n in own)
    if not returns_value:
        if prints:
            out.append(Suspect(func.lineno, "print_instead_of_return",
                               "the result is printed instead of returned"))
        else:
            out.append(Suspect(func.lineno, "missing_return", "the function returns None"))

    for default in func.args.defaults + [d for d in func.args.kw_defaults if d is not None]:
        if isinstance(default, (ast.List, ast.Dict, ast.Set)):
            out.append(Suspect(func.lineno, "mutable_default",
                               "mutable default argument shared between calls"))

    params = {a.arg for a in func.args.args}

    # result = numbers, then result[i] = ...: the caller's list is modified
    aliases = {t.id: s.lineno for s in own if isinstance(s, ast.Assign)
               and isinstance(s.value, ast.Name) and s.value.id in params
               for t in s.targets if isinstance(t, ast.Name)}
    for n in own:
        if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) \
                and isinstance(n.value, ast.Name) and n.value.id in aliases:
            out.append(Suspect(aliases[n.value.id], "aliasing",
                               f"'{n.value.id}' is the same list as the argument, not a copy"))

    # a counter is updated but something else is returned
    updated = {n.target.id for n in own if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name)}
    returned = {m.id for n in own if isinstance(n, ast.Return) and n.value is not None
                for m in ast.walk(n.value) if isinstance(m, ast.Name)}
    if updated and returned and not (updated & returned):
        last_return = max((n for n in own if isinstance(n, ast.Return)), key=lambda n: n.lineno)
        out.append(Suspect(last_return.lineno, "wrong_return_value",
                           f"{', '.join(sorted(updated))} is computed but not returned"))

    # largest = 0 then "if x > largest": wrong for lists of negative numbers
    zero_init = {t.id: s.lineno for s in func.body if isinstance(s, ast.Assign)
                 and _is_const(s.value, 0) for t in s.targets if isinstance(t, ast.Name)}
    for n in own:
        if isinstance(n, ast.Compare) and len(n.ops) == 1 \
                and isinstance(n.ops[0], (ast.Gt, ast.Lt, ast.GtE, ast.LtE)):
            for side in (n.left, n.comparators[0]):
                if isinstance(side, ast.Name) and side.id in zero_init:
                    out.append(Suspect(zero_init[side.id], "init_with_zero",
                                       f"'{side.id}' starts at 0 instead of the first element"))
    return out


# ---------- infinite loops and recursion ----------

def loop_suspects(tree: ast.AST) -> list[Suspect]:
    out = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.While):
            continue
        has_exit = any(isinstance(n, (ast.Break, ast.Return, ast.Raise)) for n in ast.walk(node))
        if isinstance(node.test, ast.Constant) and node.test.value:
            if not has_exit:
                out.append(Suspect(node.lineno, "while_true_without_exit",
                                   "while True with no break or return"))
            continue
        cond_vars = {n.id for n in ast.walk(node.test) if isinstance(n, ast.Name)}
        if cond_vars and not (cond_vars & names_modified(node.body)) and not has_exit:
            out.append(Suspect(node.lineno, "loop_var_not_updated",
                               "no variable of the condition is updated in the loop"))
    return dedupe(out)


def recursion_suspects(tree: ast.AST) -> list[Suspect]:
    out = []
    for func in functions(tree).values():
        if not any(_is_call(n, func.name) for n in ast.walk(func)):
            continue
        has_base_case = any(isinstance(n, ast.If) and any(isinstance(r, ast.Return) for r in n.body)
                            for n in ast.walk(func))
        if not has_base_case:
            out.append(Suspect(func.lineno, "recursion_without_base_case",
                               f"{func.name} calls itself without a base case"))
    return out


def wrong_name_suspect(tree: ast.AST, tests: str, name: Optional[str]) -> Optional[Suspect]:
    """The tests call a function that does not exist: is there a close name?"""
    defined = functions(tree)
    if not name or name in defined or name not in tests:
        return None
    close = difflib.get_close_matches(name, list(defined), n=1, cutoff=0.5)
    if not close:
        return None
    func = defined[close[0]]
    return Suspect(func.lineno, "wrong_function_name",
                   f"the tests call '{name}' but the code defines '{func.name}'")


def fallback_line(func: ast.FunctionDef) -> int:
    """No known pattern: point to the most likely line of the function.

    One-line body -> that line; else the first condition inside a loop;
    else the def line.
    """
    if len(func.body) == 1:
        return func.body[0].lineno
    for loop in ast.walk(func):
        if isinstance(loop, (ast.For, ast.While)):
            for n in ast.walk(loop):
                if isinstance(n, ast.If):
                    return n.lineno
    return func.lineno


def _opposite_bounds(node: ast.BoolOp) -> bool:
    """x >= low or x <= high: same variable bounded on both sides."""
    sides = []
    for value in node.values:
        if isinstance(value, ast.Compare) and len(value.ops) == 1 and isinstance(value.left, ast.Name):
            op = value.ops[0]
            if isinstance(op, (ast.Gt, ast.GtE)):
                sides.append((value.left.id, "low"))
            elif isinstance(op, (ast.Lt, ast.LtE)):
                sides.append((value.left.id, "high"))
    names = {name for name, _ in sides}
    return any({(n, "low"), (n, "high")} <= set(sides) for n in names)


# ---------- AST helpers ----------

def functions(tree: ast.AST) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def walk_own_body(func: ast.AST):
    """ast.walk without entering nested functions or lambdas."""
    stack = list(func.body)
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def names_modified(body: list[ast.stmt]) -> set[str]:
    out = set()
    for stmt in body:
        for n in ast.walk(stmt):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                out.add(n.id)
            # lst.pop(), lst.append()... also change the variable
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) \
                    and isinstance(n.func.value, ast.Name):
                out.add(n.func.value.id)
    return out


def dedupe(suspects: Iterable[Suspect]) -> list[Suspect]:
    return sorted(set(suspects), key=lambda s: (s.line, s.pattern))


def _is_call(node: ast.AST, name: str) -> bool:
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name


def _is_const(node: ast.AST, value) -> bool:
    return isinstance(node, ast.Constant) and type(node.value) is type(value) and node.value == value
