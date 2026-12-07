Generating Domains
==================

NegoLog can generate negotiation domains with the desired size, opposition and balance score. This tutorial shows
how to generate domains via the Web UI and Python, how to create a domain from your own profiles, and how to use the
generated domains in a tournament. See :doc:`../user_guide/domains` for the structure of a domain.

What you can control
--------------------

A random domain is described by a **request**. All fields have defaults:

.. list-table::
   :header-rows: 1
   :widths: 30 15 55

   * - Field
     - Default
     - Description
   * - ``DomainName``
     -
     - Domain name, i.e., ``X`` of ``domains/domainX/``.
   * - ``Namespace``
     - None
     - Optional namespace of the domain, i.e., ``domains/<namespace>/domainX/`` (e.g., ``A/B``). The Web UI, the
       API and the domain bundles use it; in Python, give it to ``CatalogManager.add(..., namespace=...)``. See
       :ref:`namespaces`.
   * - ``MinIssues``, ``MaxIssues``
     - 3, 6
     - Range of the number of issues (1 - 26). Each sample draws the number of issues from it.
   * - ``MinValues``, ``MaxValues``
     - 3, 6
     - Range of the number of values of each issue (1 - 26).
   * - ``MinSize``, ``MaxSize``
     - 0, 100000
     - Range of the domain size (number of bids). A sample whose size is out of the range is rejected.
   * - ``ReservationProfileA``, ``ReservationProfileB``
     - ``None``
     - Target reservation values of the profiles in [0, 1]. After the profiles are found, the reservation bid of the
       domain is the bid whose utilities are the closest to them (``BidSpace.get_common_bid``). A ``None`` value is
       ignored; if both are ``None``, the domain has no reservation bid (i.e., the reservation values are 0).
   * - ``MinOpposition``, ``MaxOpposition``
     - 0.0, 1.0
     - Range of the opposition. A higher opposition means a more competitive domain.
   * - ``MinBalance``, ``MaxBalance``
     - 0.0, 0.05
     - Range of the absolute balance score. A balance score close to 0 means the domain does not favor any side.
   * - ``MinUtility``, ``MaxUtility``
     - None, None
     - If both are given, the value utilities of each issue are rescaled into [``MinUtility``, ``MaxUtility``];
       otherwise, the best value of each issue has the utility 1.
   * - ``ApplyNoise``
     - True
     - Add random (Gaussian) noise to the profiles for more diverse domains. Without noise, both profiles are the
       same.
   * - ``MaxSamples``
     - 1000
     - Maximum number of samples (at most 100000). The generation fails if none of them satisfies the constraints.
   * - ``Decimals``
     - 4
     - Decimal places of the issue weights and value utilities (the issue weights still sum to 1). The constraints
       are checked on the rounded profiles. The created and edited domains are also rounded to 4 decimal places.
   * - ``Description``
     - None
     - Description of the domain, saved in ``specs.json`` and as the last column of the catalog.
   * - ``Seed``
     - None
     - Random seed. The same request with the same seed generates the same domain; the reservation values do not
       change the profiles, so they can vary with the same seed. The generator uses its own random generator, so the
       global ``random`` and NumPy generators are not changed.

The generator draws the number of issues and values and the profiles at random until they satisfy the size,
opposition and balance score ranges. It stops as soon as it finds one. Each rejected sample slightly widens the
range it violates (the size by 1 bid, the opposition and the balance score by 0.00001), so the ranges are relaxed
gradually; if no domain satisfies them within ``MaxSamples`` samples, the generation fails. The generated domains mostly have a low opposition (below 0.2); a
higher opposition is rarely or never reached.

Generator settings
~~~~~~~~~~~~~~~~~~

The settings that apply to all generated, created and edited domains are in ``domain_generator/config.yaml``:

.. code-block:: yaml

   metric_decimals: 4     # Decimal places of the domain information in specs.json and the catalog
   bid_space_dpi: 200     # Resolution of bid_space.jpg
   bid_space_quality: 90  # JPEG quality of bid_space.jpg (1 - 95)

A missing setting takes its default value, and an invalid one raises an error. The file is read once when
``domain_generator`` is imported, so restart the Web UI after changing it.

Generating via the Web UI
-------------------------

Start the Web UI (``python app.py``) and open **Domains > Generate**:

