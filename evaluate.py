import argparse
import collections
import contextlib
import datetime
import importlib
import io
import json
import pathlib
import statistics
import time

from prompts import PROMPTS

AUFGABE = "Priorisiere bitte alle offenen Tickets."
STUFEN = ["P1", "P2", "P3", "P4"]


def bewerte_ticket(agent, ticket, verbose=False):
    """Gibt dem Agenten genau ein Ticket (ohne Soll-Werte) und liest die gesetzte Priorität aus."""
    agent.TICKETS.clear()
    agent.TICKETS[ticket["id"]] = {
        "titel": ticket["titel"],
        "beschreibung": ticket["beschreibung"],
        "prioritaet": None,
    }

    protokoll = io.StringIO()
    fehler = None
    start = time.time()
    try:
        with contextlib.redirect_stdout(protokoll):
            agent.run_agent(AUFGABE)
    except Exception as e:
        fehler = f"{type(e).__name__}: {e}"
    dauer = time.time() - start

    log = protokoll.getvalue()
    if verbose:
        print(log)

    ist = agent.TICKETS[ticket["id"]]["prioritaet"]
    soll = ticket["soll_prioritaet"]
    return {
        "id": ticket["id"],
        "titel": ticket["titel"],
        "soll": soll,
        "ist": ist,
        "korrekt": ist == soll,
        "abweichung": (int(ist[1]) - int(soll[1])) if ist in STUFEN else None,
        "tool_aufrufe": log.count("] Tool: "),
        "dauer_s": round(dauer, 1),
        "fehler": fehler,
        "testzweck": ticket.get("testzweck", ""),
    }


def zusammenfassung(ergebnisse):
    n = len(ergebnisse)
    korrekt = sum(e["korrekt"] for e in ergebnisse)
    gesetzt = [e for e in ergebnisse if e["abweichung"] is not None]
    nah = sum(abs(e["abweichung"]) <= 1 for e in gesetzt)
    zu_hoch = sum(e["abweichung"] < 0 for e in gesetzt)    # P1 statt P2 = zu hoch eingestuft
    zu_niedrig = sum(e["abweichung"] > 0 for e in gesetzt)
    ohne = n - len(gesetzt)

    print("\n" + "=" * 70)
    print(f"Trefferquote:           {korrekt}/{n} = {korrekt / n:.0%}")
    print(f"Höchstens 1 Stufe daneben: {nah}/{n} = {nah / n:.0%}")
    print(f"Zu hoch eingestuft:     {zu_hoch}")
    print(f"Zu niedrig eingestuft:  {zu_niedrig}")
    print(f"Keine Priorität gesetzt: {ohne}")
    print(f"Tool-Aufrufe gesamt:    {sum(e['tool_aufrufe'] for e in ergebnisse)} "
          f"(Ø {sum(e['tool_aufrufe'] for e in ergebnisse) / n:.1f} pro Ticket)")
    print(f"Dauer gesamt:           {sum(e['dauer_s'] for e in ergebnisse):.0f} s")

    # Konfusionsmatrix: Zeile = Soll, Spalte = Ist
    tabelle = collections.Counter((e["soll"], e["ist"] or "-") for e in ergebnisse)
    spalten = STUFEN + ["-"]
    print("\nKonfusionsmatrix (Zeile = Soll, Spalte = Ist):")
    print("        " + "".join(f"{s:>5}" for s in spalten))
    for soll in STUFEN:
        print(f"  {soll:<6}" + "".join(f"{tabelle[(soll, s)]:>5}" for s in spalten))

    falsch = [e for e in ergebnisse if not e["korrekt"]]
    if falsch:
        print("\nFehleinstufungen:")
        for e in falsch:
            print(f"  {e['id']}  Soll {e['soll']}, Ist {e['ist'] or '-'}  | {e['titel']}  ({e['testzweck']})")

    return {
        "trefferquote": korrekt / n,
        "hoechstens_1_stufe_daneben": nah / n,
        "zu_hoch": zu_hoch,
        "zu_niedrig": zu_niedrig,
        "ohne_prioritaet": ohne,
        "tool_aufrufe_gesamt": sum(e["tool_aufrufe"] for e in ergebnisse),
        "dauer_gesamt_s": round(sum(e["dauer_s"] for e in ergebnisse), 1),
    }


