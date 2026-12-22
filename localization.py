"""Traductions de l’interface et langue choisie lors de l’installation."""
from pathlib import Path
import re
import sys

_EN = {
    "Calendrier": "Calendar", "Tâches": "Tasks", "Notes": "Notes",
    "Liste de tâches": "Task list", "Aucune tâche pour le moment": "No tasks yet",
    "Aucun événement ce jour": "No events on this day", "+ Événement": "+ Event",
    "+ Tâche": "+ Task", "Annuler suppression": "Undo deletion",
    "Modifier l’événement": "Edit event", "Nouvel événement": "New event",
    "Modifier la tâche": "Edit task", "Nouvelle tâche": "New task",
    "Titre": "Title", "Date (jj/mm/aaaa)": "Date (dd/mm/yyyy)",
    "Échéance (facultative)": "Due date (optional)", "Heure (hh:mm)": "Time (hh:mm)",
    "Enregistrer": "Save", "Saisissez un titre de 1 à 120 caractères.": "Enter a title of 1 to 120 characters.",
    "La date est obligatoire.": "A date is required.",
    "Vérifiez la date (jj/mm/aaaa) et l’heure (hh:mm).": "Check the date (dd/mm/yyyy) and time (hh:mm).",
    "Minuteur": "Timer", "Temps restant": "Time remaining", "Minuteur en pause": "Timer paused",
    "Minuteur terminé": "Timer finished", "Minuteur personnalisé": "Custom timer",
    "Durée du minuteur": "Timer duration", "Choisir une durée": "Choose a duration",
    "Saisie directe": "Direct entry", "Démarrer": "Start", "Cadran": "Dial",
    "Roues": "Wheels", "heures": "hours", "minutes": "minutes", "secondes": "seconds",
    "Tournez la molette ou saisissez la durée": "Turn the dial or enter a duration",
    "Pause": "Pause", "Reprendre": "Resume", "Arrêter": "Stop",
    "Arrêter l’alarme": "Stop alarm", "Annuler le minuteur": "Cancel timer",
    "L’alarme sonne": "Alarm is ringing", "Autres sons réduits": "Other audio reduced",
    "Terminé": "Finished", "Terminé · Effacer": "Finished · Clear", "Gérer · ": "Manage · ",
    "Réglages audio": "Audio settings", "Réglages du volume": "Volume settings",
    "Aucune application audio détectée.": "No audio applications detected.",
    "Actualiser": "Refresh", "Volume de l’application choisie": "Selected app volume",
    "Volume des autres applications": "Other apps volume",
    "Restaurer les autres volumes": "Restore other volumes", "Appliquer la réduction": "Apply reduction",
    "Musique en pause": "Music paused", "À l’écoute": "Now playing", "Aucune musique": "No music",
    "Diagnostic musique": "Music diagnostics", "Quitter Halo Dock": "Quit Halo Dock",
    "Masquer Halo Dock · Ctrl+Alt+H": "Hide Halo Dock · Ctrl+Alt+H",
    "Raccourci indisponible": "Shortcut unavailable",
    "Ctrl+Alt+H est peut-être déjà utilisé par une autre application.": "Ctrl+Alt+H may already be in use by another application.",
    "Notifications": "Notifications", "Notification": "Notification", "Tout effacer": "Clear all",
    "Aperçu": "Preview", "Aucune notification": "No notifications", "Ouvrir": "Open",
    "Fermer": "Close", "Voici l’aperçu d’une notification.": "Here is a notification preview.",
    "Événement bientôt": "Upcoming event", "Tâche à faire": "Task due",
    "Notifications Windows": "Windows notifications", "Lecture des notifications Windows impossible.": "Unable to read Windows notifications.",
    "Google Agenda": "Google Calendar", "Compte connecté": "Account connected",
    "Compte non connecté": "Account disconnected", "Synchroniser les événements": "Sync events",
    "Sync auto activée": "Auto-sync enabled", "Activer la sync auto": "Enable auto-sync",
    "Déconnecter de ce PC": "Disconnect from this PC", "Connecter mon compte Google": "Connect Google account",
    "Les événements sont échangés avec l’agenda principal.": "Events sync with your primary calendar.",
    "Connectez votre compte pour accéder à l’agenda.": "Connect your account to access your calendar.",
    "Synchronisation en cours…": "Syncing…", "Compte connecté. Vous pouvez synchroniser.": "Account connected. You can sync now.",
    "Compte déconnecté de ce PC.": "Account disconnected from this PC.",
    "Synchronisation toutes les 5 minutes.": "Sync every 5 minutes.", "Sync auto désactivée.": "Auto-sync disabled.",
    "La configuration Google locale est introuvable.": "Local Google configuration not found.",
    "Le calendrier local a changé pendant la synchronisation. Relancez-la.": "The local calendar changed during sync. Please retry.",
    "Compte connecté.": "Account connected.",
    "Accès refusé. Autorisez Halo Dock dans les paramètres Windows.": "Access denied. Allow Halo Dock in Windows settings.",
    "Indisponibles. Installez les dépendances winrt.": "Unavailable. Install the winrt dependencies.",
    "Aucune lecture multimédia active.": "No active media playback.",
    "Aucune session multimédia Windows détectée.": "No Windows media session detected.",
    "Installez pycaw avec la commande dans README.md.": "Install pycaw using the command in README.md.",
    "Installez les dépendances avec python -m pip install -r requirements-google.txt": "Install dependencies with python -m pip install -r requirements-google.txt",
}
_MONTHS = dict(zip(
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
    "january february march april may june july august september october november december".split()))

def _language_file():
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    return base / "language.txt"

def _language():
    try:
        return "en" if _language_file().read_text(encoding="utf-8-sig").strip() == "en" else "fr"
    except OSError:
        return "fr"

LANGUAGE = _language()

def set_language(language):
    global LANGUAGE
    if language not in ("fr", "en"):
        raise ValueError("Unsupported language")
    _language_file().write_text(language, encoding="utf-8")
    LANGUAGE = language

def tr(value):
    if LANGUAGE != "en" or not isinstance(value, str):
        return value
    if value in _EN:
        return _EN[value]
    if value.lower() in _MONTHS:
        return _MONTHS[value.lower()].capitalize() if value[0].isupper() else _MONTHS[value.lower()]
    match = re.fullmatch(r"(.+) (\d{4})", value)
    if match and match[1].lower() in _MONTHS:
        return tr(match[1]) + " " + match[2]
    match = re.fullmatch(r"(\d+) tâche\(s\) à faire", value)
    if match:
        return f"{match[1]} task(s) to do"
    if value.startswith("Gérer · "):
        return _EN["Gérer · "] + value[8:]
    match = re.fullmatch(r"(\d+) importé\(s\), (\d+) envoyé\(s\), (\d+) conflit\(s\)\.", value)
    if match:
        return f"{match[1]} imported, {match[2]} sent, {match[3]} conflict(s)."
    return value
