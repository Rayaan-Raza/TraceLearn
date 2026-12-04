"""Mine real (failing -> accepted) attempt pairs and label each by the edit that fixed it.

    wsl python3 scripts/mine_fix_pairs.py --raw /mnt/g/TraceLearn/Datasets_RAW

For every failing submission with a LATER Accepted attempt by the same user on the same
problem, tokenise both versions and diff them. When the whole fix is ONE contiguous
token edit, that edit alone turns a failing program into a passing one, so the label is
read off the edit, not guessed from the failing code:

  `<`<->`<=` (or `>`<->`>=`) in a loop header        -> CPP_LOOP_BOUNDARY
  the same flip in an `if`/ternary condition          -> CPP_RANGE_CHECK
  a +1/-1 added/removed, or a literal moved by 1,
    in an index, bound, start value or count         -> CPP_OFF_BY_ONE
  a declared array size increased by more than 1     -> CPP_ARRAY_BOUNDS
  `=` -> `==` in a condition                         -> CPP_ASSIGN_VS_COMPARE
  `++` <-> `--` in a loop update                     -> CPP_WRONG_LOOP_DIR
  a declaration gains an initialiser                 -> CPP_UNINITIALIZED_VAR
  any other single-token edit                        -> CPP_OTHER_ERROR (output text, formula, ...)

Multi-edit fixes are not labelled (the failing cause is ambiguous). The failing code is
the only thing the model sees; the fix is used for the label and never as a feature.
Output: annotations/fix_pairs.jsonl (gitignored cache copy has the code).
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

DS = ROOT / "data" / "misconception_dataset"
TOK = re.compile(r'"(?:\\.|[^"\\])*"|' + r"'(?:\\.|[^'\\])*'|[A-Za-z_]\w*|" + r"\d+\.?\d*|<<=|>>=|<=|>=|==|!=|\+\+|--|&&|\|\||<<|>>|->|[^\sA-Za-z_\d]")
CMP = {"<", "<=", ">", ">="}
NUM = re.compile(r"\d+")


def tokens(code: str) -> list[str]:
    code = re.sub(r"//[^\n]*|/\*.*?\*/", "", code, flags=re.S)
    return TOK.findall(code)


def enclosing(toks: list[str], at: int) -> str:
    """Keyword of the innermost `( ... )` header that contains token index `at`, else ''."""
    depth = 0
    for i in range(at - 1, -1, -1):
        t = toks[i]
        if t == ")":
            depth += 1
        elif t == "(":
            if depth == 0:
                return toks[i - 1] if i else ""
            depth -= 1
        elif t in ("{", "}") and depth == 0:
            break
        # A ';' at depth 0 does not end the search: inside `for (init; cond; step)` the header's '('
        # is further back. Before 2026-11-30 every `for` with an init clause read as '' (an `if`),
        # so its operator fixes were labelled RANGE_CHECK instead of LOOP_BOUNDARY. An ordinary
        # statement still reaches '{' or '}' first, because the parentheses before it are balanced.
    return ""


def in_brackets(toks: list[str], at: int) -> bool:
    depth = 0
    for i in range(at - 1, -1, -1):
        if toks[i] == "]":
            depth += 1
        elif toks[i] == "[":
            if depth == 0:
                return True
            depth -= 1
        elif toks[i] in (";", "{", "}"):
            break
    return False


IDENT = re.compile(r"[A-Za-z_]\w*")
ASSIGN_OPS = {"=", "+=", "-=", "*=", "/=", "%=", "<<=", ">>=", "|=", "&=", "^="}
KEYWORDS = {"if", "else", "for", "while", "do", "return", "int", "long", "char", "double", "float", "bool",
            "auto", "const", "unsigned", "break", "continue", "true", "false", "sizeof"}


def _match(toks: list[str], at: int, step: int) -> int:
    """Index of the bracket matching toks[at] (step +1 forward from an opener, -1 back from a closer)."""
    pair = {"(": ")", "{": "}", ")": "(", "}": "{"}
    depth = 0
    i = at
    while 0 <= i < len(toks):
        if toks[i] == toks[at]:
            depth += 1
        elif toks[i] == pair[toks[at]]:
            depth -= 1
            if depth == 0:
                return i
        i += step
    return -1


def _clauses(toks: list[str], lp: int, rp: int) -> list[tuple[int, int]]:
    """Token spans of the `;`-separated clauses of a `for (...)` header between lp and rp."""
    out, start, depth = [], lp + 1, 0
    for i in range(lp + 1, rp):
        if toks[i] in ("(", "[", "{"):
            depth += 1
        elif toks[i] in (")", "]", "}"):
            depth -= 1
        elif toks[i] == ";" and depth == 0:
            out.append((start, i))
            start = i + 1
    out.append((start, rp))
    return out


def enclosing_loop(toks: list[str], at: int):
    """The innermost loop whose braced body contains token index `at`:
    (kind, condition span, body span, step span or None), else None."""
    i, depth = at - 1, 0
    while i >= 0:
        t = toks[i]
        if t == "}":
            depth += 1
        elif t == "{":
            if depth:
                depth -= 1
            else:
                close = _match(toks, i, 1)
                if close < 0:
                    return None
                if i >= 1 and toks[i - 1] == "do":
                    if close + 2 < len(toks) and toks[close + 1] == "while" and toks[close + 2] == "(":
                        return ("do", (close + 3, _match(toks, close + 2, 1)), (i + 1, close), None)
                    return None
                if i >= 1 and toks[i - 1] == ")":
                    lp = _match(toks, i - 1, -1)
                    kw = toks[lp - 1] if lp >= 1 else ""
                    if kw == "while":
                        return ("while", (lp + 1, i - 1), (i + 1, close), None)
                    if kw == "for":
                        cl = _clauses(toks, lp, i - 1)
                        return ("for", cl[1], (i + 1, close), cl[2]) if len(cl) == 3 else None
                # an `if` / `else` / plain block: look further out
        i -= 1
    return None


def _assigns(toks: list[str], k: int) -> bool:
    """toks[k:] starts with an assignment operator (`tokens` splits `+=` into `+`, `=`)."""
    t = toks[k] if k < len(toks) else ""
    return t in ASSIGN_OPS or (t in COMPOUND and k + 1 < len(toks) and toks[k + 1] == "=")


COMPOUND = {"+", "-", "*", "/", "%", "|", "&", "^"}


def _modifies(toks: list[str], v: str) -> bool:
    for k, t in enumerate(toks):
        if t != v:
            continue
        nxt = toks[k + 1] if k + 1 < len(toks) else ""
        prv = toks[k - 1] if k else ""
        if _assigns(toks, k + 1) or nxt in ("++", "--") or prv in ("++", "--", ">>", "&"):
            return True
    return False


def _update_vars(b: list[str]) -> list[str] | None:
    """The variables an inserted run of 1-3 update statements (`v++`, `++v`, `v op= expr`, `v = expr`,
    separated by `;` or `,`) writes, or None when the insertion is anything else."""
    s = list(b)
    while s and s[0] in (";", ","):
        s = s[1:]
    while s and s[-1] in (";", ","):
        s = s[:-1]
    if not s or "{" in s or "}" in s:
        return None
    parts, cur, depth = [], [], 0
    for t in s:
        depth += t in ("(", "[")
        depth -= t in (")", "]")
        if t in (";", ",") and depth == 0:
            parts.append(cur)
            cur = []
        else:
            cur.append(t)
    parts.append(cur)
    if len(parts) > 3:
        return None
    out = []
    for q in parts:
        if len(q) == 2 and q[0] in ("++", "--") and IDENT.fullmatch(q[1]):
            out.append(q[1])
        elif len(q) == 2 and q[1] in ("++", "--") and IDENT.fullmatch(q[0]):
            out.append(q[0])
        elif len(q) >= 3 and IDENT.fullmatch(q[0]) and q[0] not in KEYWORDS and _assigns(q, 1) and q[-1] != "=":
            out.append(q[0])
        else:
            return None
    return out


def _stale_update(vs: list[str], cond: list[str], scope: list[str]) -> bool:
    """Some inserted update writes a variable the condition reads, and the buggy loop never writes it."""
    hit = [v for v in vs if v in cond]
    return bool(hit) and not any(_modifies(scope, v) for v in hit)


def _updated_at(toks: list[str], k: int) -> bool:
    """toks[k] is the target of `++` / `--` / an assignment."""
    return (k + 1 < len(toks) and (toks[k + 1] in ("++", "--") or _assigns(toks, k + 1))) or         (k >= 1 and toks[k - 1] in ("++", "--"))


CONTROL = {"if", "for", "while", "do", "else", "switch", "{", "}", ";"}


def brace_loop_bodies(toks: list[str]) -> list[str]:
    """`toks` with every `for (...)` / `while (...)` body that is one plain statement (no control
    keyword, no braces) wrapped in `{ }`; a `do ... while (...);` tail is left alone."""
    opens, closes = set(), set()
    for k, t in enumerate(toks):
        if t not in ("for", "while") or k + 1 >= len(toks) or toks[k + 1] != "(":
            continue
        rp = _match(toks, k + 1, 1)
        if rp < 0 or rp + 1 >= len(toks) or toks[rp + 1] in CONTROL:
            continue
        depth, q = 0, rp + 1
        while q < len(toks):
            if toks[q] in ("(", "["):
                depth += 1
            elif toks[q] in (")", "]"):
                depth -= 1
            elif toks[q] in ("{", "}") or (toks[q] in CONTROL and depth == 0 and toks[q] != ";"):
                q = -1
                break
            elif toks[q] == ";" and depth == 0:
                break
            q += 1
        if 0 < q < len(toks):
            opens.add(rp + 1)
            closes.add(q)
    if not opens:
        return toks
    out = []
    for k, t in enumerate(toks):
        if k in opens:
            out.append("{")
        out.append(t)
        if k in closes:
            out.append("}")
    return out


def _for_header(toks: list[str], at: int):
    """(open paren, close paren, clauses) of the `for (...)` header containing token index `at`."""
    k = at - 1
    while k >= 0 and toks[k] != "(":
        k = _match(toks, k, -1) - 1 if toks[k] == ")" else k - 1
    if k < 1 or toks[k - 1] != "for":
        return None
    rp = _match(toks, k, 1)
    cl = _clauses(toks, k, rp)
    return (k, rp, cl) if len(cl) == 3 else None


def _for_body(toks: list[str], rp: int) -> list[str]:
    lo = rp + 1
    if lo < len(toks) and toks[lo] == "{":
        return toks[lo:_match(toks, lo, 1) + 1]
    hi = next((q for q in range(lo, len(toks)) if toks[q] == ";"), len(toks))
    return toks[lo:hi + 1]


def stale_exit(old: list[str], new: list[str], tag: str, i1: int, i2: int, j1: int, j2: int) -> tuple[str, str] | None:
    """CPP_STALE_EXIT when the fix makes a loop's exit variable move. The buggy loop (condition,
    body and step) never writes the variable its condition reads, and the fix:
    - "loop exit update added": inserts an update of it into the braced body or the `for` step
      (the `while_add_update` / `for_add_missing_step` repairs);
    - "loop update moves the tested variable": renames the target of an existing update (`++i` ->
      `++j` in `for (j = 0; j < n; ++i)`) to it;
    - "loop tests the stepped variable": replaces the condition's variable or constant by the one
      the step moves (`for_test_the_stepped_variable`; `1 <= n` -> `i <= n`)."""
    a, b = old[i1:i2], new[j1:j2]
    text = f"{' '.join(a) or '-'} => {' '.join(b) or '-'}"
    if tag == "insert":
        vs = _update_vars(b)
        if not vs:
            return None
        if enclosing(old, i1) == "for":
            h = _for_header(old, i1)
            if not h:
                return None
            _, rp, cl = h
            if not (cl[2][0] <= i1 <= cl[2][1]):
                return None  # only an update put into the step clause
            if cl[2][0] != cl[2][1] and "," not in (b[:1] + b[-1:]):
                return None
            cond = old[cl[1][0]:cl[1][1]]
            if _stale_update(vs, cond, cond + old[cl[2][0]:cl[2][1]] + _for_body(old, rp)):
                return "CPP_STALE_EXIT", f"loop exit update added: {text}"
            return None
        lp = enclosing_loop(old, i1)
        if not lp:
            return None
        _, (c0, c1), (b0, b1), step = lp
        cond = old[c0:c1]
        if _stale_update(vs, cond, cond + old[b0:b1] + (old[step[0]:step[1]] if step else [])):
            return "CPP_STALE_EXIT", f"loop exit update added: {text}"
        return None
    if tag != "replace" or len(a) != 1 or len(b) != 1 or not IDENT.fullmatch(b[0]):
        return None
    x, y = a[0], b[0]
    if not (IDENT.fullmatch(x) or NUM.fullmatch(x)) or x in KEYWORDS or y in KEYWORDS:
        return None
    patched = old[:i1] + [y] + old[i2:]
    if enclosing(old, i1) == "for":
        h = _for_header(old, i1)
        if not h:
            return None
        _, rp, cl = h
        cond, stepc, body = old[cl[1][0]:cl[1][1]], old[cl[2][0]:cl[2][1]], _for_body(old, rp)
        if cl[1][0] <= i1 < cl[1][1]:
            if _modifies(stepc, y) and y not in cond and (NUM.fullmatch(x) or not _modifies(cond + stepc + body, x)):
                return "CPP_STALE_EXIT", f"loop tests the stepped variable: {text}"
        elif cl[2][0] <= i1 < cl[2][1] and IDENT.fullmatch(x):
            if _updated_at(patched, i1) and y in cond and not _modifies(cond + stepc + body, y):
                return "CPP_STALE_EXIT", f"loop update moves the tested variable: {text}"
        return None
    lp = enclosing_loop(old, i1)
    if lp and IDENT.fullmatch(x) and _updated_at(patched, i1):
        _, (c0, c1), (b0, b1), step = lp
        cond = old[c0:c1]
        if y in cond and not _modifies(cond + old[b0:b1] + (old[step[0]:step[1]] if step else []), y):
            return "CPP_STALE_EXIT", f"loop update moves the tested variable: {text}"
    return None


def classify(old: list[str], new: list[str]) -> tuple[str, str] | None:
    """(label, short reason) when the fix is one contiguous edit, else None."""
    ops = [o for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if o[0] != "equal"]
    if len(ops) != 1:
        return None
    tag, i1, i2, j1, j2 = ops[0]
    a, b = old[i1:i2], new[j1:j2]
    if len(a) > 6 or len(b) > 6:
        return None
    where = enclosing(old, i1)
    text = f"{' '.join(a) or '-'} => {' '.join(b) or '-'}"
    if len(a) == 1 and len(b) == 1:
        x, y = a[0], b[0]
        if x in CMP and y in CMP and x.rstrip("=") == y.rstrip("="):
            if where in ("for", "while"):
                return "CPP_LOOP_BOUNDARY", f"loop operator {text}"
            if where in ("if", ""):
                return "CPP_RANGE_CHECK", f"condition operator {text}"
        if x in CMP and y in CMP and where in ("for", "while"):
            return "CPP_WRONG_LOOP_DIR", f"loop comparison direction {text}"
        if x == "=" and y == "==" and where in ("if", "while"):
            return "CPP_ASSIGN_VS_COMPARE", f"assignment in condition {text}"
        if x in ("++", "--") and y in ("++", "--"):
            return "CPP_WRONG_LOOP_DIR", f"loop step {text}"
        if NUM.fullmatch(x) and NUM.fullmatch(y):
            dx, dy = int(x), int(y)
            if abs(dx - dy) == 1:
                if where == "if":
                    return "CPP_RANGE_CHECK", f"condition constant {text}"
                return "CPP_OFF_BY_ONE", f"constant moved by one {text}"
            if in_brackets(old, i1) and dy > dx and where == "":
                return "CPP_ARRAY_BOUNDS", f"array size {text}"
    stale = stale_exit(old, new, tag, i1, i2, j1, j2)
    if stale:
        return stale
    if tag in ("insert", "delete") or (a and b):
        pm =[t for t in a + b if t in ("+", "-")]
        nums = [t for t in a + b if NUM.fullmatch(t) and t == "1"]
        if pm and nums and len(a + b) <= 3 and tag in ("insert", "delete"):
            return "CPP_OFF_BY_ONE", f"+/-1 {'added' if tag == 'insert' else 'removed'}: {text}"
        if len(a) == len(b) == 0:
            return None
        if tag == "insert" and b[:1] == ["="] and i1 >= 1 and re.fullmatch(r"[A-Za-z_]\w*", old[i1 - 1]) and \
                i1 >= 2 and old[i1 - 2] in ("int", "float", "double", "long", "char"):
            return "CPP_UNINITIALIZED_VAR", f"initialiser added {text}"
        if tag == "insert" and i1 >= 2:
            # Sub-rules added 2026-12-03 for the wider CodeNet run, each with its own reason so the
            # review measures them apart from "initialiser added".
            head = _statement_head(old, i1)
            if head and head[0] in PRIM_TYPES and "(" not in head:
                if b[:1] == ["="] and IDENT.fullmatch(old[i1 - 1]) and len(b) >= 2 and "," not in b and ";" not in b:
                    return "CPP_UNINITIALIZED_VAR", f"declaration initialiser added {text}"
                if old[i1 - 1] == "]" and (b in (["=", "{", "}"], ["{", "}"]) or (len(b) == 4 and b[:2] == ["=", "{"]
                                                                                  and b[2] == "0" and b[3] == "}")):
                    return "CPP_UNINITIALIZED_VAR", f"array initialiser added {text}"
    return "CPP_OTHER_ERROR", f"other edit {text}"


PRIM_TYPES = {"int", "long", "short", "char", "float", "double", "bool", "unsigned", "signed", "ll", "LL", "lint",
              "int64_t", "uint64_t", "int32_t", "size_t", "ull", "ld", "i64", "u64", "lli"}


def _statement_head(toks: list[str], at: int) -> list[str]:
    """Tokens of the statement that contains index `at`, up to `at`."""
    lo = at
    while lo > 0 and toks[lo - 1] not in (";", "{", "}"):
        lo -= 1
    while lo < at and toks[lo] in ("static", "const"):
        lo += 1
    return toks[lo:at]


def hunks(old: list[str], new: list[str]):
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    return [o for o in sm.get_opcodes() if o[0] != "equal"]


def hunk_label(old, new, op):
    tag, i1, i2, j1, j2 = op
    return classify(old[:i1] + new[j1:j2] + old[i2:], old) and None  # placeholder, replaced below


def candidates(old: list[str], new: list[str], max_hunks: int = 4, max_tokens: int = 30):
    """Per-hunk classification of a small multi-edit fix: [(label, reason)], or None when too large."""
    ops = hunks(old, new)
    if not ops or len(ops) > max_hunks or sum(max(o[2] - o[1], o[4] - o[3]) for o in ops) > max_tokens:
        return None
    out = []
    for tag, i1, i2, j1, j2 in ops:
        a, b = old[max(0, i1 - 0):i2], new[j1:j2]
        mid_old = old[:i1] + a + old[i2:]
        # classify this hunk alone: diff old against old-with-only-this-hunk-applied
        patched = old[:i1] + b + old[i2:]
        r = classify(old, patched)
        if r:
            out.append(r)
    return out or None


def main(argv=None) -> int:
    from codestream_common import find_raw, load_problems, load_submissions
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default=None)
    args = ap.parse_args(argv)
    raw = find_raw(args.raw)
    subs = load_submissions(raw)
    groups = defaultdict(list)
    for s in subs:
        groups[(s.user_id, s.problem_id)].append(s)
    rows = []
    multi = []
    for group in groups.values():
        group.sort(key=lambda s: s.attempt_number)
        for i, s in enumerate(group):
            if s.verdict == "Accepted" or s.verdict == "Compilation Error":
                continue
            fixed = next((t for t in group[i + 1:] if t.verdict == "Accepted"), None)
            if fixed is None:
                continue
            res = classify(tokens(s.code), tokens(fixed.code))
            if not res:
                cands = candidates(tokens(s.code), tokens(fixed.code))
                multi.append((s, fixed, cands))
            if res:
                rows.append({"submission_id": s.submission_id, "problem_id": s.problem_id, "verdict": s.verdict,
                             "label": res[0], "edit": res[1], "fixed_submission_id": fixed.submission_id,
                             "attempts_to_fix": fixed.attempt_number - s.attempt_number})
    rows.sort(key=lambda r: r["submission_id"])
    out = DS / "cache" / "fix_pairs.jsonl"
    out.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(len(rows), "single-edit fix pairs;", Counter(r["label"] for r in rows).most_common())
    print("problems:", len({r["problem_id"] for r in rows}))
    c2 = Counter()
    for s, fixed, cands in multi:
        if cands:
            for lab in {c[0] for c in cands if c[0] != "CPP_OTHER_ERROR"}:
                c2[lab] += 1
    print("multi-edit pairs with a classifiable hunk:", c2.most_common(), "of", len(multi))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
