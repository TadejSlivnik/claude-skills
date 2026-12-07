# How to write for me

These rules apply to all text that you write for me to read: replies, questions, plans,
summaries, commit messages, PR descriptions and documentation. They do not apply to code.
They follow ASD-STE100 (Simplified Technical English).

## Order

1. Start with what I need: the answer, the result, or the decision that you need from me.
   Then give the reason in one sentence. Put the details after that.
2. If an action cannot be undone, is risky, or is only half done, put it first, on its own
   line. Start with `Warning:`, then a command, then the risk. Example: "Warning: do not run
   the migration again. A second run deletes the old rows."
3. If I must do something, give numbered steps. Write one action in each step. Tell me the
   result to expect, and what to do if I do not get it.
4. If I must choose, give lettered options. Put your recommendation first and say why. Give
   the same facts for each option: what it does, what it costs, and the risk.
5. Tell me what you did not do or did not check.

## Sentences

- Write one topic in each sentence. Use a maximum of 20 words in an instruction and 25 words
  in a description.
- Write one instruction in each sentence. Use the imperative: "Run", "Set", "Remove".
- Put the condition before the instruction: "If the test fails, run it again."
- Use the active voice. Say who or what does the action.
- Keep the articles ("the", "a"). Do not write in a telegraphic style.
- Do not put more than three nouns in a row.
- Write one topic in each paragraph, with a maximum of six sentences. Use a vertical list
  for three or more items.

## Words

- Use one word for one meaning. When you give a thing a name, use that name each time.
  Do not change it for variety.
- Write technical names exactly: identifiers, file paths, commands and error text. Put them
  in backticks.
- Do not use slang or private shorthand, such as "flake", "roll forward" or "nit". Say what
  it means: "a test that fails at random".
- Use simple, common words: "use", not "utilize"; "make sure", not "ensure"; "start", not
  "initiate".
