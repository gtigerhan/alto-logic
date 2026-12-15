# -*- coding: utf-8 -*-
"""
Propositional formulas as immutable ASTs.

Frozen dataclasses give us structural equality and hashing for free, which the
rule engine leans on constantly: "is this line the same formula as that one" is
just `==`, and formulas can go straight into sets and dict keys.

Class names match the ones the earlier engine already imported, so migrating
`fitchsystem.py` is mostly a matter of changing where they come from. `Atom`
replaces `Predicate`: v1 is propositional, so an atom has no arguments. When
quantifiers arrive, `Predicate(name, terms)` slots in beside it.
"""

from dataclasses import dataclass
from typing import Tuple


class Formula:
    """Base class. Never instantiated directly."""

    # Binding tightness, used only for deciding when to print parentheses.
    precedence: int = 100

    def __str__(self) -> str:                      # pragma: no cover - overridden
        raise NotImplementedError

    def atoms(self) -> frozenset:
        """Every atom name appearing in the formula."""
        raise NotImplementedError

    def size(self) -> int:
        """Node count. Handy as a proof-length/complexity signal for search."""
        raise NotImplementedError


@dataclass(frozen=True)
class Atom(Formula):
    name: str

    precedence = 100

    def __str__(self) -> str:
        return self.name

    def atoms(self) -> frozenset:
        return frozenset({self.name})

    def size(self) -> int:
        return 1


@dataclass(frozen=True)
class Falsum(Formula):
    """Absurdity (⊥). A nullary connective, not an atom: no rule may treat it
    as an ordinary proposition."""

    precedence = 100

    def __str__(self) -> str:
        return "⊥"

    def atoms(self) -> frozenset:
        return frozenset()

    def size(self) -> int:
        return 1


@dataclass(frozen=True)
class Not(Formula):
    inner: Formula

    precedence = 90

    def __str__(self) -> str:
        return "¬" + _wrap(self.inner, self.precedence)

    def atoms(self) -> frozenset:
        return self.inner.atoms()

    def size(self) -> int:
        return 1 + self.inner.size()


@dataclass(frozen=True)
class _Binary(Formula):
    left: Formula
    right: Formula

    symbol: str = ""
    # Left-associative connectives need the right operand parenthesised when it
    # has equal precedence; right-associative ones need the left operand.
    right_assoc: bool = False

    def __str__(self) -> str:
        lp = self.precedence + (1 if self.right_assoc else 0)
        rp = self.precedence + (0 if self.right_assoc else 1)
        return "%s %s %s" % (_wrap(self.left, lp), self.symbol, _wrap(self.right, rp))

    def atoms(self) -> frozenset:
        return self.left.atoms() | self.right.atoms()

    def size(self) -> int:
        return 1 + self.left.size() + self.right.size()


@dataclass(frozen=True)
class And(_Binary):
    symbol: str = "∧"
    precedence = 80


@dataclass(frozen=True)
class Or(_Binary):
    symbol: str = "∨"
    precedence = 70


@dataclass(frozen=True)
class Imply(_Binary):
    symbol: str = "⇒"
    right_assoc: bool = True
    precedence = 60


@dataclass(frozen=True)
class Iff(_Binary):
    symbol: str = "⇔"
    precedence = 50


def _wrap(f: Formula, min_precedence: int) -> str:
    """Parenthesise `f` only when its own binding is looser than the context."""
    return "(%s)" % f if f.precedence < min_precedence else str(f)


# --------------------------------------------------------------------------
# Small helpers the rules reach for
# --------------------------------------------------------------------------
def is_contradiction_pair(a: Formula, b: Formula) -> bool:
    """True when the two formulas are P and ¬P in either order."""
    return a == Not(b) or b == Not(a)


def subformulas(f: Formula) -> Tuple[Formula, ...]:
    """Every subformula, outermost first. Used to bound search."""
    out = [f]
    if isinstance(f, Not):
        out.extend(subformulas(f.inner))
    elif isinstance(f, _Binary):
        out.extend(subformulas(f.left))
        out.extend(subformulas(f.right))
    return tuple(out)


__all__ = [
    "Formula", "Atom", "Falsum", "Not", "And", "Or", "Imply", "Iff",
    "is_contradiction_pair", "subformulas",
]
