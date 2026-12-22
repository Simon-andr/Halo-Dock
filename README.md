# Halo Dock

Une capsule noire attachée au bord supérieur de Windows. Survolez-la pour afficher les commandes.

## Démarrage

L’installateur Windows se trouve dans `installer/Halo-Dock-Setup.exe` après compilation. Il propose le français ou l’anglais, affiche la licence MIT et permet de choisir les raccourcis et le lancement à la connexion Windows.

Pour le reconstruire, installez Inno Setup 6 et PyInstaller dans l’environnement du projet, puis lancez `build-installer.ps1`. Le script reconstruit aussi l’exécutable.

Installez Python avec Tcl/Tk, puis ouvrez PowerShell dans ce dossier.

```powershell
python -m pip install -r requirements.txt
python halo_dock.py
```

Le fichier `Lancer Halo Dock.bat` permet aussi de démarrer la capsule.

## Utilisation

- Appuyez sur **Ctrl+Alt+H** pour masquer ou réafficher Halo Dock avec une courte animation. Une alarme de minuteur réaffiche la capsule automatiquement.

- Le titre reste visible lorsque la capsule est repliée.
- Survolez la capsule pour afficher le titre, l’artiste et les commandes de lecture.
- Cliquez sur le titre pour ouvrir les réglages audio. Les flèches choisissent l’application. Le premier curseur règle son volume. Le second indique la part du volume initial conservée par les autres applications. Cliquez sur « Appliquer la réduction » pour l’activer et sur « Restaurer les autres volumes » pour l’annuler.
- Choisissez un minuteur prédéfini ou cliquez sur `+`. Faites défiler ou glissez les roues des heures, minutes et secondes. La saisie directe accepte `hh:mm:ss` jusqu’à `23:59:59`. Le bouton « Cadran » propose aussi une molette circulaire de 60 minutes par tour. Cliquez sur Démarrer.
- Pendant le décompte, un cercle orange indique le temps restant à côté de la capsule. Cliquez dessus pour afficher le décompte complet.
- À la fin du minuteur, la capsule s’ouvre et une alarme retentit en boucle. Les autres applications sont baissées à 20 % de leur volume précédent avec `pycaw`. Cliquez sur « Arrêter l’alarme » pour restaurer leurs volumes.
- Les boutons « Calendrier », « Tâches » et « Notes » ouvrent les outils d’organisation dans la capsule.
- Dans le calendrier, sélectionnez un jour pour consulter ou ajouter des événements. Cliquez sur un événement pour le modifier.
- Dans les tâches, ajoutez une échéance facultative, cochez les tâches terminées ou cliquez sur leur titre pour les modifier. Le bouton × supprime une entrée et « Annuler suppression » permet de la récupérer.
- Les notes sont enregistrées avec le bouton prévu ou en quittant leur vue.
- La cloche ouvre l’historique des notifications. Halo Dock affiche un rappel cinq minutes avant un événement et à 9 h le jour d’échéance d’une tâche. Les événements sans heure sont rappelés à 9 h. Halo Dock doit être ouvert pour afficher ces rappels.

## Notifications Windows

Halo Dock lit les notifications toast des autres applications avec `UserNotificationListener` (paquets `winrt-*` de `requirements.txt`). Au démarrage, Windows demande l’accès ; s’il est refusé, activez « Accès aux notifications à partir d’autres applications » pour Halo Dock dans Paramètres > Système > Notifications, puis relancez Halo Dock. Un éventuel paquet MSIX doit déclarer `<uap3:Capability Name="userNotificationListener"/>`.

Les nouvelles notifications s’affichent cinq secondes dans la capsule avec le logo, le nom de l’application, le titre et le corps, puis les suivantes sont présentées à tour de rôle. Celles déjà présentes au lancement sont ignorées. « Fermer » ou × retire la notification de Windows ; la fermeture automatique après cinq secondes ne fait que masquer la capsule. Le contenu des notifications n’est ni enregistré ni journalisé.

## Google Agenda

1. Installez les dépendances avec `python -m pip install -r requirements-google.txt`.
2. Dans [Google Cloud Console](https://console.cloud.google.com/), créez un projet et activez Google Calendar API. Configurez l’écran de consentement OAuth. Si l’application est en mode test, ajoutez votre compte aux utilisateurs de test.
3. Créez un identifiant OAuth de type « Application de bureau » et téléchargez son fichier JSON. Le [guide Google](https://developers.google.com/workspace/calendar/api/quickstart/python) détaille ces étapes.
4. Enregistrez le fichier JSON sous `%LOCALAPPDATA%\HaloDock\google_credentials.json`. Dans Halo Dock, ouvrez Calendrier, puis Google, et autorisez l’accès dans le navigateur si le compte est déconnecté.
5. Cliquez sur « Synchroniser les événements ». La synchronisation échange les événements de l’agenda principal dans les deux sens, y compris les suppressions des événements déjà liés.
6. Vous pouvez activer la synchronisation automatique toutes les 5 minutes pendant que Halo Dock est ouvert.

La première synchronisation importe les événements de l’année passée et des deux prochaines années. Les conflits de modifications simultanées sont signalés et restent inchangés. Les événements spéciaux de Google sont ignorés. Les tâches et les notes restent locales. Les jetons de connexion sont conservés dans `%LOCALAPPDATA%\HaloDock`.
- Faites un clic droit sur la capsule pour accéder au diagnostic musique ou quitter.

## Détection musicale

Halo Dock interroge les sessions multimédias de Windows avec Windows PowerShell. Le lecteur doit publier ses informations multimédias. En cas d’échec, Halo Dock essaie de lire le titre des fenêtres Spotify ou Deezer lorsqu’il contient le nom du morceau. Cette méthode de secours ne permet pas de confirmer l’état de lecture.

Le réglage du volume par application utilise `pycaw`. Plusieurs onglets d’un navigateur peuvent partager le même volume Windows. Les volumes réduits sont restaurés à la fermeture normale de Halo Dock.

Les événements, tâches et notes sont stockés localement dans `%LOCALAPPDATA%\HaloDock\organizer.json`. Le calendrier ne se synchronise pas avec les services en ligne.
