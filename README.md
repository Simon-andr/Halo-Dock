# Halo Dock

Une Dynamic Island pour Windows. Halo Dock affiche une capsule noire en haut de l’écran pour contrôler la musique, gérer un minuteur et retrouver son organisation.

[Français](#français) · [English](#english) · [Releases](https://github.com/Simon-andr/Halo-Dock/releases)

## Français

### Fonctionnalités

- 🎵 Lecture multimédia, titre, artiste et volume par application.
- ⏱️ Minuteurs personnalisés, pause, reprise et alarme.
- 📅 Calendrier avec synchronisation Google Agenda.
- ✅ Liste de tâches et notes locales.
- 🔔 Affichage des notifications Windows lorsque l’accès est disponible et autorisé.
- ⌨️ **Ctrl + Alt + H** masque ou réaffiche la capsule.
- 🌍 Interface en français et en anglais.

### Installation

1. Téléchargez l’installateur depuis les [releases GitHub](https://github.com/Simon-andr/Halo-Dock/releases).
2. Lancez-le, choisissez votre langue et acceptez la licence MIT si vous êtes d’accord.
3. Choisissez éventuellement un raccourci sur le bureau et le démarrage avec Windows.

Quittez Halo Dock avant de le mettre à jour. Pour changer la langue après installation, faites un clic droit sur la capsule, puis choisissez **Langue / Language**.

### Utilisation

Survolez la capsule pour ouvrir les commandes. Cliquez sur le titre multimédia pour régler les volumes. Cliquez sur le cercle du minuteur pour le mettre en pause, le reprendre ou l’arrêter.

Dans **Calendrier → Google**, connectez votre compte et lancez la synchronisation. La synchronisation automatique peut être activée toutes les cinq minutes. Un agenda connecté est également synchronisé au démarrage.

Les tâches et les notes restent locales. Les données d’organisation sont stockées dans `%LOCALAPPDATA%\HaloDock`.

### Compiler depuis les sources

Sur Windows, installez Python avec Tcl/Tk, puis ouvrez PowerShell dans le projet.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-google.txt pyinstaller
.\.venv\Scripts\python.exe halo_dock.py
```

Pour créer l’exécutable et l’installateur, installez également Inno Setup 6, puis lancez

```powershell
.\build-installer.ps1
```

Les fichiers générés se trouvent dans `dist/` et `installer/`.

## English

### Features

- 🎵 Media playback controls, track information and per-app volume.
- ⏱️ Custom timers with pause, resume and alarms.
- 📅 Calendar with Google Calendar sync.
- ✅ Local tasks and notes.
- 🔔 Windows notifications when access is available and authorized.
- ⌨️ **Ctrl + Alt + H** hides or shows the dock.
- 🌍 French and English interface.

### Installation

Download the installer from [GitHub Releases](https://github.com/Simon-andr/Halo-Dock/releases). Choose your language, review the MIT license and select any optional shortcuts or Windows startup launch.

Quit Halo Dock before updating. To change the language later, right-click the dock and select **Langue / Language**.

### Usage

Hover over the dock to expand it. Click the media title to adjust volumes. Click the timer circle to pause, resume or stop the timer.

Open **Calendar → Google** to connect your account and sync. Automatic sync can run every five minutes and a connected calendar also syncs at startup. Tasks and notes remain local.

### Build from source

On Windows, install Python with Tcl/Tk and run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-google.txt pyinstaller
.\.venv\Scripts\python.exe halo_dock.py
```

To build the executable and installer, install Inno Setup 6 and run `.\build-installer.ps1`. Build outputs are in `dist/` and `installer/`.

## License

Halo Dock is distributed under the [MIT License](LICENSE).
