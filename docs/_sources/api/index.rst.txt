API Reference
=============

The reference of the ``nenv`` library, the built-in agents, the built-in opponent models and the domain generator,
generated from the docstrings.

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Package
     - Content
   * - :doc:`core`
     - Issues, bids, preferences, bid space, actions, the agent interface, sessions and tournaments.
   * - :doc:`opponent_models`
     - The opponent model interface, the estimated preferences and the built-in opponent models.
   * - :doc:`loggers`
     - The logger interface and the built-in loggers.
   * - :doc:`pairing_schemes`
     - The pairing scheme interface, ``RoundRobin`` and ``OneVsAll``.
   * - :doc:`utils`
     - Tournament configuration, log tables, move analysis, graphs and process management.
   * - :doc:`agents`
     - The built-in agents.
   * - :doc:`domain_generator`
     - The domain generator and the domain catalog.

.. toctree::
   :hidden:

   core
   opponent_models
   loggers
   pairing_schemes
   utils
   agents
   domain_generator