1. Give the domain name and the **number of domains**. For several domains, the name becomes a prefix: ``Test``
   with 3 domains creates ``Test1``, ``Test2`` and ``Test3``.
2. Optionally, give a namespace (e.g., ``Bundles/Small``) and a description of the domains (shown in the domain
   list). The namespace is created if it does not exist.
3. Give the ranges of the number of issues, the number of values and the size, the optional reservation values and
   the opposition and balance score ranges. The
   :guilabel:`?` icons explain each field.
4. Optionally, open **Advanced** to give a seed for reproducible domains (each domain uses ``seed + index``), the
   decimal places of the profiles, or the maximum number of samples.
5. Click **Generate**. The generated domains are saved into ``domains/`` and added to the catalog,
   ``domains/catalog.xlsx``.

Then, open **Domains > Show** to see the bid space and the profiles of the generated domains, or to edit them.

Generating via Python
---------------------

Create a :class:`~domain_generator.RequestModel.RequestModel` and give it to
:func:`~domain_generator.DomainGenerator.generate_random_domain` via
:meth:`CatalogManager.add <domain_generator.CatalogManager.CatalogManager.add>`, which saves the domain and adds it
to the catalog:

.. code-block:: python

   from domain_generator import CatalogManager, RequestModel, generate_random_domain

   request = RequestModel(DomainName="Tutorial", MinIssues=3, MaxIssues=4, MinValues=4, MaxValues=6,
                          MaxSize=1000, ReservationProfileA=0.2, ReservationProfileB=0.2,
                          MinOpposition=0.1, MaxOpposition=0.2,
                          MinBalance=0.0, MaxBalance=0.05,
                          Description="Balanced domain.",
                          Seed=42)

   row = CatalogManager().add(generate_random_domain, request)

   print(row["Size"], row["IssueValues"], row["Opposition"], row["BalanceScore"])

The returned row is the catalog row of the domain (size, number of values of each issue, opposition, balance score,
Nash & Kalai points, etc.). It also reports the conflict level of NegMAS (``ConflictLevel``) and the balance values
of the MiCRO analysis (``BalanceValueA``, ``BalanceValueB`` and their distance to the Nash point,
``BalanceSimilarity``); these are only measured, not generator constraints (see
:doc:`../user_guide/domains`). The domain is saved into ``domains/domainTutorial/``:

.. code-block:: text

   domains/domainTutorial/
   ├── profileA.json
   ├── profileB.json
   ├── specs.json       ← The same information as the catalog row
   └── bid_space.jpg    ← Bid space with the Pareto frontier, Nash and Kalai points

.. note::

   ``generate_random_domain(request)`` alone only saves the domain folder. A domain must be in the catalog to be used
   in a tournament, so prefer ``CatalogManager().add``. A domain with the same name is replaced.

The field names are the same as in the Web UI and the API (e.g., ``MaxSize``, not ``max_size``), so a request can also be
loaded from a JSON or YAML file via ``RequestModel(**data)``. An unknown field is refused.

Generating a bundle of domains
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A :class:`~domain_generator.BundleModel.BundleModel` generates one domain for each combination of the given size ranges,
opposition ranges, balance score ranges and value utility ranges, ``repeat`` times each. The domains are named as the
optional ``prefix`` followed by their order (e.g., ``Bundle1``, ``Bundle2``, ... or ``1``, ``2``, ... without a
prefix), continuing from the last number of the prefix in the catalog, so the existing domains are kept. They are
placed into the optional ``namespace``:

