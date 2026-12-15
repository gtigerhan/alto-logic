# -*- coding: utf-8 -*-
"""
The propositional Fitch rule set.

Every rule is defined ONCE and exposes two operations over the same logic:

    check(conclusion, cites, proof)  -> None, or a reason it is illegal
    applications(proof, universe)    -> the (conclusion, cites) it licenses here

`apply_rule` verifies before it mutates, so a proof can only ever contain steps
that passed the check. `verify_proof` replays a finished proof independently.
Because both routes bottom out in the same `check`, the move generator and the
verifier cannot drift apart — which is what went wrong when the rule logic
lived only inside `get_legal_moves`.

Rules that introduce a formula out of nowhere (∨I picks the other disjunct, ⊥E
concludes anything) take a `universe` of candidate formulas when enumerating.
That keeps the action space finite and small enough to search over; the checker
imposes no such limit, so a human-written proof may use any formula it likes.
"""

from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from .formula import And, Falsum, Formula, Iff, Imply, Not, Or, subformulas
from .proof import Cite, Line, Proof, ProofError

Application = Tuple[Formula, Tuple[Cite, ...]]


class Rule:
    name = "?"
    #: how many citations, and of what kind: "line" or "block"
    shape: Sequence[str] = ()

    # -- verification -------------------------------------------------------
    def check(self, concl: Formula, cites: Sequence[Cite], proof: Proof) -> Optional[str]:
        """Return None if the step is legal, else a human-readable reason."""
        raise NotImplementedError

    # -- enumeration --------------------------------------------------------
    def applications(self, proof: Proof, universe: Sequence[Formula]) -> Iterable[Application]:
        raise NotImplementedError

    # -- shared helpers -----------------------------------------------------
    def _shape_error(self, cites: Sequence[Cite], proof: Proof):
        if len(cites) != len(self.shape):
            return "%s takes %d citation(s), got %d" % (self.name, len(self.shape), len(cites))
        for cite, kind in zip(cites, self.shape):
            try:
                if kind == "line":
                    proof.resolve_line(cite)
                else:
                    proof.resolve_block(cite)
            except ProofError as e:
                return str(e)
        return None

    def _lines(self, cites, proof) -> List[Line]:
        return [proof.resolve_line(c) for c in cites]


# ---------------------------------------------------------------------------
# Structural
# ---------------------------------------------------------------------------
class Reiteration(Rule):
    name = "R"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        return None if concl == src else "R must repeat %s exactly" % src

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            yield (line.formula, (lid,))


