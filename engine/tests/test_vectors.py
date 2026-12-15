# -*- coding: utf-8 -*-
"""
Emit cross-implementation test vectors.

The browser port in assets/js/fitch.js is a second implementation of this
engine, and two implementations drift. This writes what the Python engine
actually does — canonical parses, and the accept/reject verdict for every step
of a set of proof scripts — to assets/js/fitch-vectors.json, which the JS
replays via altoFitch.selfTest().

Run:  python -m tests.test_vectors      (from engine/)
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from altofitch.formula import And, Atom, Falsum, Iff, Imply, Not, Or, Formula
from altofitch.parser import ParseError, parse_formula
from altofitch.proof import Proof, ProofError
from altofitch.rules import RULES, RuleError, apply_rule

OUT = Path(__file__).resolve().parents[2] / "assets" / "js" / "fitch-vectors.json"


def key(f: Formula) -> str:
    """Fully parenthesised canonical form — the JS port's node `k`."""
    if isinstance(f, Atom):
        return f.name
    if isinstance(f, Falsum):
        return "⊥"
    if isinstance(f, Not):
        return "¬" + key(f.inner)
    sym = {And: "∧", Or: "∨", Imply: "⇒", Iff: "⇔"}[type(f)]
    return "(" + key(f.left) + sym + key(f.right) + ")"


PARSE_CASES = [
    "P", "~P", "P & Q", "P | Q -> R", "P -> Q -> R", "(P -> Q) -> R",
    "P & Q | R", "P & (Q | R)", "~~P", "~(P & Q)", "P <-> Q & R",
    "P -> #", "false", "P /\\ Q \\/ R", "¬P ∨ Q ⇒ R ∧ S",
    "P <-> Q <-> R", "~~~P", "(P)", "((P & Q))", "P|Q|R",
]

BAD_PARSES = ["", "P &", "(P", "P Q", "&P", "P @ Q", "P ->", ")"]

# Each script is a list of ops. Every op records whether the engine accepted it,
# so the JS must agree step for step — not merely on the final answer.
SCRIPTS = [
    ("conditional proof", "Q -> P", ["P"], [
        ("assume", "Q"), ("rule", "R", "P", [1]), ("close",),
    ]),
    ("degenerate subproof", "P -> P", [], [
        ("assume", "P"), ("close",),                   # closing at once gives P ⇒ P
    ]),
    ("nested conditional", "P -> (Q -> P)", [], [
        ("assume", "P"), ("assume", "Q"), ("rule", "R", "P", [1]),
        ("close",), ("close",),
    ]),
    ("modus ponens chain", "R", ["P", "P->Q", "Q->R"], [
        ("rule", "⇒E", "Q", [2, 1]), ("rule", "⇒E", "R", [3, 4]),
    ]),
    ("negation introduction", "~P", ["P->Q", "~Q"], [
        ("assume", "P"), ("rule", "R", "~Q", [2]), ("close",),
        ("rule", "¬I", "~P", [1, 5]),
    ]),
    ("excluded middle", "P | ~P", [], [
        ("assume", "~(P | ~P)"),
        ("assume", "P"), ("rule", "∨I", "P | ~P", [2]), ("close",),
        ("assume", "P"), ("rule", "R", "~(P | ~P)", [1]), ("close",),
        ("rule", "¬I", "~P", [4, 7]),
        ("rule", "∨I", "P | ~P", [8]),
        ("close",),
        ("assume", "~(P | ~P)"), ("close",),
        ("rule", "¬I", "~(~(P | ~P))", [10, 12]),
        ("rule", "¬E", "P | ~P", [13]),
    ]),
    ("or elimination", "R", ["P|Q", "P->R", "Q->R"], [
        ("rule", "∨E", "R", [1, 2, 3]),
    ]),
    ("or elimination via subproofs", "R", ["P|Q"], [
        ("assume", "P"), ("rule", "∨I", "R | P", [2]), ("close",),   # bogus but well-formed
        ("assume", "Q"), ("close",),
        ("rule", "∨E", "R", [1, 3, 5]),                # consequents differ -> rejected
    ]),
    ("biconditional", "P <-> Q", ["P->Q", "Q->P"], [
        ("rule", "⇔I", "P <-> Q", [1, 2]),
    ]),
    # every step below is meant to be REJECTED
    ("scope violation", "P -> P", [], [
        ("assume", "P"), ("rule", "R", "P", [1]), ("close",),
        ("rule", "R", "P", [1]),                       # line 1 is sealed away
    ]),
    ("wrong conclusions", "R", ["P", "P->Q"], [
        ("rule", "⇒E", "R", [2, 1]),                   # gives Q, not R
        ("rule", "⇒E", "Q", [1, 2]),                   # first cite not an implication
        ("rule", "∧E", "P", [1]),                      # not a conjunction
        ("rule", "∧I", "P & Q", [1]),                  # wrong citation count
        ("rule", "¬E", "P", [1]),                      # not a double negation
        ("rule", "⊥I", "#", [1, 2]),                   # not a contradictory pair
        ("rule", "¬I", "~P", [1, 2]),                  # line 2 is not an implication
        ("rule", "∨E", "R", [1, 2, 2]),                # line 1 is not a disjunction
    ]),
]


