import unittest

from mtg import brackets

MV = {'Thassa\'s Oracle': 2, 'Demonic Consultation': 1, 'Big A': 4, 'Big B': 3}.get
NONE = {'mld': [], 'extra-turn': []}


def combo(cards, bracket='Powerful'):
    return {'cards': cards, 'bracket': bracket}


def gcs(n):
    return [f'GC {i}' for i in range(n)]


def two_card(fast):
    return {'cards': ['A', 'B'], 'two_card': True, 'fast': fast}


class FastTest(unittest.TestCase):
    def test_cheap_pieces_are_fast(self):
        self.assertTrue(brackets.is_fast(combo(["Thassa's Oracle", 'Demonic Consultation']), MV))

    def test_seven_mana_powerful_combo_is_not_fast(self):
        self.assertFalse(brackets.is_fast(combo(['Big A', 'Big B']), MV))

    def test_ruthless_is_fast_whatever_it_costs(self):
        self.assertTrue(brackets.is_fast(combo(['Big A', 'Big B'], 'Ruthless'), MV))

    def test_unknown_mana_value_counts_as_fast(self):
        self.assertTrue(brackets.is_fast(combo(['Big A', 'Mystery Card']), MV))
        self.assertIsNone(brackets.total_mv(combo(['Big A', 'Mystery Card']), MV))


class OfficialTest(unittest.TestCase):
    def test_game_changer_caps(self):
        for n, bracket in ((0, 2), (1, 3), (3, 3), (4, 4), (6, 4), (7, 5)):
            with self.subTest(game_changers=n):
                self.assertEqual(brackets.official(gcs(n), NONE, [])[0], bracket)

    def test_fast_mana_game_changers_start_at_bracket_4_and_cap_at_three(self):
        fast = ['Ancient Tomb', 'Mox Amber', 'Chrome Mox', 'Mana Vault']
        self.assertEqual(brackets.official(fast[:1], NONE, []), (4, ['fast mana: Ancient Tomb']))
        self.assertEqual(brackets.official(fast[:3], NONE, [])[0], 4)
        self.assertEqual(brackets.official(fast, NONE, [])[0], 5)

    def test_mass_land_denial_is_bracket_5(self):
        self.assertEqual(brackets.official([], {**NONE, 'mld': ['Blood Moon']}, []),
                         (5, ['mass land denial: Blood Moon']))

    def test_a_two_card_combo_is_bracket_4_however_late(self):
        for fast in (True, False):
            self.assertEqual(brackets.official([], NONE, [two_card(fast)]), (4, ['two-card combo: A + B']))
        self.assertEqual(brackets.official([], NONE, [{**two_card(True), 'two_card': False}])[0], 2)

    def test_a_longer_combo_counted_as_two_card_says_how_many_cards(self):
        combo = {'cards': ['Commander', 'A', 'B'], 'two_card': True}
        self.assertEqual(brackets.official([], NONE, [combo])[1],
                         ['two-card combo (3 cards with the commander or tutor): Commander + A + B'])

    def test_one_extra_turn_card_is_fine_two_are_bracket_4(self):
        self.assertEqual(brackets.official([], {**NONE, 'extra-turn': ['Time Warp']}, [])[0], 2)
        self.assertEqual(brackets.official([], {**NONE, 'extra-turn': ['Time Warp', 'Time Stretch']}, [])[0], 4)


class HouseTest(unittest.TestCase):
    def test_four_game_changers_pass_at_max_4(self):
        self.assertEqual(brackets.house(gcs(4), NONE, [], 4), (True, []))
        self.assertFalse(brackets.house(gcs(5), NONE, [], 4)[0])

    def test_mass_land_denial_fails(self):
        self.assertFalse(brackets.house([], {**NONE, 'mld': ['Armageddon']}, [], 4)[0])

    def test_two_extra_turn_cards_fail(self):
        self.assertFalse(brackets.house([], {**NONE, 'extra-turn': ['Time Warp', 'Temporal Mastery']}, [], 4)[0])

    def test_fast_infinite_combo_fails_but_fast_finite_does_not(self):
        c = {'cards': ['A', 'B'], 'fast': True, 'infinite': True, 'url': 'u'}
        self.assertFalse(brackets.house([], NONE, [c], 4)[0])
        self.assertTrue(brackets.house([], NONE, [{**c, 'infinite': False}], 4)[0])


class FlagsTest(unittest.TestCase):
    def test_spellbook_flags_win_over_patterns(self):
        classified = {'Armageddon': frozenset({'mld'}), 'Winter Orb': frozenset({'stax'}),
                      'Time Warp': frozenset({'extra-turn'})}
        sb = [{'name': 'Armageddon', 'mass_land_denial': False, 'extra_turn': False},
              {'name': 'Winter Orb', 'mass_land_denial': True, 'extra_turn': False}]
        fl = brackets.flags(classified, sb)
        self.assertEqual((fl['mld'], fl['extra-turn'], fl['stax']), (['Winter Orb'], ['Time Warp'], ['Winter Orb']))


def table(**tags):
    fl = {t: [] for t in brackets.patterns.PATTERNS}
    fl.update({t: [f'{t} {i}' for i in range(n)] for t, n in tags.items()})
    return fl


NO_SALT = {'avg': 0.5, 'top': [], 'over2': []}


class PitchTest(unittest.TestCase):
    def test_names_the_main_themes_and_what_is_absent(self):
        p = brackets.pitch((4, ['4 Game Changers']), (True, []), table(goad=6, theft=3), NO_SALT, 0.41)
        self.assertEqual(p, 'Goad and theft deck, B4 on paper (4 Game Changers) '
                            'but no stax, land wipes, extra-turn chains or two-card combos.')

    def test_says_what_is_present_and_the_saltiest_card(self):
        salt = {'avg': 1.0, 'top': [('Armageddon', 2.6)], 'over2': ['Armageddon']}
        p = brackets.pitch((4, ['mass land denial: mld 0']), (False, ['x']), table(mld=1), salt, 0.1)
        self.assertIn('with land wipes', p)
        self.assertIn('Armageddon', p)

    def test_says_when_the_deck_has_a_two_card_combo(self):
        official = brackets.official(gcs(4), NONE, [two_card(False)])
        self.assertIn('with two-card combos', brackets.pitch(official, (True, []), table(), NO_SALT, 0.1))

    def test_never_names_a_tool(self):
        official = brackets.official([], NONE, [{'cards': ['Commander', 'A', 'B'], 'two_card': True}])
        p = brackets.pitch(official, (True, []), table(), NO_SALT, 0.1)
        for word in ('Spellbook', 'EDHREC', 'Scryfall', 'script', 'check', '.py', 'Archidekt'):
            self.assertNotIn(word, p)


class LineTest(unittest.TestCase):
    def test_line_shows_all_three_labels(self):
        sb = {'tag': 'R', 'name': 'Ruthless'}
        self.assertEqual(brackets.line((4, ['4 Game Changers']), sb, (True, [])),
                         'bracket: Official B4 (4 Game Changers) · Spellbook R (Ruthless) · House 3.75 ✓')
        self.assertIn('Spellbook unavailable', brackets.line((2, ['x']), 'unavailable', (False, ['y'])))


if __name__ == '__main__':
    unittest.main()
