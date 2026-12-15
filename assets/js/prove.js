/* ==========================================================================
   Alto Logic — 증명 연습, command driven.

   Everything is typed:  ie 1 2      ⇒E on lines 1 and 2
                         a P         open a subproof assuming P
                         c           close it — that IS ⇒I, and the
                                     implication appears in the parent scope

   A rule takes its citations positionally, then an OPTIONAL formula. Omit the
   formula and the engine derives it when the citations determine it uniquely;
   supply one and it is checked. Two rules (∨I, ⊥E) invent a formula out of
   nothing, so for those it is required.

   A leading slash is tolerated but never needed.

   No legality lives here — every step goes through altoFitch.applyRule.
   ========================================================================== */
(function () {
  'use strict';

  const F = window.altoFitch;
  if (!F) return;

  const $ = (s) => document.querySelector(s);
  const el = {
    goal: $('[data-pv-goal]'), status: $('[data-pv-status]'),
    lines: $('[data-pv-lines]'), screen: $('[data-pv-screen]'),
    out: $('[data-pv-out]'), form: $('[data-pv-form]'), input: $('[data-pv-input]')
  };

  /* command -> engine rule, with the citation shape the engine declares.
     `needs` marks the two rules that must be given a formula. */
  /* command -> engine rule. The citation shape comes from the rule itself, so
     this table never has to restate it. `needs` marks the rules that invent a
     formula and therefore must be given the conclusion.
     ⇒도입 is absent on purpose: closing a subproof performs it. */
  const CMD = {
    r:  { rule: 'R' },
    ai: { rule: '∧I' }, ae: { rule: '∧E' },
    oi: { rule: '∨I', needs: true }, oe: { rule: '∨E' },
    ie: { rule: '⇒E' },
    ni: { rule: '¬I' }, ne: { rule: '¬E' },
    bi: { rule: '⇔I' }, be: { rule: '⇔E' },
    fi: { rule: '⊥I' }, fe: { rule: '⊥E', needs: true }
  };

  const HELP = [
    ['a  <수식>', '가정 — 하위 증명을 엽니다'],
    ['c', '닫기 — φ 를 가정해 ψ 에 이르렀다면 φ ⇒ ψ 가 나옵니다'],
    ['', ''],
    ['r  n', '반복'],
    ['ai n m', '∧도입'], ['ae n [수식]', '∧제거'],
    ['oi n <수식>', '∨도입 — 결론 전체를 적습니다'],
    ['oe n m k', '∨제거 — 선언 하나와 조건문 둘'],
    ['ie n m', '⇒제거'],
    ['ni n m', '¬도입 — φ⇒ψ 와 φ⇒¬ψ 에서 ¬φ'],
    ['ne n', '¬제거 — 이중 부정'],
    ['bi n m', '⇔도입'], ['be n [수식]', '⇔제거'],
    ['fi n m', '⊥도입'], ['fe n <수식>', '⊥제거'],
    ['', ''],
    ['new <목표>', '새 증명'], ['prem <수식>', '전제 추가'],
    ['u', '되돌리기'], ['moves', '가능한 수 보기'], ['?', '이 도움말']
  ];

  let proof = null, goal = null, premises = [], ops = [], hist = [], histAt = 0;

  /* --- rendering --------------------------------------------------------- */
  const label = (c) => Array.isArray(c) ? c[0] + ', ' + c[1] : String(c);

  function justify(line) {
    if (line.rule === 'Premise') return '전제';
    if (line.rule === 'Assumption') return '가정';
    const c = line.cites.map(label).join(', ');
    return line.rule + (c ? ' ' + c : '');
  }

  function render() {
    el.goal.textContent = goal ? F.show(goal) : '—';
    const done = proof && proof.isComplete();
    el.status.textContent = done ? '증명 완료' : '';
    el.status.className = 'pv__status' + (done ? ' is-done' : '');

    const acc = proof ? proof.accessible().lines : new Map();
    el.lines.innerHTML = '';
    for (const line of proof.allLines()) {
      const li = document.createElement('li');
      li.className = 'pv__line' + (acc.has(line.id) ? '' : ' is-sealed');
      li.innerHTML =
        '<span class="pv__n">' + line.id + '</span>' +
        '<span class="pv__bars">' + '<i></i>'.repeat(line.depth) + '</span>' +
        '<span class="pv__f">' + F.show(line.formula) + '</span>' +
        '<span class="pv__j">' + justify(line) + '</span>';
      el.lines.appendChild(li);
    }
    if (proof.current.parent) {
      const li = document.createElement('li');
      li.className = 'pv__line pv__line--open';
      li.innerHTML = '<span class="pv__n"></span><span class="pv__bars">' +
        '<i></i>'.repeat(proof.current.depth) + '</span>' +
        '<span class="pv__f pv__open">가정 열림 — /c 로 닫습니다</span>';
      el.lines.appendChild(li);
    }
    el.screen.scrollTop = el.screen.scrollHeight;
  }

  function say(text, kind) {
    el.out.textContent = text || '';
    el.out.className = 'pv__out' + (kind ? ' is-' + kind : '');
  }

  function sayLines(rows) {
    el.out.innerHTML = rows.map(([a, b]) =>
      a ? '<div class="pv__row"><span class="pv__k">' + a + '</span><span class="pv__v">' + b + '</span></div>'
        : '<div class="pv__gap"></div>').join('');
    el.out.className = 'pv__out is-table';
  }

  /* --- command parsing --------------------------------------------------- */
  const REF = /^(\d+)(?:-(\d+))?$/;

  function parseRefs(tokens, shape) {
    const cites = [];
    for (let i = 0; i < shape.length; i++) {
      const m = REF.exec(tokens[i] || '');
      if (!m) return { error: shape.length + '개의 인용이 필요합니다 (' + (tokens[i] || '없음') + ')' };
      const isSpan = m[2] !== undefined;
      if (shape[i] === 'block' && !isSpan) return { error: (i + 1) + '번째 인용은 2-4 처럼 하위 증명이어야 합니다' };
      if (shape[i] === 'line' && isSpan) return { error: (i + 1) + '번째 인용은 줄 번호 하나여야 합니다' };
      cites.push(isSpan ? [Number(m[1]), Number(m[2])] : Number(m[1]));
    }
    return { cites, rest: tokens.slice(shape.length).join(' ').trim() };
  }

  /* Ask the rule what these citations license. The rule is the single source
     of truth for that — this never reasons about logic itself. */
  function options(ruleName, cites) {
    const uni = F.defaultUniverse(proof);
    const out = [];
    for (const [concl, ci] of F.RULES[ruleName].applications(proof, uni)) {
      if (ci.length !== cites.length) continue;
      if (ci.every((c, i) => label(c) === label(cites[i]))) out.push(concl);
    }
    const seen = new Set();
    return out.filter(f => !seen.has(f.k) && seen.add(f.k));
  }

  function runRule(key, tokens) {
    const spec = CMD[key];
    const rule = F.RULES[spec.rule];
    const parsed = parseRefs(tokens, rule.shape);
    if (parsed.error) return say(key + ' — ' + parsed.error, 'bad');

    let concl = null;
    if (parsed.rest) {
      try { concl = F.parse(parsed.rest); }
      catch (e) { return say('수식을 읽을 수 없습니다 — ' + e.message, 'bad'); }
    } else if (spec.needs) {
      return say(key + ' 에는 결론 수식이 필요합니다. 예: ' + key + ' ' +
                 tokens.slice(0, rule.shape.length).join(' ') + ' P ∨ Q', 'bad');
    } else {
      const opts = options(spec.rule, parsed.cites);
      if (opts.length === 1) concl = opts[0];
      else if (opts.length > 1)
        return say('결론이 하나로 정해지지 않습니다. 뒤에 수식을 적어 주세요 — ' +
                   opts.map(F.show).join('  또는  '), 'bad');
      else {
        const why = rule.check(F.Falsum(), parsed.cites, proof);
        return say(why || '그 인용에는 적용할 수 없습니다', 'bad');
      }
    }

    try {
      F.applyRule(proof, spec.rule, concl, parsed.cites);
      ops.push({ k: 'rule', rule: spec.rule, f: F.show(concl), cites: parsed.cites });
      say(proof.isComplete() ? '증명이 완성되었습니다.' : '', proof.isComplete() ? 'good' : '');
    } catch (e) { return say(e.message, 'bad'); }
  }

  /* --- structural + meta commands ---------------------------------------- */
  function reset(g, prem) {
    goal = g; premises = prem || [];
    proof = new F.Proof(goal, premises);
    ops = [];
  }

  function replay(list) {
    proof = new F.Proof(goal, premises);
    const kept = [];
    for (const op of list) {
      try {
        if (op.k === 'assume') proof.assume(F.parse(op.f));
        else if (op.k === 'close') proof.close();
        else F.applyRule(proof, op.rule, F.parse(op.f), op.cites);
        kept.push(op);
      } catch (e) { /* an op that no longer applies is dropped */ }
    }
    ops = kept;
  }

  function run(raw) {
    const text = raw.trim();
    if (!text) return;
    /* A leading slash is accepted but never required. */
    const tokens = text.replace(/^\//, '').split(/\s+/);
    const key = tokens.shift().toLowerCase();
    const rest = tokens.join(' ').trim();

    if (key === '?' || key === 'help') return sayLines(HELP);

    if (key === 'new') {
      if (!rest) return say('new 뒤에 목표 수식을 적어 주세요', 'bad');
      let g; try { g = F.parse(rest); } catch (e) { return say('목표를 읽을 수 없습니다 — ' + e.message, 'bad'); }
      reset(g, []);
      say('새 증명을 시작했습니다.');
      return;
    }
    if (key === 'goal') {
      if (!rest) return say('goal 뒤에 수식을 적어 주세요', 'bad');
      try { goal = F.parse(rest); proof.goal = goal; } catch (e) { return say('목표를 읽을 수 없습니다 — ' + e.message, 'bad'); }
      return say('목표를 바꿨습니다.');
    }
    if (key === 'prem') {
      if (!rest) return say('prem 뒤에 수식을 적어 주세요', 'bad');
      if (proof.current.parent) return say('하위 증명 안에서는 전제를 추가할 수 없습니다', 'bad');
      let f; try { f = F.parse(rest); } catch (e) { return say('수식을 읽을 수 없습니다 — ' + e.message, 'bad'); }
      premises.push(f);
      replay(ops.slice());
      return say('');
    }
    if (key === 'a' || key === 'assume') {
      if (!rest) return say('a 뒤에 가정할 수식을 적어 주세요', 'bad');
      let f; try { f = F.parse(rest); } catch (e) { return say('수식을 읽을 수 없습니다 — ' + e.message, 'bad'); }
      proof.assume(f);
      ops.push({ k: 'assume', f: F.show(f) });
      return say('');
    }
    if (key === 'c' || key === 'close') {
      try {
        const line = proof.close();
        ops.push({ k: 'close' });
        return say(proof.isComplete() ? '증명이 완성되었습니다.' : F.show(line.formula) + ' 를 얻었습니다.',
                   proof.isComplete() ? 'good' : '');
      } catch (e) { return say(e.message, 'bad'); }
    }
    if (key === 'u' || key === 'undo') {
      if (!ops.length) return say('되돌릴 것이 없습니다', 'bad');
      ops.pop();
      replay(ops.slice());
      return say('');
    }
    if (key === 'moves') {
      const ms = F.legalMoves(proof);
      if (!ms.length) return say('지금 적용할 수 있는 규칙이 없습니다. a 로 가정을 열어 보세요.', 'bad');
      const win = ms.find(m => F.eq(m.concl, proof.goal));
      const pick = ms.slice().sort((a, b) => a.concl.k.length - b.concl.k.length).slice(0, 6);
      const fmt = (m) => m.rule + ' ' + m.cites.map(label).join(' ') + ' → ' + F.show(m.concl);
      return sayLines([['가능한 수', String(ms.length) + '개']]
        .concat(win ? [['목표 도달', fmt(win)]] : [])
        .concat(pick.map(m => ['', fmt(m)])));
    }
    if (CMD[key]) return runRule(key, tokens);

    if (key === 'ii') return say('⇒도입은 따로 쓰지 않습니다 — c 로 하위 증명을 닫으면 나옵니다.', 'bad');
    say('알 수 없는 명령 ' + key + ' — ? 로 목록을 봅니다.', 'bad');
  }

  /* --- input ------------------------------------------------------------- */
  el.form.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = el.input.value;
    if (!text.trim()) return;
    hist.push(text); histAt = hist.length;
    run(text);
    el.input.value = '';
    render();
  });

  el.input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowUp' && histAt > 0) { e.preventDefault(); el.input.value = hist[--histAt]; }
    else if (e.key === 'ArrowDown') {
      e.preventDefault();
      if (histAt < hist.length - 1) el.input.value = hist[++histAt];
      else { histAt = hist.length; el.input.value = ''; }
    }
  });

  document.addEventListener('click', (e) => {
    if (!e.target.closest('.menu-panel, .menu-btn, a, button')) el.input.focus();
  });

  reset(F.parse('P ⇒ P'), []);
  render();
  /* one quiet line, not the whole reference — the proof gets the screen */
  say('/? 명령 목록   ·   /new <목표> 새 증명   ·   /prem <수식> 전제');
  el.input.focus();
})();
