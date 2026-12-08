"""Graft Madrid's editable-image branch onto a target's original capture graph."""

import argparse
from copy import deepcopy
import json
from pathlib import Path
import re


PIPELINES = ("normalsnapshot", "satsnapshot", "leicasnapshot")
SPLIT = "virtualInstanceEditable"
ENCODER = "HeicEditableInstance0"
CONTAINER = "yuv2HeicEditableInstance"
JPEG = "jpegrAggrInstance"
HEIF = "HeifEditInstance"
BRANCH = (SPLIT, ENCODER, CONTAINER)
PASSTHROUGH = ((SPLIT, 1, ENCODER, 0), (ENCODER, 0, CONTAINER, 0),
               (ENCODER, 1, CONTAINER, 1), (CONTAINER, 0, JPEG, 12))
EDITABLE_PLUGINS = {
    ENCODER: "com.xiaomi.plugin.offcamheic",
    CONTAINER: "com.xiaomi.plugin.yuv2Heic",
    JPEG: "com.xiaomi.plugin.jpegrAggr",
    HEIF: "com.xiaomi.plugin.heifedit",
}


def endpoints(link):
    source, target = link["SrcPort"], link["DstPort"]
    return source["NodeInstance"], source["PortId"], target["NodeInstance"], target["PortId"]


def one(rows, predicate, description):
    matches = [row for row in rows if predicate(row)]
    if len(matches) != 1:
        raise ValueError(f"Expected one {description}, found {len(matches)}")
    return matches[0]


def graft(stock, madrid):
    if stock["PipelineName"] != madrid["PipelineName"]:
        raise ValueError("Stock and donor pipeline names differ")
    result = deepcopy(stock)
    nodes = result["NodesList"]["Node"]
    links = result["PortLinkages"]["Link"]
    donor_nodes = madrid["NodesList"]["Node"]
    donor_links = madrid["PortLinkages"]["Link"]
    names = {node["NodeInstance"] for node in nodes}
    if any(name in names for name in BRANCH):
        raise ValueError("The target already defines an editable-image branch")
    if JPEG not in names or any(endpoints(link)[2:] == (JPEG, 12) for link in links):
        raise ValueError("The target has no available editable JPEG input")

    filter_node = "LeicaFilterInstance0" if "LeicaFilterInstance0" in names else "FilterInstance0"
    previous = one(links, lambda link: endpoints(link)[2:] == (filter_node, 0),
                   "pre-filter input")
    if previous["SrcPort"].get("PortFormat") != "YUV420_NV12":
        raise ValueError("Expected NV12 at the pre-filter split")

    for name in BRANCH:
        node = deepcopy(one(donor_nodes, lambda item: item["NodeInstance"] == name, name))
        nodes.append(node)

    for node in nodes:
        plugin = EDITABLE_PLUGINS.get(node["NodeInstance"])
        if plugin is not None:
            if node["NodeName"] != plugin:
                raise ValueError(f"Unexpected plugin at {node['NodeInstance']}")
            node["NodeName"] = plugin + ".madrid-reedit"

    # Keep the target's input/output formats, buffer types and follow-port settings.
    # Only the endpoints adjacent to the new splitter need to change.
    splitter_in = deepcopy(one(donor_links, lambda link: endpoints(link)[2:] == (SPLIT, 0),
                               "donor splitter input"))
    splitter_in["SrcPort"] = previous["SrcPort"]
    splitter_out = deepcopy(one(donor_links, lambda link: endpoints(link) == (SPLIT, 0, filter_node, 0),
                                "donor filtered branch"))
    splitter_out["DstPort"] = previous["DstPort"]
    links[links.index(previous)] = splitter_in
    links.append(splitter_out)

    new_edges = list(PASSTHROUGH)
    if HEIF in names:
        if any(endpoints(link)[2:] == (HEIF, 12) for link in links):
            raise ValueError("The target already uses the editable HEIF input")
        new_edges.append((JPEG, 1, HEIF, 12))
    for edge in new_edges:
        links.append(deepcopy(one(donor_links, lambda link: endpoints(link) == edge, str(edge))))
    return result


def load(path):
    text = path.read_text(encoding="utf-8-sig")
    # Stock JsonCpp configurations may include comments and trailing commas.
    string = r'"(?:\\.|[^"\\])*"'
    text = re.sub(f"{string}|//[^\n]*|/\\*[\\s\\S]*?\\*/",
                  lambda match: match.group() if match.group().startswith('"') else ' ', text)
    text = re.sub(rf"{string}|,(?=\s*[\]}}])",
                  lambda match: match.group() if match.group().startswith('"') else '', text)
    return json.loads(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stock", type=Path, help="Target firmware's etc/camera/xiaomi directory")
    parser.add_argument("madrid", type=Path, help="Madrid firmware's etc/camera/xiaomi directory")
    parser.add_argument("out", type=Path, help="Separate directory for generated capture graphs")
    args = parser.parse_args()
    if args.out.resolve() in (args.stock.resolve(), args.madrid.resolve()):
        parser.error("Use a separate output directory")

    patched = {}
    for name in PIPELINES:
        file = name + ".json"
        patched[file] = graft(load(args.stock / file), load(args.madrid / file))

    args.out.mkdir(parents=True, exist_ok=True)
    for file, graph in patched.items():
        (args.out / file).write_text(json.dumps(graph, indent=4) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
