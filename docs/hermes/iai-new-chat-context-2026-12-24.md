# New chats answered an earlier chat's question, 2026-12-24

**Symptom.** A question in a new chat was answered with the topic of the previous chat. A session export showed the correct note was supplied, next to a list naming the earlier question.

**Cause.** On a chat's first turn the COMPANION recall hook adds `iai-mcp session-start`. iai 3.3.0 fills "Most recent work", "Topic communities" and "Key memories" with snippets of 40 to 120 characters from past messages and studied notes, chosen without reference to the new question.

**Change.** `scripts/iai/stage_new_chat_330.py` stages a hook that drops those three sections in a new chat, unless the message looks back ("where did we leave off", "continue", "what were we working on"). Standing orders, session continuity, identity, critical facts and later turns are unchanged. iai still stores everything, and vault recall and the memory tools still work.

**Checked.** The staged hook ran against session-start text rendered by native iai 3.3.0 from synthetic chats. The earlier question was present with the installed hook and absent with the staged one. Dropping only "Most recent work" was not enough.

**Limits.** A look-back phrased in words the hook does not recognise starts without the snippets. After deployment the installed hook hash is `1f533130bc0856fdfbd6850da7db1edb498c7dab44b97ea9751fb610df2f1e07`, so `stage_query_330.py` and the draft in #100 refuse it until they are updated.
