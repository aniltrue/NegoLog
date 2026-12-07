Negotiation Domains
===================

NegoLog includes 719 negotiation domains in ``domains/``: 576 generated domains and 143 domains from the competitions,
frameworks and datasets of the literature. Their information (size, number of issues, opposition, balance score,
Nash & Kalai points, etc.) and a description are listed in the domain catalog, ``domains/catalog.xlsx``.

Besides the opposition and the balance score, the catalog and ``specs.json`` report two measures of the literature.
They are only informative: the generator does not take them as constraints.

- **Conflict level** (``ConflictLevel``): The ratio of the bid pairs whose utilities change in opposite directions for
  the two profiles, as in NegMAS (Mohammad et al., 2021). 1 means a zero-sum domain, 0 the same preferences. NegMAS
  samples at most 10000 pairs; NegoLog counts all pairs (``BidSpace.calculate_conflict_level``).
- **Balance values** (``BalanceValueA``, ``BalanceValueB``) and **similarity score** (``BalanceSimilarity``): The
  lowest utilities that MiCRO concedes to when both sides concede one bid at a time, and their largest distance to
  the Nash point (de Jonge, 2022). A low similarity score means that the simple rank-based strategies such as MiCRO
  are already near-optimal in the domain (``BidSpace.calculate_balance_values``,
  ``BidSpace.calculate_balance_similarity``).

References:

- Yasser Mohammad, Shinji Nakadai, and Amy Greenwald. 2021. NegMAS: A Platform for Automated Negotiations. In PRIMA
  2020: Principles and Practice of Multi-Agent Systems. Springer, Cham, 343-351.
  https://doi.org/10.1007/978-3-030-69322-0_23
- Dave de Jonge. 2022. An Analysis of the Linear Bilateral ANAC Domains Using the MiCRO Benchmark Strategy. In
  Proceedings of IJCAI-22, 223-229. https://doi.org/10.24963/ijcai.2022/32

Generated domains
-----------------

The generated domains are a benchmark set of synthetic domains covering each combination of the following
properties:

.. list-table::
   :header-rows: 1
   :widths: 20 20 60

   * - Property
     - Name part
     - Classes
   * - Noise
     - ``NoNoise_``
     - Profiles without or with random noise. Only the domains without noise state it in their names.
   * - Domain size
     - ``S``, ``M``, ``L``, ``XL``
     - Small (100 - 1500 bids), medium (2000 - 10000 bids), large (10001 - 30000 bids), extra-large (> 30000 bids,
       targeting 40000 - 50000).
   * - Opposition
     - ``OppLow``, ``OppMed``, ``OppHigh``
     - Low (0.0 - 0.2), medium (0.2 - 0.4), high (0.4 - 0.6).
   * - Balance score
     - ``BalZero``, ``BalLow``, ``BalMed``, ``BalHigh``
     - Absolute balance score of zero (<= 0.001), low (0.03 - 0.1), medium (0.1 - 0.2), high (>= 0.2).
   * - Reservation
     - ``_RvEq``, ``_RvA``, ``_RvB``
     - Equal reservation values (target 0.35 for both), favouring A (target A 0.5, B 0.2) or favouring B (target
       A 0.2, B 0.5). Without this part, the domain has no reservation bid.

Each combination has three samples (e.g., ``S_OppLow_BalZero_1``, ``S_OppLow_BalZero_2`` and ``S_OppLow_BalZero_3``)
generated with different seeds. A sample of each combination also has three reservation variants (e.g.,
``S_OppLow_BalZero_1_RvA``): they are generated with the same seed, so their profiles are the same as the sample, and
only their reservation bids differ. If the reservation targets cannot be reached with the first sample, the next
sample is used (a fourth sample is generated when needed).

The generated domains are grouped by size into the :ref:`namespaces <namespaces>` ``Small``, ``Medium``, ``Large``
and ``XLarge``; the domains without noise are in the sub-namespaces of ``NoNoise`` (e.g., ``NoNoise/Small``). For
example, ``domains: ["NoNoise/Small"]`` adds the 72 small domains without noise, and ``domains: ["NoNoise"]`` adds all
288 domains without noise. The domain names are kept, so a domain can still be given by its name alone.

The ``Description`` column of the catalog (also ``Description`` in ``specs.json``) explains each domain, e.g.:

.. code-block:: text

   No noise; small size (100-1500 bids); low opposition (0.0-0.2); zero balance (abs. balance score <= 0.001);
   reservation favours A (target A 0.50, B 0.20), same profiles as NoNoise_S_OppLow_BalZero_1; sample 1, seed 0.

