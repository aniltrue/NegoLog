NegoLog
=======

.. rst-class:: nl-tagline

**An integrated Python-based automated negotiation framework with enhanced assessment components.**

NegoLog is a framework for **bilateral automated negotiation**. Two agents exchange offers over a negotiation domain
until they reach an agreement or the deadline. NegoLog runs the negotiation tournaments, lets you develop your own
agents, opponent models and analyses, and logs every step of the negotiations for an in-depth evaluation.

.. image:: _static/workflow.png
   :class: nl-workflow
   :alt: Two agents exchange offers in a negotiation session under a protocol and a deadline; each agent uses opponent
         preference estimators; loggers evaluate the process, the outcome and the estimators.
   :width: 100%

.. raw:: html

   <div class="nl-cards">
     <a class="nl-card" href="getting_started/installation.html">
       <strong>Install</strong><span>Set up NegoLog with Python 3.12 in a virtual environment.</span>
     </a>
     <a class="nl-card" href="getting_started/quickstart.html">
       <strong>Quickstart</strong><span>Run your first tournament and read its results in a few minutes.</span>
     </a>
     <a class="nl-card" href="tutorials/index.html">
       <strong>Tutorials</strong><span>Develop agents, opponent models, loggers and pairing schemes step by step.</span>
     </a>
     <a class="nl-card" href="api/index.html">
       <strong>API Reference</strong><span>All classes of <code>nenv</code>, the built-in agents and opponent models, and the domain generator.</span>
     </a>
   </div>

Features
--------

- **nenv** (**N**\ egotiation **ENV**\ ironment): An easy-to-use negotiation library to develop agents, opponent
  models and analyses.
- **Scalable & reproducible tournaments**: Parallel sessions, *replay* & *continue* options, customizable pairing
  schemes, per-session seeds and validated YAML configurations.
- **38 built-in agents** (ANAC agents and baselines) and **13 opponent models** to compare against.
- **Opponent model assessment independent of the strategies**: The opponent models observe the received offers from
  the perspective of the agents, so their estimation performance can be evaluated without using them in a strategy.
- **Loggers**: Callback-based analysis and visualization modules for the *negotiation process*, *negotiation
  outcome* and *preference estimation*, including statistical significance tests between the agents or the opponent
  models and their correlations with the domain characteristics. Writing your own logger takes a few methods.
- **Analysis-ready logs**: Session and tournament logs in CSV, Parquet or Excel, which can be loaded as
  `pandas <https://pandas.pydata.org/>`_ data frames.
- **Domain generator & Web UI**: Generate negotiation domains with the desired size, opposition and balance (one by
  one or as a bundle of all combinations via a YAML file), configure, run and monitor tournaments in your browser.

.. note::

   This documentation is for **NegoLog 2.0**, which is a major revision of 1.0.2. See :doc:`changelog` for the
   differences and the migration notes.

.. toctree::
   :caption: Getting Started
   :maxdepth: 2
   :hidden:

   getting_started/installation
   getting_started/quickstart
   getting_started/concepts

.. toctree::
   :caption: User Guide
   :maxdepth: 2
   :hidden:

   user_guide/configuration
   user_guide/results
   user_guide/components
   user_guide/domains
   user_guide/web_ui

.. toctree::
   :caption: Tutorials
   :maxdepth: 2
   :hidden:

   tutorials/index
   tutorials/first_agent
   tutorials/agent_with_opponent_model
   tutorials/learning_agent
   tutorials/opponent_model
   tutorials/logger
   tutorials/pairing_scheme
   tutorials/log_analysis
   tutorials/domain_generation
   tutorials/python_api

.. toctree::
   :caption: Reference
   :maxdepth: 2
   :hidden:

   api/index
   troubleshooting
   changelog
   citation

Citation
--------

If you use NegoLog in your research, please cite our `IJCAI 2024 Demo Track paper
<https://doi.org/10.24963/ijcai.2024/998>`_. See :doc:`citation`.
