# Glossary

Every word the series has explained so far. Each folder's glossary has all the words from the videos before it, plus the new ones. The last folder has them all.

## New in video 1: Why AI guesses

| Word | What it means | In our shop |
|---|---|---|
| **Model** | A program that reads text and writes what is likely to come next, one small piece at a time. It doesn't look facts up. | Llama 3.2 (3B) on a laptop, behind our support assistant. |
| **Training** | How a model learned: by reading a huge amount of text before we ever used it. What it "knows" is a mix of everything it read, not our shop. | It read thousands of shop pages that say "30 days", so 30 felt likely. |
| **Token** | One small piece of text, often a word or part of a word. A model reads and writes tokens, and their count is how much it has to read. | "unworn" is two tokens: "un" + "worn". Our first prompt was 67 tokens. |
| **Prompt** | Everything the model reads before it answers: our instructions, any documents we add, and the customer's message. If a fact isn't in the prompt, the model can only guess it. | At first the prompt held only "You are the support assistant…" and the question. The returns rule wasn't in it. |
| **Grounding** | Putting your own facts into the prompt so the model answers from them instead of guessing. | Adding `rules.md` to the prompt turned "30 days" into "14 days". |
