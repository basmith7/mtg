"""Commander Spellbook: combos a decklist contains (public API, no auth)."""
from . import http

API = 'https://backend.commanderspellbook.com'
BRACKET_TAGS = {'C': 'Core', 'E': 'Exhibition', 'O': 'Oddball', 'P': 'Powerful', 'S': 'Spicy', 'R': 'Ruthless',
                'B': 'Banned'}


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
        'bracket': BRACKET_TAGS.get(v['bracketTag'], v['bracketTag']),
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
    Returns {'included': [...], 'almost': [...]} of combo dicts (id, cards, missing, results, bracket,
    prerequisites, templates, description, url). `almost` is missing exactly one card, in colour identity."""
    names = set(commanders) | set(cards)
    r = http.request('POST', f'{API}/find-my-combos', _body(commanders, cards))['results']
    return {'included': [_combo(v, names) for v in r['included']],
            'almost': [_combo(v, names) for v in r['almostIncluded']]}


def _two_card(c):
    """Spellbook's `definitelyTwoCard` leaves out pairs that need anything else on the table (Dualcaster Mage +
    Twinflame wants a creature) and calls those `arguablyTwoCard`, along with three-card combos that include the
    commander. Count the arguable ones that list two cards and nothing more. `relevant` drops loops that need a
    payoff to win."""
    v = c['combo']
    pair = len({u['card']['name'] for u in v['uses']}) <= 2 and not v['requires']
    return c['definitelyTwoCard'] or (c['arguablyTwoCard'] and c['relevant'] and pair)


def estimate_bracket(commanders, cards):
    """Spellbook's bracket estimate (same arguments as find_combos), or None if the call fails.
    {'tag': 'P', 'name': 'Powerful', 'cards': [{'name', 'game_changer', 'mass_land_denial', 'extra_turn',
    'banned'}], 'combos': [{'id', 'cards', 'bracket', 'two_card', 'speed', 'lock', 'tag'}]}.
    `cards` holds only the cards Spellbook flags; `two_card` is from _two_card; a combo's `tag`
    is its own bracket tag and `bracket` that tag's name (as in find_combos)."""
    try:
        r = http.request('POST', f'{API}/estimate-bracket', _body(commanders, cards))
        return {
            'tag': r['bracketTag'],
            'name': BRACKET_TAGS.get(r['bracketTag'], r['bracketTag']),
            'cards': [{'name': c['card']['name'], 'game_changer': c['gameChanger'],
                       'mass_land_denial': c['massLandDenial'], 'extra_turn': c['extraTurn'], 'banned': c['banned']}
                      for c in r['cards']],
            'combos': [{'id': c['combo']['id'],
                        'cards': [u['card']['name'] for u in c['combo']['uses'] for _ in range(u['quantity'])],
                        'bracket': BRACKET_TAGS.get(c['combo']['bracketTag'], c['combo']['bracketTag']),
                        'two_card': _two_card(c), 'speed': c['speed'], 'lock': c['lock'],
                        'tag': c['combo']['bracketTag']}
                       for c in r['combos']],
        }
    except (OSError, KeyError, TypeError):  # network down, an HTTP error, or an unexpected response
        return None
