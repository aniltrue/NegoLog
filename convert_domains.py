import argparse
import sys

from domain_generator import PLATFORMS, CatalogManager, convert_domain

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Convert NegoLog domains into the formats of other negotiation "
                                                 "platforms, i.e., <output>/<platform>/<name>/.",
                                     epilog="Example: python convert_domains.py Small Human/NEGOTIATOR "
                                            "--platforms genius geniusweb negmas negotiator")
    parser.add_argument("domains", nargs="+", help="Domain names or namespaces (all of their domains) in the catalog.")
    parser.add_argument("--platforms", nargs="+", choices=PLATFORMS, required=True, help="Target platforms.")
    parser.add_argument("--root", default="domains", help="Directory of the domains. Default: domains")
    parser.add_argument("--output", default="converted_domains",
                        help="Directory of the converted domains. Default: converted_domains")
    parser.add_argument("--human-profile", choices=("A", "B"), default="A",
                        help="NEGOTIATOR: profile of the human in study.json; the other is the agent's. Default: A")
    parser.add_argument("--geniusweb-value-key", choices=("DiscreteValueSetUtilities", "discreteutils"),
                        default="DiscreteValueSetUtilities",
                        help="GeniusWeb: JSON key of the value utilities, 'DiscreteValueSetUtilities' (GeniusWeb "
                             "Python, ANL) or 'discreteutils' (read by NegMAS). Default: DiscreteValueSetUtilities")

    arguments = parser.parse_args()
    catalog = CatalogManager(arguments.root)
    frame = catalog.read()
    namespaces = frame["Namespace"].fillna("")
    folders = {}

    for name in arguments.domains:  # A name is a domain, or a namespace with its sub-namespaces
        rows = frame[(frame["DomainName"] == name) | (namespaces == name) | namespaces.str.startswith(name + "/")]

        if rows.empty:
            print(f"Domain or namespace ({name}) cannot be found in the catalog.", file=sys.stderr)
            sys.exit(1)

        folders.update({domain: catalog.folder(domain, namespace)
                        for domain, namespace in zip(rows["DomainName"], rows["Namespace"])})

    try:
        for folder in folders.values():
            for platform in arguments.platforms:
                convert_domain(folder, platform, arguments.output, human_profile=arguments.human_profile,
                               value_key=arguments.geniusweb_value_key)
    except Exception as exc:
        print(f"Domain conversion failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Converted domains: {len(folders)} to {', '.join(arguments.platforms)} (in '{arguments.output}').")
