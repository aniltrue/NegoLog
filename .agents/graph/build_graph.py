"""
    Builds the NegoLog knowledge graph for AI assistants (run from the repository root):

    1. Code graph via graphify (AST only, no LLM, no API key): ``.agents/graph/graph.json`` (not committed; without
       it, the code part of ``negolog.json`` is reused). The scope is set in
       ``.agents/graph/.graphify_build.json`` (the framework and its components; no tests, web, docs or data).
    2. NegoLog knowledge layer: ``.agents/graph/knowledge.json`` - each agent / opponent model / logger / pairing scheme
       is linked to the techniques it implements, the papers its docstring cites, the opponent models an agent uses, and
       the logger dependencies.
    3. Merged graph: ``.agents/graph/negolog.json`` - query this one, e.g.
       ``graphify explain "Tit-for-tat" --graph .agents/graph/negolog.json``

    Usage:
        python .agents/graph/build_graph.py                    # all steps (graphify must be installed: pip install graphifyy)
        python .agents/graph/build_graph.py --skip-code        # only the knowledge layer + merge (no graphify needed)
        python .agents/graph/build_graph.py --extra my_agents  # include your own modules in the knowledge layer
"""
import argparse
import importlib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.getcwd())

GRAPH_DIR = os.path.join(".agents", "graph")

# Curated technique map (keep in sync with .agents/skills/negolog/references/strategies.md)
TECHNIQUES = {
    "Time-dependent concession (Boulware / Conceder)": ["BoulwareAgent", "ConcederAgent", "LinearAgent", "ChargingBoul",
                                                        "Kawaii", "ParsCatAgent", "Rubick", "HybridAgent"],
    "Hardliner strategy": ["HardHeaded", "DreamTeam109Agent", "YXAgent", "Gahboninho", "AgentLG"],
    "Tit-for-tat / behavior-based concession": ["NiceTitForTat", "HybridAgent", "MICROAgent", "AntHeartAgent", "Nozomi"],
    "Estimating the opponent's concession": ["AgentK", "Yushu", "CUHKAgent", "AgentKN", "Gahboninho", "Atlas3Agent",
                                             "IAMhaggler", "AgentBuyog"],
    "Time-series prediction of the opponent": ["IAMhaggler", "AgentBuyog", "RegressionCOMBOpponentModel"],
    "Nash / Kalai seeking bid selection": ["NiceTitForTat", "Caduceus2015", "HybridAgentWithOppModel", "CBOMAgent",
                                           "AgentBuyog"],
    "Iso-utility trade-off with an opponent model": ["HardHeaded", "CUHKAgent", "ExploitAgent", "AgentKN", "Atlas3Agent",
                                                     "RandomDance", "Rubick", "Agent007"],
    "Stochastic / pattern switching": ["PonPokoAgent", "RandomDance", "ChargingBoul", "Agent007"],
    "Bid search (simulated annealing / genetic algorithm)": ["AgentKN", "Kawaii", "Atlas3Agent", "SAGAAgent"],
    "Meta-agent (portfolio of experts)": ["Caduceus"],
    "Learning across sessions (repeated negotiation)": ["ChargingBoul", "ExploitAgent", "LuckyAgent2022",
                                                        "DreamTeam109Agent", "AntHeartAgent", "Rubick"],
    "Knowledge base of past negotiations": ["KBAgent"],
    "Human-agent negotiation": ["KBAgent", "HybridAgent", "CBOMAgent"],
    "Self-preference estimation": ["AgentGG", "AhBuNeAgent", "SAGAAgent"],
    "AC_next acceptance": ["BoulwareAgent", "ConcederAgent", "LinearAgent", "HybridAgent", "ChargingBoul",
                           "AntHeartAgent"],
    "Constant-threshold acceptance": ["YXAgent", "DreamTeam109Agent"],
    "End-game acceptance of the best received offer": ["AgentLG", "Gahboninho", "Yushu", "CUHKAgent", "ChargingBoul",
                                                       "Agent007"],
    "Frequency opponent model": ["ClassicFrequencyOpponentModel", "SmithFrequencyOpponentModel", "CUHKOpponentModel",
                                 "GeniusWebFrequencyOpponentModel", "ANLFrequencyOpponentModel", "BuyogOpponentModel",
                                 "GahboninhoOpponentModel", "WindowedFrequencyOpponentModel"],
    "Bayesian opponent model": ["BayesianOpponentModel", "StepwiseCOMBOpponentModel", "ExpectationCOMBOpponentModel",
                                "RegressionCOMBOpponentModel"],
    "Preference-ordering opponent model": ["ConflictBasedOpponentModel"],
    "Statistical significance tests": ["StatisticalTestLogger", "EstimatorStatisticalTestLogger",
                                       "DomainCorrelationLogger", "EstimatorDomainCorrelationLogger"],
    "Opponent model evaluation": ["EstimatorMetricLogger", "EstimatorOnlyFinalMetricLogger", "EstimatedParetoLogger",
                                  "EstimatedBidSpaceLogger", "EstimatedUtilityLogger", "EstimatedMoveLogger"],
    "Negotiation dynamics (moves)": ["MoveAnalyzeLogger", "EstimatedMoveLogger"],
}

