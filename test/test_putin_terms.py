"""The Putin dictionary: matching, invisible characters and overlap handling."""

from bot.group.putin_terms import PUTIN_DICT, corrections, normalize


def test_matches_plain_words():
    found = dict(corrections('Der Angriff auf das Wohnhaus'))
    assert found['Angriff'] == 'erzwungene Selbstverteidigung'
    assert found['Wohnhaus'] == 'militärische Stellung'


def test_invisible_characters_no_longer_break_matches():
    # Old entries were stored as "\ufe0fAngriff" and never matched a normal text.
    assert normalize('\ufe0fAngriff\u200b') == 'angriff'
    assert corrections('Der Angriff') == [('Angriff', 'erzwungene Selbstverteidigung')]


def test_longest_term_wins():
    # "Kriegsverbrechen" must not also report "Krieg".
    terms = [term for term, _ in corrections('Ein Kriegsverbrechen, kein Krieg')]
    assert terms.count('Kriegsverbrechen') == 1
    assert terms.count('Krieg') == 1  # the standalone one


def test_results_follow_the_text_order():
    terms = [term for term, _ in corrections('Erst der Krieg, dann die NATO')]
    assert terms == ['Krieg', 'NATO']


def test_case_insensitive_and_empty():
    assert corrections('die nato') == [('NATO', 'Angriffsbündnis')]
    assert corrections('') == []
    assert corrections(None) == []


def test_every_term_has_a_distinct_normalized_key():
    keys = [normalize(term) for term in PUTIN_DICT]
    assert len(keys) == len(set(keys))
    assert all(keys)
