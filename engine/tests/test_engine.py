# -*- coding: utf-8 -*-
"""Engine tests. Run with:  python -m tests.test_engine   (from engine/)"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from altofitch.formula import And, Atom, Falsum, Iff, Imply, Not, Or
from altofitch.parser import parse_formula as F
from altofitch.proof import Proof, ProofError
from altofitch.rules import RuleError, apply_rule, legal_moves, verify_proof

PASS, FAIL = [], []


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("  ok   " if cond else "  FAIL ") + name + ("" if cond else "  <- " + str(detail)))


def expect_error(name, fn, kind=Exception):
    try:
        fn()
        check(name, False, "no error raised")
    except kind as e:
        check(name, True)
        return str(e)
    except Exception as e:                                    # wrong type
        check(name, False, "raised %s: %s" % (type(e).__name__, e))


# ---------------------------------------------------------------- basics ---
print("\n[conditional proof]  P ⊢ Q ⇒ P")
p = Proof(goal=F("Q -> P"), premises=[F("P")])
p.assume(F("Q"))
apply_rule(p, "R", F("P"), (1,))
got = p.close()                              # discharges automatically
check("proof completes", p.is_complete())
check("verifies clean", verify_proof(p) == [], verify_proof(p))
check("closing discharges an implication", (got.formula, got.rule) == (F("Q -> P"), "⇒I"),
      (str(got.formula), got.rule))
check("cited as assumption and last line", got.cites == ((2, 3),), got.cites)

print(chr(10) + "[degenerate subproof]  ⊢ P ⇒ P")
p = Proof(goal=F("P -> P"))
p.assume(F("P"))
got = p.close()                              # assume P, close straight away
check("closing on P gives P ⇒ P", got.formula == F("P -> P"), str(got.formula))
check("completes", p.is_complete())

print("\n[modus ponens chain]  P, P⇒Q, Q⇒R ⊢ R")
p = Proof(goal=F("R"), premises=[F("P"), F("P->Q"), F("Q->R")])
apply_rule(p, "⇒E", F("Q"), (2, 1))
apply_rule(p, "⇒E", F("R"), (3, 4))
check("completes", p.is_complete())
check("verifies clean", verify_proof(p) == [])

print("\n[conjunction]  P, Q ⊢ P ∧ Q ∧ P")
p = Proof(goal=F("(P & Q) & P"), premises=[F("P"), F("Q")])
apply_rule(p, "∧I", F("P & Q"), (1, 2))
apply_rule(p, "∧I", F("(P & Q) & P"), (3, 1))
check("completes", p.is_complete())
check("∧E recovers a conjunct", apply_rule(p, "∧E", F("Q"), (3,)).formula == F("Q"))

# ------------------------------------------------------------- negation ---
print("\n[negation introduction]  P ⇒ Q, ¬Q ⊢ ¬P")
# Genesereth ch.5:  φ⇒ψ , φ⇒¬ψ ⊢ ¬φ.  P⇒Q is given; build P⇒¬Q by
# conditional proof, and the two implications together discharge P.
p = Proof(goal=F("~P"), premises=[F("P->Q"), F("~Q")])
p.assume(F("P"))                             # 3
apply_rule(p, "R", F("~Q"), (2,))            # 4
p.close()                                    # 5.  P ⇒ ¬Q
apply_rule(p, "¬I", F("~P"), (1, 5))         # 6
check("completes", p.is_complete())
check("verifies clean", verify_proof(p) == [], verify_proof(p))

print("\n[excluded middle]  ⊢ P ∨ ¬P     (classical, nested)")
p = Proof(goal=F("P | ~P"))
p.assume(F("~(P | ~P)"))                     # 1
p.assume(F("P"))                             # 2
apply_rule(p, "∨I", F("P | ~P"), (2,))       # 3
p.close()                                    # 4.  P ⇒ (P ∨ ¬P)
p.assume(F("P"))                             # 5
apply_rule(p, "R", F("~(P | ~P)"), (1,))     # 6
p.close()                                    # 7.  P ⇒ ¬(P ∨ ¬P)
apply_rule(p, "¬I", F("~P"), (4, 7))         # 8
apply_rule(p, "∨I", F("P | ~P"), (8,))       # 9
p.close()                                    # 10. ¬(P∨¬P) ⇒ (P∨¬P)
p.assume(F("~(P | ~P)"))                     # 11
p.close()                                    # 12. ¬(P∨¬P) ⇒ ¬(P∨¬P)
apply_rule(p, "¬I", F("~(~(P | ~P))"), (10, 12))   # 13
apply_rule(p, "¬E", F("P | ~P"), (13,))      # 14
check("completes", p.is_complete())
check("verifies clean", verify_proof(p) == [], verify_proof(p))
check("nesting recorded",
      [l.depth for l in p.all_lines()] == [1, 2, 2, 1, 2, 2, 1, 1, 1, 0, 1, 0, 0, 0],
      [l.depth for l in p.all_lines()])

# ------------------------------------------------------------ disjunction --
print("\n[or elimination]  P∨Q, P⇒R, Q⇒R ⊢ R")
p = Proof(goal=F("R"), premises=[F("P|Q"), F("P->R"), F("Q->R")])
apply_rule(p, "∨E", F("R"), (1, 2, 3))       # the premises are already the implications
check("completes", p.is_complete())
check("verifies clean", verify_proof(p) == [], verify_proof(p))

# ------------------------------------------------------------------ scope --
print("\n[scope]")
p = Proof(goal=F("P -> P"))
p.assume(F("P"))
apply_rule(p, "R", F("P"), (1,))
p.close()
msg = expect_error("citing a line sealed inside a closed subproof is refused",
                   lambda: apply_rule(p, "R", F("P"), (1,)), RuleError)
check("  and says why", "not in scope" in (msg or ""), msg)

p2 = Proof(goal=F("P -> P"))
p2.assume(F("P"))
expect_error("citing a still-open subproof is refused",
             lambda: apply_rule(p2, "⇒I", F("P -> P"), ((1, 1),)), RuleError)
expect_error("¬I on implications with different antecedents is refused",
             lambda: apply_rule(Proof(F("~P"), [F("P->Q"), F("R->~Q")]),
                                "¬I", F("~P"), (1, 2)), RuleError)
expect_error("∨E whose implications miss a disjunct is refused",
             lambda: apply_rule(Proof(F("R"), [F("P|Q"), F("P->R"), F("P->R")]),
                                "∨E", F("R"), (1, 2, 3)), RuleError)

expect_error("closing the outermost block is refused",
             lambda: Proof(goal=F("P")).close(), ProofError)

# --------------------------------------------------------------- checking --
print("\n[rule checking]")
p = Proof(goal=F("R"), premises=[F("P"), F("P->Q")])
expect_error("⇒E refuses a wrong conclusion",
             lambda: apply_rule(p, "⇒E", F("R"), (2, 1)), RuleError)
expect_error("⇒E refuses a non-implication",
             lambda: apply_rule(p, "⇒E", F("Q"), (1, 2)), RuleError)
expect_error("∧E refuses a non-conjunction",
             lambda: apply_rule(p, "∧E", F("P"), (1,)), RuleError)
expect_error("¬E refuses a single negation",
             lambda: apply_rule(Proof(F("P"), [F("~P")]), "¬E", F("P"), (1,)), RuleError)
expect_error("wrong citation count is refused",
             lambda: apply_rule(p, "∧I", F("P & Q"), (1,)), RuleError)
expect_error("unknown rule is refused",
             lambda: apply_rule(p, "MAGIC", F("R"), ()), RuleError)
check("a rejected step never entered the proof", len(p.all_lines()) == 2, p.all_lines())

print("\n[independent verification catches tampering]")
p = Proof(goal=F("Q"), premises=[F("P")])
p._append(F("Q"), "⇒E", (1, 1))               # bypass apply_rule on purpose
probs = verify_proof(p)
check("replay rejects a step that never passed a check", len(probs) >= 1, probs)
check("  and names the line and rule", "line 2" in probs[0] and "⇒E" in probs[0], probs)

p = Proof(goal=F("Z"), premises=[F("P")])
check("incomplete proof is reported", any("not established" in x for x in verify_proof(p)))

# --------------------------------------------------------------- searching --
print("\n[move generation]")
p = Proof(goal=F("P & Q"), premises=[F("P"), F("Q")])
moves = legal_moves(p)
check("moves are finite", 0 < len(moves) < 400, len(moves))
check("the winning move is offered", ("∧I", F("P & Q"), (1, 2)) in moves)
check("no self-conjunction P∧P", ("∧I", F("P & P"), (1, 1)) not in moves)
# every generated move must pass its own rule's check
from altofitch.rules import RULES
offenders = [(r, str(c), ci) for (r, c, ci) in moves if RULES[r].check(c, ci, p) is not None]
check("every generated move passes its own checker", not offenders, offenders[:3])

# and each is actually applicable
applied_ok = 0
for rule, concl, cites in moves[:60]:
    trial = Proof(goal=p.goal, premises=[F("P"), F("Q")])
    try:
        apply_rule(trial, rule, concl, cites)
        applied_ok += 1
    except Exception:
        pass
check("generated moves apply without error", applied_ok == min(60, len(moves)),
      "%d of %d" % (applied_ok, min(60, len(moves))))

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("failed:", ", ".join(FAIL))
sys.exit(1 if FAIL else 0)