# ---------------------------------------------------------------------------
# Conjunction
# ---------------------------------------------------------------------------
class AndIntro(Rule):
    name = "∧I"
    shape = ("line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        a, b = (l.formula for l in self._lines(cites, proof))
        if not isinstance(concl, And):
            return "∧I must conclude a conjunction"
        if concl.left != a or concl.right != b:
            return "∧I on those lines gives %s" % And(a, b)
        return None

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for i, li in lines.items():
            for j, lj in lines.items():
                if i == j:
                    continue          # A ∧ A is legal but never useful
                yield (And(li.formula, lj.formula), (i, j))


class AndElim(Rule):
    name = "∧E"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        if not isinstance(src, And):
            return "∧E needs a conjunction, got %s" % src
        if concl != src.left and concl != src.right:
            return "∧E on %s gives %s or %s" % (src, src.left, src.right)
        return None

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            if isinstance(line.formula, And):
                yield (line.formula.left, (lid,))
                yield (line.formula.right, (lid,))


# ---------------------------------------------------------------------------
# Disjunction
# ---------------------------------------------------------------------------
class OrIntro(Rule):
    name = "∨I"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        if not isinstance(concl, Or):
            return "∨I must conclude a disjunction"
        if concl.left != src and concl.right != src:
            return "∨I from %s needs it as one of the disjuncts" % src
        return None

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            for other in universe:
                yield (Or(line.formula, other), (lid,))
                yield (Or(other, line.formula), (lid,))


class OrElim(Rule):
    """Genesereth ch.5:  φ∨ψ , φ⇒χ , ψ⇒χ  ⊢  χ"""
    name = "∨E"
    shape = ("line", "line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        disj, i1, i2 = (l.formula for l in self._lines(cites, proof))
        if not isinstance(disj, Or):
            return "∨E needs a disjunction, got %s" % disj
        if not (isinstance(i1, Imply) and isinstance(i2, Imply)):
            return "∨E needs an implication for each disjunct"
        if {i1.left, i2.left} != {disj.left, disj.right}:
            return "∨E needs %s⇒χ and %s⇒χ" % (disj.left, disj.right)
        if i1.right != i2.right:
            return "both implications must share a consequent (%s vs %s)" % (i1.right, i2.right)
        return None if concl == i1.right else "∨E gives %s" % i1.right

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for d_id, dl in lines.items():
            d = dl.formula
            if not isinstance(d, Or):
                continue
            for a_id, al in lines.items():
                a = al.formula
                if not (isinstance(a, Imply) and a.left == d.left):
                    continue
                for b_id, bl in lines.items():
                    b = bl.formula
                    if (isinstance(b, Imply) and b.left == d.right and b.right == a.right):
                        yield (a.right, (d_id, a_id, b_id))


# ---------------------------------------------------------------------------
# Implication
# ---------------------------------------------------------------------------
class ImplyIntro(Rule):
    """Genesereth ch.5:  a subproof assuming φ and reaching ψ gives φ⇒ψ.

    The only rule that consumes a subproof, and the reason subproofs exist.
    `Proof.close()` applies it automatically, so `applications` yields nothing:
    closing is the move, and offering the same implication again would only
    duplicate a line the proof already has."""
    name = "⇒I"
    shape = ("block",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        blk = proof.resolve_block(cites[0])
        want = Imply(blk.assumption.formula, blk.last_line.formula)
        return None if concl == want else "⇒I on that subproof gives %s" % want

    def applications(self, proof, universe):
        return ()          # discharged by close(), never chosen freely


class ImplyElim(Rule):
    """Modus ponens."""
    name = "⇒E"
    shape = ("line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        f, a = (l.formula for l in self._lines(cites, proof))
        if not isinstance(f, Imply):
            return "⇒E needs an implication as its first citation, got %s" % f
        if f.left != a:
            return "⇒E needs %s, but line %s is %s" % (f.left, cites[1], a)
        return None if concl == f.right else "⇒E gives %s" % f.right

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for i, li in lines.items():
            if not isinstance(li.formula, Imply):
                continue
            for j, lj in lines.items():
                if lj.formula == li.formula.left:
                    yield (li.formula.right, (i, j))


# ---------------------------------------------------------------------------
# Negation and absurdity
# ---------------------------------------------------------------------------
class NotIntro(Rule):
    """Genesereth ch.5:  φ⇒ψ , φ⇒¬ψ  ⊢  ¬φ

    NOT the LPL form (a subproof ending in ⊥). This book never uses ⊥, and
    derives a negation from a sentence implying both something and its
    opposite."""
    name = "¬I"
    shape = ("line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        f, g = (l.formula for l in self._lines(cites, proof))
        if not (isinstance(f, Imply) and isinstance(g, Imply)):
            return "¬I needs two implications, φ⇒ψ and φ⇒¬ψ"
        if f.left != g.left:
            return "¬I needs both implications to share an antecedent (%s vs %s)" % (f.left, g.left)
        if g.right != Not(f.right) and f.right != Not(g.right):
            return "¬I needs the consequents to be ψ and ¬ψ (got %s and %s)" % (f.right, g.right)
        want = Not(f.left)
        return None if concl == want else "¬I on those lines gives %s" % want

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for i, li in lines.items():
            f = li.formula
            if not isinstance(f, Imply):
                continue
            for j, lj in lines.items():
                g = lj.formula
                if i != j and isinstance(g, Imply) and f.left == g.left and g.right == Not(f.right):
                    yield (Not(f.left), (i, j))


class NotElim(Rule):
    """Double negation elimination — what makes the system classical."""
    name = "¬E"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        if not (isinstance(src, Not) and isinstance(src.inner, Not)):
            return "¬E needs a double negation, got %s" % src
        return None if concl == src.inner.inner else "¬E gives %s" % src.inner.inner

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            f = line.formula
            if isinstance(f, Not) and isinstance(f.inner, Not):
                yield (f.inner.inner, (lid,))


class FalsumIntro(Rule):
    """From A and ¬A, conclude ⊥."""
    name = "⊥I"
    shape = ("line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        a, b = (l.formula for l in self._lines(cites, proof))
        if b != Not(a):
            return "⊥I needs A then ¬A; got %s then %s" % (a, b)
        return None if isinstance(concl, Falsum) else "⊥I concludes ⊥"

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for i, li in lines.items():
            for j, lj in lines.items():
                if lj.formula == Not(li.formula):
                    yield (Falsum(), (i, j))


class FalsumElim(Rule):
    """Ex falso quodlibet."""
    name = "⊥E"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        return None if isinstance(src, Falsum) else "⊥E needs ⊥, got %s" % src

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            if isinstance(line.formula, Falsum):
                for f in universe:
                    yield (f, (lid,))


# ---------------------------------------------------------------------------
# Biconditional
# ---------------------------------------------------------------------------
class IffIntro(Rule):
    name = "⇔I"
    shape = ("line", "line")

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        f, g = (l.formula for l in self._lines(cites, proof))
        if not (isinstance(f, Imply) and isinstance(g, Imply)):
            return "⇔I needs two implications"
        if f.left != g.right or f.right != g.left:
            return "⇔I needs A⇒B and B⇒A"
        want = Iff(f.left, f.right)
        return None if concl == want else "⇔I gives %s" % want

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for i, li in lines.items():
            f = li.formula
            if not isinstance(f, Imply):
                continue
            for j, lj in lines.items():
                g = lj.formula
                if isinstance(g, Imply) and f.left == g.right and f.right == g.left:
                    yield (Iff(f.left, f.right), (i, j))


class IffElim(Rule):
    name = "⇔E"
    shape = ("line",)

    def check(self, concl, cites, proof):
        err = self._shape_error(cites, proof)
        if err:
            return err
        src = proof.resolve_line(cites[0]).formula
        if not isinstance(src, Iff):
            return "⇔E needs a biconditional, got %s" % src
        opts = (Imply(src.left, src.right), Imply(src.right, src.left))
        return None if concl in opts else "⇔E on %s gives %s or %s" % (src, opts[0], opts[1])

    def applications(self, proof, universe):
        lines, _ = proof.accessible()
        for lid, line in lines.items():
            f = line.formula
            if isinstance(f, Iff):
                yield (Imply(f.left, f.right), (lid,))
                yield (Imply(f.right, f.left), (lid,))


# ---------------------------------------------------------------------------
# Registry and the two entry points
# ---------------------------------------------------------------------------
RULES: Dict[str, Rule] = {r.name: r for r in [
    Reiteration(), AndIntro(), AndElim(), OrIntro(), OrElim(),
    ImplyIntro(), ImplyElim(), NotIntro(), NotElim(),
    FalsumIntro(), FalsumElim(), IffIntro(), IffElim(),
]}


class RuleError(Exception):
    pass


def apply_rule(proof: Proof, rule_name: str, concl: Formula,
               cites: Sequence[Cite] = ()) -> Line:
    """Verify a step, then commit it. Nothing enters a proof unchecked."""
    rule = RULES.get(rule_name)
    if rule is None:
        raise RuleError("Unknown rule %r" % rule_name)
    why = rule.check(concl, tuple(cites), proof)
    if why is not None:
        raise RuleError(why)
    return proof._append(concl, rule_name, tuple(cites))


def default_universe(proof: Proof) -> List[Formula]:
    """Candidate formulas for the rules that invent one: everything in scope
    plus every subformula of the goal. Finite, and enough to reach any goal
    built from those parts."""
    seen, out = set(), []
    lines, _ = proof.accessible()
    for f in [l.formula for l in lines.values()] + list(subformulas(proof.goal)):
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out


def legal_moves(proof: Proof, universe: Optional[Sequence[Formula]] = None
                ) -> List[Tuple[str, Formula, Tuple[Cite, ...]]]:
    """Every (rule, conclusion, citations) available from where we stand."""
    uni = list(universe) if universe is not None else default_universe(proof)
    out = []
    for name, rule in RULES.items():
        for concl, cites in rule.applications(proof, uni):
            out.append((name, concl, tuple(cites)))
    return out


def verify_proof(proof: Proof) -> List[str]:
    """Re-check a finished proof from scratch, independently of how it was
    built. Returns a list of problems; empty means sound.

    Replaying into a fresh Proof is what makes this a real check: it rebuilds
    the scope state step by step rather than trusting the object handed to us.
    """
    problems: List[str] = []
    replay = Proof(proof.goal)

    def walk(block, into):
        for item in block.items:
            if isinstance(item, Line):
                if item.auto:
                    # produced by the close() below; already checked there
                    continue
                if item.rule == "Premise":
                    into._append(item.formula, "Premise", ())
                elif item.rule == "Assumption":
                    pass          # handled when its block opens
                else:
                    rule = RULES.get(item.rule)
                    if rule is None:
                        problems.append("line %d: unknown rule %r" % (item.id, item.rule))
                        into._append(item.formula, item.rule, item.cites)
                        continue
                    why = rule.check(item.formula, item.cites, into)
                    if why is not None:
                        problems.append("line %d (%s): %s" % (item.id, item.rule, why))
                    into._append(item.formula, item.rule, item.cites)
            else:
                assumption = item.assumption
                if assumption is None:
                    problems.append("a subproof has no assumption")
                    continue
                into.assume(assumption.formula)
                walk(item, into)
                if item.closed:
                    got = into.close()
                    want = next((x for x in block.items
                                 if isinstance(x, Line) and x.auto and x.id == got.id), None)
                    if want is None:
                        problems.append("subproof %s closed without discharging" % (item.span(),))
                    elif want.formula != got.formula:
                        problems.append("line %d: closing that subproof gives %s, not %s"
                                        % (got.id, got.formula, want.formula))

    walk(proof.root, replay)
    if not proof.is_complete():
        problems.append("the goal %s is not established at the top level" % proof.goal)
    return problems


__all__ = ["RULES", "Rule", "RuleError", "apply_rule", "legal_moves",
           "verify_proof", "default_universe"]
