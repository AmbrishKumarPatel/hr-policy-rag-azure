import json
from typing import Literal

from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool
from langchain_openai import AzureChatOpenAI
from pydantic import BaseModel, Field

import config
import tickets
from azure_clients import token_provider
from it_search import search_it_kb as _search_it_kb
from search import search as _search_hr
from datetime import datetime, timezone
from langgraph.types import interrupt

# ---------- Server pe rakha data (model ise badal nahi sakta) ----------
USERS = {"ravi": ["all"], "priya": ["all", "hr"]}
LEAVE = {
    "ravi": {"annual_leave_left": 12, "sick_leave_left": 5},
    "priya": {"annual_leave_left": 8, "sick_leave_left": 7},
}
IT_ADMINS = {"itadmin"}   # sirf ye log password reset approve kar sakte hai

def _current_user(config: RunnableConfig) -> str:
    """User hamara code config me deta hai. Model ise dekh ya badal nahi sakta."""
    return config["configurable"]["user"]


# ---------- Document grader (sirf kaam ke chunks rakho) ----------
grader_llm = AzureChatOpenAI(
    azure_endpoint=config.AZURE_OPENAI_ENDPOINT,
    azure_deployment=config.AZURE_OPENAI_CHAT_DEPLOYMENT,
    api_version=config.AZURE_OPENAI_API_VERSION,
    azure_ad_token_provider=token_provider,
    temperature=0,
)


class RelevantChunks(BaseModel):
    relevant_ids: list[int] = Field(description="IDs of chunks that directly answer the question")


grader = grader_llm.with_structured_output(RelevantChunks)


def keep_relevant(query, chunks):
    """Sirf wahi chunks rakho jo sawal ka seedha jawab dete hai."""
    if not chunks:
        return []
    listing = "\n\n".join(f"[{i}] {c['content'][:800]}" for i, c in enumerate(chunks))
    result = grader.invoke(
        "You check search results. Return the IDs of chunks that directly help answer "
        "the exact question. A chunk on a related but different topic is NOT relevant.\n\n"
        f"Question: {query}\n\nChunks:\n{listing}"
    )
    kept = [chunks[i] for i in result.relevant_ids if 0 <= i < len(chunks)]
    print(f"   [grader] kept {len(kept)}/{len(chunks)} chunks")
    return kept


# ---------- HR tools ----------
@tool
def search_hr_policy(query: str, config: RunnableConfig) -> str:
    """Search Zava HR policy documents: benefits, PerksPlus, health plans, employee handbook, job roles."""
    user = _current_user(config)
    hits = _search_hr(query, USERS[user], top=5)
    chunks = [{"source": h["source"], "page": h["page"], "content": h["content"]} for h in hits]
    chunks = keep_relevant(query, chunks)
    if not chunks:
        return json.dumps({"result": "NO_RELEVANT_DOCUMENTS"})
    return json.dumps(chunks)


@tool
def get_my_leave_balance(config: RunnableConfig) -> str:
    """Get the current user's remaining annual and sick leave days."""
    return json.dumps(LEAVE.get(_current_user(config), {"error": "No leave data"}))


# ---------- IT tools ----------
@tool
def search_it_kb(query: str, config: RunnableConfig) -> str:
    """Search Zava IT knowledge-base articles for troubleshooting steps
    (VPN, password, account lock, MFA, Outlook, Wi-Fi, Teams, slow laptop, software install, ticket priorities)."""
    hits = _search_it_kb(query, top=3)
    chunks = [{"article": h["article_id"], "section": h["section"], "content": h["content"]} for h in hits]
    chunks = keep_relevant(query, chunks)
    if not chunks:
        return json.dumps({"result": "NO_RELEVANT_DOCUMENTS"})
    return json.dumps(chunks)


@tool
def create_ticket(
    category: Literal["Network", "Account", "Email", "Hardware", "Software", "Other"],
    priority: Literal["High", "Medium", "Low"],
    title: str,
    description: str,
    config: RunnableConfig,
) -> str:
    """Create an IT support ticket for the current user.
    Use only when troubleshooting steps did not work, the KB says to raise a ticket, or the user asks for one."""
    return json.dumps(tickets.create_ticket(_current_user(config), category, priority, title, description))

@tool
def request_password_reset(reason: str, config: RunnableConfig) -> str:
    """Request a password reset for the current user's OWN account.
    It needs approval from the IT Service Desk. A password is never shown in chat."""
    user = _current_user(config)

    # ⏸ Graph yahin rukta hai jab tak IT admin faisla na de.
    # Resume par ye function shuru se dobara chalta hai, isliye iske PEHLE koi side effect nahi.
    decision = interrupt({"action": "password_reset", "user": user, "reason": reason[:300]})

    approver = decision.get("approver")
    if not decision.get("approved"):
        return json.dumps({"status": "rejected", "by": approver})

    # Code check: approver asli IT admin ho, aur khud apna approve na kare
    if approver not in IT_ADMINS or approver == user:
        print(f"   [AUDIT] password_reset user={user} REJECTED: '{approver}' is not an IT admin")
        return json.dumps({"status": "rejected", "reason": "Approver is not authorised"})

    # Asli company me yahan Entra ID / Microsoft Graph API se reset hota
    print(f"   [AUDIT] password_reset user={user} approved_by={approver} "
          f"at={datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC")
    return json.dumps({
        "status": "done",
        "message": "Temporary password sent by SMS to the registered phone. "
                   "It is never shown in chat. Change it at first login.",
    })

@tool
def get_my_tickets(config: RunnableConfig) -> str:
    """List the current user's IT tickets with their status."""
    return json.dumps(tickets.get_my_tickets(_current_user(config)))

@tool
def add_ticket_note(ticket_id: str, note: str, config: RunnableConfig) -> str:
    """Add new details (error message, steps tried, location) to one of the user's existing tickets."""
    return json.dumps(tickets.add_ticket_note(_current_user(config), ticket_id, note))


TOOLS = [search_hr_policy, get_my_leave_balance, search_it_kb, create_ticket,
         add_ticket_note, get_my_tickets, request_password_reset]