Literature and competition domains
----------------------------------

These domains are converted from their original sources into the NegoLog format; their opposition and balance score
are measured by ``BidSpace`` as for the generated domains, and their ``Description`` cites the source (competition,
framework or paper, the original files or scenario) and what is adapted. They are grouped into
:ref:`namespaces <namespaces>` next to the namespaces of the generated domains:

.. code-block:: text

   domains/
   ├── ANAC/            ← 2010, 2011, 2012, 2013, 2015, 2016 and 2022 (a sub-namespace for each year)
   ├── Genius/
   ├── GeniusWeb/
   ├── Human/           ← Holiday, JobInterview
   │   ├── CaSiNo/
   │   ├── Craigslist/
   │   ├── DealOrNoDeal/
   │   ├── JobCandidate/
   │   └── NEGOTIATOR/
   ├── Small/           ← Generated domains with noise (S_*), also Medium/ (M_*), Large/ (L_*), XLarge/ (XL_*)
   └── NoNoise/         ← Generated domains without noise
       ├── Small/       ← NoNoise_S_*
       ├── Medium/      ← NoNoise_M_*
       ├── Large/       ← NoNoise_L_*
       └── XLarge/      ← NoNoise_XL_*

A namespace includes its sub-namespaces, e.g., ``domains: ["Human"]`` adds ``Holiday``, ``JobInterview`` and all
domains of ``Human/CaSiNo``, ``Human/Craigslist``, etc., and ``domains: ["ANAC/2012"]`` adds only the ANAC 2012
domains. The domain names are kept, so a domain can still be given by its name alone. Each namespace has a
``README.md`` which describes the source and lists its domains with their size, opposition and balance score.

.. list-table::
   :header-rows: 1
   :widths: 24 30 46

   * - Source
     - Namespace: names
     - Domains
   * - ANAC 2010 - 2013 (bilateral)
     - ``ANAC/<year>``: ``ANAC<year>_<Domain>``
     - 35 domains of the Automated Negotiating Agents Competition from the Genius templates, e.g.,
       ``ANAC2010_EnglandZimbabwe``, ``ANAC2011_Grocery``, ``ANAC2012_Supermarket``, ``ANAC2013_SmartPhone``. A
       domain reused in later years (e.g., Grocery in ANAC 2012) is included once, under its first year.
   * - ANAC 2015 - 2016 (multilateral)
     - ``ANAC/2015``, ``ANAC/2016``: ``ANAC2015_<Domain>``, ``ANAC2016_<Domain>``
     - 28 three-party domains of the Genius templates; NegoLog uses their first two profiles.
   * - ANAC 2022 (bilateral)
     - ``ANAC/2022``: ``ANAC2022_Domain00`` - ``ANAC2022_Domain49``
     - The 50 domains of the Automated Negotiation League (GeniusWeb) in the official example agent repository,
       randomly generated by the domain generator of the league; ANL 2023 uses the same domains. The issues and
       values are unnamed, and there is no reservation bid.
   * - Genius
     - ``Genius``: ``Genius_<Domain>``, ``SON``; ``Human/JobCandidate``: ``JobCandidate*``
     - Party (four profile pairs), Jobs, Thompson, Inheritance, Pie (Rubinstein bargaining) and AuctionWars
       (distributive and integrative item division); the Employer-Job Candidate domain of Lin et al. (2008) with its
       short-term, long-term and compromise types; the service-oriented negotiation domain of Faratin et al. (1998),
       discretized into 11 levels.
   * - GeniusWeb
     - ``GeniusWeb``: ``GeniusWeb_<Domain>``
     - The Party, JapanTrip and Fitness example domains.
   * - Human-agent negotiation
     - ``Human``: ``Holiday``; ``Human/NEGOTIATOR``: ``NEGOTIATOR_HolidayA``, ``NEGOTIATOR_HolidayB``
     - Holiday domain of Doğru, Keskin & Aydoğan (ACM TiiS 2025) with the example human profile and the conflicting
       agent profile of the study; Holiday A/B of the NEGOTIATOR framework (Keskin et al., IJCAI 2024) with its
       example profiles.
   * - Negotiation dialogue datasets
     - ``Human``: ``JobInterview``; ``Human/CaSiNo``: ``CaSiNo_*``; ``Human/DealOrNoDeal``: ``DealOrNoDeal_*``;
       ``Human/Craigslist``: ``CraigslistBargain``
     - CaSiNo (Chawla et al., 2021) with four priority relations; three frequent Deal or No Deal contexts (Lewis et
       al., 2017) with low, medium and high opposition; a CraigslistBargain scenario (He et al., 2018) as a
       single-issue price negotiation; the profiles of a Job Interview dialogue (Yamaguchi et al., 2021) with the
       median opposition.