.. list-table::
   :header-rows: 1
   :widths: 25 20 55

   * - Field
     - Default
     - Description
   * - ``prefix``
     - ``""``
     - Prefix of the domain names; empty for numbered names only.
   * - ``namespace``
     - None
     - Namespace of the domains (e.g., ``Bundles/Small``), created if it does not exist. ``null`` places them
       directly into ``domains/``.
   * - ``size_ranges``
     - ``[[0, 100000]]``
     - Domain size (number of bids) ranges as ``[minimum, maximum]`` pairs.
   * - ``opposition_ranges``
     - ``[[0.0, 1.0]]``
     - Opposition ranges as ``[minimum, maximum]`` pairs in [0, 1].
   * - ``balance_ranges``
     - ``[[0.0, 0.05]]``
     - Absolute balance score ranges as ``[minimum, maximum]`` pairs in [0, 1].
   * - ``utility_ranges``
     - ``[null]``
     - Value utility ranges as ``[minimum, maximum]`` pairs in [0, 1] (the minimum must be less than the maximum), or
       ``null`` for no rescaling.
   * - ``repeat``
     - 1
     - Number of domains for each combination.
   * - ``max_try``
     - 3
     - Maximum number of attempts for each domain. A domain that does not satisfy its constraints is tried again
       with another seed.
   * - ``seed``
     - None
     - Random seed. The i-th domain (starting from 0) gets ``seed + i`` in its first attempt and ``seed + i + k * N``
       in its k-th retry, where ``N`` is the number of domains; so all seeds are distinct, and adding retries does not
       change the domains generated in the first attempt. Without a seed, each attempt is random.
   * - ``settings``
     - ``{}``
     - Other fields of the request shared by all domains, with the same keys as above (e.g., ``ReservationProfileA``,
       ``MinIssues``, ``MaxValues``, ``MaxSamples``). The fields determined by the bundle (e.g., ``MaxSize``, ``Namespace``,
       ``Seed``) are not allowed. Each domain describes its combination unless a ``Description`` is given.

The bundle is validated before any domain is generated. Then, the domains are generated in order and added to the
catalog; a domain with the same name is replaced. A domain that does not satisfy its constraints (i.e.,
``DomainGenerationError``) is tried again with another seed; after ``max_try`` attempts, it is skipped (its name is
left unused) and the others are still generated. The names of the skipped domains are reported at the end, and the
script exits with code 1 if any domain is skipped. A conflict between a domain name and a namespace (i.e.,
``NamespaceConflictError``) stops the generation.

Write the bundle as a YAML file (see ``domain_generator/bundle_example.yaml``):

.. code-block:: yaml

   prefix: Example
   namespace: Examples/Bundle   # Optional
   size_ranges:
     - [0, 1000]
     - [1000, 10000]
   opposition_ranges:
     - [0.0, 0.1]
     - [0.1, 0.2]
   repeat: 2
   max_try: 3
   seed: 42
   settings:
     MinIssues: 3
     MaxIssues: 6
     ReservationProfileA: 0.2
     ReservationProfileB: 0.2

and run it from the repository root. The arguments override the values in the file, and a bundle can also be given
only via the arguments:

.. code-block:: console

   $ python generate_domains.py domain_generator/bundle_example.yaml
   $ python generate_domains.py domain_generator/bundle_example.yaml --size-ranges [0,500] --opposition-ranges [0.0,0.1] [0.1,0.2]
   $ python generate_domains.py --prefix Small --namespace Bundles/Small --size-ranges [0,50] [50,100] --settings "{MaxIssues: 3, Decimals: 3}"

Each list item is parsed as in YAML (e.g., ``[0.1,0.2]``, without spaces). ``--root`` changes the domain directory
(``domains`` by default), and ``--help`` lists all arguments. The same bundle can be generated via Python:

.. code-block:: python

   from domain_generator import BundleModel, generate_domain_bundle, load_domain_bundle

   bundle = BundleModel(prefix="Example", namespace="Examples/Bundle", size_ranges=[(0, 1000), (1000, 10000)],
                        opposition_ranges=[(0.0, 0.1), (0.1, 0.2)], repeat=2, seed=42)
   # or: bundle = load_domain_bundle("domain_generator/bundle_example.yaml")

   rows, failed = generate_domain_bundle(bundle)  # Catalog rows, names of the skipped domains

The output shows the progress of each domain:

.. code-block:: text

   [1/8] Example1: Size=450, Opposition=0.0, BalanceScore=-0.037
   [2/8] Example2: Size=900, Opposition=0.0591, BalanceScore=0.0357
   ...
   Generated domains: 8 (in 'domains').

A failed attempt is reported with its seed and the reason before the next attempt:

.. code-block:: text

   [<i>/<n>] <name> failed (attempt <k>/<max_try>, seed <seed>): No domain satisfies the size, opposition and
   balance score constraints in 1000 samples (the lowest error: <error>).

The same bundle can also be generated via the Web UI: open **Domains > Generate bundle**, give the optional prefix,
namespace and description, and add a row for each size and range. The number of domains (at most 100) is shown next
to **Generate**, and the shared settings (reservation values, noise and the **Advanced** parameters) apply to all
domains. The skipped domains are reported after the generation.

