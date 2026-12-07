Custom Pairing Schemes
======================

A **pairing scheme** decides which agents negotiate with each other, in which domains and on which side. NegoLog
provides ``RoundRobin`` (default) and ``OneVsAll`` (see :doc:`../user_guide/configuration`). For other experimental
designs, write your own scheme.

The interface
-------------

A pairing scheme extends :class:`~nenv.PairingScheme.AbstractPairingScheme.AbstractPairingScheme` and implements
``generate(config)``. It returns a list of **negotiation combinations**:

.. code-block:: python

   (AgentA class, AgentB class, domain name, repeat suffix)

- ``config`` is the validated :class:`~nenv.utils.TournamentConfig.TournamentConfig`. ``config.agents`` contains
  the agent **classes** in the configured order, and ``config.domains`` the domain names.
- The **repeat suffix** separates the session logs of the repetitions. ``self.repeat_suffixes(config)`` provides them
  (``["", "_repeat2", ...]`` for ``repeat: 2``).
- Each combination must be unique, since the session log file name is generated from the agent names, the domain name
  and the repeat suffix.
- ``shuffle`` is applied after ``generate``, so you do not need to handle it.

Example: The first agent always starts
--------------------------------------

The scheme below evaluates the first agent against each other agent, but only as AgentA (i.e., it always makes the
first offer with *profileA*). Save it as ``my_pairing_scheme.py``:

.. code-block:: python

   from typing import List

   from nenv.PairingScheme import AbstractPairingScheme, NegotiationCombination


   class FirstAgentStarts(AbstractPairingScheme):
       """
           The first agent negotiates with each other agent in each domain, always as AgentA (i.e., it always makes
           the first offer with profileA).
       """

       def generate(self, config) -> List[NegotiationCombination]:
           combinations = []

           target_agent, *other_agents = config.agents

           for domain in config.domains:
               for other_agent in other_agents:
                   for repeat_suffix in self.repeat_suffixes(config):
                       combinations.append((target_agent, other_agent, domain, repeat_suffix))

           return combinations

Use it via its import path:

.. code-block:: console

   python run.py --agents HardHeaded BoulwareAgent ConcederAgent --domains S_OppMed_BalLow_1 \
       --deadline-round 50 --repeat 2 --pairing-scheme my_pairing_scheme.FirstAgentStarts \
       --result-dir results/first_agent_starts

The tournament runs four sessions: HardHeaded vs. Boulware and HardHeaded vs. Conceder, twice each.

More ideas
----------

- **Domain-specific opponents**: Pair the agents differently in each domain.
- **Curriculum**: Order the combinations from small to large domains (keep ``shuffle: false``).
- **Subsampling**: For a large number of agents, sample a fixed number of opponents for each agent with
  ``random.sample`` (the tournament seed is already set when ``generate`` is called).

The pairing schemes are also listed in the :doc:`../user_guide/web_ui`, and your own scheme can be selected by its
import path.

Next: :doc:`log_analysis`.
