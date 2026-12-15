# -*- coding: utf-8 -*-
"""
Formula parser.

Recursive descent over a small token stream. Accepts both the Unicode symbols
the textbook uses and plain ASCII, so proofs can be typed on any keyboard:

    ¬ ~ !            negation
    ∧ & /\\           conjunction
    ∨ | \\/           disjunction
    ⇒ -> => ⊃        implication      (right associative)
    ⇔ <-> <=> ≡      biconditional
    ⊥ false #        absurdity

Precedence, loosest to tightest: ⇔ , ⇒ , ∨ , ∧ , ¬ , atom/parenthesis.
Errors carry the offset so a UI can point at the offending character.
"""

from typing import List, Tuple

from .formula import Formula, Atom, Falsum, Not, And, Or, Imply, Iff


class ParseError(ValueError):
    def __init__(self, message: str, position: int, source: str):
        self.position = position
        self.source = source
        super().__init__("%s (at position %d)\n  %s\n  %s^" %
                         (message, position, source, " " * position))


# Longest first, so "<->" is matched before "<" and "->" before "-".
_OPERATORS: List[Tuple[str, str]] = [
    ("<->", "IFF"), ("<=>", "IFF"), ("⇔", "IFF"), ("≡", "IFF"),
    ("->", "IMP"), ("=>", "IMP"), ("⇒", "IMP"), ("⊃", "IMP"),
    ("/\\", "AND"), ("∧", "AND"), ("&", "AND"),
    ("\\/", "OR"), ("∨", "OR"), ("|", "OR"),
    ("¬", "NOT"), ("~", "NOT"), ("!", "NOT"),
    ("⊥", "BOT"), ("#", "BOT"),
    ("(", "LP"), (")", "RP"),
]


def tokenize(text: str) -> List[Tuple[str, str, int]]:
    """-> list of (kind, text, position)."""
    tokens: List[Tuple[str, str, int]] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
            continue

        for literal, kind in _OPERATORS:
            if text.startswith(literal, i):
                tokens.append((kind, literal, i))
                i += len(literal)
                break
        else:
            if ch.isalpha() or ch == "_":
                j = i
                while j < n and (text[j].isalnum() or text[j] == "_"):
                    j += 1
                word = text[i:j]
                # `false` / `true` are spelled out rather than symbolic
                if word.lower() == "false":
                    tokens.append(("BOT", word, i))
                else:
                    tokens.append(("ATOM", word, i))
                i = j
            else:
                raise ParseError("Unexpected character %r" % ch, i, text)
    tokens.append(("END", "", n))
    return tokens


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.tokens = tokenize(text)
        self.pos = 0

    # -- token helpers ------------------------------------------------------
    def peek(self) -> Tuple[str, str, int]:
        return self.tokens[self.pos]

    def take(self) -> Tuple[str, str, int]:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def accept(self, kind: str):
        if self.peek()[0] == kind:
            return self.take()
        return None

    def expect(self, kind: str, what: str):
        tok = self.accept(kind)
        if tok is None:
            k, txt, at = self.peek()
            raise ParseError("Expected %s but found %s" %
                             (what, repr(txt) if txt else "end of input"),
                             at, self.text)
        return tok

    # -- grammar, loosest binding first -------------------------------------
    def parse(self) -> Formula:
        f = self.iff()
        kind, txt, at = self.peek()
        if kind != "END":
            raise ParseError("Unexpected %r after a complete formula" % txt, at, self.text)
        return f

    def iff(self) -> Formula:
        left = self.implication()
        while self.peek()[0] == "IFF":
            self.take()
            left = Iff(left, self.implication())
        return left

    def implication(self) -> Formula:
        left = self.disjunction()
        if self.peek()[0] == "IMP":
            self.take()
            return Imply(left, self.implication())   # right associative
        return left

    def disjunction(self) -> Formula:
        left = self.conjunction()
        while self.peek()[0] == "OR":
            self.take()
            left = Or(left, self.conjunction())
        return left

    def conjunction(self) -> Formula:
        left = self.unary()
        while self.peek()[0] == "AND":
            self.take()
            left = And(left, self.unary())
        return left

    def unary(self) -> Formula:
        if self.peek()[0] == "NOT":
            self.take()
            return Not(self.unary())
        return self.primary()

    def primary(self) -> Formula:
        kind, txt, at = self.peek()
        if kind == "ATOM":
            self.take()
            return Atom(txt)
        if kind == "BOT":
            self.take()
            return Falsum()
        if kind == "LP":
            self.take()
            inner = self.iff()
            self.expect("RP", "a closing ')'")
            return inner
        raise ParseError("Expected a formula but found %s" %
                         (repr(txt) if txt else "end of input"), at, self.text)


def parse_formula(text: str) -> Formula:
    """Parse a single formula. Raises ParseError with a position on failure."""
    if not text or not text.strip():
        raise ParseError("Empty formula", 0, text or "")
    return _Parser(text).parse()


__all__ = ["parse_formula", "tokenize", "ParseError"]
