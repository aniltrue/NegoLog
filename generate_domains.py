import argparse
import os.path
import sys
from typing import Union, get_origin

import yaml
from domain_generator import BundleModel, PLATFORMS, load_domain_bundle, generate_converted_bundle

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate a bundle of random domains, one for each combination of the "
                                                 "given ranges, and add them to the catalog. The arguments override "
                                                 "the values in the YAML file.",
                                     epilog="Example: python generate_domains.py domain_generator/bundle_example.yaml "
                                            "--size-ranges [0,1000] [1000,10000] --opposition-ranges [0.0,0.1] [0.1,0.2] "
                                            "--platforms negolog genius --output converted_domains")
    parser.add_argument("config", nargs="?", help="Path to the domain bundle (YAML) file.")
    parser.add_argument("--root", default="domains", help="Directory of the domains. Default: domains")
    parser.add_argument("--platforms", nargs="+", choices=("negolog",) + PLATFORMS, default=["negolog"],
                        help="Platforms of the generated domains. 'negolog' adds them to the catalog (--root); the "
                             "others are generated in a temporary directory, then converted into --output. "
                             "Default: negolog")
    parser.add_argument("--output", default="converted_domains",
                        help="Directory of the converted domains, i.e., <output>/<platform>/<name>/. "
                             "Default: converted_domains")
    parser.add_argument("--human-profile", choices=("A", "B"), default="A",
                        help="NEGOTIATOR: profile of the human in study.json; the other is the agent's. Default: A")
    parser.add_argument("--geniusweb-value-key", choices=("DiscreteValueSetUtilities", "discreteutils"),
                        default="DiscreteValueSetUtilities",
                        help="GeniusWeb: JSON key of the value utilities, 'DiscreteValueSetUtilities' (GeniusWeb "
                             "Python, ANL) or 'discreteutils' (read by NegMAS). Default: DiscreteValueSetUtilities")

    for name, field in BundleModel.model_fields.items():  # Each bundle field is a CLI argument
        flag = "--" + name.replace("_", "-")

        if get_origin(field.annotation) is list:  # Each item is parsed as in YAML, e.g., [0.1,0.3]
            parser.add_argument(flag, dest=name, nargs="+", type=yaml.safe_load, default=argparse.SUPPRESS,
                                help=field.description)
        elif field.annotation in (str, Union[None, str]):  # e.g., the prefix and the namespace
            parser.add_argument(flag, dest=name, default=argparse.SUPPRESS, help=field.description)
        else:  # Numbers, mappings and 'null' are parsed as in YAML
            parser.add_argument(flag, dest=name, type=yaml.safe_load, default=argparse.SUPPRESS,
                                help=field.description)

    arguments = vars(parser.parse_args())
    bundle_path = arguments.pop("config")
    root = arguments.pop("root")
    platforms = list(dict.fromkeys(arguments.pop("platforms")))
    converted = [platform for platform in platforms if platform != "negolog"]
    output = arguments.pop("output")
    options = {"human_profile": arguments.pop("human_profile"), "value_key": arguments.pop("geniusweb_value_key")}

    if bundle_path is not None and not os.path.exists(bundle_path):
        print(f"File ({bundle_path}) cannot be found!")

        exit(1)

    try:
        bundle = load_domain_bundle(bundle_path or {}, arguments)
        rows, failed = generate_converted_bundle(bundle, converted, output, root if "negolog" in platforms else None,
                                                 **options)
    except Exception as exc:
        print(f"Domain generation failed: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Generated domains: {len(rows)}" + (f" (in '{root}')" if "negolog" in platforms else "") +
          (f", converted to {', '.join(converted)} (in '{output}')." if converted else "."))

    if len(failed) > 0:
        print(f"Failed domains: {len(failed)} ({', '.join(failed)}).", file=sys.stderr)
        sys.exit(1)
