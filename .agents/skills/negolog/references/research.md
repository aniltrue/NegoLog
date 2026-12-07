# Research protocol

Goal: ground every design suggestion in what is already known, without burying the user in text.

## Order of sources

1. **This repository**: `catalog.py --search <term>`, [strategies.md](strategies.md), the code graph
   (`negolog-graph`), the class docstrings (they cite the original papers), `docs/_sources/`.
2. **[literature.md](literature.md)**: findings by topic, with confidence markers.
3. **Web** (if the tool can search): Google Scholar / Semantic Scholar / arXiv / DBLP with the queries below; ANAC
   pages (<https://anac.cs.brown.edu/>, past editions linked from the overviews); agent source code in Genius,
   GeniusWeb and the ANL repositories (e.g. `autoneg/negmas-geniusweb-bridge`); NegMAS docs for ANAC history.
4. If there is no web access: say what you would check and give the best answer from 1-2, labeled as unverified.

Useful queries: `"automated negotiation" <technique>`, `ANAC <year> agent <name>`, `"bilateral negotiation"
"opponent model" <idea>`, `"alternating offers" reinforcement learning`, `negotiation LLM alternating offers utility`.

## Rules

- Cite as *Author (Year), short title, venue* + link/DOI when known, and the NegoLog file that implements it.
- Do not invent papers, numbers, parameter values or rankings. If you are unsure, say "[unverified]".
- For a **re-implementation** of a published agent/model: follow the paper; where the paper is silent, follow the
  authors' code; a newer version by the same authors may replace older values. Do not "fix" or critique the paper's
  assumptions silently - report differences instead. If too much is unspecified, recommend not implementing it.
- For a **new design**: present 1 recommended approach (+ at most 1-2 alternatives in one line each), why, and what
  built-in agent/model is closest so the user can start from it.

## Output shape for a research answer

```
Recommendation: <one or two sentences>
Closest existing work: <component (path)> - <paper>; <component> - <paper>
Why: <2-4 bullets with the key findings>
Open question for you: <only if a decision depends on it>
```

Keep it to this unless the user asks for a full review.
