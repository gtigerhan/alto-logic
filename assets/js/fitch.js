/* ==========================================================================
   Alto Logic — Fitch engine (browser port)

   A direct port of engine/altofitch/*.py. The Python package remains the
   source of truth for the RL work; this exists so the course page can check
   proofs with no server and no download.

   The two are kept honest by engine/tests/test_vectors.py, which emits a JSON
   file of proofs and expected verdicts that this implementation must reproduce
   exactly — run the check from the 증명 연습 page's console with altoFitch.selfTest().

   Structure mirrors the Python: formula, parser, proof (structure + scope),
   rules (check + enumerate from one definition).
   ========================================================================== */
(function (global) {
  'use strict';

  /* --- formula ----------------------------------------------------------
     Each node carries `k`, a fully parenthesised canonical key. Structural
     equality is then a string compare, which is what Python gets free from
     frozen dataclasses, and it makes formulas usable as Map/Set keys. */
  const Atom   = (name)  => ({ t: 'atom', name, k: name });
  const Falsum = ()      => ({ t: 'bot', k: '⊥' });
  const Not    = (f)     => ({ t: 'not', inner: f, k: '¬' + f.k });
  const And    = (l, r)  => ({ t: 'and', left: l, right: r, k: '(' + l.k + '∧' + r.k + ')' });
  const Or     = (l, r)  => ({ t: 'or',  left: l, right: r, k: '(' + l.k + '∨' + r.k + ')' });
  const Imply  = (l, r)  => ({ t: 'imp', left: l, right: r, k: '(' + l.k + '⇒' + r.k + ')' });
  const Iff    = (l, r)  => ({ t: 'iff', left: l, right: r, k: '(' + l.k + '⇔' + r.k + ')' });

  const eq = (a, b) => !!a && !!b && a.k === b.k;

  const PREC = { atom: 100, bot: 100, not: 90, and: 80, or: 70, imp: 60, iff: 50 };
  const SYM  = { and: '∧', or: '∨', imp: '⇒', iff: '⇔' };

  function show(f) {
    if (f.t === 'atom') return f.name;
    if (f.t === 'bot') return '⊥';
    if (f.t === 'not') return '¬' + wrap(f.inner, PREC.not);
    const rightAssoc = f.t === 'imp';
    const lp = PREC[f.t] + (rightAssoc ? 1 : 0);
    const rp = PREC[f.t] + (rightAssoc ? 0 : 1);
    return wrap(f.left, lp) + ' ' + SYM[f.t] + ' ' + wrap(f.right, rp);
  }
  function wrap(f, min) { return PREC[f.t] < min ? '(' + show(f) + ')' : show(f); }

  function subformulas(f, out) {
    out = out || [];
    out.push(f);
    if (f.t === 'not') subformulas(f.inner, out);
    else if (f.left) { subformulas(f.left, out); subformulas(f.right, out); }
    return out;
  }

  /* --- parser ------------------------------------------------------------ */
  class ParseError extends Error {
    constructor(message, position, source) {
      super(message);
      this.position = position;
      this.source = source;
    }
  }

  const OPS = [
    ['<->', 'IFF'], ['<=>', 'IFF'], ['⇔', 'IFF'], ['≡', 'IFF'],
    ['->', 'IMP'], ['=>', 'IMP'], ['⇒', 'IMP'], ['⊃', 'IMP'],
    ['/\\', 'AND'], ['∧', 'AND'], ['&', 'AND'],
    ['\\/', 'OR'], ['∨', 'OR'], ['|', 'OR'],
    ['¬', 'NOT'], ['~', 'NOT'], ['!', 'NOT'],
    ['⊥', 'BOT'], ['#', 'BOT'],
    ['(', 'LP'], [')', 'RP']
  ];

  function tokenize(text) {
    const out = [];
    let i = 0;
    outer: while (i < text.length) {
      const ch = text[i];
      if (/\s/.test(ch)) { i++; continue; }
      for (const [lit, kind] of OPS) {
        if (text.startsWith(lit, i)) { out.push([kind, lit, i]); i += lit.length; continue outer; }
      }
      if (/[A-Za-z_]/.test(ch)) {
        let j = i;
        while (j < text.length && /[A-Za-z0-9_]/.test(text[j])) j++;
        const w = text.slice(i, j);
        out.push([w.toLowerCase() === 'false' ? 'BOT' : 'ATOM', w, i]);
        i = j;
        continue;
      }
      throw new ParseError('알 수 없는 문자 ' + JSON.stringify(ch), i, text);
    }
    out.push(['END', '', text.length]);
    return out;
  }

  function parse(text) {
    if (!text || !text.trim()) throw new ParseError('수식이 비어 있습니다', 0, text || '');
    const toks = tokenize(text);
    let pos = 0;
    const peek = () => toks[pos];
    const take = () => toks[pos++];

    function iff() {
      let left = imp();
      while (peek()[0] === 'IFF') { take(); left = Iff(left, imp()); }
      return left;
    }
    function imp() {
      const left = disj();
      if (peek()[0] === 'IMP') { take(); return Imply(left, imp()); }   // right assoc
      return left;
    }
    function disj() {
      let left = conj();
      while (peek()[0] === 'OR') { take(); left = Or(left, conj()); }
      return left;
    }
    function conj() {
      let left = unary();
      while (peek()[0] === 'AND') { take(); left = And(left, unary()); }
      return left;
    }
    function unary() {
      if (peek()[0] === 'NOT') { take(); return Not(unary()); }
      return primary();
    }
    function primary() {
      const [kind, txt, at] = peek();
      if (kind === 'ATOM') { take(); return Atom(txt); }
      if (kind === 'BOT')  { take(); return Falsum(); }
      if (kind === 'LP') {
        take();
        const inner = iff();
        if (peek()[0] !== 'RP') throw new ParseError("')' 가 필요합니다", peek()[2], text);
        take();
        return inner;
      }
      throw new ParseError('수식이 필요한 자리입니다' + (txt ? ' — ' + txt + ' 를 만났습니다' : ''), at, text);
    }

    const f = iff();
    if (peek()[0] !== 'END') throw new ParseError('수식이 끝난 뒤에 ' + peek()[1] + ' 가 남았습니다', peek()[2], text);
    return f;
  }

  /* --- proof: structure and scope only, no rule knowledge ---------------- */
  class ProofError extends Error {}

  class Block {
    constructor(parent, depth) {
      this.parent = parent;
      this.depth = depth;
      this.items = [];
      this.closed = false;
    }
    get assumption() {
      if (!this.parent || !this.items.length) return null;
      const first = this.items[0];
      return first instanceof Block ? null : first;
    }
    get lastLine() {
      for (let i = this.items.length - 1; i >= 0; i--) {
        const it = this.items[i];
        if (!(it instanceof Block)) return it;
        const inner = it.lastLine;
        if (inner) return inner;
      }
      return null;
    }
    span() {
      const a = this.assumption, b = this.lastLine;
      if (!a || !b) throw new ProofError('비어 있는 하위 증명은 인용할 수 없습니다');
      return [a.id, b.id];
    }
    *lines() {
      for (const it of this.items) {
        if (it instanceof Block) yield* it.lines();
        else yield it;
      }
    }
  }

  const citeKey = (c) => Array.isArray(c) ? c[0] + '-' + c[1] : String(c);

  class Proof {
    constructor(goal, premises) {
      this.goal = goal;
      this.root = new Block(null, 0);
      this.current = this.root;
      this._next = 1;
      for (const p of (premises || [])) this._append(p, 'Premise', []);
    }
    _append(formula, rule, cites, auto) {
      const line = { id: this._next++, formula, rule, cites: cites.slice(), depth: this.current.depth, auto: !!auto };
      this.current.items.push(line);
      return line;
    }
    assume(formula) {
      const b = new Block(this.current, this.current.depth + 1);
      this.current.items.push(b);
      this.current = b;
      return this._append(formula, 'Assumption', []);
    }
    close() {
      if (!this.current.parent) throw new ProofError('가장 바깥 블록은 닫을 수 없습니다');
      if (!this.current.assumption) throw new ProofError('가정이 없는 하위 증명은 닫을 수 없습니다');
      /* Closing IS Implication Introduction (Genesereth ch.5): a subproof
         that assumed φ and reached ψ discharges to φ ⇒ ψ in the parent scope,
         cited as its assumption line and its last line. Assuming φ and closing
         at once gives φ ⇒ φ, which is correct. Subproofs feed nothing else in
         this system, so there is no separate discharge step. */
      const b = this.current;
      const span = b.span();
      b.closed = true;
      this.current = b.parent;
      return this._append(Imply(b.assumption.formula, b.lastLine.formula), '⇒I', [span], true);
    }
    openChain() {
      const chain = [];
      for (let n = this.current; n; n = n.parent) chain.push(n);
      return chain;
    }
    /* Walking only the OPEN chain gives both scope rules at once: a closed
       subproof's interior is off-chain and unreachable, while the block itself
       is citable from its parent. */
    accessible() {
      const lines = new Map(), subs = new Map();
      for (const block of this.openChain()) {
        for (const it of block.items) {
          if (it instanceof Block) { if (it.closed) subs.set(citeKey(it.span()), it); }
          else lines.set(it.id, it);
        }
      }
      return { lines, subs };
    }
    resolveLine(c) {
      const { lines } = this.accessible();
      if (Array.isArray(c) || !lines.has(c)) throw new ProofError(c + '번 줄은 여기서 인용할 수 없습니다');
      return lines.get(c);
    }
    resolveBlock(c) {
      const { subs } = this.accessible();
      const k = citeKey(c);
      if (!Array.isArray(c) || !subs.has(k)) throw new ProofError(k + ' 은 여기서 인용할 수 있는 닫힌 하위 증명이 아닙니다');
      return subs.get(k);
    }
    isComplete() {
      return this.root.items.some(it => !(it instanceof Block) && eq(it.formula, this.goal));
    }
    allLines() { return Array.from(this.root.lines()); }
  }

  /* --- rules: each defined once, checking AND enumerating ---------------- */
  function shapeError(rule, cites, proof) {
    if (cites.length !== rule.shape.length)
      return rule.name + ' 은(는) 인용 ' + rule.shape.length + '개가 필요합니다 (' + cites.length + '개 주어짐)';
    for (let i = 0; i < cites.length; i++) {
      try {
        if (rule.shape[i] === 'line') proof.resolveLine(cites[i]);
        else proof.resolveBlock(cites[i]);
      } catch (e) { return e.message; }
    }
    return null;
  }

  const L = (proof, cites) => cites.map(c => proof.resolveLine(c).formula);

  const RULES = {};
  function rule(name, shape, check, applications) {
    RULES[name] = { name, shape, check, applications };
  }

  rule('R', ['line'],
    (c, ci, p) => { const e = shapeError(RULES.R, ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      return eq(c, s) ? null : 'R 은 ' + show(s) + ' 를 그대로 반복해야 합니다'; },
    (p) => { const out = []; for (const [id, l] of p.accessible().lines) out.push([l.formula, [id]]); return out; });

  rule('∧I', ['line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['∧I'], ci, p); if (e) return e;
      const [a, b] = L(p, ci);
      if (c.t !== 'and') return '∧I 는 연언을 결론으로 냅니다';
      return eq(c, And(a, b)) ? null : '그 두 줄에 ∧I 를 쓰면 ' + show(And(a, b)) + ' 가 됩니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [i, li] of ls) for (const [j, lj] of ls) if (i !== j) out.push([And(li.formula, lj.formula), [i, j]]);
      return out; });

  rule('∧E', ['line'],
    (c, ci, p) => { const e = shapeError(RULES['∧E'], ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      if (s.t !== 'and') return '∧E 는 연언이 필요합니다 (' + show(s) + ' 이(가) 주어짐)';
      return (eq(c, s.left) || eq(c, s.right)) ? null
        : show(s) + ' 에 ∧E 를 쓰면 ' + show(s.left) + ' 또는 ' + show(s.right) + ' 가 됩니다'; },
    (p) => { const out = [];
      for (const [id, l] of p.accessible().lines) if (l.formula.t === 'and') { out.push([l.formula.left, [id]]); out.push([l.formula.right, [id]]); }
      return out; });

  rule('∨I', ['line'],
    (c, ci, p) => { const e = shapeError(RULES['∨I'], ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      if (c.t !== 'or') return '∨I 는 선언을 결론으로 냅니다';
      return (eq(c.left, s) || eq(c.right, s)) ? null : show(s) + ' 가 선언지 가운데 하나여야 합니다'; },
    (p, uni) => { const out = [];
      for (const [id, l] of p.accessible().lines) for (const o of uni) { out.push([Or(l.formula, o), [id]]); out.push([Or(o, l.formula), [id]]); }
      return out; });

  /* Genesereth ch.5:  φ∨ψ , φ⇒χ , ψ⇒χ  ⊢  χ  — implications, not subproofs. */
  rule('∨E', ['line', 'line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['∨E'], ci, p); if (e) return e;
      const [d, i1, i2] = L(p, ci);
      if (d.t !== 'or') return '∨E 는 선언이 필요합니다 (' + show(d) + ' 이(가) 주어짐)';
      if (i1.t !== 'imp' || i2.t !== 'imp') return '∨E 는 선언지마다 조건문이 하나씩 필요합니다';
      const want = new Set([d.left.k, d.right.k]);
      if (!(want.has(i1.left.k) && want.has(i2.left.k) && i1.left.k !== i2.left.k))
        return '∨E 에는 ' + show(d.left) + ' ⇒ χ 와 ' + show(d.right) + ' ⇒ χ 가 필요합니다';
      if (!eq(i1.right, i2.right)) return '두 조건문의 후건이 같아야 합니다 (' + show(i1.right) + ' vs ' + show(i2.right) + ')';
      return eq(c, i1.right) ? null : '∨E 의 결론은 ' + show(i1.right) + ' 입니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [di, dl] of ls) { const d = dl.formula; if (d.t !== 'or') continue;
        for (const [ai, al] of ls) { const a = al.formula; if (a.t !== 'imp' || !eq(a.left, d.left)) continue;
          for (const [bi, bl] of ls) { const b = bl.formula;
            if (b.t === 'imp' && eq(b.left, d.right) && eq(b.right, a.right)) out.push([a.right, [di, ai, bi]]); } } }
      return out; });

  rule('⇒I', ['block'],
    (c, ci, p) => { const e = shapeError(RULES['⇒I'], ci, p); if (e) return e;
      const b = p.resolveBlock(ci[0]);
      const want = Imply(b.assumption.formula, b.lastLine.formula);
      return eq(c, want) ? null : '그 하위 증명에 ⇒I 를 쓰면 ' + show(want) + ' 가 됩니다'; },
    () => []);   /* close() applies it; offering it again would duplicate a line */

  rule('⇒E', ['line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['⇒E'], ci, p); if (e) return e;
      const [f, a] = L(p, ci);
      if (f.t !== 'imp') return '⇒E 는 첫 인용이 조건문이어야 합니다 (' + show(f) + ' 이(가) 주어짐)';
      if (!eq(f.left, a)) return '⇒E 에는 ' + show(f.left) + ' 가 필요한데 ' + show(a) + ' 가 주어졌습니다';
      return eq(c, f.right) ? null : '⇒E 의 결론은 ' + show(f.right) + ' 입니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [i, li] of ls) { if (li.formula.t !== 'imp') continue;
        for (const [j, lj] of ls) if (eq(lj.formula, li.formula.left)) out.push([li.formula.right, [i, j]]); }
      return out; });

  /* Genesereth ch.5:  φ⇒ψ , φ⇒¬ψ  ⊢  ¬φ  — not a subproof ending in ⊥. */
  rule('¬I', ['line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['¬I'], ci, p); if (e) return e;
      const [f, g] = L(p, ci);
      if (f.t !== 'imp' || g.t !== 'imp') return '¬I 에는 조건문 두 개가 필요합니다 (φ⇒ψ 와 φ⇒¬ψ)';
      if (!eq(f.left, g.left)) return '¬I 는 두 조건문의 전건이 같아야 합니다 (' + show(f.left) + ' vs ' + show(g.left) + ')';
      if (!eq(g.right, Not(f.right)) && !eq(f.right, Not(g.right)))
        return '¬I 는 후건이 ψ 와 ¬ψ 여야 합니다 (' + show(f.right) + ', ' + show(g.right) + ' 이(가) 주어짐)';
      const want = Not(f.left);
      return eq(c, want) ? null : '¬I 의 결론은 ' + show(want) + ' 입니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [i, li] of ls) { const f = li.formula; if (f.t !== 'imp') continue;
        for (const [j, lj] of ls) { const g = lj.formula;
          if (i !== j && g.t === 'imp' && eq(f.left, g.left) && eq(g.right, Not(f.right))) out.push([Not(f.left), [i, j]]); } }
      return out; });

  rule('¬E', ['line'],
    (c, ci, p) => { const e = shapeError(RULES['¬E'], ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      if (!(s.t === 'not' && s.inner.t === 'not')) return '¬E 는 이중 부정이 필요합니다 (' + show(s) + ' 이(가) 주어짐)';
      return eq(c, s.inner.inner) ? null : '¬E 의 결론은 ' + show(s.inner.inner) + ' 입니다'; },
    (p) => { const out = [];
      for (const [id, l] of p.accessible().lines) { const f = l.formula;
        if (f.t === 'not' && f.inner.t === 'not') out.push([f.inner.inner, [id]]); }
      return out; });

  rule('⊥I', ['line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['⊥I'], ci, p); if (e) return e;
      const [a, b] = L(p, ci);
      if (!eq(b, Not(a))) return '⊥I 는 A 와 ¬A 가 필요합니다 (' + show(a) + ' 와 ' + show(b) + ' 가 주어짐)';
      return c.t === 'bot' ? null : '⊥I 의 결론은 ⊥ 입니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [i, li] of ls) for (const [j, lj] of ls) if (eq(lj.formula, Not(li.formula))) out.push([Falsum(), [i, j]]);
      return out; });

  rule('⊥E', ['line'],
    (c, ci, p) => { const e = shapeError(RULES['⊥E'], ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      return s.t === 'bot' ? null : '⊥E 는 ⊥ 가 필요합니다 (' + show(s) + ' 이(가) 주어짐)'; },
    (p, uni) => { const out = [];
      for (const [id, l] of p.accessible().lines) if (l.formula.t === 'bot') for (const f of uni) out.push([f, [id]]);
      return out; });

  rule('⇔I', ['line', 'line'],
    (c, ci, p) => { const e = shapeError(RULES['⇔I'], ci, p); if (e) return e;
      const [f, g] = L(p, ci);
      if (f.t !== 'imp' || g.t !== 'imp') return '⇔I 는 조건문 두 개가 필요합니다';
      if (!eq(f.left, g.right) || !eq(f.right, g.left)) return '⇔I 에는 A⇒B 와 B⇒A 가 필요합니다';
      const want = Iff(f.left, f.right);
      return eq(c, want) ? null : '⇔I 의 결론은 ' + show(want) + ' 입니다'; },
    (p) => { const out = [], ls = [...p.accessible().lines];
      for (const [i, li] of ls) { const f = li.formula; if (f.t !== 'imp') continue;
        for (const [j, lj] of ls) { const g = lj.formula;
          if (g.t === 'imp' && eq(f.left, g.right) && eq(f.right, g.left)) out.push([Iff(f.left, f.right), [i, j]]); } }
      return out; });

  rule('⇔E', ['line'],
    (c, ci, p) => { const e = shapeError(RULES['⇔E'], ci, p); if (e) return e;
      const s = p.resolveLine(ci[0]).formula;
      if (s.t !== 'iff') return '⇔E 는 쌍조건문이 필요합니다 (' + show(s) + ' 이(가) 주어짐)';
      const a = Imply(s.left, s.right), b = Imply(s.right, s.left);
      return (eq(c, a) || eq(c, b)) ? null : '⇔E 의 결론은 ' + show(a) + ' 또는 ' + show(b) + ' 입니다'; },
    (p) => { const out = [];
      for (const [id, l] of p.accessible().lines) { const f = l.formula;
        if (f.t === 'iff') { out.push([Imply(f.left, f.right), [id]]); out.push([Imply(f.right, f.left), [id]]); } }
      return out; });

  class RuleError extends Error {}

  function applyRule(proof, name, concl, cites) {
    const r = RULES[name];
    if (!r) throw new RuleError('알 수 없는 규칙: ' + name);
    const why = r.check(concl, cites || [], proof);
    if (why) throw new RuleError(why);
    return proof._append(concl, name, cites || []);
  }

  function defaultUniverse(proof) {
    const seen = new Set(), out = [];
    const pool = [...proof.accessible().lines.values()].map(l => l.formula).concat(subformulas(proof.goal));
    for (const f of pool) if (!seen.has(f.k)) { seen.add(f.k); out.push(f); }
    return out;
  }

  function legalMoves(proof, universe) {
    const uni = universe || defaultUniverse(proof);
    const out = [];
    for (const name of Object.keys(RULES))
      for (const [concl, cites] of RULES[name].applications(proof, uni))
        out.push({ rule: name, concl, cites });
    return out;
  }

  /* --- cross-implementation self test ------------------------------------
     Replays engine/tests/test_vectors.py. Error MESSAGES are deliberately not
     compared — Python's are English, these are Korean, and both are for
     humans. What must agree is the verdict: which steps are accepted, which
     are rejected, the spans, the resulting lines and the final completeness. */
  async function selfTest(url) {
    const res = await fetch(url || 'assets/js/fitch-vectors.json', { cache: 'no-store' });
    const v = await res.json();
    const fails = [];
    const note = (m) => fails.push(m);

    for (const c of v.parse) {
      let f = null;
      try { f = parse(c.src); } catch (e) { note('parse threw on ' + c.src + ': ' + e.message); continue; }
      if (f.k !== c.key) note('parse ' + JSON.stringify(c.src) + ' -> ' + f.k + ', python says ' + c.key);
      if (show(f) !== c.show) note('show ' + JSON.stringify(c.src) + ' -> ' + show(f) + ', python says ' + c.show);
    }
    for (const bad of v.parse_errors) {
      let threw = false;
      try { parse(bad); } catch (e) { threw = e instanceof ParseError; }
      if (!threw) note('expected a parse error for ' + JSON.stringify(bad));
    }

    for (const sc of v.scripts) {
      const p = new Proof(parse(sc.goal), sc.premises.map(parse));
      sc.steps.forEach((st, i) => {
        const where = sc.name + ' step ' + (i + 1);
        let ok = true, span = null, disch = null;
        try {
          if (st.op === 'assume') p.assume(parse(st.arg));
          else if (st.op === 'close') { const ln = p.close(); span = ln.cites[0]; disch = ln.formula.k; }
          else applyRule(p, st.rule, parse(st.concl),
                         (st.cites || []).map(c => Array.isArray(c) ? c : c));
        } catch (e) {
          if (!(e instanceof RuleError || e instanceof ProofError)) throw e;
          ok = false;
        }
        if (ok !== st.ok) note(where + ': ' + (ok ? 'accepted' : 'rejected') + ', python ' + (st.ok ? 'accepted' : 'rejected'));
        if (st.op === 'close' && st.ok && span) {
          if (String(span) !== String(st.span)) note(where + ': span ' + span + ', python ' + st.span);
          if (st.discharged && disch !== st.discharged)
            note(where + ': close gives ' + disch + ', python ' + st.discharged);
        }
      });
      if (p.isComplete() !== sc.complete)
        note(sc.name + ': complete=' + p.isComplete() + ', python ' + sc.complete);
      const mine = p.allLines();
      if (mine.length !== sc.lines.length) {
        note(sc.name + ': ' + mine.length + ' lines, python ' + sc.lines.length);
      } else {
        mine.forEach((l, i) => {
          const w = sc.lines[i];
          if (l.id !== w.id || l.formula.k !== w.key || l.rule !== w.rule || l.depth !== w.depth)
            note(sc.name + ' line ' + l.id + ': ' + l.formula.k + '/' + l.rule + '/d' + l.depth +
                 ' vs python ' + w.key + '/' + w.rule + '/d' + w.depth);
        });
      }
    }

    const total = v.parse.length + v.parse_errors.length +
                  v.scripts.reduce((n, s) => n + s.steps.length + 1 + s.lines.length, 0);
    if (fails.length) console.error('altoFitch.selfTest: %d/%d checks FAILED', fails.length, total, fails);
    else console.log('altoFitch.selfTest: all %d checks agree with the Python engine', total);
    return { total, failures: fails };
  }

  global.altoFitch = {
    Atom, Falsum, Not, And, Or, Imply, Iff, eq, show, subformulas,
    parse, ParseError, Proof, Block, ProofError,
    RULES, RuleError, applyRule, legalMoves, defaultUniverse, selfTest
  };
})(window);
