#!/usr/bin/env python3
"""Semantic checks (OWL 2 RL + SHACL) of the Team B pipeline.

  python check.py <set> [--project .] [--out outputs/00_pipeline/semantic]

<set>: dictionary (stage mapping) · aims (stage aims) · published (stage export: schema.json) ·
run (provenance of the run so far) ·
crate (stage package: the RO-Crate plus the run's provenance). Steps:
  1. knowledge graph (kg.py), built from upstream files, never by the stage under check;
  2. OWL 2 RL closure (owlrl) with ontology/tb.ttl;
  3. graph_consistent: no member of owl:Nothing, no node in two disjoint classes
     (the counterpart of Z3's facts_consistent: an inconsistent graph proves nothing);
  4. SHACL (pySHACL) with the set's shapes on the closed graph, no further inference;
  5. one result per targeted node shape. A shape with no focus nodes fails (vacuity guard)
     unless it carries tb:vacuousAllowed with the reason.
Writes <out>/<set>.kg.nt (sorted N-Triples), <set>.report.ttl, <set>.json.
Exit 0 all passed · 1 a check failed · 4 usage · 127 rdflib/pyshacl/owlrl missing.
"""
import argparse
import hashlib
import json
import os
import sys
for _s in (sys.stdout, sys.stderr):  # Windows consoles and pipes may not be UTF-8: never crash on a symbol
    try:
        _s.reconfigure(errors="replace")
    except Exception:
        pass
import time

sys.dont_write_bytecode = True
try:
    import owlrl
    import pyshacl
    import rdflib
    from rdflib import Graph, Namespace
    from rdflib.namespace import OWL, RDF
except ImportError as e:  # pragma: no cover
    print(f"semantic-check needs rdflib, pyshacl and owlrl (python -m pip install rdflib pyshacl owlrl): {e}")
    sys.exit(127)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kg  # noqa: E402

SH = Namespace("http://www.w3.org/ns/shacl#")
SETS = {
    "dictionary": (["dictionary.ttl"], kg.dictionary_graph),
    "aims": (["aims.ttl"], kg.aims_graph),
    "run": (["run.ttl"], kg.run_graph),
    "published": (["published.ttl"], kg.published_graph),
    "crate": (["run.ttl", "crate.ttl"], kg.crate_graph),
}


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def rdf_list(g, head):
    out = []
    while head and head != RDF.nil:
        out.append(g.value(head, RDF.first))
        head = g.value(head, RDF.rest)
    return out


def consistency(closed):
    problems = [f"{s} is a member of owl:Nothing" for s in closed.subjects(RDF.type, OWL.Nothing)]
    for adc in closed.subjects(RDF.type, OWL.AllDisjointClasses):
        members = rdf_list(closed, closed.value(adc, OWL.members))
        for i, a in enumerate(members):
            for b in members[i + 1:]:
                for x in set(closed.subjects(RDF.type, a)) & set(closed.subjects(RDF.type, b)):
                    problems.append(f"{x} is both {a} and {b} (declared disjoint)")
    for a, b in closed.subject_objects(OWL.disjointWith):
        for x in set(closed.subjects(RDF.type, a)) & set(closed.subjects(RDF.type, b)):
            problems.append(f"{x} is both {a} and {b} (declared disjoint)")
    return problems


def focus_nodes(shapes, ns, data):
    nodes, targeted = set(), False
    for c in shapes.objects(ns, SH.targetClass):
        targeted = True
        nodes |= set(data.subjects(RDF.type, c))
    for n in shapes.objects(ns, SH.targetNode):
        targeted = True
        if (n, None, None) in data:
            nodes.add(n)
    for p in shapes.objects(ns, SH.targetSubjectsOf):
        targeted = True
        nodes |= set(data.subjects(p, None))
    for p in shapes.objects(ns, SH.targetObjectsOf):
        targeted = True
        nodes |= {o for o in data.objects(None, p) if not isinstance(o, rdflib.Literal)}
    return nodes if targeted else None


def shape_of_result(shapes, src):
    if (src, RDF.type, SH.NodeShape) in shapes:
        return src
    parent = shapes.value(predicate=SH.property, object=src)
    return parent if parent is not None else src


