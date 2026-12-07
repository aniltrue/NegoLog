Tutorials
=========

These tutorials show how to extend NegoLog step by step. Each tutorial is self-contained, but they build on each
other in the order below. The examples run from the repository root after :doc:`../getting_started/quickstart`.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Tutorial
     - You will learn
   * - :doc:`first_agent`
     - Implement a time-based agent with a bidding and an acceptance strategy, and run it in a tournament.
   * - :doc:`agent_with_opponent_model`
     - Use an opponent model in your strategy to offer better bids for the opponent.
   * - :doc:`learning_agent`
     - Learn from the previous sessions with the same opponents (repeated negotiation) via the agent storage.
   * - :doc:`opponent_model`
     - Implement an opponent model, evaluate it directly in Python, and compare it with the built-in models in a
       tournament.
   * - :doc:`logger`
     - Write a logger with the session and tournament callbacks, logger dependencies and session data.
   * - :doc:`pairing_scheme`
     - Decide which agents negotiate with each other via a custom pairing scheme.
   * - :doc:`log_analysis`
     - Analyze the logs with pandas, build a dataset of offers, and replay a tournament with new opponent models.
   * - :doc:`domain_generation`
     - Generate domains with the desired size, opposition and balance score, create a domain from your own profiles,
       and use them in a tournament.
   * - :doc:`python_api`
     - Run tournaments and single sessions from your own Python scripts.

Where to put your code
----------------------

Your components do not need to be inside NegoLog's packages. Put them in any importable module, e.g., in the
repository root:

.. code-block:: text

   NegoLog/
   ├── my_agent.py             ← class MyAgent
   ├── my_opponent_model.py    ← class MyFrequencyOpponentModel
   ├── my_logger.py            ← class ConcessionLogger
   └── run.py

and refer to them by their **full import path** in the configuration, e.g., ``my_agent.MyAgent``. The built-in
components are referred to by their class names only.

For a larger project, you can organize your components as a package (e.g., ``my_research/agents/my_agent.py`` →
``my_research.agents.my_agent.MyAgent``).

.. note::

   Loading a component by its import path executes its Python code. Use only trusted code.

.. tip::

   Give your component class a docstring. The Web UI shows its first paragraph as the help tip of the component
   automatically. Keep that paragraph a short summary (2-4 sentences) and put the details into the next paragraphs.
   A bold title, e.g., ``**MyAgent by Name**:``, becomes the title of the help tip; reStructuredText markup and
   citations (e.g., ``[Author2024]_``) are shown as plain text.

   .. code-block:: python

      class MyAgent(nenv.AbstractAgent):
          """
              **MyAgent by Name**:
                  MyAgent concedes linearly over time and accepts an offer above its target utility. [Author2024]_

                  The details of the bidding and acceptance strategies...
          """
