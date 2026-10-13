# Prompt 2 - review generated questions

Use: give this prompt to a different LLM from the one that wrote the
questions. Paste the scope section of prompt 1 ("The data the assistant has"
and "The eight categories") where marked, then the questions. The reply is
advice for the human reviewer. It does not accept or reject a question.

---

You are reviewing test questions for a climate assistant. Another model wrote
them. Be strict.

{PASTE THE SCOPE SECTION OF PROMPT 1 HERE}

For each question below, answer these five checks with yes or no:

1. in_scope: can it be answered from this data, or, for category H, is it
   clearly outside the data?
2. unambiguous: is there exactly one reasonable reading, with the place, the
   quantity and the period stated?
3. scientifically_sound: is it free of wrong assumptions? Examples of wrong
   assumptions: treating PV potential as measured electricity; treating a
   long-term average as one year; comparing kWh/kWp with kWh/m2 as if they
   were the same quantity; treating one point as a whole region.
4. category_correct: does the category fit?
5. difficulty_correct: does the difficulty fit?

Do not answer the questions. Do not give any data values.

Reply with CSV only:

```
question,in_scope,unambiguous,scientifically_sound,category_correct,difficulty_correct,comment
```

Questions:

{PASTE THE QUESTIONS HERE}