The conversion keeps the issues, values, issue weights and value utilities of the sources (e.g., Genius normalizes
the value evaluations by their maximum and the integer issues by their linear evaluators). Since a domain has one
reservation bid for both agents, the reservation bid is the common bid closest to the original reservation values of
the profiles (e.g., ANAC 2012 - 2016, GeniusWeb); if no bid is within 0.1 of them (e.g., the walk-away payoff of
CaSiNo), the domain has no reservation bid. The descriptions give the original values. The discount factors are not
modelled. Domains larger than 200,000 bids (e.g., ANAC 2011 Energy) and non-linear domains (ANAC 2014) are not
included.

Selecting domains for a benchmark
---------------------------------

Since the names of the generated domains encode the classes, a benchmark can select a balanced subset instead of
all domains (a round robin tournament of :math:`n` agents on :math:`d` domains runs :math:`n (n - 1) \cdot d`
sessions; see :doc:`configuration`):

- **General benchmark**: One sample of each class combination without reservation bid, e.g., the 48 domains
  ``NoNoise_*_1`` (or ``*_1`` with noise). Add the ``*_2`` and ``*_3`` samples to check that the results do not
  depend on a single sample.
- **Effect of a property**: Keep the other classes fixed and vary only one, e.g., ``NoNoise_M_OppLow_BalZero_1``,
  ``NoNoise_M_OppMed_BalZero_1`` and ``NoNoise_M_OppHigh_BalZero_1`` for the opposition.
- **Effect of the reservation bid**: Compare a sample with its ``_RvEq``, ``_RvA`` and ``_RvB`` variants; their
  profiles are the same, so only the reservation bid differs.
- **Opponent modeling**: Prefer the domains without noise for a clean comparison, and the domains with noise to
  test the robustness. The large domains make the evaluation of the opponent models slower.
- **Comparability with the literature**: Add the competition and literature domains, e.g., the ANAC domains
  (``ANAC*``) to compare with the results of the competitions, or the human-agent and dataset domains (e.g.,
  ``Holiday``, ``JobInterview``, ``CaSiNo_*``, ``DealOrNoDeal_*``) for human-agent negotiation research. They also add
  domain structures that the generator does not produce (e.g., zero-sum or fully cooperative domains, tiny or
  single-issue domains).
- **Quick tests**: Use a few small domains (``S_*``, or the namespace ``NoNoise/Small``). The extra-large domains
  (``XL_*``) test the scalability of the agents and opponent models, but they make the sessions and the analysis
  slower.

The catalog can be filtered in Python to build the ``domains`` list:

.. code-block:: python

   from domain_generator import CatalogManager

   catalog = CatalogManager().read()
   names = catalog["DomainName"]

   # One sample of each combination, without noise and reservation bid (48 domains)
   domains = list(names[names.str.startswith("NoNoise_") & names.str.endswith("_1")])

   # The ANAC domains (or simply domains = ["ANAC"])
   domains = list(names[catalog["Namespace"].str.startswith("ANAC", na=False)])

   # Or filter by the measured values, e.g., medium-size domains with high opposition
   domains = list(catalog.loc[(catalog["Size"] >= 2000) & (catalog["Opposition"] >= 0.4), "DomainName"])

Use the same domain list (and seed) for all compared agents or opponent models, and report it with the results.

Domain structure
----------------

A domain named ``X`` is a folder ``domains/domainX/``, or ``domains/<namespace>/domainX/`` in a namespace, with two
preference profiles:

.. code-block:: text

   domains/NoNoise/Small/domainNoNoise_S_OppMed_BalZero_2/
   ├── profileA.json    ← Preferences of AgentA
   ├── profileB.json    ← Preferences of AgentB
   ├── specs.json       ← Domain information
   └── bid_space.jpg    ← Bid space plot

A profile defines the issue weights, the value weights of each issue and the reservation bid of the domain:

.. code-block:: json

   {
    "reservationBid": {"IssueA": "ValueB", "IssueB": "ValueA", "IssueC": "ValueC"},
    "issueWeights": {"IssueA": 0.17, "IssueB": 0.33, "IssueC": 0.5},
    "issues": {
     "IssueA": {"ValueA": 0.2, "ValueB": 0.61, "ValueC": 1.0},
     "IssueB": {"ValueA": 0.2, "ValueB": 0.61, "ValueC": 1.0},
     "IssueC": {"ValueA": 0.2, "ValueB": 0.61, "ValueC": 1.0}
    }
   }

