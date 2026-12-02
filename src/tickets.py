import uuid
from datetime import datetime, timezone

from azure.data.tables import TableServiceClient
import config
from azure_clients import credential

CATEGORIES = ["Network", "Account", "Email", "Hardware", "Software", "Other"]
PRIORITIES = ["High", "Medium", "Low"]

service = TableServiceClient(endpoint=config.AZURE_STORAGE_TABLE_ENDPOINT, credential=credential)
table = service.create_table_if_not_exists("tickets")


def create_ticket(user, category, priority, title, description):
    """User ke naam pe naya ticket banata hai."""
    # Model galat value bheje to yahin rok do (code wala hard control)
    if category not in CATEGORIES:
        return {"error": f"Category must be one of {CATEGORIES}"}
    if priority not in PRIORITIES:
        return {"error": f"Priority must be one of {PRIORITIES}"}

    ticket_id = f"TKT-{datetime.now(timezone.utc):%y%m%d}-{uuid.uuid4().hex[:4].upper()}"
    table.create_entity({
        "PartitionKey": user,          # har user ka alag partition
        "RowKey": ticket_id,
        "category": category,
        "priority": priority,
        "title": title[:200],
        "description": description[:2000],
        "status": "Open",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    return {"ticket_id": ticket_id, "status": "Open", "priority": priority}


def get_my_tickets(user):
    """Sirf isi user ke tickets. Kisi aur ke kabhi nahi."""
    rows = table.query_entities("PartitionKey eq @user", parameters={"user": user})
    return [
        {"ticket_id": r["RowKey"], "title": r["title"], "category": r["category"],
         "priority": r["priority"], "status": r["status"], "created_at": r["created_at"]}
        for r in rows
    ]


if __name__ == "__main__":
    print(create_ticket("ravi", "Network", "Medium", "VPN not connecting",
                        "Zava Connect shows Connection failed after restart."))
    print(create_ticket("ravi", "Printer", "Low", "Test", "Wrong category test"))
    print("Ravi:", get_my_tickets("ravi"))
    print("Priya:", get_my_tickets("priya"))