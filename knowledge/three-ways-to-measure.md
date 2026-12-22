# Three ways to measure

By Aventure Cloud

- **Human evaluation** — people grade with rubrics. Slowest, most expensive, highest quality: the gold standard and source of truth. It does not scale to thousands or hundreds of thousands of interactions a day, so use it to guide the other methods.
- **Code-based metrics** — deterministic checks (valid JSON, ZIP format, required fields, keywords, response time, word count). Cheap, fast, objective — and blind to meaning.
- **LLM judges** — automate humanlike grading of subjective qualities such as helpfulness and escalation accuracy, using a prompt, context, and a clear rubric with acceptable and not-acceptable examples.

Decision rule: if a metric can be evaluated objectively, do not use an LLM judge for it. Start with human evaluation on a small set, then scale with judges thoughtfully.
