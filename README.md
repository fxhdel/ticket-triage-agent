# KI-Agent für Ticket-Triage

Ein minimaler KI-Agent, der IT-Service-Tickets selbstständig liest und priorisiert (P1–P4) – ohne Framework, um das Grundprinzip von Agenten zu verstehen: **Modell + Tools + Schleife**.

## Varianten

| Datei | Modell | Kosten | Geschwindigkeit |
|---|---|---|---|
| `ticket_agent.py` | Claude über die Anthropic API | wenige Cent | Sekunden |
| `ticket_agent_ollama_qwen.py` | lokales Open-Weight-Modell (z. B. Qwen3) über Ollama | kostenlos | abhängig von der Hardware |

## So funktioniert der Agent

1. **Tools** – Python-Funktionen: `list_tickets`, `get_ticket`, `set_priority`
2. **Tool-Beschreibungen** – JSON-Schemas, an denen das Modell erkennt, was es aufrufen kann
3. **Agenten-Schleife** – Das Modell fordert Tools an, der Code führt sie aus und gibt die Ergebnisse zurück, bis die Aufgabe erledigt ist
4. **Fehlerbehandlung** – Fehler gehen als Tool-Ergebnis ans Modell zurück, damit es sich selbst korrigieren kann

## Starten

```bash
pip install -r requirements.txt
```

**Claude-Variante:** API-Key als Umgebungsvariable setzen (nie in den Code schreiben):
```powershell
$env:ANTHROPIC_API_KEY="dein-key"
python ticket_agent.py
```

**Ollama-Variante:** [Ollama](https://ollama.com) installieren, dann:
```bash
ollama pull qwen3:4b
python ticket_agent_ollama_qwen.py
```

## Erkenntnisse aus dem lokalen Test

Mit `qwen3:4b` auf einer Laptop-CPU (ohne Grafikkarte) dauerte ein Durchlauf ca. 30 Minuten. Das Ergebnis war korrekt, aber das Protokoll zeigte typische Schwächen kleiner Modelle:

- **Doppelte Tool-Aufrufe** in einem Schritt
- **Falsche Parameternamen** (`priority` statt `prioritaet`) – durch die Fehlerbehandlung hat sich der Agent im nächsten Schritt selbst korrigiert
- **Grobe Priorisierungsregeln** – „Passwort vergessen“ wurde als P4 eingestuft, obwohl der Nutzer nicht arbeiten kann

## Nächste Schritte

- [ ] Duplikat-Sperre für identische Tool-Aufrufe
- [ ] Impact-Urgency-Matrix im System-Prompt
- [ ] Human-in-the-Loop: Bestätigung vor `set_priority`
- [ ] Tools als MCP-Server bereitstellen
