# -*- coding: utf-8 -*-
"""
Proof structure: lines, subproof blocks, and the scope rules that decide what a
step is allowed to cite.

Two structures sit on top of each other, exactly as in a Fitch diagram:

  * a TREE of blocks — each subproof opens on an assumption and everything
    inside it is discharged when it closes;
  * a DAG of citations — each line names the earlier lines, and the earlier
    closed subproofs, it was derived from.

A citation is either an ``int`` (a line number) or an ``(int, int)`` pair (a
closed subproof, written ``3-7`` the way the textbook writes it). Being able to
cite a whole subproof is what makes ⇒I, ¬I and ∨E work properly.

This module deliberately knows NOTHING about inference rules. It enforces
structure and scope only; whether a step actually follows is `rules.py`'s job.
That split is what lets the same rule definitions drive both the verifier and
the move generator.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

from .formula import Formula, Imply

Cite = Union[int, Tuple[int, int]]


class ProofError(Exception):
    """Structural or scope violation. Not a failed rule check."""


@dataclass
class Line:
    id: int
    formula: Formula
    rule: str
    cites: Tuple[Cite, ...]
    depth: int
    #: True for the implication a closing subproof discharges automatically.
    auto: bool = False

    def __str__(self) -> str:
        cites = ", ".join(("%d, %d" % c) if isinstance(c, tuple) else str(c)
                          for c in self.cites)
        just = self.rule + (" " + cites if cites else "")
        return "%s%s    %s" % ("│  " * self.depth, self.formula, just)


class Block:
    """A subproof box. The root block is the proof itself and has no
    assumption; every other block opens on exactly one."""

    def __init__(self, parent: Optional["Block"], depth: int):
        self.parent = parent
        self.depth = depth
        self.items: List[Union[Line, "Block"]] = []
        self.closed = False

    # -- contents -----------------------------------------------------------
    @property
    def assumption(self) -> Optional[Line]:
        """The line this block opened on (None for the root block)."""
        if self.parent is None or not self.items:
            return None
        first = self.items[0]
        return first if isinstance(first, Line) else None

    @property
    def last_line(self) -> Optional[Line]:
        """The final LINE of the block, descending into a trailing subproof
        only if that is genuinely the last thing in the box."""
        for item in reversed(self.items):
            if isinstance(item, Line):
                return item
            inner = item.last_line
            if inner is not None:
                return inner
        return None

    def span(self) -> Tuple[int, int]:
        """(first line id, last line id) — how this block is cited."""
        a, b = self.assumption, self.last_line
        if a is None or b is None:
            raise ProofError("An empty subproof cannot be cited")
        return (a.id, b.id)

    def lines(self):
        """Every line in this block, including nested ones, in order."""
        for item in self.items:
            if isinstance(item, Line):
                yield item
            else:
                yield from item.lines()


class Proof:
    def __init__(self, goal: Formula, premises: Optional[List[Formula]] = None):
        self.goal = goal
        self.root = Block(parent=None, depth=0)
        self.current = self.root
        self._next_id = 1
        for p in premises or []:
            self._append(p, "Premise", ())

    # -- construction -------------------------------------------------------
    def _append(self, formula: Formula, rule: str, cites: Tuple[Cite, ...],
                auto: bool = False) -> Line:
        line = Line(self._next_id, formula, rule, tuple(cites), self.current.depth, auto)
        self._next_id += 1
        self.current.items.append(line)
        return line

    def assume(self, formula: Formula) -> Line:
        """Open a subproof on `formula`."""
        block = Block(parent=self.current, depth=self.current.depth + 1)
        self.current.items.append(block)
        self.current = block
        return self._append(formula, "Assumption", ())

    def close(self) -> Line:
        """Close the innermost subproof, discharging its assumption.

        Closing IS the introduction of an implication: a subproof that assumed
        φ and reached ψ discharges to φ ⇒ ψ in the parent scope, cited as the
        assumption line and the last line (Genesereth ch.5 writes this
        "Implication Introduction: 3, 5"). Assuming φ and closing at once gives
        φ ⇒ φ, which is correct.

        This is the only thing subproofs are for in this system — Negation
        Introduction and Or Elimination take implications, not subproofs — so
        there is nothing to gain by making the discharge a separate step.
        """
        if self.current.parent is None:
            raise ProofError("The outermost block cannot be closed")
        if self.current.assumption is None:
            raise ProofError("Cannot close a subproof with no assumption")
        block = self.current
        span = block.span()
        block.closed = True
        self.current = block.parent
        return self._append(Imply(block.assumption.formula, block.last_line.formula),
                            "⇒I", (span,), auto=True)

    # -- scope --------------------------------------------------------------
    def _open_chain(self) -> List[Block]:
        """Innermost open block out to the root."""
        chain, node = [], self.current
        while node is not None:
            chain.append(node)
            node = node.parent
        return chain

    def accessible(self) -> Tuple[Dict[int, Line], Dict[Tuple[int, int], Block]]:
        """What the next step may cite, from where we currently stand.

        Walking only the open chain gives the scope rule for free: a closed
        subproof's interior lives in a block that is not on the chain, so its
        lines are unreachable, while the block itself is reachable as a unit
        from its parent. An open subproof is never citable, because the block
        we are standing in is skipped as a citable unit.
        """
        lines: Dict[int, Line] = {}
        subs: Dict[Tuple[int, int], Block] = {}
        for block in self._open_chain():
            for item in block.items:
                if isinstance(item, Line):
                    lines[item.id] = item
                elif item.closed:
                    subs[item.span()] = item
        return lines, subs

    def resolve_line(self, cite: Cite) -> Line:
        lines, _ = self.accessible()
        if not isinstance(cite, int) or cite not in lines:
            raise ProofError("Line %s is not in scope here" % (cite,))
        return lines[cite]

    def resolve_block(self, cite: Cite) -> Block:
        _, subs = self.accessible()
        key = tuple(cite) if isinstance(cite, (tuple, list)) else cite
        if not isinstance(key, tuple) or key not in subs:
            raise ProofError("Subproof %s is not a closed subproof in scope here" % (cite,))
        return subs[key]

    # -- status -------------------------------------------------------------
    def is_complete(self) -> bool:
        """True when the goal stands at the top level, discharged of every
        assumption. Any top-level line will do — it need not be the last."""
        return any(isinstance(i, Line) and i.formula == self.goal
                   for i in self.root.items)

    @property
    def depth(self) -> int:
        return self.current.depth

    def all_lines(self) -> List[Line]:
        return list(self.root.lines())

    def __str__(self) -> str:
        width = max((len(str(l.id)) for l in self.all_lines()), default=1)
        out = ["Goal: %s" % self.goal]
        for line in self.all_lines():
            out.append("%*d. %s" % (width, line.id, line))
        if self.is_complete():
            out.append("— complete —")
        return "\n".join(out)


__all__ = ["Proof", "Block", "Line", "Cite", "ProofError"]
