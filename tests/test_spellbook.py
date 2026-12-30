import copy
import json
import os
import unittest
import urllib.error
from unittest import mock

from mtg import spellbook

FIXTURES = os.path.join(os.path.dirname(__file__), 'fixtures')


def load(name):
    with open(os.path.join(FIXTURES, name)) as f:
        return json.load(f)


COMBOS = load('spellbook_combos.json')  # a real reply, trimmed to the fields the client reads
CARDS = [u['card']['name'] for v in COMBOS['results']['included'] for u in v['uses']]


def find(reply=COMBOS):
    with mock.patch.object(spellbook.http, 'request', return_value=reply):
        found = spellbook.find_combos([], CARDS)
    return {frozenset(c['cards']): c for c in found['included']}


ORACLE = frozenset(["Thassa's Oracle", 'Demonic Consultation'])
DUALCASTER = frozenset(['Dualcaster Mage', 'Twinflame'])
REVEILLARK = frozenset(['Karmic Guide', 'Reveillark', 'Viscera Seer'])
HULLBREAKER = frozenset(['Hullbreaker Horror', 'Sol Ring'])
TURNS = frozenset(['Time Sieve', 'Thopter Assembly'])


class FindCombosTest(unittest.TestCase):
    def test_two_card_means_two_cards_and_nothing_more(self):
        found = find()
        for cards, expected in ((ORACLE, True), (DUALCASTER, True), (TURNS, True),
                                (REVEILLARK, False), (HULLBREAKER, False)):  # Hullbreaker also needs a cheap permanent
            with self.subTest(cards=sorted(cards)):
                self.assertEqual(found[cards]['two_card'], expected)

    def test_a_pair_that_only_helps_other_cards_counts_only_without_prerequisites(self):
        def two_card(prerequisites):
            reply = copy.deepcopy(COMBOS)
            v = next(v for v in reply['results']['included'] if {u['card']['name'] for u in v['uses']} == ORACLE)
            v['notablePrerequisites'] = prerequisites
            for p in v['produces']:
                p['feature']['status'] = 'C'
            return find(reply)[ORACLE]['two_card']
        self.assertTrue(two_card(''))
        self.assertFalse(two_card('You control another creature.'))

    def test_quick_is_a_cheap_clean_two_card_win_or_infinite_turns(self):
        found = find()
        for cards, expected in ((ORACLE, True), (TURNS, True), (DUALCASTER, False), (REVEILLARK, False)):
            with self.subTest(cards=sorted(cards)):
                self.assertEqual(found[cards]['quick'], expected)

    def test_quick_stops_above_four_mana(self):
        for mana, expected in ((4, True), (5, False)):
            reply = copy.deepcopy(COMBOS)
            for v in reply['results']['included']:
                v['manaValueNeeded'] = mana
            with self.subTest(mana=mana):
                self.assertEqual(find(reply)[ORACLE]['quick'], expected)

    def test_quick_counts_every_piece_but_cards_in_the_library(self):
        reply = copy.deepcopy(COMBOS)
        for v in reply['results']['included']:
            v['produces'][0]['feature']['status'] = 'S'  # as if the three-card loop won on its own
        self.assertFalse(find(reply)[REVEILLARK]['quick'])
        for v in reply['results']['included']:
            v['uses'][0]['zoneLocations'] = ['L']
        self.assertTrue(find(reply)[REVEILLARK]['quick'])

    def test_bracket_is_a_number(self):
        self.assertEqual((find()[ORACLE]['bracket'], find()[DUALCASTER]['bracket']), (4, 1))


class EstimateBracketTest(unittest.TestCase):
    def estimate(self, **kw):
        with mock.patch.object(spellbook.http, 'request', **kw) as req:
            return spellbook.estimate_bracket(['Tymna the Weaver'], ['Armageddon']), req

    def test_parses_a_real_reply(self):
        est, req = self.estimate(return_value=load('spellbook_estimate.json'))
        self.assertTrue(req.call_args.args[1].endswith('/estimate-bracket'))
        self.assertEqual(est, {'bracket': 5, 'mld': ['Armageddon'],
                               'extra_turns': ['Time Warp', 'Temporal Manipulation', 'Time Sieve']})

    def test_nothing_to_report_and_no_allowed_bracket(self):
        est, _ = self.estimate(return_value={'bracket': None, 'verdicts': [], 'reasons': []})
        self.assertEqual(est, {'bracket': None, 'mld': [], 'extra_turns': []})

    def test_http_error_gives_none(self):
        self.assertIsNone(self.estimate(side_effect=urllib.error.HTTPError('u', 500, 'boom', {}, None))[0])


if __name__ == '__main__':
    unittest.main()
