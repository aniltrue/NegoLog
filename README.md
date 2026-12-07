<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/_static/negolog-dark.svg">
    <img src="docs/_static/negolog-light.svg" alt="NegoLog logo" width="120">
  </picture>
</p>

# NegoLog

**NegoLog: An Integrated Python-based Automated Negotiation Framework with Enhanced Assessment Components**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.11 | 3.12 | 3.13](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/downloads/)
[![Version 2.0.1](https://img.shields.io/badge/version-2.0.1-blue.svg)](CHANGELOG.md)
[![Documentation](https://img.shields.io/badge/docs-online-green.svg)](https://aniltrue.github.io/NegoLog/)
[![IJCAI 2024](https://img.shields.io/badge/IJCAI-2024-orange.svg)](https://doi.org/10.24963/ijcai.2024/998)

> [!NOTE]
> 🎉 **NegoLog 2.0 is released!** Parallel tournaments with replay & continue, 12 new agents and 9 new opponent
> models, 719 bundled domains, statistical significance tests, repeated negotiation, a redesigned Web UI and guidance
> for AI coding assistants. See [What's New in 2.0](#whats-new-in-20) and the [Changelog](CHANGELOG.md).

NegoLog is a Python framework for **bilateral automated negotiation**. Two agents exchange offers over a negotiation
domain until they reach an agreement or the deadline. NegoLog runs negotiation tournaments, lets you develop your own
agents, opponent models and analyses, and logs every step of the negotiations for an in-depth evaluation.

📖 **Documentation:** <https://aniltrue.github.io/NegoLog/> — installation, quickstart, tutorials and the API reference.

![NegoLog workflow: two agents exchange offers in a negotiation session under a protocol and a deadline; each agent uses opponent preference estimators; loggers evaluate the process, the outcome and the estimators.](docs/_static/workflow.png)

## Table of Contents

- [Features](#features)
- [What's New in 2.0](#whats-new-in-20)
- [Installation](#installation)
- [Quickstart](#quickstart)
- [Usage](#usage)
  - [Command Line](#command-line)
  - [Web-Based User Interface](#web-based-user-interface)
  - [Domain Generation](#domain-generation)
- [Development](#development)
  - [Web UI and Documentation Sources](#web-ui-and-documentation-sources)
  - [AI-Assisted Development](#ai-assisted-development)
- [Citation](#citation)
- [License](#license)

## Features

- **nenv** (**N**egotiation **ENV**ironment): An easy-to-use negotiation library to develop agents, opponent models
  and analyses.
- **Scalable & reproducible tournaments**: Parallel sessions, *replay* & *continue* options, customizable pairing
  schemes, repeated negotiations where the agents learn across the sessions, per-session seeds and validated YAML
  configurations.
- **38 built-in agents** (ANAC agents and baselines) and **13 opponent models** to compare against.
- **Opponent model assessment independent of the strategies**: The opponent models observe the received offers from
  the perspective of the agents during the negotiation, so their estimation performance can be evaluated without
  using them in an agent strategy.
- **Loggers**: Callback-based **Analytics and Visualization Modules** for the evaluation of the *negotiation
  process*, *negotiation outcome* and *preference estimation*, including statistical significance tests between the
  agents or the opponent models and their correlations with the domain characteristics. You can implement your own
  logger with a few methods.
- **Analysis-ready logs**: Session and tournament logs in CSV (`,` or `;`), Parquet or Excel, which can be loaded as
  [pandas](https://pandas.pydata.org/) data frames.
- **Domain Generator Tool**: Generates negotiation domains with the desired size, opposition and balance, one by one
  or as a bundle of all combinations of the given ranges.
- **Web-based User Interface**: Generate domains, create tournament configurations, run and monitor tournaments.
- **AI-assisted development**: Skills and a knowledge graph that guide AI coding assistants to develop agents,
  opponent models, loggers and experiments with the built-in components and the literature
  ([AI-Assisted Development](#ai-assisted-development)).

## What's New in 2.0

NegoLog 2.0 is a major revision of 1.0.2:

- **Parallel sessions**: Run the sessions in parallel worker processes.
- **Replay & Continue**: Replay a finished tournament to evaluate new opponent models and loggers without running the
  agents again, or continue an interrupted one.
- **New agents & opponent models**: AgentK, Yushu, Nozomi, Gahboninho, AgentLG, DreamTeam109Agent, ChargingBoul,
  Agent007, ExploitAgent, AntHeartAgent, CBOM Agent and KBAgent; CUHK, three COMB variants, Smith Frequency, ANL
  Frequency, GeniusWeb Frequency, Gahboninho and Buyog.
- **Modernized domain generator**: Domains with the target size, opposition and balance score, managed in a domain
  catalog. Domain bundles generate a domain for each combination of the given
  ranges via a YAML file or CLI (`generate_domains.py`). The domains can be written for Genius, GeniusWeb,
  NegMAS and NEGOTIATOR, too (previously only for Genius).
- **New bundled domains**: 719 domains of two groups:
  - 576 generated domains covering each combination of noise, size, opposition, balance score and reservation
    values, which makes selecting domains for a benchmark easier.
  - 143 literature domains of the ANAC competitions (2010 - 2016 and 2022), other frameworks (Genius, GeniusWeb,
    NEGOTIATOR), human-agent negotiation studies and dialogue datasets (CaSiNo, Deal or No Deal, CraigslistBargain,
    Job Interview).
- **Domain measures**: Besides the opposition and the balance score, the conflict level of NegMAS and the balance
  values of the MiCRO analysis describe each domain (catalog, `specs.json`, Web UI).
- **Reservation bid**: The outcome of a session without an agreement, as if it was accepted.
- **Vectorized utilities**: Faster bid space analysis and opponent model evaluation via matrix multiplication.
- **Flexible logs**: CSV (`,` or `;`), Parquet or Excel logs via `LogTable`, and logger dependencies.
- **Pairing schemes**: `RoundRobin`, `OneVsAll` (e.g., for Reinforcement Learning) or your own.
- **Repeated negotiation**: With `learning: true`, the agents get the opponent name and their own storage directory
  (`agent_storage/<tournament name>/<agent name>/`) to learn across the sessions.
- **New assessment metrics**: Pearson, SMAPE, and the estimated opposition & balance score.
- **Statistical tests**: `StatisticalTestLogger` tests whether the differences between the agents are significant
  (utilities, Nash distance, product score, social welfare, agreement rate and time). The agents are paired on the
  same opponent, domain and side; the crossed bootstrap accounts for the dependencies across the domains and the
  opponents, and the Holm correction is applied for each reference agent. `EstimatorStatisticalTestLogger`
  compares the opponent models in the same way on the final RMSE, Spearman, Kendall-Tau and Pearson, and
  `DomainCorrelationLogger` and `EstimatorDomainCorrelationLogger` test the correlations between the performance
  of the agents or the opponent models and the domain characteristics (size, number of issues, opposition and
  absolute balance score). The results are heatmaps with the adjusted p-values (stars and bold for the significant
  ones) and Excel files with the raw and adjusted p-values.
- **Redesigned Web UI** with help tips generated from the docstrings.
- **Validated configuration & CLI**: Each configuration field is a command-line argument, and the YAML file is
  optional.
- **AI-assisted development**: `AGENTS.md`, seven skills for AI coding assistants (Claude Code, Codex, Cursor,
  Copilot, ...) and a knowledge graph of the components, their techniques and papers.
- **Documentation & tutorials**, **faithful implementations** of the agents and opponent models, and **Python 3.11 -
  3.13** with install scripts and a test suite.

> [!IMPORTANT]
> The results of 2.0 are not directly comparable with 1.0.2. See the [Changelog](CHANGELOG.md) for all changes and
> the migration notes.

## Installation

NegoLog requires **Python 3.11, 3.12 or 3.13** (3.12 is recommended) and is tested on Windows, Linux and macOS.

```bash
git clone https://github.com/aniltrue/NegoLog.git
cd NegoLog
```

The install scripts create a virtual environment (`.venv`) and install NegoLog with its dependencies:

```bash
# macOS / Linux
./install.sh
source .venv/bin/activate
```

```powershell
# Windows (PowerShell)
powershell -ExecutionPolicy Bypass -File .\install.ps1
.\.venv\Scripts\Activate.ps1
```

Alternatively, install it manually in your own environment:

```bash
python -m pip install -e .        # ".[dev]" also installs the test tools
```

See the [installation guide](https://aniltrue.github.io/NegoLog/getting_started/installation.html) for the options of
the install scripts.

## Quickstart

```bash
python run.py tournament_configurations/quickstart.yaml
```

Boulware and Conceder agents negotiate on a small domain in two sessions, while two opponent models observe the
offers. The results are written into `results/quickstart/`:

| File | Content |
| --- | --- |
| `results.csv` | Tournament log: one row per session |
| `sessions/*.csv` | Session logs: one row per offer |
| `summary.xlsx` | Per-agent summary |
| `opponent model/` | Opponent model evaluation: metrics, plots and summary |

The logs can be loaded as data frames:

```python
from nenv.utils import LogTable

results = LogTable.load("results/quickstart/results.csv", "CSV").to_data_frame("TournamentResults")
print(results[["AgentA", "AgentB", "Result", "AgentAUtility", "AgentBUtility"]])
```

> [!NOTE]
> A tournament deletes its `result_dir` before it starts. Use a different `result_dir` to keep the previous results.

## Usage

NegoLog is accessible through the command line and a Web-based user interface.

### Command Line

A tournament is configured by a [YAML](https://yaml.org/) file. See
[tournament_example.yaml](tournament_configurations/tournament_example.yaml) for all fields with their descriptions.

```bash
python run.py tournament_configurations/tournament_example.yaml
```

Each field is also a command-line argument which overrides the YAML file:

```bash
# Change some settings of a configuration
python run.py tournament_configurations/quickstart.yaml --repeat 3 --result-dir results/repeat3

# Without a YAML file
python run.py --agents BoulwareAgent ConcederAgent HardHeaded --domains S_OppLow_BalZero_1 S_OppMed_BalLow_1 \
    --deadline-round 100 --estimators ClassicFrequencyOpponentModel \
    --loggers BidSpaceLogger TournamentSummaryLogger

# Run the sessions in parallel
python run.py tournament_configurations/tournament_example.yaml --n-worker -1

# Generate the domains of a bundle for the tournament instead of giving the domains
python run.py --agents BoulwareAgent ConcederAgent --deadline-round 100 --bundle domain_generator/bundle_example.yaml

# Continue an interrupted tournament
python run.py tournament_configurations/tournament_example.yaml --continue

# Evaluate other opponent models on a finished tournament without running the agents
python run.py tournament_configurations/tournament_example.yaml --replay \
    --estimators BayesianOpponentModel StepwiseCOMBOpponentModel

# Repeated negotiation: the agents get the opponent name and a storage directory to learn across the sessions
python run.py tournament_configurations/tournament_example.yaml --learning --repeat 5
```

Run `python run.py --help` for all arguments, and see the
[configuration guide](https://aniltrue.github.io/NegoLog/user_guide/configuration.html) for details.

### Web-Based User Interface

[![backend Flask](https://img.shields.io/badge/backend-Flask-blue.svg)](https://flask.palletsprojects.com/)
[![frontend React](https://img.shields.io/badge/frontend-React-blue.svg)](https://react.dev/)

NegoLog provides a Web-based user interface to generate negotiation domains, create and edit tournament
configurations, run and monitor tournaments:

```bash
python app.py            # http://127.0.0.1:5000
python app.py -p 5001    # Another port
```

The interface is already built, so Node.js is not needed. See the
[Web UI guide](https://aniltrue.github.io/NegoLog/user_guide/web_ui.html).

### Domain Generation

NegoLog includes 719 negotiation domains in `domains/`:

- **Generated domains** (576): Synthetic domains for each combination of noise, size (S, M, L and XL
  up to 50,000 bids), opposition, balance score and reservation values, with three samples each; their names (e.g.,
  `NoNoise_S_OppLow_BalZero_1_RvA`) explain them. They are grouped by size into the namespaces `Small`, `Medium`,
  `Large` and `XLarge`, and those without noise into `NoNoise/Small`, `NoNoise/Medium`, etc., so a tournament can use
  e.g. `--domains NoNoise/Small`.
- **Literature domains** (143): Known domains of the ANAC competitions 2010 - 2016 and 2022 (e.g.,
  `ANAC2011_Grocery`, `ANAC2022_Domain00`), other frameworks such as Genius, GeniusWeb and NEGOTIATOR (e.g.,
  `Genius_Party_1_2`, `JobCandidate`, `NEGOTIATOR_HolidayA` / `B`), human-agent negotiation studies (`Holiday`) and
  negotiation dialogue datasets (`CaSiNo_*`, `DealOrNoDeal_*`, `CraigslistBargain`, `JobInterview`). They are grouped
  into namespaces: `ANAC` (with a sub-namespace for each year, e.g., `ANAC/2012`), `Genius`, `GeniusWeb` and `Human`
  (`Holiday`, `JobInterview` and the sub-namespaces `CaSiNo`, `Craigslist`, `DealOrNoDeal`, `JobCandidate` and
  `NEGOTIATOR`), so a tournament can use e.g. `--domains Human` or `--domains ANAC/2012`. Each namespace has a
  `README.md` that lists its domains.

The `Description` column of `domains/catalog.xlsx` explains each domain and cites its source. Besides the opposition
and the balance score, the catalog and `specs.json` report the **conflict level** of NegMAS
([Mohammad et al., 2021](https://doi.org/10.1007/978-3-030-69322-0_23)) and the **balance values** of the MiCRO
analysis with their distance to the Nash point ([de Jonge, 2022](https://doi.org/10.24963/ijcai.2022/32)); they are
only measured, not generator constraints.

For a benchmark, select a balanced subset instead of all domains, e.g., one sample of each combination
(`NoNoise_*_1`, 48 domains), domains differing in a single property (e.g., `OppLow` / `OppMed` / `OppHigh`), a
sample with its `_RvEq`, `_RvA` and `_RvB` variants (the same profiles with different reservation bids), or the
competition domains (namespace `ANAC`) for comparability with the literature. See
[selecting domains for a benchmark](https://aniltrue.github.io/NegoLog/user_guide/domains.html#selecting-domains-for-a-benchmark).

New domains with the desired size, opposition and balance score can be generated via the Web UI
(**Domains > Generate**) or Python:

```python
from domain_generator import CatalogManager, RequestModel, generate_random_domain

# The reservation bid is the bid whose utilities are the closest to the optional reservation values
request = RequestModel(DomainName="Example", MinIssues=3, MaxIssues=4, MinValues=4, MaxValues=6, MaxSize=1000,
                       ReservationProfileA=0.2, ReservationProfileB=0.2, MinOpposition=0.1, MaxOpposition=0.2,
                       MaxBalance=0.05, Description="Example domain.", Seed=42)

row = CatalogManager().add(generate_random_domain, request)  # Saved into domains/domainExample/
print(row["Size"], row["Opposition"], row["BalanceScore"])
```

Then, use it in a tournament via `--domains Example`.

Domains can be grouped into **namespaces**, i.e., `domains/<namespace>/domain<name>/` (e.g., `Bundles/Small`):
`CatalogManager().add(generate_random_domain, request, namespace="Bundles/Small")`, or the namespace field of the Web
UI and the domain bundles. A tournament can be given a namespace instead of its domains (`--domains Bundles`, including
`Bundles/Small`), and the Web UI lists the namespaces as a tree to filter and select the domains. The domain names are
unique in all namespaces and cannot be the same as a namespace.

A **domain bundle** generates a domain for each combination of the given size, opposition, balance score and value
utility ranges (`repeat` times each), named as `Example1`, `Example2`, ... (optional `prefix`, continuing from
its last number in the catalog) in an optional `namespace`. A domain that does not satisfy its constraints is tried
again with another seed, up to `max_try` times. Like `run.py`, the arguments override the YAML file:

```bash
python generate_domains.py domain_generator/bundle_example.yaml
python generate_domains.py domain_generator/bundle_example.yaml --size-ranges [0,500] --opposition-ranges [0.0,0.1] [0.1,0.2]
python generate_domains.py --prefix Small --namespace Bundles/Small --size-ranges [0,50] [50,100] --max-try 5 --seed 1
```

The domain generator is not limited to NegoLog: the domains can be generated for (or converted to) **Genius,
GeniusWeb, NegMAS and NEGOTIATOR**, with the same utilities as in NegoLog (`converted_domains/<platform>/<name>/` by
default):

```bash
python generate_domains.py domain_generator/bundle_example.yaml --platforms genius geniusweb negmas negotiator
python convert_domains.py Small Human/NEGOTIATOR --platforms geniusweb --output converted_domains
```

A domain can also be created from your own profiles via `generate_domain`. See the
[domain generation tutorial](https://aniltrue.github.io/NegoLog/tutorials/domain_generation.html).

## Development

NegoLog is designed to be extended. Your components can be placed in any importable module and referred to by their
import path in the configuration (e.g., `my_agent.MyAgent`).

| Component | Base class | Tutorial |
| --- | --- | --- |
| Agent strategy | `nenv.AbstractAgent` | [Your First Agent](https://aniltrue.github.io/NegoLog/tutorials/first_agent.html) |
| Opponent model | `nenv.OpponentModel.AbstractOpponentModel` | [Your First Opponent Model](https://aniltrue.github.io/NegoLog/tutorials/opponent_model.html) |
| Logger | `nenv.logger.AbstractLogger` | [Your First Logger](https://aniltrue.github.io/NegoLog/tutorials/logger.html) |
| Pairing scheme | `nenv.PairingScheme.AbstractPairingScheme` | [Custom Pairing Schemes](https://aniltrue.github.io/NegoLog/tutorials/pairing_scheme.html) |
| Domain | `domain_generator.RequestModel` | [Generating Domains](https://aniltrue.github.io/NegoLog/tutorials/domain_generation.html) |

For example, a time-based agent with the AC_Next acceptance strategy:

```python
from typing import Optional

import nenv
from nenv import Action, Bid


class MyAgent(nenv.AbstractAgent):
    """Time-based agent with the AC_Next acceptance strategy."""

    e: float = 0.2  #: Concession parameter

    @property
    def name(self) -> str:
        return "MyAgent"

    def initiate(self, opponent_name: Optional[str]):
        pass  # Initialize the variables here, not in the constructor

    def receive_offer(self, bid: Bid, t: float):
        pass  # Update your opponent model here

    def act(self, t: float) -> Action:
        bid = self.preference.get_bid_at(1. - t ** (1. / self.e))
        offer = self.make_offer(bid)  # The reservation bid instead of a bid below the reservation value

        if self.can_accept() and self.last_received_bids[-1].utility >= offer.bid.utility:
            return self.accept_action

        return offer
```

> Tip: give your classes a docstring; the Web UI shows its first paragraph as the help tip automatically.

Save it as `my_agent.py` and run it against the built-in agents:

```bash
python run.py --agents my_agent.MyAgent BoulwareAgent HardHeaded --domains S_OppMed_BalLow_1 \
    --deadline-round 100 --loggers BidSpaceLogger TournamentSummaryLogger \
    --result-dir results/my_agent
```

See the [tutorials](https://aniltrue.github.io/NegoLog/tutorials/index.html) for more, including using an opponent
model in an agent, learning across sessions (repeated negotiation), analyzing the logs and running NegoLog from
Python.

To run the tests, install the `dev` extra (`./install.sh --dev`) and run `python -m pytest -q tests`.

### Web UI and Documentation Sources

The built Web UI (`web_framework/`) and the built documentation (`docs/`) are part of this repository, so neither
Node.js nor Sphinx is needed to use NegoLog. Their sources are kept in two separate public repositories, linked as
optional Git submodules that are not downloaded by default:

| Folder | Repository | Content |
| --- | --- | --- |
| `frontend/` | [NegoLog-frontend](https://github.com/aniltrue/NegoLog-frontend) | React source of the Web UI (built into `web_framework/`) |
| `docs_src/` | [NegoLog-docs](https://github.com/aniltrue/NegoLog-docs) | Sphinx source of the documentation (built into `docs/`) |

Download them only to change the interface or the documentation:

```bash
git submodule update --init --checkout frontend docs_src    # or only one of them
```

`git clone --recurse-submodules` and `git submodule update --init` skip them. The `README.md` of each folder explains
the build and the tests that every change must pass. The Web UI is a local tool; to host it for others (login, roles,
database, CORS), download `frontend/` and read its
[DEPLOYMENT.md](https://github.com/aniltrue/NegoLog-frontend/blob/HEAD/DEPLOYMENT.md) first.

### AI-Assisted Development

NegoLog ships guidance for AI coding assistants (Claude Code, Codex, Cursor, Copilot, ...): [AGENTS.md](AGENTS.md),
task skills for agents, opponent models, loggers, learning (RL / data-driven / LLM-based) agents and experiments in
`.agents/skills/` (linked from `.claude/skills` for Claude Code), and a knowledge graph of the components, their
techniques and papers in `.agents/graph/`. Ask your assistant, e.g., *"Design an agent that does well against
hardliners; check how the built-in agents solve it"*. See [.agents/README.md](.agents/README.md).

## Citation

If you use NegoLog in your research, please cite our [IJCAI 2024 Demo Track paper](https://doi.org/10.24963/ijcai.2024/998):

```bibtex
@inproceedings{Dogru2024NegoLog,
  title     = {{NegoLog}: An Integrated {Python}-based Automated Negotiation Framework with Enhanced Assessment Components},
  author    = {Do{\u{g}}ru, An{\i}l and Keskin, Mehmet Onur and Jonker, Catholijn M. and Baarslag, Tim and Aydo{\u{g}}an, Reyhan},
  booktitle = {Proceedings of the Thirty-Third International Joint Conference on Artificial Intelligence, {IJCAI-24}},
  publisher = {International Joint Conferences on Artificial Intelligence Organization},
  editor    = {Kate Larson},
  pages     = {8640--8643},
  year      = {2024},
  month     = aug,
  note      = {Demo Track},
  doi       = {10.24963/ijcai.2024/998},
  url       = {https://doi.org/10.24963/ijcai.2024/998}
}
```

The built-in agents and opponent models are re-implementations of the work of their original authors. Please also
cite the original papers given in their documentation if your research relies on them.

## License

NegoLog framework & library
Copyright (C) 2024 Anıl Doğru & M. Onur Keskin & Reyhan Aydoğan

This program is free software; you can redistribute it and/or modify it under the terms of the GNU General Public
License as published by the Free Software Foundation; either version 3 of the License.

This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without even the implied
warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the [GNU General Public License](LICENSE) for
more details.
