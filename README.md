# Discord Inline Translator Bot

Ein eigener Discord Translation Bot für Deutsch / Englisch / Französisch / Polnisch.

## Features

- User setzen ihre Lesesprache selbst
- Auto-Erkennung der Nachrichtensprache
- Übersetzung per Webhook im selben Channel
- Username + Avatar werden übernommen
- Original kann optional gelöscht werden
- Kein klassischer Bot-Spam

## Installation

```bash
pip install -r requirements.txt
```

`.env.example` zu `.env` kopieren und Token eintragen:

```env
DISCORD_TOKEN=dein_token
PREFIX=!
```

Bot starten:

```bash
python bot.py
```

## Discord Developer Portal

Aktiviere beim Bot:

- Message Content Intent
- Server Members Intent optional

Bot Permissions:

- View Channels
- Send Messages
- Manage Messages
- Manage Webhooks
- Read Message History

## Commands

Sprache setzen:

```text
!lang de
!lang en
!lang fr
!lang pl
```

Aktuelle Sprache anzeigen:

```text
!mylang
```

Channel aktivieren:

```text
!translate_on
```

Channel deaktivieren:

```text
!translate_off
```

Originalnachricht löschen aktivieren:

```text
!delete_original on
```

Originalnachricht löschen deaktivieren:

```text
!delete_original off
```

## Beispiel

Fabian setzt:

```text
!lang de
```

John setzt:

```text
!lang en
```

Fabian schreibt:

```text
Hallo, wie geht es dir?
```

Der Bot postet per Webhook:

```text
Fabian [EN]: Hello, how are you?
```

## Hinweis

Discord kann nicht pro User dieselbe Nachricht unsichtbar unterschiedlich darstellen. Deshalb erzeugt der Bot übersetzte Webhook-Nachrichten.
