[![Version](https://img.shields.io/github/v/release/M4RC-XX/homeassistant_steam_dashboard?style=for-the-badge)](https://github.com/M4RC-XX/homeassistant_steam_dashboard/releases)
[![Downloads](https://img.shields.io/github/downloads/M4RC-XX/homeassistant_steam_dashboard/total?style=for-the-badge)](https://github.com/M4RC-XX/homeassistant_steam_dashboard/releases)
[![Contributors](https://img.shields.io/github/contributors/M4RC-XX/homeassistant_steam_dashboard?style=for-the-badge)](https://github.com/M4RC-XX/homeassistant_steam_dashboard/graphs/contributors)
[![Validate](https://img.shields.io/github/actions/workflow/status/M4RC-XX/homeassistant_steam_dashboard/validate.yml?style=for-the-badge&label=Validate)](https://github.com/M4RC-XX/homeassistant_steam_dashboard/actions/workflows/validate.yml)
<br>
<p align="center">
  <img src="images/logo.png" width="100" height="100" alt="Steam Dashboard Logo">
</p>

# Steam Dashboard Integration for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> [!TIP]
> **Deutschsprachige Anleitung:** Eine deutsche Version dieser Dokumentation findest du [weiter unten](#-deutsche-anleitung).

An unofficial Home Assistant integration for Steam built for modern Home Assistant versions (**2026.3+**). Monitor your Steam profile, track gaming habits with long-term statistics, display live game covers, and trigger smart home automations directly from your dashboard.

## ✨ Features

* **Live Status & Current Game:** Clean translated status states (`online`, `playing`, `offline`, `away`, `busy`, `snooze`, `private`, …) plus a dedicated **Current Game** sensor with game cover & store URL attributes.
* **Native Image & Binary Sensor Entities:** Includes `image` entities for your Steam **Avatar** and **Current Game Cover**, as well as a diagnostic **Account Ban** binary sensor (VAC, Community, and Game bans).
* **Gaming Statistics & Long-Term History:** Tracks owned games, total playtime, and 2-week playtime (with a list of recently played games as attributes) using proper Home Assistant `state_class` metadata for history graphs.
* **Device Grouping & Multi-Account Ready:** All entities of a Steam profile are grouped neatly under one Steam service device (`has_entity_name`), supporting multiple Steam accounts side by side.
* **Easy Setup & Maintenance:** Supports **Steam ID64**, **Steam Profile URLs**, or **Custom Vanity Names** directly in the UI, with credential validation, **Options** (configurable polling interval & free-to-play toggle), **Reconfigure**, and automatic **Reauthentication** if an API key is revoked.
* **Privacy Aware & Local Branding:** Gracefully handles private profiles/friends lists and ships local brand icons (Home Assistant 2026.3+).

---

## 🛠️ Prerequisites

1. Log in to the [Steam Developer API page](https://steamcommunity.com/dev/apikey) and generate a free **Steam Web API Key**.
2. Have your **Steam ID64** (17-digit number), your **Steam Profile URL** (e.g. `https://steamcommunity.com/id/yourname`), or your **Custom Vanity Name** ready.
3. **Privacy Note:** To fetch playtime, level, and friends count, your Steam profile's **Game Details** and **Friends List** must be set to **Public**.

---

## 📦 Installation (Home Assistant Marketplace / HACS)

<a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=M4RC-XX&repository=homeassistant_steam_dashboard&category=integration" target="_blank"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Open your Home Assistant instance and open a repository inside HACS / Marketplace." /></a>

1. Open Home Assistant and navigate to **Settings → Marketplace** (Home Assistant **2026.11+**) or **HACS**.
2. Open the menu in the top right corner and select **Custom repositories**.
3. Paste the URL of this repository and select **Integration** as the category.
4. Search for **Steam Dashboard** and click **Download**.
5. **Restart** Home Assistant.

---

## ⚙️ Configuration & Options

1. Go to **Settings → Devices & Services**.
2. Click **Add Integration** and search for **Steam Dashboard**.
3. Enter your **Steam ID64**, **Profile URL**, or **Custom Name** along with your **Steam Web API Key**.
4. Click **Submit**. Your Steam device and entities will appear immediately.
5. *(Optional)* Click **Configure** on the integration entry to adjust the update interval (60–3600s) or toggle whether free-to-play games are included.

> [!NOTE]
> **Upgrading from v1.0.x:** Existing configurations are migrated automatically without losing your entity IDs or recorder history. Note that `Status` and `Ban status` now use localized enum values (`online`, `playing`, `clean`, `banned`, …) that Home Assistant automatically translates in the UI, while the currently played game is now available cleanly on its own `Current game` sensor and as an attribute on `Status`.

---

## 🖥️ Dashboard Example (Sections View + Visibility Condition)

Show the currently played game cover only while playing:

```yaml
type: picture-entity
entity: image.steam_yourname_current_game_cover
name: Now Playing
show_state: false
visibility:
  - condition: state
    entity: sensor.steam_yourname_status
    state: playing
```

---

## 🇩🇪 Deutsche Anleitung

### Voraussetzungen
Du benötigst einen kostenlosen **Steam Web API Key** ([hier erstellen](https://steamcommunity.com/dev/apikey)) sowie deine **Steam ID64**, deine **Steam-Profil-URL** oder deinen **Custom-Namen** (wird automatisch aufgelöst).
**Wichtig:** Damit Spielzeit, Level und Freunde abgerufen werden können, müssen die Privatsphäreeinstellungen deines Steam-Profils (*Spieldetails* und *Freundesliste*) auf **Öffentlich** stehen.

### Installation
1. Öffne in Home Assistant **Einstellungen → Marketplace** (ab HA **2026.11**) bzw. **HACS**.
2. Füge dieses Repository als **Benutzerdefiniertes Repository** (Kategorie: *Integration*) hinzu.
3. Suche nach **Steam Dashboard**, lade die Integration herunter und **starte Home Assistant neu**.

### Einrichtung & Optionen
1. Gehe zu *Einstellungen → Geräte & Dienste → Integration hinzufügen* und suche nach **Steam Dashboard**.
2. Gib deine Steam ID64 (oder Profil-URL / Custom-Namen) sowie deinen Steam Web API Key ein.
3. Über **Konfigurieren** lassen sich das Abrufintervall (Standard: 300 Sekunden) und die Einbeziehung von Free-to-Play-Spielen jederzeit anpassen. Über das Menü der Integration kannst du den API-Key außerdem neu konfigurieren, ohne die Integration löschen zu müssen.

### Hinweis zum Update von v1.0.x
Bestehende Installationen werden beim Update automatisch und **ohne Datenverlust** migriert: Alle bestehenden `unique_id`s, Entitäts-IDs und die bisherige Historie bleiben erhalten und werden automatisch unter einem gemeinsamen Steam-Gerät gruppiert. Die Sensoren *Status* und *Bann-Status* verwenden ab v1.1.0 sprachunabhängige Enum-Zustände (`online`, `playing`, `clean`, `banned`, …), die Home Assistant automatisch in der eingestellten Sprache anzeigt; das aktuell gespielte Spiel steht zusätzlich als eigener Sensor **Aktuelles Spiel** bereit.

---

## 📝 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

*Disclaimer: This project is not affiliated with or endorsed by Valve Corporation or Steam.*