If the generation fails
~~~~~~~~~~~~~~~~~~~~~~~

``DomainGenerationError`` is raised when no domain satisfies the constraints within the maximum number of
samples; its ``best_error`` is the lowest error reached (the distance of the opposition and absolute balance score to
their requested ranges; infinite if no sample has a size in the range). In that case:

- Widen the opposition or balance score range, or lower the opposition: an opposition above 0.2 is rarely reached.
- Check that the size range can be reached with the ranges of the number of issues and values.
- Increase ``MaxSamples``.
- Try another seed, or enable the noise (``ApplyNoise=True``); without noise, both profiles are the same, so the
  opposition is 0. A domain bundle tries other seeds itself (``max_try``).
- Check whether the ranges are reasonable for the size: a very small domain has only a few possible outcomes, so
  extreme opposition values may not be reachable.

A ``ValueError`` (``pydantic.ValidationError``) is raised for an invalid request, e.g., a minimum greater than its
maximum.

Creating a domain from your own profiles
----------------------------------------

To define the profiles yourself, e.g., to reproduce a domain from a paper, use
:func:`~domain_generator.DomainGenerator.generate_domain` with the issue weights and the value utilities of both
profiles. Both profiles must have the same issues and values:

.. code-block:: python

   from domain_generator import CatalogManager, generate_domain

   issue_weights_a = {"Price": 0.6, "Delivery": 0.4}
   issue_weights_b = {"Price": 0.3, "Delivery": 0.7}

   issues_a = {"Price": {"Low": 0.2, "Medium": 0.6, "High": 1.0},
               "Delivery": {"Fast": 0.3, "Slow": 1.0}}
   issues_b = {"Price": {"Low": 1.0, "Medium": 0.5, "High": 0.1},
               "Delivery": {"Fast": 1.0, "Slow": 0.4}}

   row = CatalogManager().add(generate_domain, "Shop", issue_weights_a, issue_weights_b, issues_a, issues_b,
                              reservation_bid={"Price": "Medium", "Delivery": "Slow"})

   print(row["Opposition"], row["BalanceScore"], row["ReservationValueA"], row["ReservationValueB"])

The weights are normalized while loading the profiles, i.e., the issue weights sum to 1. The reservation bid is
optional; without it, the reservation values are 0. The same can be done in the Web UI via **Domains > Create
manually**, which previews the bid space before saving.

Using the generated domains
---------------------------

Refer to a generated domain by its name in the tournament configuration:

.. code-block:: yaml

   domains: ["Tutorial", "Shop", "Example1"]

or on the command line:

.. code-block:: bash

   python run.py --agents BoulwareAgent ConcederAgent --domains Tutorial Shop --deadline-round 100

To inspect a domain in Python:

.. code-block:: python

   from nenv import BidSpace, domain_loader

   preference_a, preference_b = domain_loader("Tutorial")
   bid_space = BidSpace(preference_a, preference_b)

   print(len(bid_space), bid_space.calculate_opposition(), bid_space.nash_point)

.. _converting-domains:

Converting domains to other platforms
-------------------------------------

The domain generator is not limited to NegoLog (the previous version could only write the domains for Genius): the
generated (or bundled) domains can be used in Genius, GeniusWeb, NegMAS and NEGOTIATOR. ``--platforms`` of
``generate_domains.py`` generates the bundle in a temporary directory and converts each domain into
``<output>/<platform>/<name>/``; ``negolog`` also keeps the domains in the catalog. ``convert_domains.py`` converts
domains (or whole namespaces) that are already in the catalog:

.. code-block:: console

   $ python generate_domains.py domain_generator/bundle_example.yaml --platforms genius geniusweb negmas negotiator
   $ python generate_domains.py --prefix Small --size-ranges [0,100] --platforms negolog genius --output converted_domains
   $ python convert_domains.py Small Human/NEGOTIATOR --platforms geniusweb negotiator