def run_script(goal, premises, ops):
    p = Proof(parse_formula(goal), [parse_formula(x) for x in premises])
    steps = []
    for op in ops:
        kind = op[0]
        try:
            if kind == "assume":
                p.assume(parse_formula(op[1]))
                steps.append({"op": "assume", "arg": op[1], "ok": True})
            elif kind == "close":
                line = p.close()
                steps.append({"op": "close", "ok": True,
                              "span": list(line.cites[0]),
                              "discharged": key(line.formula)})
            else:
                _, rule, concl, cites = op
                cites = [tuple(c) if isinstance(c, list) else c for c in cites]
                apply_rule(p, rule, parse_formula(concl), cites)
                steps.append({"op": "rule", "rule": rule, "concl": concl,
                              "cites": [list(c) if isinstance(c, tuple) else c for c in cites],
                              "ok": True})
        except (RuleError, ProofError) as e:
            entry = {"op": kind, "ok": False, "error": str(e)}
            if kind == "rule":
                entry.update({"rule": op[1], "concl": op[2],
                              "cites": [list(c) if isinstance(c, (list, tuple)) else c for c in op[3]]})
            elif kind == "assume":
                entry["arg"] = op[1]
            steps.append(entry)
    return steps, p


def main():
    vectors = {"parse": [], "parse_errors": [], "scripts": []}

    for src in PARSE_CASES:
        f = parse_formula(src)
        vectors["parse"].append({"src": src, "key": key(f), "show": str(f)})

    for src in BAD_PARSES:
        try:
            parse_formula(src)
            raise AssertionError("expected a ParseError for %r" % src)
        except ParseError:
            vectors["parse_errors"].append(src)

    for name, goal, premises, ops in SCRIPTS:
        steps, p = run_script(goal, premises, ops)
        vectors["scripts"].append({
            "name": name, "goal": goal, "premises": premises,
            "steps": steps,
            "complete": p.is_complete(),
            "lines": [{"id": l.id, "key": key(l.formula), "rule": l.rule, "depth": l.depth}
                      for l in p.all_lines()],
        })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(vectors, ensure_ascii=False, indent=1), encoding="utf-8")

    n_steps = sum(len(s["steps"]) for s in vectors["scripts"])
    n_rej = sum(1 for s in vectors["scripts"] for st in s["steps"] if not st["ok"])
    print("wrote %s" % OUT)
    print("  %d parse cases, %d bad-parse cases" % (len(vectors["parse"]), len(vectors["parse_errors"])))
    print("  %d scripts, %d steps (%d of them expected to be rejected)"
          % (len(vectors["scripts"]), n_steps, n_rej))


if __name__ == "__main__":
    main()