The issue weights sum to 1, and the value weights are in [0, 1]. Both profiles of a domain must have the same issues
and values.

The **reservation bid** is optional (``null`` or missing). It is the outcome of a session without an agreement, as if
it was accepted; both profiles have the same reservation bid (also given as ``ReservationBid`` in ``specs.json``). The
reservation value of a profile is its utility of the reservation bid, or 0 without a reservation bid.

.. _using-a-domain-in-a-tournament:

Using a domain in a tournament
------------------------------

Give the domain name (``X`` of ``domainX``) in ``domains``:

.. code-block:: yaml

   domains: ["NoNoise_S_OppMed_BalZero_2", "M_OppHigh_BalLow_1_RvA"]

A domain must also have a row in ``domains/catalog.xlsx``; the domains created via the Web UI are registered
automatically.

A **namespace** (e.g., ``Bundles/Small`` for ``domains/Bundles/Small/``) adds all its domains, including the domains
of its sub-namespaces, so domain names and namespaces can be given together:

.. code-block:: yaml

   domains: ["Bundles/Small", "NoNoise_S_OppMed_BalZero_2"]

In the Web UI, the namespaces are listed as a tree next to the domains: click a namespace to list only its domains,
or check it to select all of them. See :ref:`namespaces` to place the domains into namespaces.

Loading a domain in Python
--------------------------

.. code-block:: python

   from nenv import domain_loader, Preference, BidSpace

   preference_a, preference_b = domain_loader("NoNoise_S_OppMed_BalZero_2")
   # or: Preference("domains/NoNoise/Small/domainNoNoise_S_OppMed_BalZero_2/profileA.json")

   bid_space = BidSpace(preference_a, preference_b)
   print(len(bid_space.bid_points), bid_space.calculate_opposition())

Creating domains
----------------

The easiest way to create a domain is the :doc:`web_ui`:

- **Manual** (**Domains > Create manually**): Define the issues, values and weights of both profiles; NegoLog
  previews the bid space before saving.
- **Random generation** (**Domains > Generate**): Give the ranges of the number of issues, the number of values, the
  domain size, the opposition and the balance score. The domain structure and the profiles are drawn at random until
  they satisfy the constraints; otherwise, the generation fails after the maximum number of samples. See :doc:`../tutorials/domain_generation`.

The generated domains are saved into ``domains/`` and registered in ``domains/catalog.xlsx``. The domain generator
can also be used from Python:

.. code-block:: python

   from domain_generator import CatalogManager, RequestModel, generate_random_domain

   request = RequestModel(DomainName="Example", MaxSize=1000, MinOpposition=.1, MaxOpposition=.2, Seed=1)

   row = CatalogManager().add(generate_random_domain, request)  # domains/domainExample/ and its catalog row

To generate many domains at once, a **domain bundle** generates one domain for each combination of the given size ranges,
opposition, balance score and value utility ranges, named as ``<prefix>1``, ``<prefix>2``, ... (continuing from the
last number of the optional prefix in the catalog) and placed into the optional namespace. A failed domain is
tried again with another seed (``max_try``):

.. code-block:: console

   $ python generate_domains.py domain_generator/bundle_example.yaml
   $ python generate_domains.py --prefix Bundle --namespace Bundles --size-ranges [0,1000] [1000,10000] --opposition-ranges [0.0,0.1] [0.1,0.2]

.. _domains-other-platforms:

The domains can also be generated for (or converted to) other platforms, i.e., Genius, GeniusWeb, NegMAS and
NEGOTIATOR, with the same utilities as in NegoLog. ``--platforms`` generates the bundle in a temporary directory and
writes the converted domains into ``converted_domains/<platform>/<name>/`` (``--output``); ``convert_domains.py``
converts the domains or namespaces of the catalog:

.. code-block:: console

   $ python generate_domains.py domain_generator/bundle_example.yaml --platforms genius geniusweb negmas negotiator
   $ python convert_domains.py Small Human/NEGOTIATOR --platforms geniusweb negotiator

See :ref:`converting-domains` for the files and notes of each platform.

``generate_domain`` creates a domain from the given issue weights and value utilities of both profiles, and the
optional reservation bid and description.
``CatalogManager`` also lists (``names``, ``namespaces``, ``read``) and removes (``remove``) the domains. See
:doc:`../tutorials/domain_generation` for all request fields, domain bundles, namespaces and handling the failed
generations.

.. tip::

   The bid space size is the product of the numbers of values of the issues, and NegoLog enumerates all bids.
   Domains with more than several hundred thousand bids make the analysis (e.g., Pareto frontier and opponent
   model evaluation) slow.
