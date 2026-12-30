"""Commander Spellbook: combos a decklist contains (public API, no auth)."""
from . import http

API = 'https://backend.commanderspellbook.com'
FAST_MANA_NEEDED = 4  # a two-card win for this much mana or less counts as quick


def _wins(v):
    """Whether any result wins or pays off by itself (feature status S), without another card to use it."""
    return any(p['feature']['status'] == 'S' for p in v['produces'])


def _two_card(v):
    """Two cards and nothing more. A pair with notable prerequisites (Dualcaster Mage + Twinflame) counts
    when it wins without another payoff; one without them also counts for a contextual result (status C)."""
    pair = len({u['card']['name'] for u in v['uses']}) <= 2 and not v['requires']
    contextual = any(p['feature']['status'] == 'C' for p in v['produces'])
    return pair and (_wins(v) or (contextual and not v['notablePrerequisites']))


def _quick(v):
    """What Spellbook called Ruthless until 2026-12-22, for a combo: a win from at most two pieces (cards
    in the library aside), with no notable prerequisites and FAST_MANA_NEEDED mana or less; or infinite turns."""
    if any(p['feature']['name'] == 'Infinite turns' for p in v['produces']):
        return True
    pieces = sum(u['quantity'] for u in v['uses'] if 'L' not in u['zoneLocations'])
    pieces += sum(r['quantity'] for r in v['requires'])
    return (_wins(v) and pieces <= 2 and not v['notablePrerequisites']
            and v['manaValueNeeded'] <= FAST_MANA_NEEDED)


def _combo(v, deck_names):
    """Flatten an API variant. `missing` = pieces not in the deck (empty for included combos)."""
    cards = [u['card']['name'] for u in v['uses'] for _ in range(u['quantity'])]
    feats = [p['feature'] for p in v['produces']]
    main = [f['name'] for f in feats if f['status'] != 'H'] or [f['name'] for f in feats]
    return {
        'id': v['id'],
        'cards': cards,
        'missing': [c for c in dict.fromkeys(cards) if c not in deck_names],
        'results': main,
        'bracket': v['bracket'],
        'two_card': _two_card(v),
        'quick': _quick(v),
        'prerequisites': ' '.join(filter(None, [v['easyPrerequisites'], v['notablePrerequisites']])),
        'templates': [r['template']['name'] for r in v['requires']],
        'description': v['description'],
        'url': f'https://commanderspellbook.com/combo/{v["id"]}/',
    }


def _body(commanders, cards):
    return {'commanders': [{'card': c} for c in commanders],
            'main': [{'card': c} for c in cards if c not in commanders]}


def find_combos(commanders, cards):
    """commanders, cards: lists of card names (cards = the 99, or any list; commanders may repeat there).
    Returns {'included': [...], 'almost': [...]} of combo dicts (id, cards, missing, results,
    bracket (1..5 or None), two_card, quick, prerequisites, templates, description, url).
    `almost` is missing exactly one card, in colour identity."""
    names = set(commanders) | set(cards)
    r = http.request('POST', f'{API}/find-my-combos', _body(commanders, cards))['results']
    return {'included': [_combo(v, names) for v in r['included']],
            'almost': [_combo(v, names) for v in r['almostIncluded']]}


def estimate_bracket(commanders, cards):
    """Spellbook's bracket estimate (same arguments as find_combos), or None if the call fails.
    {'bracket': 1..5, or None when a banned card rules out every bracket, 'mld': [names], 'extra_turns': [names]}.
    `mld` is every mass-land-denial card in the list. `extra_turns` is empty below two such cards, because
    Spellbook only reports them once they break a rule."""
    try:
        r = http.request('POST', f'{API}/estimate-bracket', _body(commanders, cards))
        reasons = {x['rule']: x['cards'] for x in r['reasons']}
        return {'bracket': r['bracket'], 'mld': reasons.get('mass_land_denial', []),
                'extra_turns': reasons.get('extra_turn_cards', [])}
    except (OSError, KeyError, TypeError):  # network down, an HTTP error, or an unexpected response
        return None