.. list-table::
   :header-rows: 1
   :widths: 15 35 50

   * - Platform
     - Files
     - Notes
   * - ``genius``
     - ``<name>.xml``, ``<name>_profileA.xml``, ``<name>_profileB.xml``
     - Genius XML (domain template and additive utility spaces). Genius divides the evaluations of each issue by
       their maximum, so the evaluations are the value utilities divided by their maximum, and the issue weights are
       multiplied by it; the issue weights sum to the maximum utility of the profile (1 only if each issue has a value
       with utility 1). The reservation value is the utility of the reservation bid; no discount. Add the domain to
       Genius' ``domainrepository.xml`` (or via the GUI) to use it.
   * - ``geniusweb``
     - ``<name>.json``, ``profileA.json``, ``profileB.json``, ``specials.json``
     - GeniusWeb JSON as in the profiles server and the ANL templates: ``LinearAdditiveUtilitySpace`` profiles with
       the domain and the reservation bid; ``specials.json`` has the size, opposition, Nash and Kalai bids and the
       Pareto frontier as in the ANL domains. ``--geniusweb-value-key discreteutils`` writes the value utilities with the
       key that NegMAS reads (``DiscreteValueSetUtilities`` by default, as in GeniusWeb Python).
   * - ``negmas``
     - Same as ``genius``
     - NegMAS loads the folder via ``negmas.inout.Scenario.load(folder)``.
   * - ``negotiator``
     - ``domain.json``, ``profileA.xml``, ``profileB.xml``, ``study.json``
     - NEGOTIATOR domain JSON, importable domain XML with a complete profile, and a study configuration with the
       assigned human and agent profiles (``--human-profile``: the human gets profile ``A`` by default).

All platforms calculate the same utilities and reservation values as NegoLog. GeniusWeb and NEGOTIATOR require the
issue weights to sum to 1, which holds for the generated domains. The same can be done via Python:

.. code-block:: python

   from domain_generator import BundleModel, convert_domain, generate_converted_bundle

   rows, failed = generate_converted_bundle(BundleModel(prefix="Example", size_ranges=[(0, 100)]), ["genius", "geniusweb"],
                                            "converted_domains")
   convert_domain("domains/Human/NEGOTIATOR/domainNEGOTIATOR_HolidayA", "negmas", "converted_domains")

Managing the catalog
--------------------

:class:`~domain_generator.CatalogManager.CatalogManager` lists and removes the domains together with their folders:

.. code-block:: python

   from domain_generator import CatalogManager

   catalog = CatalogManager()

   print(catalog.names)                 # Domain names
   print(catalog.read().head())         # Catalog as a pandas DataFrame

   catalog.remove(["Tutorial", "Shop"])

Each change keeps the domain folders and the catalog consistent: if a step fails, the previous domains and catalog
are kept.

.. _namespaces:

Namespaces
~~~~~~~~~~

A **namespace** groups the domains into a folder, i.e., ``domains/<namespace>/domainX/``. A namespace can have
several levels separated by ``/``, e.g., ``Bundles/Small`` is the ``Small`` branch of ``Bundles``. The namespace of
each domain is the ``Namespace`` column of the catalog (empty for the domains directly in ``domains/``).

.. code-block:: python

   from domain_generator import CatalogManager, RequestModel, generate_random_domain

   catalog = CatalogManager()
   request = RequestModel(DomainName="Small1", MaxSize=100, Seed=1)

   catalog.add(generate_random_domain, request, namespace="Bundles/Small")  # domains/Bundles/Small/domainSmall1/

   print(catalog.namespace("Small1"))    # Bundles/Small
   print(catalog.namespaces())           # ['Bundles', 'Bundles/Small'], including the parents

The namespace is created if it does not exist; otherwise, the domain is added into it. Replacing a domain with
another namespace moves it, and a namespace without any domain is removed. The catalog manager checks the names
before any change:

- The domain names are unique in all namespaces, so a domain is still referred to by its name alone.
- A domain name cannot be the same as a namespace or one of its parents (e.g., a domain ``Bundles`` and the namespace
  ``Bundles/Small``), compared case-insensitively. Otherwise, ``NamespaceConflictError`` is raised and nothing is
  changed.

A tournament can be given a namespace instead of listing its domains, e.g., ``domains: ["Bundles"]`` adds all domains
of ``Bundles`` and ``Bundles/Small``. See :ref:`using-a-domain-in-a-tournament`.

.. tip::

   NegoLog enumerates all bids of a domain. Domains with more than several hundred thousand bids make the analysis
   (e.g., Pareto frontier and opponent model evaluation) slow. The Web UI limits the size to 100,000 bids.
