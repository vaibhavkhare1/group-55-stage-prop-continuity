# Terminal interface

From the project root, run `python -m src.app` and type a question at `You:`.
Use `/help` for examples, `/reset` to clear conversation memory, and `/quit` to
exit. The terminal calls `DialogueManager.resolve` and `engine.handle`;
continuity checks and permissions stay in the existing engine and rules.

The default synthetic actor is the stage manager. Use `--role prop_master` or
`--role production_manager` to select another demo actor, and `--db PATH` to
use another database. Changes and audit records persist in the selected database.

Scope and filters can carry over to supported read follow-ups. Answers to
clarifications complete unfinished requests. Completed writes are never replayed
from memory. See `src/dialogue/README.md` for examples and limits.
