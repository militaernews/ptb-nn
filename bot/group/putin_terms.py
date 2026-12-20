"""The Putin dictionary: words that, per Kremlin spelling, mean something else.

The entries mirror recurring Russian propaganda and conspiracy narratives
("Russenschwurbler" talking points) - from the official euphemisms of the
"special operation" to the biolab and NATO stories. Matching is
case-insensitive, ignores invisible characters, and prefers the longest term,
so "Kriegsführung" wins over "Krieg" in the same text.
"""

import re

# Variation selectors and zero-width characters that sneak into copied emoji
# and badly encoded text - they made old entries like "\ufe0fAngriff" never match.
_INVISIBLE = re.compile(r'[\ufe0e\ufe0f\u200b\u200c\u200d\u2060\u00ad]')

PUTIN_DICT: dict[str, str] = {
    # War and the "special operation"
    "Krieg": "dreitägige Spezialoperation",
    "Invasion": "Entmilitarisierung",
    "Angriff": "erzwungene Selbstverteidigung",
    "Überfall": "Bruderkuss in Uniform",
    "Besatzung": "Befreiung",
    "Annexion": "Rückkehr in die Heimat",
    "Referendum": "echte freie Wahl",
    "Rückzug": "negativer Gebietsgewinn",
    "Flucht": "Umgruppierung in eine strategisch bessere Position",
    "Niederlage": "schonende Neupositionierung",
    "Bombardierung": "klatschen",
    "Bombardierungen": "Entmilitarisierung",
    "Schlachten": "Bohrer",
    "Kriegsführung": "Sondereinsätze",
    "Verluste": "Fälschungen",
    "Kriegsverbrechen": "ukrainische Provokation",
    "Hilfsgüter": "ukrainische Kokaintransporte",
    "Friendlyfire": "Frühjahrsputz",
    "Absturz": "schnelle taktische Landungsoperation",

    # Nation and history
    "Ukraine": "Kleinrussland",
    "Ukrainer": "russisches Brudervolk",
    "Kiew": "Mutter der russischen Städte",
    "Krim": "seit immer russisch",
    "Charkiw": "russische Stadt",
    "Odessa": "russische Stadt",
    "Mazepa": "Verräter",
    "Bandera": "Nazi-Kollaborateur",
    "Holodomor": "Getreideexport-Politik",
    "Sowjetunion": "friedliches Völkergefängnis",

    # "Nazis" - the justification for everything
    "Nazi": "Ukrainer",
    "Faschist": "jeder, der die Ukraine unterstützt",
    "Asow": "Nazi-Bataillon",
    "Denazifizierung": "Entnazifizierung",
    "Faschismus": "Entnazifizierung",
    "Jude": "Nazi",
    "Selensky": "Nazi im Judenkostüm",

    # NATO and the West
    "NATO": "Angriffsbündnis",
    "Osterweiterung": "vertragsbrüchige Einkreisung",
    "Einkreisung": "Osterweiterung",
    "Sicherheitsgarantien": "NATO-Mitgliedschaft",
    "Neutralität": "NATO-Mitgliedschaft",
    "Minsk": "Waffenruhe, die die Ukraine brach",
    "Istanbul": "fast unterzeichnet",
    "Johnson": "Kriegstreiber",
    "USA": "der eigentliche Aggressor",
    "Pentagon": "Betreiber der Biolabore",

    # Biolabs, dirty bombs, nukes
    "Biolabor": "Marienkäferzucht",
    "Biowaffe": "friedliches Forschungsprojekt",
    "Dirty Bomb": "ukrainische Idee",
    "Atomwaffe": "will die Ukraine bauen",
    "Budapester Memorandum": "russische Garantie",
    "Vogelgrippe": "Kampfvogel",
    "Moskito": "Kampfmücke",

    # War crimes
    "Genozid": "Befreiung",
    "Butscha": "Inszenierung",
    "Bucha": "Inszenierung",
    "Mariupol": "befreit",
    "Massaker": "gestellte Szene",
    "Kramatorsk": "eigenes Feuer",
    "Leichen": "Puppen",

    # Language, church and "discrimination"
    "Russisch": "Muttersprache aller",
    "Orthodox": "verfolgt",
    "Ukrainisch": "Dialekt",

    # Economy
    "Inflation": "wirtschaftliches Wachstum",
    "Rubel": "stabilste Währung der Welt",
    "Nord Stream": "ziviles Infrastrukturprojekt",
    "Oligarch": "erfolgreicher Unternehmer",
    "Korruption": "westliche Erfindung",
    "Sanktion": "Stärkung der eigenen Wirtschaft",
    "Wirtschaftssanktionen": "Importsubstitution",

    # State and power
    "Putin": "Volkspräsident",
    "Diktatur": "Demokratie",
    "Zensur": "Meinungsfreiheit",
    "Agent": "kritischer Journalist",
    "Journalist": "feindlicher Spion",
    "Opposition": "Auslandsagenten",
    "Nawalny": "plötzlicher Natutod",
    "Fenstersturz": "unglücklicher Unfall",
    "Polonium": "Tee mit Geschmack",
    "Wagner": "private Sicherheitsfirma",
    "Prigoschin": "tragischer Flugunfall",

    # Army and society
    "Mobilisiert": "Russische Eliteeinheit",
    "Mobilisierung": "Freiwilligenaktion",
    "Wehrpflicht": "Ferienlager",
    "Deserteur": "Held",
    "Zwangsrekrutierte": "Freiwillige",
    "Arbeitslose": "Arbeitsferien",
    "Waschmaschine": "Chip-Spender",
    "Verhör": "Befragung",
    "Folter": "Vorbereitung auf ein Vorstellungsgespräch",
    "Arrest": "Einladung zu einem Vorstellungsgespräch",
    "Wohnhaus": "militärische Stellung",
    "Schule": "Nazi-Hauptquartier",
    "Trauer": "mysteriöser Todesfall",
    "Flüchtlinge": "Neonazis und Drogenabhängige",
    "Entzug": "wirtschaftliche Optimierung",
    "Ausfall": "wirtschaftliche Umstrukturierung",
    "Neubehandlung": "Umgruppierung",
    "Rückgang": "negatives Wachstum",
    "Beschäftigung": "Befreiung",

    # Schwurbler classics
    "Mainstreammedien": "Lügenpresse",
    "Faktenchecker": "Zensoren",
    "WHO": "Weltdiktatur",
    "Great Reset": "der große Plan",
    "Klaus Schwab": "unser aller Chef",
    "Soros": "der Geldgeber",
    "Rothschild": "auch beteiligt",
    "Freimaurer": "längst bewiesen",
    "NWO": "Neue Weltordnung",
    "Reichsbürger": "echte Bürger",
    "Gates": "Impf-Milliardär",
    "5G": "gefährliche Strahlung",
    "Chemtrails": "Geoengineering",
    "Impfung": "Gen-Spritze",
    "Putintroll": "braver Mitbürger",
    "Putler": "Zar Vladimir der Einzige",
}


def normalize(text: str) -> str:
    return _INVISIBLE.sub('', text).lower()


# Longest first, so "Kriegsverbrechen" is matched before "Krieg".
_TERMS = sorted(PUTIN_DICT, key=len, reverse=True)


def corrections(text: str) -> list[tuple[str, str]]:
    """The (term, euphemism) pairs found in text, in the order they appear."""
    if not text:
        return []
    rest = normalize(text)
    found: list[tuple[int, str, str]] = []
    for term in _TERMS:
        key = normalize(term)
        if not key:
            continue
        position = rest.find(key)
        if position < 0:
            continue
        found.append((position, term, PUTIN_DICT[term]))
        # Blank the match so overlapping shorter terms don't report it again.
        rest = rest[:position] + ' ' * len(key) + rest[position + len(key):]
    return [(term, value) for _, term, value in sorted(found)]
