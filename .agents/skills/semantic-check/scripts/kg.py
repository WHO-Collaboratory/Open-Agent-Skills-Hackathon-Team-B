"""Knowledge graphs of the Team B pipeline, built from upstream files only (never by a stage).

  dictionary_graph(project)  mapping configs + data dictionary descriptions
  aims_graph(project)        aims.json + the workbook's data dictionary
  run_graph(project)         stage records, gate results, approvals, input manifest
  crate_graph(project)       ro-crate-metadata.json (local RO-Crate 1.2 context, no network)
"""
import csv
import glob
import json
import os
import sys
from urllib.parse import quote

from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

TB = Namespace("https://w3id.org/teamb-pipeline#")
SCHEMA = Namespace("http://schema.org/")
HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SKILLS, "pipeline-harness", "scripts"))
import pipeline_lib as L  # noqa: E402

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))


def u(*parts):
    return URIRef("urn:teamb:" + "/".join(quote(str(p), safe="") for p in parts))


def new_graph():
    g = Graph()
    for p, ns in (("tb", TB), ("schema", SCHEMA), ("prov", PROV), ("dct", DCTERMS)):
        g.bind(p, ns)
    return g


# ------------------------------------------------------------------ data dictionary
def dictionary_descriptions(P):
    """{(table, column): description} from the extracted data_dictionary.csv, else the raw workbook."""
    out = {}
    hits = glob.glob(os.path.join(P.stage_dir("extract"), "*", "data_dictionary.csv"))
    if hits:
        with open(hits[0], encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                if (r.get("column") or "").strip():
                    out[(r["sheet"].strip().lower(), r["column"].strip())] = (r.get("description") or "").strip()
        return out
    for wb in P.input_files("raw_data"):
        try:
            sheets = L.read_table_file(wb)
        except ValueError:
            continue
        if "data_dictionary" in sheets:
            h, rows = sheets["data_dictionary"]
            i, j, k = h.index("sheet"), h.index("column"), h.index("description")
            for r in rows:
                if r[j]:
                    out[(str(r[i]).strip().lower(), str(r[j]).strip())] = str(r[k] or "").strip()
    return out


def add_dictionary_only(g, desc):
    for (t, c), d in desc.items():
        v = u("var", t, c)
        g.add((u("table", t), RDF.type, TB.Table))
        g.add((v, RDF.type, TB.Variable))
        g.add((v, TB.inTable, u("table", t)))
        g.add((v, SCHEMA.name, Literal(c)))
        if d:
            g.add((v, SCHEMA.description, Literal(d)))


def dictionary_graph(P, sources):
    g = new_graph()
    roles = add_roles(g)
    desc = dictionary_descriptions(P)
    for path in sorted(glob.glob(os.path.join(P.stage_dir("mapping"), "*.json"))):
        if os.path.basename(path).startswith("_"):
            continue
        sources.append(P.rel(path))
        cfg = json.load(open(path, encoding="utf-8"))
        if cfg.get("dataset_role") == "metadata":
            continue  # the data dictionary describes the others; it is not itself data
        t = (cfg.get("dataset_name") or os.path.basename(path)[:-5]).lower()
        tab = u("table", t)
        g.add((tab, RDF.type, TB.Table))
        g.add((tab, SCHEMA.name, Literal(t)))
        refs = {c for r in cfg.get("reference_datasets", []) for c in r.get("linked_columns", [])}
        for c in cfg.get("columns", []):
            v = u("var", t, c.get("target_column") or c.get("source_column"))
            g.add((v, RDF.type, TB.Variable))
            g.add((v, TB.inTable, tab))
            g.add((v, SCHEMA.name, Literal(c.get("source_column"))))
            if c.get("inferred_type"):
                g.add((v, TB.valueType, Literal(c["inferred_type"])))
            if c.get("semantic_role"):
                g.add((v, TB.hasRole, role_iri(c["semantic_role"])))
            if c.get("links_to"):
                t2, c2 = c["links_to"].split(".", 1)
                g.add((v, TB.linksTo, u("var", t2, c2)))
            if isinstance(c.get("contains_pii"), bool):
                g.add((v, TB.containsPersonalData, Literal(c["contains_pii"], datatype=XSD.boolean)))
            d = desc.get((t, c.get("source_column"))) or (c.get("notes") or "").strip()
            if d:
                g.add((v, SCHEMA.description, Literal(d)))
            dom = c.get("reference_dataset") or c.get("allowed_values") or (
                "reference dataset" if c.get("target_column") in refs else None)
            if dom:
                g.add((v, TB.domainFrom, Literal(json.dumps(dom) if not isinstance(dom, str) else dom)))
    return g


# ------------------------------------------------------------------ roles and the published schema
ACCEPTS = {"identifier": ["identifier", "string"], "date": ["date", "datetime"], "number": ["integer", "float"],
           "categorical": ["categorical", "string"], "boolean": ["boolean"], "text": ["string", "unknown"], "any": ["any"]}


def role_iri(name):
    return URIRef(str(TB) + "role_" + str(name))


def add_roles(g):
    import yaml
    roles = yaml.safe_load(open(os.path.join(SKILLS, "pipeline-harness", "references", "roles.yaml"), encoding="utf-8"))["roles"]
    for r, spec in roles.items():
        g.add((role_iri(r), RDF.type, TB.Role))
        for t in ACCEPTS.get(spec.get("type", "any"), ["any"]):
            g.add((role_iri(r), TB.acceptsType, Literal(t)))
    return roles


def published_graph(P, sources):
    g = new_graph()
    add_roles(g)
    path = os.path.join(P.stage_dir("export"), "published", "schema.json")
    sources.append(P.rel(path))
    sc = json.load(open(path, encoding="utf-8"))
    for t, spec in sc.get("tables", {}).items():
        tab = u("table", t)
        g.add((tab, RDF.type, TB.PublishedTable))
        for c in spec.get("columns", []):
            v = u("var", t, c["name"])
            g.add((v, RDF.type, TB.Variable))
            g.add((v, TB.inTable, tab))
            g.add((v, SCHEMA.name, Literal(c["name"])))
            if c.get("role"):
                g.add((v, TB.hasRole, role_iri(c["role"])))
            if c.get("type"):
                g.add((v, TB.valueType, Literal(c["type"])))
            if c.get("links_to"):
                t2, c2 = c["links_to"].split(".", 1)
                g.add((v, TB.linksTo, u("var", t2, c2)))
    return g


# ------------------------------------------------------------------ aims
PICOT = {"P": TB.Population, "I": TB.Intervention, "C": TB.Comparison, "O": TB.Outcome, "T": TB.TimeFrame}


def aims_graph(P, sources):
    g = new_graph()
    add_dictionary_only(g, dictionary_descriptions(P))
    path = os.path.join(P.stage_dir("aims"), "aims.json")
    sources.append(P.rel(path))
    a = json.load(open(path, encoding="utf-8"))
    for r in a.get("requirements", []):
        n = u("req", r.get("id"))
        g.add((n, RDF.type, TB.Requirement))
        src = r.get("source") or {}
        if src.get("quote"):
            g.add((n, SCHEMA.citation, Literal(src["quote"])))
        for ln in src.get("lines") or []:
            g.add((n, SCHEMA.position, Literal(int(ln))))
    for o in a.get("out_of_scope", []):
        if (o.get("reason") or "").strip():
            g.add((u("req", o.get("requirement")), SCHEMA.disambiguatingDescription, Literal(o["reason"])))
    for aim in a.get("aims", []):
        an = u("aim", aim.get("id"))
        g.add((an, RDF.type, TB.Aim))
        for rid in aim.get("requirements", []):
            g.add((u("req", rid), TB.servedBy, an))
        for k, cls in PICOT.items():
            el = (aim.get("picot") or {}).get(k)
            if el is None:
                continue
            en = u("aim", aim.get("id"), k)
            g.add((an, SCHEMA.hasPart, en))
            g.add((en, RDF.type, cls))
            if el.get("applicable") is False:
                g.add((en, RDF.type, TB.NotApplicable))
                if el.get("reason"):
                    g.add((en, SCHEMA.disambiguatingDescription, Literal(el["reason"])))
            if el.get("text"):
                g.add((en, SCHEMA.description, Literal(el["text"])))
            for dref in el.get("data") or []:
                if dref.get("sheet") and dref.get("column"):
                    g.add((en, TB.boundTo, u("var", dref["sheet"].lower(), dref["column"])))
    return g


# ------------------------------------------------------------------ provenance of the run
def run_graph(P, sources):
    g = new_graph()
    man_p = os.path.join(P.pipe, "input_manifest.json")
    sources.append(P.rel(man_p))
    man = json.load(open(man_p, encoding="utf-8"))
    for iid, files in man["inputs"].items():
        for rel, meta in files.items():
            n = u("file", rel)
            g.add((n, RDF.type, TB.InputFile))
            g.add((n, SCHEMA.additionalType, Literal(iid)))
            g.add((n, TB.sha256, Literal(meta["sha256"])))
    order = [s["id"] for s in P.layout["stages"]]
    for sid in order:
        rec = P.record(sid)
        if not rec or sid == "pipeline" or rec.get("status") not in ("passed", "approved", "awaiting_approval"):
            continue
        st = P.stage(sid)
        sources.append(P.rel(P.record_path(sid)))
        run, gate = u("run", sid), u("gate", sid)
        g.add((run, RDF.type, TB.CheckpointRun if st.get("checkpoint") else TB.StageRun))
        g.add((run, SCHEMA.identifier, Literal(sid)))
        g.add((gate, RDF.type, TB.GateRun))
        val = os.path.join(P.pipe, rec.get("validation") or "")
        frm = os.path.join(P.pipe, rec.get("formal") or "")
        vpass = os.path.isfile(val) and json.load(open(val, encoding="utf-8")).get("passed") is True
        fpass = os.path.isfile(frm) and json.load(open(frm, encoding="utf-8")).get("passed") is True
        g.add((gate, TB.passedValidator, Literal(vpass)))
        g.add((gate, TB.passedFormal, Literal(fpass)))
        for rel, sha in (rec.get("outputs") or {}).items():
            n = u("file", rel)
            g.add((n, RDF.type, TB.PublishedOutput if st.get("publishes") else TB.StageOutput))
            g.add((n, PROV.wasGeneratedBy, run))
            g.add((n, TB.checkedBy, gate))
            g.add((n, TB.sha256, Literal(sha)))
        sreads, ireads = L.direct_reads(P.layout, sid)
        for up in sreads:
            if P.record(up) and P.record(up).get("status") != "skipped":
                g.add((run, TB.dependsOn, u("run", up)))
        for iid in ireads:
            for rel in man["inputs"].get(iid, {}):
                g.add((run, TB.dependsOn, u("file", rel)))
        appr = P.approval(sid)
        if appr:
            an = u("approval", sid)
            g.add((an, RDF.type, TB.Approval))
            g.add((run, TB.approvedBy, an))
            g.add((an, TB.digestMatches, Literal(appr.get("outputs_digest") == rec.get("outputs_digest"))))
    return g


# ------------------------------------------------------------------ RO-Crate
def crate_graph(P, sources):
    crate = os.path.join(P.stage_dir("package"), "crate")
    meta_p = os.path.join(crate, "ro-crate-metadata.json")
    sources.append(P.rel(meta_p))
    meta = json.load(open(meta_p, encoding="utf-8"))
    declared = meta.get("@context")
    if declared not in ("https://w3id.org/ro/crate/1.2/context", ["https://w3id.org/ro/crate/1.2/context"]):
        raise ValueError(f"unexpected @context {declared!r}: the local context subset covers RO-Crate 1.2 only")
    ctx = json.load(open(os.path.join(os.path.dirname(HERE), "context", "ro-crate-1.2-subset.jsonld"),
                         encoding="utf-8"))["@context"]
    g = new_graph()
    g.parse(data=json.dumps({"@context": ctx, "@graph": meta["@graph"]}), format="json-ld",
            base="file:///crate/")
    g += run_graph(P, sources)
    # link each stage run to its CreateAction (by identifier)
    for act in g.subjects(RDF.type, SCHEMA.CreateAction):
        ident = g.value(act, SCHEMA.identifier)
        if ident is not None:
            g.add((u("run", str(ident)), TB.publishedAs, act))
    return g