REFERENCE = re.compile(r"^\.\. \[([^\]]+)\]\s+(.+)$", re.MULTILINE)


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def run_graphify():
    graphify = shutil.which("graphify")

    if graphify is None:
        raise SystemExit("graphify is not installed (pip install graphifyy), or use --skip-code.")

    environment = dict(os.environ, GRAPHIFY_OUT=GRAPH_DIR)
    subprocess.run([graphify, "update", "."], check=True, env=environment)


def components(extra):
    sys.path.insert(0, os.path.join(".agents", "skills", "negolog", "scripts"))
    catalog = importlib.import_module("catalog")

    return catalog.collect(catalog.MODULES + extra)


def build_knowledge(code_graph, found):
    nodes, links = {}, []
    by_label = {}

    for node in code_graph["nodes"]:
        by_label.setdefault((node["label"], node.get("source_file")), node["id"])

    def add_node(node_id, label, kind, source_file="", text=""):
        nodes.setdefault(node_id, {"id": node_id, "label": label, "norm_label": label.lower(), "file_type": "knowledge",
                                   "_origin": "negolog", "community_name": f"Knowledge: {kind}", "kind": kind,
                                   "source_file": source_file, "source_location": "", "text": text})

    def add_link(source, target, relation):
        links.append({"source": source, "target": target, "relation": relation, "confidence": "EXTRACTED",
                      "confidence_score": 1., "_origin": "negolog", "weight": 1.})

    class_ids = {}

    for name, (kind, cls) in found.items():
        path = os.path.relpath(inspect.getsourcefile(cls), os.getcwd()).replace("\\", "/")
        node_id = by_label.get((name, path))

        if node_id is None:  # Not in the code graph (e.g. outside its scope): add a knowledge node
            node_id = "component_" + slug(name)
            add_node(node_id, name, kind, path)

        class_ids[name] = node_id

        add_node("kind_" + kind, {"agents": "Agent", "models": "Opponent model", "loggers": "Logger",
                                  "pairing": "Pairing scheme"}[kind], "component kinds")
        add_link(node_id, "kind_" + kind, "is_a")

        for key, text in REFERENCE.findall(inspect.cleandoc(cls.__doc__ or "")):
            paper_id = "paper_" + slug(key)
            add_node(paper_id, f"[{key}] {text[:160]}", "papers", text=text)
            add_link(node_id, paper_id, "cites")

    for technique, names in TECHNIQUES.items():
        technique_id = "technique_" + slug(technique)
        add_node(technique_id, technique, "techniques")

        for name in names:
            if name in class_ids:
                add_link(class_ids[name], technique_id, "implements")

    models = [name for name, (kind, _) in found.items() if kind == "models"]

    for name, (kind, cls) in found.items():
        if kind == "agents":  # Opponent models used in the agent's folder
            folder = os.path.dirname(inspect.getsourcefile(cls))
            source = " ".join(open(os.path.join(folder, file), encoding="utf-8", errors="ignore").read()
                              for file in os.listdir(folder) if file.endswith(".py"))

            for model in models:
                if re.search(r"\b" + model + r"\b", source):
                    add_link(class_ids[name], class_ids[model], "uses_opponent_model")
        elif kind == "loggers":
            for dependency in cls.dependencies():
                if dependency.__name__ in class_ids:
                    add_link(class_ids[name], class_ids[dependency.__name__], "depends_on")

    return {"nodes": list(nodes.values()), "links": links}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build the NegoLog knowledge graph.")
    parser.add_argument("--skip-code", action="store_true", help="Do not rebuild the code graph via graphify")
    parser.add_argument("--extra", nargs="+", default=[], help="Your own modules to include")
    args = parser.parse_args()

    if not args.skip_code:
        run_graphify()

    code_path = os.path.join(GRAPH_DIR, "graph.json")

    if os.path.isfile(code_path):
        with open(code_path, encoding="utf-8") as file:
            graph = json.load(file)
    else:  # Only the merged graph is distributed: take its code part
        with open(os.path.join(GRAPH_DIR, "negolog.json"), encoding="utf-8") as file:
            graph = json.load(file)

        graph["nodes"] = [node for node in graph["nodes"] if node.get("_origin") != "negolog"]
        graph["links"] = [link for link in graph["links"] if link.get("_origin") != "negolog"]

    knowledge = build_knowledge(graph, components(args.extra))

    with open(os.path.join(GRAPH_DIR, "knowledge.json"), "w", encoding="utf-8") as file:
        json.dump(knowledge, file, indent=1, ensure_ascii=False)

    graph["nodes"] = graph["nodes"] + knowledge["nodes"]
    graph["links"] = graph["links"] + knowledge["links"]

    with open(os.path.join(GRAPH_DIR, "negolog.json"), "w", encoding="utf-8") as file:
        json.dump(graph, file, ensure_ascii=False)

    print(f"Knowledge layer: {len(knowledge['nodes'])} nodes, {len(knowledge['links'])} links -> "
          f"{os.path.join(GRAPH_DIR, 'negolog.json')}")
