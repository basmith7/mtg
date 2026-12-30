"""Commander bracket rules: the official bracket, the house verdict, and what makes a combo fast (pure).

    from mtg import brackets
    brackets.is_fast(combo, mv)              # combo: a spellbook combo dict; mv: card name -> mana value or None
    fl = brackets.flags(classified, estimate) # {'mld': [names], 'extra-turn': [names], 'goad': ...}
    brackets.official(gcs, fl, combos)       # (2..5, [reasons])
    brackets.house(gcs, fl, combos, max_gc)  # (ok, [reasons])
    brackets.line(official, spellbook, house)
    brackets.pitch(official, house, fl, salt_summary, share)   # a Rule 0 sentence

Official criteria: WotC Commander Brackets as of the 2026-12-14 update, tabled in RULES.md. Only the card
limits are counted here, so the result is the lowest bracket whose limits the list meets. Intent and speed
are the player's call: Bracket 1 (theme) is never inferred, and a deck can play above its number.
House rules: RULES.md.
"""
from mtg import patterns

FAST_MV = 6  # combo pieces totalling this much mana value or less can land by turn 3-4
B3_MAX_GC = 3
B4_MAX_GC = 6
B4_MAX_FAST_MANA = 3
# WotC's "Permanent Fast Mana" Game Changers: none in Bracket 3. Scryfall flags Game Changers but not their category.
FAST_MANA = {'Ancient Tomb', 'Chrome Mox', "Gaea's Cradle", 'Gemstone Caverns', 'Grim Monolith', "Lion's Eye Diamond",
             'Mana Vault', "Mishra's Workshop", 'Mox Amber', 'Mox Diamond', 'Mox Opal', "Serra's Sanctum"}


def total_mv(combo, mv):
    """Sum of the pieces' mana values, or None if any is unknown."""
    mvs = [mv(n) for n in combo['cards']]
    return None if None in mvs else int(sum(mvs))


def is_fast(combo, mv):
    """FAST: pieces total FAST_MV or less, or it is `quick` (spellbook._quick: a two-card win for little mana, or
    infinite turns). An unknown mana value counts as fast, so it gets looked at."""
    t = total_mv(combo, mv)
    return t is None or t <= FAST_MV or combo['quick']


def mana_value(data):
    """card name -> mana value or None, from Scryfall data ({name: card})."""
    def mv(n):  # Spellbook sometimes names one face of a double-faced card
        c = data.get(n) or next((v for k, v in data.items() if n in k.split(' // ')), None)
        return c.get('cmc', 0) if c else None
    return mv


def flags(classified, estimate=None):
    """{tag: [names]} for every patterns tag. classified: {name: patterns.classify(card)}.
    estimate: spellbook.estimate_bracket's dict (or None). Its `mld` list replaces the patterns', and so does
    its `extra_turns` list unless it is empty: Spellbook doesn't name a lone extra-turn card."""
    out = {t: [] for t in patterns.PATTERNS}
    for name, tags in classified.items():
        for t in tags:
            out[t].append(name)
    if estimate:
        out['mld'] = [n for n in classified if n in estimate['mld']]
        if estimate['extra_turns']:
            out['extra-turn'] = [n for n in classified if n in estimate['extra_turns']]
    return out


def _cards(c):
    return ' + '.join(c['cards'])


def _mld(flags):
    return ['mass land denial: ' + ', '.join(flags['mld'])] if flags['mld'] else []


def _extra_turns(flags):
    cards = flags['extra-turn']
    return [f'{len(cards)} extra-turn cards: ' + ', '.join(cards)] if len(cards) > 1 else []


def official(gcs, flags, combos):
    """(bracket, [reasons]). gcs: Game Changer names; flags: from flags(); combos: dicts with 'cards' and
    'two_card' (spellbook.find_combos' included combos). From Bracket 4 up, every reason the deck is above
    Bracket 3 is listed, highest bracket first."""
    n, fast = len(gcs), [g for g in gcs if g in FAST_MANA]
    found = [(5, why) for why in _mld(flags)]  # (bracket, reason)
    if gcs:
        found.append((5 if n > B4_MAX_GC else 4 if n > B3_MAX_GC else 3, f'{n} Game Changer{"s" * (n > 1)}'))
    if fast:
        found.append((5 if len(fast) > B4_MAX_FAST_MANA else 4, 'fast mana: ' + ', '.join(fast)))
    found += [(4, why) for why in _extra_turns(flags)]
    found += [(4, f'two-card combo: {_cards(c)}') for c in combos if c['two_card']]
    if not found:
        return 2, ['no Game Changers or two-card combos']
    bracket = max(b for b, _ in found)
    return bracket, [why for b, why in sorted(found, key=lambda f: -f[0]) if b >= min(bracket, 4)]


def house(gcs, flags, combos, max_gc):
    """(ok, [reasons]) against RULES.md. combos: dicts with 'cards', 'fast', 'infinite' and 'url'
    (find_combos' included combos, annotated)."""
    out = [f'{len(gcs)} Game Changers (max {max_gc})'] if len(gcs) > max_gc else []
    out += _mld(flags) + _extra_turns(flags)
    out += [f'fast infinite combo: {_cards(c)} ({c["url"]})' for c in combos if c['fast'] and c['infinite']]
    return not out, out


def line(official, spellbook, house):
    """'bracket: Official B4 (4 Game Changers) · Spellbook B4 · House 3.75 ✓'.
    spellbook: estimate_bracket's dict, or a short string such as 'unavailable'."""
    n, why = official
    sb = spellbook
    if isinstance(spellbook, dict):
        sb = f'B{spellbook["bracket"]}' if spellbook['bracket'] else 'no bracket (banned card)'
    return f'bracket: Official B{n} ({"; ".join(why)}) · Spellbook {sb} · House 3.75 {"✓" if house[0] else "✗"}'


THEMES = {'goad': 'goad', 'theft': 'theft', 'donate': 'gift', 'stax': 'stax', 'vote': 'voting', 'coin': 'coin-flip',
          'monarch': 'monarch'}
THEME_MIN = 3  # cards with a tag before it names the deck


def pitch(official, house, flags, salt_summary, share):
    """One plain Rule 0 sentence for the other players, e.g. 'Goad and theft deck, B4 on paper
    (4 Game Changers) but no stax, land denial or two-card combos.' Never names a tool."""
    themes = sorted((t for t in THEMES if len(flags[t]) >= THEME_MIN), key=lambda t: -len(flags[t]))[:2]
    what = (' and '.join(THEMES[t] for t in themes).capitalize() + ' deck' if themes
            else 'Interactive deck' if share >= 0.25 else 'Mostly self-focused deck')
    n, why = official
    two = any(r.startswith('two-card') for r in why)
    present = {'stax': bool(flags['stax']), 'land denial': bool(flags['mld']),
               'extra-turn chains': len(flags['extra-turn']) > 1, 'two-card combos': two}
    absent = [k for k, v in present.items() if not v]
    has = [k for k, v in present.items() if v]
    out = f'{what}, B{n} on paper ({why[0]})'
    if has:
        out += ' with ' + _join(has)
    elif absent:
        out += ' but no ' + _join(absent, 'or')
    if salt_summary['over2']:
        out += f'; the saltiest card is {salt_summary["top"][0][0]}'
    if not house[0]:
        out += '; it bends our house rules'
    return out + '.'


def _join(xs, word='and'):
    return xs[0] if len(xs) == 1 else ', '.join(xs[:-1]) + f' {word} ' + xs[-1]