def lauf(agent, tickets, nr, anzahl, verbose):
    if anzahl > 1:
        print(f"\n--- Durchlauf {nr}/{anzahl} ---")
    ergebnisse = []
    for i, ticket in enumerate(tickets, 1):
        e = bewerte_ticket(agent, ticket, verbose)
        ergebnisse.append(e)
        status = "OK    " if e["korrekt"] else "FALSCH"
        extra = f"  FEHLER: {e['fehler']}" if e["fehler"] else ""
        print(f"[{i:>2}/{len(tickets)}] {status} {e['id']}  Soll {e['soll']}  Ist {e['ist'] or '-'}  "
              f"({e['tool_aufrufe']} Tools, {e['dauer_s']} s)  {e['titel']}{extra}")
        if e["fehler"] and "authentication" in e["fehler"].lower():
            raise SystemExit("\nAbbruch: Der API-Key wurde abgelehnt. Bitte Key prüfen und neu setzen.")
    return ergebnisse, zusammenfassung(ergebnisse)


def gesamtauswertung(laeufe):
    quoten = [k["trefferquote"] for _, k in laeufe]
    print("\n" + "#" * 70)
    print(f"GESAMT über {len(laeufe)} Durchläufe")
    print(f"Trefferquote je Lauf:   " + ", ".join(f"{q:.0%}" for q in quoten))
    print(f"Durchschnitt:           {statistics.mean(quoten):.1%}  (min {min(quoten):.0%}, max {max(quoten):.0%})")

    zaehler = collections.Counter()
    for ergebnisse, _ in laeufe:
        for e in ergebnisse:
            zaehler[e["id"]] += e["korrekt"]
    wackelig = {tid: n for tid, n in zaehler.items() if n < len(laeufe)}
    if wackelig:
        print("Tickets, die nicht in jedem Lauf richtig waren:")
        for tid, n in sorted(wackelig.items()):
            print(f"  {tid}: {n}/{len(laeufe)} richtig")
    return {
        "trefferquote_je_lauf": quoten,
        "trefferquote_mittel": statistics.mean(quoten),
        "richtig_je_ticket": dict(zaehler),
    }


def main():
    p = argparse.ArgumentParser(description="Evaluation des Ticket-Triage-Agenten")
    p.add_argument("--agent", default="ticket_agent_claude",
                   help="Modulname des Agenten (Datei ohne .py), Standard: ticket_agent_claude")  
    p.add_argument("--tickets", default="test_tickets.json", help="Pfad zur Testdaten-Datei")
    p.add_argument("--prompt", choices=sorted(PROMPTS),
                   help="Prompt-Variante aus prompts.py (ohne Angabe: SYSTEM aus der Agenten-Datei)")
    p.add_argument("--model", help="Modell überschreiben, z. B. claude-sonnet-5-5")
    p.add_argument("--runs", type=int, default=1, help="Anzahl Durchläufe (Standard: 1)")
    p.add_argument("--label", help="Name für die Ergebnisdatei (Standard: <prompt>_<modell>)")
    p.add_argument("--nur", nargs="*", metavar="ID", help="Nur diese Ticket-IDs testen")
    p.add_argument("-v", "--verbose", action="store_true", help="Agenten-Protokoll anzeigen")
    args = p.parse_args()

    agent = importlib.import_module(args.agent)
    if args.prompt:
        agent.SYSTEM = PROMPTS[args.prompt]
    if args.model:
        agent.MODEL = args.model
    prompt_name = args.prompt or "eigener-SYSTEM"
    label = args.label or f"{prompt_name}_{agent.MODEL}"

    with open(args.tickets, encoding="utf-8") as f:
        tickets = json.load(f)["tickets"]
    if args.nur:
        tickets = [t for t in tickets if t["id"] in args.nur]

    print(f"Agent: {args.agent} | Modell: {agent.MODEL} | Prompt: {prompt_name} | "
          f"Durchläufe: {args.runs} | Tickets: {len(tickets)}")

    laeufe = [lauf(agent, tickets, nr, args.runs, args.verbose) for nr in range(1, args.runs + 1)]
    gesamt = gesamtauswertung(laeufe) if args.runs > 1 else None

    ordner = pathlib.Path("ergebnisse")
    ordner.mkdir(exist_ok=True)
    zeit = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
    datei = ordner / f"{zeit}_{label}.json"
    with open(datei, "w", encoding="utf-8") as f:
        json.dump({
            "zeitpunkt": zeit,
            "label": label,
            "agent": args.agent,
            "modell": agent.MODEL,
            "prompt": prompt_name,
            "system_prompt": agent.SYSTEM,
            "durchlaeufe": args.runs,
            "gesamt": gesamt,
            "laeufe": [{"kennzahlen": k, "ergebnisse": e} for e, k in laeufe],
        }, f, ensure_ascii=False, indent=2)
    print(f"\nGespeichert: {datei}")

if __name__ == "__main__":
    main()
