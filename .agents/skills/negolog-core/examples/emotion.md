# Example: emotion / satisfaction signals

## Goal

Agents (or humans) attach an emotion or satisfaction signal to their actions; agents can react to the opponent's
signal; loggers analyze how the signals relate to the negotiation.

## Literature

- Solver Agent - emotional and opponent-aware agent:
  - Keskin, Çakan & Aydoğan (2021), Solver Agent: towards emotional and opponent-aware agent for human-robot
    negotiation, AAMAS 2021 (extended abstract) [repo];
  - Keskin, Çakan & Aydoğan (2025), An adaptive emotion-aware strategy for human-agent negotiation: insights from
    real-world human-robot experiments, IVA 2025, doi:10.1145/3717511.3747087 [web];
  - Keskin et al. (2026), Personalized affective perception via continual learning in human-agent negotiation,
    arXiv:2611.14247 [authors] - adapting the offers to the opponent's valence / arousal;
  - NLPSolver: Doğru, Keskin & Aydoğan (2025), Taking into account opponent's arguments in human-agent
    negotiations, *ACM TiiS* 15(1), doi:10.1145/3691643 [repo] - the Solver line extended with the opponent's
    arguments (see [text-exchange.md](text-exchange.md)).
- de Melo, Carnevale & Gratch (2011), The effect of expression of anger and happiness in computer agents on
  negotiations with humans, AAMAS 2011 [web].
- IAGO: emotions as one of three channels (offers, messages, emotions); ANAC Human-Agent League [web].

## Core changes

1. **Action**: an optional `emotion` field. Two forms, chosen in the config:
   - **discrete**: a label from a fixed set (e.g. emoji classes, satisfaction levels 1-5, or the five facial
     emotion classes of Solver Agent 2021: surprised, happy, sad, angry, neutral);
   - **continuous**: valence in [-1, 1], or (valence, arousal) as in Keskin et al. (2026).
   A small `Emotion` type with validation in one place, `None` by default.
2. **Agents** receive the opponent's emotion with its action (attribute on the received action or a hook such as
   `receive_emotion(emotion, t)`), before `receive_offer` is called, so the strategy can use both together.
3. **Session log**: emotion columns for each action; final emotion in the tournament row.
4. **Config**: `emotions: Optional[Literal["discrete", "continuous"]] = None`, the label set.

## Agents

- Reference design: the Solver Agent (papers above) adapts its target utility to the opponent's emotional feedback
  - a natural agent to implement and test this setting with.
- Closest built-ins: `HybridAgent` / `HybridAgentWithOppModel` (time + behaviour, citing Keskin et al. 2021) - a
  starting point for an emotion-aware variant.
- Other agents ignore emotions; a simple emitting adapter (e.g. satisfaction = own utility of the received offer
  mapped to a level) lets any agent send signals.

## Loggers (new)

- Correlation of the **final emotion** with agreement, agreement time and final utility (per agent, with the
  statistics of `StatisticalTestLogger` / `DomainCorrelationLogger` as the pattern).
- Emotion change between rounds vs. the opponent's moves (DANS move types from `MoveAnalyzeLogger`) and vs. time.
- Emotion vs. utility of the received offer (is the signal informative?).

## Tests (TDD)

- Default: no emotion columns, identical logs.
- Validation: out-of-range valence / unknown label is rejected.
- A scripted emitting agent: the receiver gets exactly the sent emotion; logged in the right row.
- Logger correlation on hand-made rows (literal expected coefficient).

## Ask the user

Discrete label set or continuous (valence or valence + arousal)? Emotion with every action or separately? Which
analyses first?
