import uuid
from datetime import datetime, timedelta, timezone

from azure.core.exceptions import ResourceNotFoundError
from azure.data.tables import TableServiceClient, UpdateMode
import config
from azure_clients import credential

CATEGORIES = ["Network", "Account", "Email", "Hardware", "Software", "Other"]
PRIORITIES = ["High", "Medium", "Low"]
DUPLICATE_WINDOW = timedelta(minutes=60)   # itne time me same category ka ticket = duplicate

service = TableServiceClient(endpoint=config.AZURE_STORAGE_TABLE_ENDPOINT, credential=credential)
table = service.create_table_if_not_exists("tickets")


def _find_recent_open(user, category):
    """Is user ka, isi category ka, abhi-abhi bana Open ticket dhundo."""
    now = datetime.now(timezone.utc)
    rows = table.query_entities(
        "PartitionKey eq @user and category eq @cat and status eq 'Open'",
        parameters={"user": user, "cat": category},
    )
    for r in rows:
        created = datetime.fromisoformat(r["created_at"])
        if now - created <= DUPLICATE_WINDOW:
            return r
    return None


def create_ticket(user, category, priority, title, description):
    """User ke naam pe naya ticket banata hai (duplicate nahi banne deta)."""
    if category not in CATEGORIES:
        return {"error": f"Category must be one of {CATEGORIES}"}
    if priority not in PRIORITIES:
        return {"error": f"Priority must be one of {PRIORITIES}"}

    # ---- Idempotency: same issue ka ticket pehle se hai to wahi wapas do ----
    existing = _find_recent_open(user, category)
    if existing:
        return {
            "ticket_id": existing["RowKey"],
            "status": existing["status"],
            "duplicate": True,
            "message": "An open ticket for this issue already exists. "
                       "Use add_ticket_note to add new details to it.",
        }

    ticket_id = f"TKT-{datetime.now(timezone.utc):%y%m%d}-{uuid.uuid4().hex[:4].upper()}"
    table.create_entity({
        "PartitionKey": user,
        "RowKey": ticket_id,
        "category": category,
        "priority": priority,
        "title": title[:200],
        "description": description[:2000],
        "notes": "",
        "status": "Open",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"ticket_id": ticket_id, "status": "Open", "priority": priority}


def add_ticket_note(user, ticket_id, note):
    """User ke apne ticket me nayi jankari jodna."""
    try:
        # PartitionKey = user, to kisi aur ka ticket mil hi nahi sakta
        ticket = table.get_entity(partition_key=user, row_key=ticket_id)
    except ResourceNotFoundError:
        return {"error": f"Ticket {ticket_id} not found for this user."}

    stamp = f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M}"
    notes = (ticket.get("notes", "") + f"\n[{stamp}] {note[:1000]}").strip()
    table.update_entity(
        {"PartitionKey": user, "RowKey": ticket_id, "notes": notes[-4000:]},
        mode=UpdateMode.MERGE,   # sirf notes badlo, baaki fields waise hi
    )
    return {"ticket_id": ticket_id, "note_added": True}


def get_my_tickets(user):
    """Sirf isi user ke tickets. Kisi aur ke kabhi nahi."""
    rows = table.query_entities("PartitionKey eq @user", parameters={"user": user})
    return [
        {"ticket_id": r["RowKey"], "title": r["title"], "category": r["category"],
         "priority": r["priority"], "status": r["status"], "created_at": r["created_at"],
         "notes": r.get("notes", "")}
        for r in rows
    ]


if __name__ == "__main__":
    print("1. Naya ticket:", t1 := create_ticket("testuser", "Network", "High", "VPN down", "Cannot connect"))
    print("2. Dobara same category:", create_ticket("testuser", "Network", "High", "VPN still down", "Same issue"))
    print("3. Note jodna:", add_ticket_note("testuser", t1["ticket_id"], "Error: Connection failed, gateway Zava-India"))
    print("4. Galat ticket ID:", add_ticket_note("testuser", "TKT-000000-XXXX", "test"))
    print("5. Doosre user ka ticket:", add_ticket_note("priya", t1["ticket_id"], "hack"))
    print("6. List:", get_my_tickets("testuser"))