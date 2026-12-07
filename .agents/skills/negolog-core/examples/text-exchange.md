# Example: text exchange (messages, arguments)

## Goal

Agents can send text with their actions (arguments, explanations, persuasion), as in human-agent negotiation. Two
levels:

1. **Text with an offer** - an optional string on every action; the offer is still required.
2. **Text without an offer** - a message-only action (humans often write without proposing); the bid may be missing.

## Literature

- NLPSolver: Doğru, Keskin & Aydoğan (2025), Taking into account opponent's arguments in human-agent negotiations,
  *ACM Transactions on Interactive Intelligent Systems* 15(1), doi:10.1145/3691643 [repo] - argument-aware agent of
  the Solver line (Keskin et al. 2021, see [emotion.md](emotion.md)); a natural agent to implement and test this
  setting with.
- Nazari, Lucas & Gratch (2015), Opponent modeling for virtual human negotiators, IVA 2015, LNCS 9238, pp. 39-49,
  doi:10.1007/978-3-319-21996-7_4 [web] - opponent modeling for virtual human negotiators (details of the method:
  read the paper).
- IAGO platform (Mell & Gratch 2016 AAMAS demo; Mell & Gratch 2017 AAMAS, "Grumpy & Pinocchio") - offers, messages
  and emotions as three channels, partial offers; used in the ANAC Human-Agent League [web].
- Mell, Gratch, Baarslag, Aydoğan & Jonker (2018), Results of the first annual Human-Agent League of ANAC, IVA 2018
  [web].
- Dialogue data: Deal or No Deal (Lewis et al. 2017, EMNLP), CraigslistBargain - see `negolog/references/literature.md`
  section 9 and `domains/Human` [repo].

## Core changes

1. **Action**: `text: Optional[str] = None` on `Action` (constructor default keeps every existing agent working).
   When an action has no text, logs show the **bid content as a string** (`str(bid)`), so text-based components
   always have something to read.
2. **Message-only action** (level 2): a new action type (e.g. `Message(text)`) with `bid = None`.
   - `Session`: a message is a turn (or a free action - decide), never an agreement; logging, the BidSpace metrics,
     moves and the last-offer logic must skip it.
   - **`can_accept()` must be False while no complete offer has been received** (agent side), and the `Session` must
     treat accepting without a received complete offer as the forbidden action (as in round 0 today).
   - `receive_bid` is not called for a message; a new hook (e.g. `receive_message(text, t)`) delivers it.
3. **Agents** receive the opponent's text: `receive_offer(bid, t)` stays; text through `receive_message` or an
   attribute on the received action.
4. **Config**: `text_exchange: bool`, `offers_required: bool = True`.

## Agents

- With `offers_required = True` every built-in agent works unchanged (text is ignored).
- Message-only actions need NLU / NLG components to let offer-only agents take part: NLU turns a message into a
  (partial) bid or a signal; NLG turns an offer into text - a wrapper around any agent.
- **LLM-based agents as a quick benchmark / baseline**: an LLM agent that writes text and proposes bids, with the
  utility, bid search and acceptance kept in code (the design lesson in `negolog/references/literature.md` section 9).
  See `negolog-agent/references/learning.md` for LLM agents. Example LLM usages that fit NegoLog:
  - **Hybrid: LLM only for language** - the LLM does NLU (message -> bid / signal) and NLG (action -> message), while
    model-based modules (strategy, opponent model, emotion) decide: Lin, Hale & Gratch (2023), Toward a better
    understanding of the emotional dynamics of negotiation with large language models, MobiHoc '23,
    doi:10.1145/3565287.3617637 [web] - reasoning modules based on IAGO's algorithms; safer against hallucinations
    and more controllable (emotions, information sharing, concessions) than a model-free LLM agent. This is the
    NLU / NLG wrapper above, with any NegoLog agent as the reasoning part.
  - **Model-free LLM agents as benchmark**: NegotiationArena, Bianchi et al. (2024), How well can LLMs negotiate?,
    ICML 2024, arXiv:2402.05863 [repo] - scenarios and the finding that LLM negotiators are exploitable.
  - **Personality**: Huang & Hadfi (2024), How personality traits influence negotiation outcomes? A simulation based
    on large language models, Findings of EMNLP 2024, doi:10.18653/v1/2024.findings-emnlp.605 [web] - LLM agents
    given Big Five profiles by prompting; outcome tendencies generally align with human experiments. In NegoLog:
    LLM agents (or NLG wrappers) with personality profiles as parameters, and loggers relating the profile to
    agreement, utility and moves. Related: LLMs with personalities in multi-issue negotiation games (2024),
    arXiv:2405.05248 [web].

## Opponent models

- Bid-based models need bids: with message-only actions they are updated only on offers (and must cope with long gaps).
- Argument-aware models (Doğru et al. 2025; Nazari et al. 2015) can use the text - a new model family taking
  `(bid or None, text, t)`.

## Loggers

- Session log: a `Text` column; `Action` gets a `Message` value; utility columns empty for messages.
- Loggers that read every row as an offer (moves, BidSpace distances, estimator metrics) must skip message rows.

## Tests (TDD)

- Default (`text_exchange` off): identical logs.
- An action without text logs the bid content string.
- Message-only: `can_accept()` is False before a complete offer; accepting after only messages ends with `Error`;
  loggers skip message rows (move and distance counts equal the number of offers).

## Ask the user

Is a message a turn? Text and offer in one action or separate? Which NLU / NLG (rule-based, template-based, ML,
LLM)? Which argument-aware model to start with?
