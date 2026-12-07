# Conversation memory

`DialogueManager` in `manager.py` owns one terminal session. `resolve()` returns
a `ResolvedRequest` or `Clarification`; it never executes a change. After the
engine executes, `remember()` saves successful read context. `/reset` clears it.

Try `Any conflicts in Act 3?`, `Only for the crown.`, `What about Act 2?`,
and `all props`. For slot filling, ask `Which props are needed?` then answer
`Act 2 Scene 2`. An explicit scope replaces the earlier scope. Answers complete
pending clarifications; a new complete operation replaces the pending request.

Failed reads preserve the last successful scope. Completed writes and approvals
are never reused as follow-up actions. Memory is private to this Python session,
not restored after exit. Arbitrary pronouns and paraphrases remain unsupported.
