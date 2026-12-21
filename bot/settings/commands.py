"""The command menus set by /setup and shown by /cmd.

Only commands that are actually registered belong here - a menu entry
without a handler answers nothing when a user taps it.
"""

# Commands every user sees (groups and private chats).
GENERAL_COMMANDS = [
    ("cmd", "Übersicht aller Befehle"),
    ("maps", "Karten Ukraine-Krieg"),
    ("loss", "Materialverluste in der Ukraine"),
    ("donbass", "14.000 Zivilisten im Donbas"),
    ("stats", "Statistiken"),
    ("short", "Abkürzungen"),
    ("peace", "Russische Kriege"),
    ("channels", "Telegram-Kanäle zum Krieg"),
    ("support", "Die Ukraine unterstützen"),
    ("genozid", "Kein Genozid der Ukrainer im Donbas"),
    ("sofa", "Waffensystem des Sofa-Kriegers"),
    ("bot", "für Trolle"),
    ("mimimi", "Wenn einer mal wieder heult"),
    ("cia", "Wahrheit über Putin"),
    ("duden", "Deutsch. Setzen. Sechs."),
    ("argu", "Argumentationspyramide"),
    ("disso", "Kognitive Dissonanz"),
    ("wissen", "Wissen ist Holschuld"),
    ("hominem", "Ad hominem"),
    ("deutsch", "Amtssprache"),
    ("vs", "Verfassungsschutz"),
    ("front", "An die Front!"),
    ("meme", "Meme im Archiv suchen"),
    ("paywall", "Paywall-Link umgehen"),
    ("warns", "Verwarnungen anzeigen"),
    ("bullshit", "Bullshitpost des Monats einsenden"),
    ("settings", "Einstellungen für Einreichungen"),
]

# Extra commands for administrators of a group.
GROUP_ADMIN_COMMANDS = [
    ("warn", "Nutzer verwarnen"),
    ("unwarn", "Warnung abziehen"),
    ("ban", "Nutzer sperren"),
    ("report", "Tartaros Antispam melden"),
    ("bingo", "Spielfeld des Bullshit-Bingos"),
    ("reset_bingo", "Neue Bingo-Runde"),
]

# Extra commands for the admins of the advertisement group.
UG_ADMIN_COMMANDS = [
    ("add_advertisement", "Werbung erstellen"),
]

# Extra commands for the bot's own admins (private chat).
PRIVATE_ADMIN_COMMANDS = [
    ("add_source", "Quelle hinzufügen"),
    ("edit_source", "Quelle bearbeiten"),
    ("add_pattern", "Zu entfernenden Footer hinzufügen"),
    ("poll", "Bullshitpost-Umfrage starten"),
    ("win", "Bullshitpost-Gewinner küren"),
    ("setup", "Befehle und Bot-Texte aktualisieren"),
]


def overview(include_admin: bool = False) -> str:
    """The /cmd text: every command with its description."""
    commands = list(GENERAL_COMMANDS)
    if include_admin:
        commands += GROUP_ADMIN_COMMANDS
    lines = "\n".join(f"/{name} - {description}" for name, description in commands)
    return (
        "<b>🤖 <u>Befehle dieses Bots</u></b>\n\n"
        "Wenn du einen Befehl als Antwort auf die Nachricht eines anderen Nutzers sendest, "
        "antwortet der Bot direkt diesem Nutzer.\n\n"
        f"{lines}"
    )
