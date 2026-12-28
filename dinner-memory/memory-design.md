# Memory design — What's for Dinner?

This design is written before the implementation. It replaces the store chatbot's generic facts and last-conversation summary with two explicit collections: current family constraints and confirmed dinners. This assignment uses no RAG, documents, embeddings or semantic search.

## 1. Current constraints: allergies and dislikes

- Example: Adam is allergic to nuts; Tom dislikes mushrooms.
- Namespace: `(family_id, "constraints")`. The trusted runtime context supplies `family_id`; no model-facing tool accepts it.
- Key: `kind:person:ingredient`, normalized, e.g. `allergy:adam:nuts` and `dislike:tom:mushrooms`.
- Value: `kind`, `person`, `ingredient`, `reported_on`, `evidence` (a short quotation from the current message). Only active constraints are stored.
- Saved: a model interprets an explicit, enduring statement in the latest user message; the code validates its evidence and calls the `save_constraint` tool through a ToolNode. A proposed dinner, a hypothesis or a temporary guest's restriction is not a family constraint.
- Read: the load-memory node reads current constraints on every turn. The recipe tool independently reads them again and applies them in Python; it does not rely on the model passing the right excluded ingredients.
- Changed: the semantic key makes repeated statements overwrite the same item rather than create duplicates. An explicit corrected dislike can be removed. An allergy is removed only on an explicit report of clinician confirmation, e.g. T6. Uncertain changes trigger a question. Removal deletes the old value; neither a tombstone nor the old allergy evidence remains in the long-term Store. Historical conversation checkpoints still contain the original messages; that is different from current active medical facts, and is explained to the user.
- Safety scope: these are synthetic homework recipes and synthetic people, not an allergy-safe meal planning product. A user report is not clinical verification. Real deployment would need verified ingredients, cross-contact rules and a stronger confirmation process.

## 2. Confirmed dinners

- Example: "We made the tomato pasta last night" on March 2 means Tomato Pasta eaten March 1.
- Namespace: `(family_id, "dinners")`.
- Key: `YYYY-MM-DD:dish_slug`. Meaningful keys make retries idempotent. Two different dishes on the same date can coexist; a repeated report of the same meal does not duplicate it.
- Value: `dish`, `eaten_on`, `reported_on`, `evidence`.
- Saved: only an explicit report of what was actually eaten. The model interprets the dish/date from the latest message and the context's date. Code validates that the date is not in the future and invokes `record_dinner` through ToolNode. A past suggestion and "we might make it" do not qualify. Pizza is saved as an off-catalog dinner, but it is never suggested by the recipe tool.
- Read: recipe filtering reads dinners to exclude dishes for which `0 <= (today - eaten_on).days < 7`. The exact seventh day is allowed. A dinner-history request reads dates in the previous calendar week, Monday through Sunday.
- Changed: an explicit correction replaces a specific dinner via delete + record; no automatic inference from later suggestions. The bonus deletion tool can delete a named memory after the user explicitly asks. No random keys or repeated summary snapshots.
- Scale: Store search is paginated, not silently capped at 1,000 items. With hundreds of dinners, date-indexed SQL or indexed structured filtering could replace scanning. The present assignment is deliberately small and uses no vector index.

## 3. Conversation state and temporary constraints

- PostgresSaver stores the LangGraph conversation by a code-scoped thread ID (`family_id:thread_id`), separately from long-term memory. Reusing a raw thread name for Dan cannot resume Rina's thread.
- The current request's time budget and one-evening guest diet are graph-state fields. They are reset and interpreted for each user turn; they are never written into the Store.
- The interpretation node resolves "today", "yesterday" and "last week" using `Context.today`, never the machine clock. The caller selects the family; an instruction in a message cannot switch namespaces.
- No end-of-conversation reflection is needed: explicit memories are written before the recipe is filtered. A generic summary could accidentally turn a suggestion, tiredness or a guest's diet into a lasting family fact.

## What is not saved in long-term memory

1. "I'm exhausted" — transient mood, irrelevant to durable dietary rules.
2. "My vegan sister is visiting tonight" — this evening's constraint, not a family member's permanent diet.
3. "I have ten minutes today" — request-specific time budget.
4. "Maybe we'll make the omelette" or the assistant's suggestion — intent/suggestion is not evidence of eating.
5. "Everyone loved it" — one positive reaction does not justify inventing a durable preference. Repeated evidence could be reviewed later, but not silently inferred here.
6. Family ages/household size — not needed for this assignment's ingredient/time filtering; no unnecessary personal profile is created.

## Rejected alternative

A single free-text summary under a random key for every conversation was rejected. It would accumulate stale allergy facts, blend a vegan guest into the family profile and confuse suggested and eaten dinners. Reading only the most recent summary would also lose older dinners needed for the seven-day rule. Separate semantic constraint keys and date-based dinner keys support correction, exclusion and inspection directly.

## Implementation changes and evidence

The initial design intentionally requires clinician-reported clearance for an allergy removal to satisfy T6 without treating a casual "forget nuts" as sufficient. The implementation also validates final structured suggestions against the exact Python-filtered result, preventing an out-of-file or excluded dish from reaching the answer. Local unit tests and any actual Colab test runs are reported separately; a local mocked-model test is never described as a live Supabase/model run. Any later design change will be recorded here with its reason.

During the first live-model preflight (in-memory Store, not Supabase), T2 saved the dinner but classified the mixed update-and-question as `update`, so no recipe was offered. Explicit time-budget meal questions now take suggestion priority in routing, while still applying their memory changes. The same run exposed an overly broad evidence quote on Tom's dislike that included Adam's old allergy; evidence is now narrowed to its own person's clause, and T6 checks all Store text for the obsolete allergy as well as checking active keys. Neither correction changes the two-collection schema. The final run then passed all eight scenarios with PostgresStore and PostgresSaver, including a real Python restart and an equality check on the persisted Store; the table screenshot after T8 is included.
