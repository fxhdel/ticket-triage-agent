# KI-Agent für Ticket-Triage

Ein minimaler KI-Agent, der IT-Service-Tickets selbstständig liest und priorisiert (P1–P4) – ohne Framework, um das Grundprinzip von Agenten zu verstehen: **Modell + Tools + Schleife**. Dazu eine Evaluation, die misst, wie gut der Agent priorisiert und welche Prompt-Variante besser funktioniert.

## Ergebnis auf einen Blick

| Prompt | Modell | Trefferquote (Mittel aus 3 Läufen) | Einzelläufe |
|---|---|---|---|
| Baseline (einfache Regel) | Claude Haiku 5.5 | **83,3 %** | 80 %, 85 %, 85 % |
| Impact-Urgency-Matrix | Claude Haiku 5.5 | **93,3 %** | 95 %, 95 %, 90 % |

Die Matrix im System-Prompt verbessert die Trefferquote um 10 Prozentpunkte und beseitigt die systematische Überpriorisierung der Baseline.

## Dateien

| Datei | Inhalt |
|---|---|
| `ticket_agent_claude.py` | Agent mit Claude über die Anthropic API |
| `ticket_agent_ollama.py` | Agent mit lokalem Open-Weight-Modell (Qwen3) über Ollama |
| `prompts.py` | System-Prompt-Varianten (`baseline`, `matrix`) |
| `test_tickets.json` | 20 Test-Tickets mit Soll-Priorität, Bewertungsmatrix und dokumentierten Korrekturen |
| `evaluate.py` | Evaluationsskript: lässt den Agenten jedes Ticket priorisieren und vergleicht mit dem Soll-Wert |
| `ergebnisse/` | Gespeicherte Evaluationsläufe inkl. verwendetem Modell und Prompt |

## So funktioniert der Agent

1. **Tools** – Python-Funktionen: `list_tickets`, `get_ticket`, `set_priority`
2. **Tool-Beschreibungen** – JSON-Schemas, an denen das Modell erkennt, was es aufrufen kann
3. **Agenten-Schleife** – Das Modell fordert Tools an, der Code führt sie aus und gibt die Ergebnisse zurück, bis die Aufgabe erledigt ist
4. **Fehlerbehandlung** – Fehler gehen als Tool-Ergebnis ans Modell zurück, damit es sich selbst korrigieren kann

## Starten

```bash
pip install -r requirements.txt
```

**Claude-Variante:** API-Key als Umgebungsvariable setzen (nie in den Code schreiben). Mit `Read-Host` landet der Key nicht im PowerShell-Verlauf:
```powershell
$env:ANTHROPIC_API_KEY = Read-Host "API-Key"
python ticket_agent_claude.py
```

**Ollama-Variante:** [Ollama](https://ollama.com) installieren, dann:
```bash
ollama pull qwen3:4b
python ticket_agent_ollama.py
```

## Evaluation

### Testdaten
20 Tickets in `test_tickets.json`, darunter bewusst gewählte Grenzfälle:
- Ransomware hinter einem harmlosen Titel („Merkwürdige Meldung auf meinem PC“)
- Einzelne meldende Person, aber geschäftskritischer Prozess (Lohnlauf)
- „DRINGEND!!!“ bei einer Kleinigkeit, VIP-Nutzer mit geringfügigem Problem
- Absehbare, aber noch nicht eingetretene Störungen (Fileserver, SSL-Zertifikat)

Die Soll-Prioritäten folgen einer Impact-Urgency-Matrix (Auswirkung × Dringlichkeit → P1–P4), die in der Datei dokumentiert ist.

### Ausführen
```powershell
python evaluate.py --prompt baseline --model claude-haiku-5-5 --runs 3
python evaluate.py --prompt matrix --model claude-haiku-5-5 --runs 3
python evaluate.py --prompt matrix --nur INC011 INC012 -v    # einzelne Tickets mit Protokoll
```

Das Skript gibt Trefferquote, Fehlerrichtung (zu hoch/zu niedrig), Konfusionsmatrix und instabile Tickets aus und speichert jeden Lauf in `ergebnisse/`.

### Vorgehen und Erkenntnisse
- **Mehrere Durchläufe:** LLM-Antworten sind nicht deterministisch. Bei 20 Tickets entspricht ein einzelnes Ticket 5 Prozentpunkten, daher wird jede Variante dreimal ausgeführt.
- **Korrektur der Testdaten:** Die Analyse der Agenten-Begründungen zeigte, dass zwei Soll-Werte den eigenen Matrix-Regeln widersprachen (INC011, INC016). Sie wurden anhand der Regeln korrigiert, nicht anhand der Agenten-Antwort, und in `test_tickets.json` dokumentiert.
- **Deckeneffekt:** Mit Claude Sonnet erreichten Baseline und Matrix-Prompt nach der Korrektur beide 95 %. Das Modell war zu stark, um einen Unterschied zu zeigen. Der Vergleich wurde deshalb mit dem kleineren Claude Haiku durchgeführt.
- **Wirkung der Matrix:** Die Baseline stufte drei Tickets in allen Läufen eine Stufe zu hoch ein (Phishing-Meldung ohne Klick, Ausfall in einer Abteilung, Störung mit Workaround). Mit der Matrix wurden diese Fälle korrekt priorisiert.
- **Kosten der Verbesserung:** Der längere Prompt erhöht die Laufzeit um ca. 20 %.
- **Verbleibender Fehler:** Das ablaufende SSL-Zertifikat (INC011) stuft Haiku auch mit Matrix stabil als P1 statt P2 ein.

### Einschränkungen
20 Tickets und 3 Läufe pro Variante sind ein kleiner Test, keine statistisch abgesicherte Studie. Der Matrix-Prompt enthält dieselben Regeln, nach denen die Soll-Werte vergeben wurden. Das bildet eine Unternehmensrichtlinie ab, bedeutet aber auch, dass die Ergebnisse auf neuen, unbekannten Tickets geprüft werden sollten.

## Erkenntnisse aus dem lokalen Test

Mit `qwen3:4b` auf einer Laptop-CPU (ohne Grafikkarte) dauerte ein Durchlauf mit 3 Tickets ca. 30 Minuten. Das Ergebnis war korrekt, aber das Protokoll zeigte typische Schwächen kleiner Modelle:

- **Doppelte Tool-Aufrufe** in einem Schritt
- **Falsche Parameternamen** (`priority` statt `prioritaet`) – durch die Fehlerbehandlung hat sich der Agent im nächsten Schritt selbst korrigiert
- **Grobe Priorisierungsregeln** – „Passwort vergessen“ wurde als P4 eingestuft, obwohl der Nutzer nicht arbeiten kann

Mit der Claude API dauert ein Evaluationslauf über alle 20 Tickets dagegen ca. 1,5–2 Minuten.

## Nächste Schritte

- [x] Impact-Urgency-Matrix im System-Prompt
- [x] Evaluation mit Testdaten und mehreren Durchläufen
- [ ] Neue, ungesehene Test-Tickets, um die Verallgemeinerung zu prüfen
- [ ] Duplikat-Sperre für identische Tool-Aufrufe (relevant für kleine lokale Modelle)
- [ ] Human-in-the-Loop: Bestätigung vor `set_priority`
- [ ] Tools als MCP-Server bereitstellen