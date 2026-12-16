# TeamsWebhookNotifier

A Python helper that sends Microsoft Teams messages (with Markdown, tables and file attachments) by calling a Power Automate flow through an HTTP webhook. No interactive sign-in is needed.

> This is a sanitized portfolio version of an internal automation I built at work. Company names, endpoints, credentials and data were replaced with placeholders, so it will not run against the original systems as-is.

## What it does

- Sends a message to one or several users, optionally repeated, with a pause between sends.
- Converts simple Markdown (bold, italic, code, links, lists, headings and tables) to the HTML that Teams renders.
- Sends files: they are base64-encoded and posted to a second flow that stores them in OneDrive and replies with a link in the message.
- Can be used as a script or imported from other automations (`from enviar_teams import enviar_mensaje`).

## How it works

- The flow URL is read from an environment variable (`TEAMS_WEBHOOK_URL`, `TEAMS_WEBHOOK_FILES_URL`) and, if it is not set, from a text file next to the script (`webhook_url.txt`, `webhook_archivos_url.txt`). The URL is a secret and is never stored in the repository.
- Each message is an HTTP POST with `requests`, with the payload `{"para": ..., "mensaje": ...}` (plus `nombre` and `contenido` for files).
- A small Markdown-to-HTML converter handles tables, lists and inline formatting.

## Tech stack

Python 3, requests, Microsoft Power Automate (HTTP-triggered flows).

## Project structure

```
TeamsWebhookNotifier/
  enviar_teams.py
  webhook_url.example.txt
  .env.example
  requirements.txt
```

## Setup

1. `python -m venv .venv` and `pip install -r requirements.txt`.
2. Provide the flow URL in one of two ways:
   - set the environment variable (see `.env.example`; the script reads `os.environ` and does not load `.env` files by itself), for example `$env:TEAMS_WEBHOOK_URL = "https://..."`; or
   - copy `webhook_url.example.txt` to `webhook_url.txt` and paste your flow URL inside. For attachments, use `webhook_archivos_url.txt` or `TEAMS_WEBHOOK_FILES_URL`.

## Usage

Edit the configuration section at the top of `enviar_teams.py` (recipients, message, files) and run:

```
python enviar_teams.py
```

From another script:

```python
from enviar_teams import enviar_mensaje

enviar_mensaje(["user1@example.com", "user2@example.com"], "**Done**: the bot finished")
enviar_mensaje("user1@example.com", "Attached report", archivos=[r"C:\path\to\report.xlsx"])
```

Author: Miguel Angel Gonzalez Higuita
