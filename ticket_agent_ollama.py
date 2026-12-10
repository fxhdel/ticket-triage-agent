import json
import ollama

MODEL = "qwen3:4b"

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
    if prioritaet not in ("P1", "P2", "P3", "P4"):
        return {"fehler": "Priorität muss P1, P2, P3 oder P4 sein"}
    TICKETS[ticket_id]["prioritaet"] = prioritaet
    print(f"   -> {ticket_id} auf {prioritaet} gesetzt ({begruendung})")
    return {"ok": True}

TOOL_FUNCTIONS = {"list_tickets": list_tickets, "get_ticket": get_ticket, "set_priority": set_priority}


TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "list_tickets",
            "description": "Listet alle offenen Tickets mit ID, Titel und aktueller Priorität.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": "Liefert die Details (Titel, Beschreibung) zu einem Ticket.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "string", "description": "z. B. INC001"}},
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_priority",
            "description": "Setzt die Priorität eines Tickets. Nur nach Prüfung der Details verwenden.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string"},
                    "prioritaet": {"type": "string", "enum": ["P1", "P2", "P3", "P4"]},
                    "begruendung": {"type": "string", "description": "Kurze Begründung"},
                },
                "required": ["ticket_id", "prioritaet", "begruendung"],
            },
        },
    },
]

SYSTEM = (
    "Du bist ein Service-Desk-Agent. Priorisiere Tickets nach Auswirkung und Dringlichkeit: "
    "P1 = viele Nutzer, Geschäftsbetrieb gestört; P4 = Einzelfall, kaum Auswirkung. "
    "Nutze die Tools: erst list_tickets, dann get_ticket für jedes Ticket, dann set_priority. "
    "Antworte zum Schluss mit einer kurzen Zusammenfassung auf Deutsch."
)

def run_agent(aufgabe, max_schritte=15):
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": aufgabe},
    ]

    for schritt in range(max_schritte):
        response = ollama.chat(model=MODEL, messages=messages, tools=TOOLS, think=False)
        msg = response.message
        messages.append(msg)
        
        if not msg.tool_calls:
            return msg.content
        
        for call in msg.tool_calls:
            name = call.function.name
            args = call.function.arguments or {}
            print(f"[Schritt {schritt + 1}] Tool: {name}({args})")
            try:
                result = TOOL_FUNCTIONS[name](**args)
            except Exception as e:              
                result = {"fehler": str(e)}
            messages.append({
                "role": "tool",
                "tool_name": name,
                "content": json.dumps(result, ensure_ascii=False),
            })

    return "Abgebrochen: maximale Schrittzahl erreicht."


if __name__ == "__main__":
    antwort = run_agent("Priorisiere bitte alle offenen Tickets.")
    print("\nAgent:", antwort)
    print("\nErgebnis:", json.dumps(list_tickets(), ensure_ascii=False, indent=2))
