"""Password reset approval ka demo.

Employee (terminal 1):
    python approval_demo.py ask ravi pw1 "I forgot my password. Please reset it."
IT admin (alag terminal, kabhi bhi baad me):
    python approval_demo.py pending ravi pw1
    python approval_demo.py approve ravi pw1 itadmin
    python approval_demo.py reject  ravi pw1 itadmin
"""
import sys

from helpdesk_graph import chat, decide, pending_approvals

command, user, session = sys.argv[1], sys.argv[2], sys.argv[3]

if command == "ask":
    print("->", chat(user, sys.argv[4], session))
elif command == "pending":
    print("Pending:", pending_approvals(user, session))
elif command in ("approve", "reject"):
    approver = sys.argv[4]
    if not pending_approvals(user, session):
        print("Is thread me koi approval pending nahi hai.")
    else:
        print("->", decide(user, session, approver, approved=(command == "approve")))
else:
    print("Use: ask | pending | approve | reject")