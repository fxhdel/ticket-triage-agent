import json
import anthropic

client = anthropic.Anthropic()
MODEL = "claude-haiku-5-5"

TICKETS = {
    "INC001": {"titel": "Drucker 3. OG druckt nicht", "beschreibung": "Seit heute früh, betrifft eine Person.", "prioritaet": None},
    "INC002": {"titel": "VPN für alle Mitarbeitenden down", "beschreibung": "Niemand im Homeoffice kommt ins Netz.", "prioritaet": None},
    "INC003": {"titel": "Passwort vergessen", "beschreibung": "Nutzer kann sich nicht anmelden.", "prioritaet": None},
}

def list_tickets():
    return [{"id": k, "titel": v["titel"], "prioritaet": v["prioritaet"]} for k, v in TICKETS.items()]

def get_ticket(ticket_id):
    return TICKETS.get(ticket_id, {"fehler": f"Ticket {ticket_id} nicht gefunden"})

def set_priority(ticket_id, prioritaet, begruendung):
    if ticket_id not in TICKETS:
        return {"fehler": f"Ticket {ticket_id} nicht gefunden"}
    TICKETS[ticket_id]["prioritaet"] = prioritaet
    print(f"   -> {ticket_id} auf {prioritaet} gesetzt ({begruendung})")
    return {"ok": True}

TOOL_FUNCTIONS = {"list_tickets": list_tickets, "get_ticket": get_ticket, "set_priority": set_priority}

TOOLS = [
    {
        "name": "list_tickets",
        "description": "Listet alle offenen Tickets mit ID, Titel und aktueller Priorität.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_ticket",
        "description": "Liefert die Details (Titel, Beschreibung) zu einem Ticket.",
        "input_schema": {
            "type": "object",
            "properties": {"ticket_id": {"type": "string", "description": "z. B. INC001"}},
            "required": ["ticket_id"],
        },
    },
    {
        "name": "set_priority",
        "description": "Setzt die Priorität eines Tickets. Nur nach Prüfung der Details verwenden.",
        "input_schema": {
            "type": "object",
            "properties": {
                "ticket_id": {"type": "string"},
                "prioritaet": {"type": "string", "enum": ["P1", "P2", "P3", "P4"]},
                "begruendung": {"type": "string", "description": "Kurze Begründung"},
            },
            "required": ["ticket_id", "prioritaet", "begruendung"],
        },
    },
]

SYSTEM = (
    "Du bist ein Service-Desk-Agent. Bestimme für jedes Ticket zuerst Auswirkung und Dringlichkeit "
    "und leite daraus die Priorität ab.\n\n"
    "Auswirkung:\n"
    "- hoch: viele Nutzer, die ganze Organisation oder ein geschäftskritischer Prozess; "
    "Sicherheitsvorfälle mit möglicher Kompromittierung\n"
    "- mittel: eine Abteilung oder ein Team\n"
    "- niedrig: eine einzelne Person\n\n"
    "Dringlichkeit:\n"
    "- hoch: Arbeit komplett blockiert, kein Workaround oder akute Frist\n"
    "- mittel: Arbeit eingeschränkt, Workaround vorhanden oder Problem verschärft sich bald\n"
    "- niedrig: kaum Einschränkung, kann warten\n\n"
    "Priorität:\n"
    "- P1: Auswirkung hoch + Dringlichkeit hoch\n"
    "- P2: hoch + mittel oder mittel + hoch\n"
    "- P3: hoch + niedrig, mittel + mittel oder niedrig + hoch\n"
    "- P4: alle übrigen Kombinationen\n\n"
    "Sieh dir immer erst die Details an, bevor du eine Priorität setzt. "
    "Nenne in der Begründung die gewählte Auswirkung und Dringlichkeit."
)

def run_agent(aufgabe, max_schritte=10):
    messages = [{"role": "user", "content": aufgabe}]

    for schritt in range(max_schritte):
        response = client.messages.create(
            model=MODEL, max_tokens=1024, system=SYSTEM, tools=TOOLS, messages=messages
        )
        messages.append({"role": "assistant", "content": response.content})
        
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        ergebnisse = []
        for block in response.content:
            if block.type == "tool_use":
                print(f"[Schritt {schritt + 1}] Tool: {block.name}({block.input})")
                try:
                    result = TOOL_FUNCTIONS[block.name](**block.input)
                except Exception as e:          
                    result = {"fehler": str(e)}
                ergebnisse.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": json.dumps(result, ensure_ascii=False),
                })
        messages.append({"role": "user", "content": ergebnisse})

    return "Abgebrochen: maximale Schrittzahl erreicht."


if __name__ == "__main__":
    antwort = run_agent("Priorisiere bitte alle offenen Tickets.")
    print("\nAgent:", antwort)