def local(n):
    s = str(n)
    return s.split("#")[-1]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("set", choices=sorted(SETS))
    ap.add_argument("--project", default=".")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    P = kg.L.Project(a.project)
    out = a.out or os.path.join(P.pipe, "semantic")
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    shape_files, builder = SETS[a.set]
    result = {"set": a.set, "created": kg.L.now(), "passed": False, "errors": [], "checks": [], "sources": [],
              "engine": {"rdflib": rdflib.__version__, "pyshacl": pyshacl.__version__,
                         "owlrl": getattr(owlrl, "__version__", "?"),
                         "inference": "OWL 2 RL (owlrl), then SHACL without further inference"}}

    def finish(res):
        json.dump(res, open(os.path.join(out, f"{a.set}.json"), "w", encoding="utf-8"), indent=2)
        for c in res["checks"]:
            print(f"  {'✓' if c['passed'] else '✗'} {c['id']}: {c['focus_nodes']} focus node(s), {c['violations']} violation(s)")
            if not c["passed"]:
                for m in c["messages"][:5]:
                    print(f"      {m}")
        for e in res["errors"]:
            print(f"  ✗ {e}")
        print(f"semantic {a.set}: {'PASSED' if res['passed'] else 'FAILED'}")
        return 0 if res["passed"] else 1

    try:
        data = builder(P, result["sources"])
    except Exception as e:
        result["errors"].append(f"knowledge graph could not be built: {type(e).__name__}: {e}")
        return finish(result)
    ont_path = os.path.join(ASSETS, "ontology", "tb.ttl")
    ontology = Graph().parse(ont_path, format="turtle")
    shapes = Graph()
    shape_paths = [os.path.join(ASSETS, "shapes", f) for f in shape_files]
    for p in shape_paths:
        shapes.parse(p, format="turtle")
    kg_file = os.path.join(out, f"{a.set}.kg.nt")
    lines = sorted(set(data.serialize(format="nt").splitlines()))
    open(kg_file, "w", encoding="utf-8").write("\n".join(l for l in lines if l.strip()) + "\n")
    closed = Graph()
    for t in data:
        closed.add(t)
    for t in ontology:
        closed.add(t)
    n0 = len(closed)
    owlrl.DeductiveClosure(owlrl.OWLRL_Semantics, axiomatic_triples=False, datatype_axioms=False).expand(closed)
    result["triples"] = {"knowledge_graph": len(data), "with_ontology": n0, "inferred": len(closed) - n0}
    problems = consistency(closed)
    result["checks"].append({"id": "graph_consistent", "kind": "consistency",
                             "description": "Knowledge graph and ontology consistent under OWL 2 RL (vacuity guard).",
                             "focus_nodes": len(set(closed.subjects())), "violations": len(problems),
                             "passed": not problems, "messages": problems[:10]})
    conforms, report, _ = pyshacl.validate(closed, shacl_graph=shapes, inference="none", advanced=True,
                                           allow_warnings=True, abort_on_first=False)
    report.serialize(os.path.join(out, f"{a.set}.report.ttl"), format="turtle")
    per_shape = {}
    for r in report.subjects(RDF.type, SH.ValidationResult):
        ns = shape_of_result(shapes, report.value(r, SH.sourceShape))
        per_shape.setdefault(ns, []).append(f"{report.value(r, SH.focusNode)}: {report.value(r, SH.resultMessage)}")
    for ns in sorted(set(shapes.subjects(RDF.type, SH.NodeShape)), key=str):
        focus = focus_nodes(shapes, ns, closed)
        if focus is None:
            continue
        viol = sorted(per_shape.get(ns, []))
        allowed = shapes.value(ns, kg.TB.vacuousAllowed)
        vacuous = len(focus) == 0 and allowed is None
        entry = {"id": local(ns), "kind": "shape", "description": str(shapes.value(ns, SH.description) or ""),
                 "focus_nodes": len(focus), "violations": len(viol), "passed": not viol and not vacuous,
                 "messages": (["vacuous: no focus nodes in this graph"] if vacuous else []) + viol[:10]}
        if len(focus) == 0 and allowed is not None:
            entry["vacuous_allowed"] = str(allowed)
        result["checks"].append(entry)
    result["shacl_conforms"] = bool(conforms)
    result["files"] = {"knowledge_graph": os.path.basename(kg_file), "report": f"{a.set}.report.ttl",
                       "ontology_md5": md5(ont_path), "shapes_md5": {os.path.basename(p): md5(p) for p in shape_paths}}
    result["seconds"] = round(time.time() - t0, 2)
    result["passed"] = all(c["passed"] for c in result["checks"]) and not result["errors"]
    return finish(result)


if __name__ == "__main__":
    sys.exit(main())
