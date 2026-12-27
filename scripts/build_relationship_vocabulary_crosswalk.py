"""V3: inventory every relationship term MoneySweep declares or emits, and check the crosswalk.

    python scripts/build_relationship_vocabulary_crosswalk.py          # write the report
    python scripts/build_relationship_vocabulary_crosswalk.py --check  # fail if stale or unmapped

Read-only over the repository. Terms come from four places:

- schema enums under a relationship key (``edge_type``, ``relationship_type``, ``relation_type``);
- the government-entity relationship config;
- the entity-network kernel's blocked money-movement verbs (its eight relationship families are
  the classification axis every concept is placed on, not terms);
- Python code under ``moneysweep/``, ``scripts/`` and ``server/`` that sets a relationship key
  to a string literal, a conditional of literals, a ``.get()`` default, or a value from a
  module-level ``*_EDGE_TYPE`` mapping.

Code that sets a relationship key from any other expression is a *dynamic site*. Its terms
cannot be read statically, so the crosswalk must name the vocabulary each dynamic site draws
from. The check fails on any term or dynamic site the crosswalk does not account for.

Write-time vocabulary check: a term is *canonical* when it is the id of the concept it maps to
EXACTly in the same direction, or an EXACT ``canonical_v1`` edge type (the adopted rule keeps the
``canonical_v1`` spelling where it already has the concept). A money-movement (``MONEY_FLOW``)
concept is never canonical as a relationship term: money movement belongs in
``MoneyFlowObservation``. Every other term is written at a
*write site*: the emitting file for a code term, or the vocabulary itself for a declared term.
The registry's ``write_time_exceptions`` lists the non-canonical write sites that existed when
the check was introduced. The check fails on a non-canonical term at any site not listed, and
reports a listed site that no longer writes the term as stale, so the list only shrinks. The
kernel's money-movement verbs are excluded: the kernel blocks them; it does not write them.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import defaultdict
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from moneysweep.entity_network import RelationshipFamily  # noqa: E402
from moneysweep.entity_network.policy import _MONEY_FLOW_RELATION_TYPES  # noqa: E402

CROSSWALK_PATH = REPO_ROOT / "registries" / "relationship_vocabulary_crosswalk_v1.yaml"
OUT_JSON = REPO_ROOT / "reports" / "relationship_vocabulary_crosswalk_v1.json"
OUT_MD = REPO_ROOT / "reports" / "relationship_vocabulary_crosswalk_v1.md"
GOV_CONFIG = "config/government_entities/relationship_types.yml"
KERNEL_MONEY_VERBS = "moneysweep/entity_network/policy.py#_MONEY_FLOW_RELATION_TYPES"
CODE_VOCABULARY = "code"
CANONICAL_V1 = "schemas/canonical_v1/edges.schema.json"
SCHEMA_KEYS = frozenset({"edge_type", "relationship_type", "relation_type"})
CODE_KEYS = SCHEMA_KEYS | {"rel_type"}
CODE_ROOTS = ("moneysweep", "scripts", "server")
MATCH_TYPES = frozenset({"EXACT", "NARROWER", "BROADER", "UNMAPPED", "CONFLICT"})
MONEY_FLOW = "MONEY_FLOW"
HUB_CLASSES = frozenset({"prii:AssertedRelationship", "prii:DerivedRelationship"})


class CrosswalkError(ValueError):
    """The crosswalk registry is malformed or does not cover the inventory."""


# --- extraction ------------------------------------------------------------------


def _schema_terms(root: Path) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)

    def walk(node: Any, source: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key in SCHEMA_KEYS and isinstance(value, dict):
                    for term in value.get("enum") or []:
                        if isinstance(term, str):
                            found[source].add(term)
                walk(value, source)
        elif isinstance(node, list):
            for item in node:
                walk(item, source)

    for path in sorted((root / "schemas").rglob("*.json")):
        walk(json.loads(path.read_text(encoding="utf-8")), path.relative_to(root).as_posix())
    return found


def _literal_terms(node: ast.expr | None) -> list[str] | None:
    """Terms an expression can evaluate to, or None if it is not statically readable."""
    if node is None:
        return None
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) and node.value else []
    if isinstance(node, ast.IfExp):
        body, orelse = _literal_terms(node.body), _literal_terms(node.orelse)
        return None if body is None or orelse is None else body + orelse
    # A ``*_EDGE_TYPE.get(key, default)`` lookup is not a literal: it can return any mapped
    # value. _resolve() handles it with the module's mapping, so it is left unresolved here.
    return None


def _edge_type_maps(tree: ast.Module) -> dict[str, list[str]]:
    maps: dict[str, list[str]] = {}
    for node in tree.body:
        if (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
            and node.targets[0].id.endswith("_EDGE_TYPE")
            and isinstance(node.value, ast.Dict)
        ):
            maps[node.targets[0].id] = [
                v.value
                for v in node.value.values
                if isinstance(v, ast.Constant) and isinstance(v.value, str)
            ]
    return maps


def _scope_nodes(scope: ast.AST) -> Iterable[ast.AST]:
    """Nodes in one scope, not descending into nested function or class bodies."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def _name_values(scope: ast.AST) -> dict[str, list[ast.expr]]:
    """Every expression assigned to each plain name within one scope."""
    values: dict[str, list[ast.expr]] = defaultdict(list)
    for node in _scope_nodes(scope):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    values[target.id].append(node.value)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value:
            values[node.target.id].append(node.value)
        elif isinstance(node, ast.For) and isinstance(node.iter, (ast.List, ast.Tuple)):
            # for a, b in (("x", 1), ("y", 2)): each literal row feeds the loop names.
            for row in node.iter.elts:
                if isinstance(node.target, ast.Name):
                    values[node.target.id].append(row)
                elif isinstance(node.target, ast.Tuple) and isinstance(row, (ast.Tuple, ast.List)):
                    for name, item in zip(node.target.elts, row.elts):
                        if isinstance(name, ast.Name):
                            values[name.id].append(item)
    return values


Argument = tuple[ast.expr | None, dict[str, list[ast.expr]]]


def _parameter_arguments(
    scopes: list[tuple[ast.AST, dict[str, list[ast.expr]]]],
    function: ast.FunctionDef | ast.AsyncFunctionDef,
) -> dict[str, list[Argument]]:
    """For each parameter of one function, every argument the file's calls pass to it.

    Each argument is paired with the names of the scope the call sits in, so it is resolved
    where it was written. A call that does not pass the parameter visibly (``*args``,
    ``**kwargs``, or an omitted argument) contributes None, which keeps the site dynamic.
    """
    names = [a.arg for a in function.args.posonlyargs + function.args.args]
    offset = 1 if names and names[0] in {"self", "cls"} else 0
    callers = {function.name} | _forwarders(scopes, function.name)
    arguments: dict[str, list[Argument]] = defaultdict(list)
    for scope, scope_names in scopes:
        for node in _scope_nodes(scope):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            called = func.id if isinstance(func, ast.Name) else getattr(func, "attr", None)
            if called not in callers or _is_forwarding_call(node):
                continue
            starred = any(isinstance(a, ast.Starred) for a in node.args)
            for index, name in enumerate(names[offset:]):
                keyword = next((k.value for k in node.keywords if k.arg == name), None)
                if keyword is not None:
                    arguments[name].append((keyword, scope_names))
                elif not starred and index < len(node.args):
                    arguments[name].append((node.args[index], scope_names))
                else:
                    arguments[name].append((None, scope_names))
    return arguments


def _is_forwarding_call(call: ast.Call) -> bool:
    return any(isinstance(a, ast.Starred) for a in call.args) and any(
        k.arg is None for k in call.keywords
    )


def _forwarders(scopes: list[tuple[ast.AST, dict[str, list[ast.expr]]]], target: str) -> set[str]:
    """Names of functions whose whole body forwards ``*args, **kwargs`` to ``target``."""
    found: set[str] = set()
    for scope, _ in scopes:
        if not isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = [
            n
            for n in scope.body
            if not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))
        ]
        if len(body) != 1 or not isinstance(body[0], (ast.Expr, ast.Return)):
            continue
        call = body[0].value
        if (
            isinstance(call, ast.Call)
            and isinstance(call.func, ast.Name)
            and call.func.id == target
            and _is_forwarding_call(call)
        ):
            found.add(scope.name)
    return found


def _resolve(
    value: ast.expr | None,
    names: dict[str, list[ast.expr]],
    arguments: dict[str, list[Argument]],
    maps: dict[str, list[str]],
    seen: frozenset[tuple[int, str]] = frozenset(),
) -> tuple[list[str], bool]:
    """Terms a value can take, following local names and call arguments.

    Returns the literal terms found and whether they are complete. Incomplete means at
    least one path sets the value from something not statically readable (data, a
    computed string), so the site is dynamic even if some of its terms are known.
    """
    found = _literal_terms(value)
    if found is not None:
        return found, True
    if (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Attribute)
        and isinstance(value.func.value, ast.Name)
        and value.func.value.id in maps
    ):
        default, complete = (
            _resolve(value.args[1], names, arguments, maps, seen)
            if len(value.args) > 1
            else ([], True)
        )
        return maps[value.func.value.id] + default, complete
    if isinstance(value, ast.BoolOp) and isinstance(value.op, ast.Or):
        parts = [_resolve(v, names, arguments, maps, seen) for v in value.values]
        return [t for p, _ in parts for t in p], all(c for _, c in parts)
    if isinstance(value, ast.IfExp):
        body = _resolve(value.body, names, arguments, maps, seen)
        orelse = _resolve(value.orelse, names, arguments, maps, seen)
        return body[0] + orelse[0], body[1] and orelse[1]
    if isinstance(value, ast.Name) and (id(names), value.id) not in seen:
        sources: list[Argument] = [(v, names) for v in names.get(value.id, [])]
        sources += list(arguments.get(value.id, []))
        if not sources:
            return [], False
        collected: list[str] = []
        complete = True
        for source, source_names in sources:
            if source is None:
                complete = False
                continue
            # Call arguments are resolved in the caller's scope, without parameter lookups.
            source_arguments = arguments if source_names is names else {}
            terms, ok = _resolve(
                source, source_names, source_arguments, maps, seen | {(id(names), value.id)}
            )
            collected += terms
            complete = complete and ok
        return collected, complete
    return [], False


def _code_sites(root: Path) -> tuple[dict[str, set[str]], set[str]]:
    """Return term -> emitting files, and the set of dynamic sites ("file:key")."""
    terms: dict[str, set[str]] = defaultdict(set)
    dynamic: set[str] = set()
    for base in CODE_ROOTS:
        for path in sorted((root / base).rglob("*.py")):
            rel = path.relative_to(root).as_posix()
            tree = ast.parse(path.read_text(encoding="utf-8"))
            maps = _edge_type_maps(tree)
            scope_nodes: list[ast.AST] = [tree] + [
                n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            scopes = [(scope, _name_values(scope)) for scope in scope_nodes]
            for scope, names in scopes:
                arguments = (
                    _parameter_arguments(scopes, scope)
                    if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef))
                    else {}
                )
                for node in _scope_nodes(scope):
                    for key, value in _relationship_pairs(node):
                        found, complete = _resolve(value, names, arguments, maps)
                        if not complete:
                            dynamic.add(f"{rel}:{key}")
                        for term in found:
                            terms[term].add(rel)
    return terms, dynamic


def _relationship_pairs(node: ast.AST) -> list[tuple[str, ast.expr | None]]:
    """(key, value) pairs where a node sets a relationship key."""
    if isinstance(node, ast.Dict):
        return [
            (k.value, v)
            for k, v in zip(node.keys, node.values)
            if isinstance(k, ast.Constant) and k.value in CODE_KEYS
        ]
    if isinstance(node, ast.keyword) and node.arg in CODE_KEYS:
        return [(node.arg, node.value)]
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = node.targets[0]
        if (
            isinstance(target, ast.Subscript)
            and isinstance(target.slice, ast.Constant)
            and target.slice.value in CODE_KEYS
        ):
            return [(str(target.slice.value), node.value)]
    return []


def extract(root: Path = REPO_ROOT) -> dict[str, Any]:
    vocabularies: dict[str, list[str]] = {
        source: sorted(terms) for source, terms in sorted(_schema_terms(root).items())
    }
    config = yaml.safe_load((root / GOV_CONFIG).read_text(encoding="utf-8"))
    vocabularies[GOV_CONFIG] = sorted(item["id"] for item in config["relationship_types"])
    vocabularies[KERNEL_MONEY_VERBS] = sorted(_MONEY_FLOW_RELATION_TYPES)
    code_terms, dynamic = _code_sites(root)
    vocabularies[CODE_VOCABULARY] = sorted(code_terms)
    return {
        "vocabularies": vocabularies,
        "code_term_locations": {t: sorted(files) for t, files in sorted(code_terms.items())},
        "dynamic_sites": sorted(dynamic),
    }


# --- crosswalk ---------------------------------------------------------------------


def load_crosswalk(path: Path = CROSSWALK_PATH) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def validate_crosswalk(crosswalk: dict[str, Any]) -> None:
    concepts = crosswalk["concepts"]
    families = {f.value for f in RelationshipFamily} | {MONEY_FLOW}
    for concept_id, concept in concepts.items():
        if concept["family"] not in families:
            raise CrosswalkError(f"{concept_id}: unknown family {concept['family']}")
        if concept["hub_class"] not in HUB_CLASSES:
            raise CrosswalkError(f"{concept_id}: unknown hub class {concept['hub_class']}")
        if not str(concept.get("meaning", "")).strip():
            raise CrosswalkError(f"{concept_id}: missing meaning")
    for vocabulary, terms in crosswalk["mappings"].items():
        for term, mapping in terms.items():
            where = f"{vocabulary}:{term}"
            if mapping["match"] not in MATCH_TYPES:
                raise CrosswalkError(f"{where}: unknown match type")
            target = mapping.get("concept")
            if mapping["match"] == "UNMAPPED":
                if target is not None:
                    raise CrosswalkError(f"{where}: an UNMAPPED term names no concept")
            elif target not in concepts:
                raise CrosswalkError(f"{where}: unknown concept {target}")
            if not isinstance(mapping.get("inverse", False), bool):
                raise CrosswalkError(f"{where}: inverse must be true or false")
            if (
                mapping["match"] in {"UNMAPPED", "CONFLICT"}
                and not str(mapping.get("note", "")).strip()
            ):
                raise CrosswalkError(f"{where}: {mapping['match']} needs a note")
    exceptions = crosswalk.get("write_time_exceptions") or {}
    if not isinstance(exceptions, dict) or not all(
        isinstance(terms, list) and all(isinstance(term, str) for term in terms)
        for terms in exceptions.values()
    ):
        raise CrosswalkError("write_time_exceptions must map each write site to a list of terms")
    for term in _MONEY_FLOW_RELATION_TYPES:
        mapping = crosswalk["mappings"].get(KERNEL_MONEY_VERBS, {}).get(term)
        if mapping is None or concepts[mapping["concept"]]["family"] != MONEY_FLOW:
            raise CrosswalkError(f"kernel money verb {term} must map to a MONEY_FLOW concept")


def is_canonical(crosswalk: dict[str, Any], vocabulary: str, term: str) -> bool:
    """True when ``term`` is the canonical spelling of the concept it maps to.

    A money-movement concept is never canonical as a relationship term, whatever its
    spelling: the kernel keeps money movement in ``MoneyFlowObservation``.
    """
    mapping = crosswalk["mappings"].get(vocabulary, {}).get(term)
    if mapping is None or mapping["match"] != "EXACT":
        return False
    if crosswalk["concepts"][mapping["concept"]]["family"] == MONEY_FLOW:
        return False
    if mapping.get("concept") == term and not mapping.get("inverse", False):
        return True
    v1 = crosswalk["mappings"].get(CANONICAL_V1, {}).get(term)
    return v1 is not None and v1["match"] == "EXACT"


def noncanonical_write_sites(
    inventory: dict[str, Any], crosswalk: dict[str, Any]
) -> dict[str, list[str]]:
    """Location -> non-canonical terms written there (files for code, else the vocabulary)."""
    sites: dict[str, set[str]] = defaultdict(set)
    for vocabulary, terms in inventory["vocabularies"].items():
        if vocabulary == KERNEL_MONEY_VERBS:
            continue
        for term in terms:
            if is_canonical(crosswalk, vocabulary, term):
                continue
            if vocabulary == CODE_VOCABULARY:
                for location in inventory["code_term_locations"].get(term, []):
                    sites[location].add(term)
            else:
                sites[vocabulary].add(term)
    return {location: sorted(terms) for location, terms in sorted(sites.items())}


def build_report(inventory: dict[str, Any], crosswalk: dict[str, Any]) -> dict[str, Any]:
    validate_crosswalk(crosswalk)
    concepts = crosswalk["concepts"]
    mappings = crosswalk["mappings"]
    unclassified: list[str] = []
    stale: list[str] = []
    rows: list[dict[str, Any]] = []
    for vocabulary, terms in inventory["vocabularies"].items():
        declared = mappings.get(vocabulary, {})
        for term in terms:
            mapping = declared.get(term)
            if mapping is None:
                unclassified.append(f"{vocabulary}:{term}")
                continue
            concept = mapping.get("concept")
            rows.append(
                {
                    "vocabulary": vocabulary,
                    "term": term,
                    "match": mapping["match"],
                    "concept": concept,
                    "family": concepts[concept]["family"] if concept else None,
                    "inverse": bool(mapping.get("inverse", False)),
                    "note": mapping.get("note", ""),
                }
            )
        stale += [f"{vocabulary}:{t}" for t in declared if t not in terms]
    stale += [f"{v}:*" for v in mappings if v not in inventory["vocabularies"]]

    declared_dynamic = crosswalk.get("dynamic_sites", {})
    unaccounted_dynamic = [s for s in inventory["dynamic_sites"] if s not in declared_dynamic]
    stale += [f"dynamic:{s}" for s in declared_dynamic if s not in inventory["dynamic_sites"]]
    for site, info in declared_dynamic.items():
        if info["draws_from"] not in inventory["vocabularies"] and info["draws_from"] != "data":
            raise CrosswalkError(f"{site}: draws_from names no known vocabulary")

    written = noncanonical_write_sites(inventory, crosswalk)
    excepted = crosswalk.get("write_time_exceptions") or {}
    write_time_violations = [
        f"{location}:{term}"
        for location, terms in written.items()
        for term in terms
        if term not in excepted.get(location, [])
    ]
    stale += [
        f"write_time:{location}:{term}"
        for location, terms in excepted.items()
        for term in terms
        if term not in written.get(location, [])
    ]

    by_term: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        if row["concept"]:
            by_term[row["term"].upper()].add(row["concept"])
    homonyms = {t: sorted(c) for t, c in sorted(by_term.items()) if len(c) > 1}
    by_concept: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        if row["concept"]:
            by_concept[row["concept"]].append(f"{row['vocabulary']}:{row['term']}")
    money_edges = [
        f"{r['vocabulary']}:{r['term']}"
        for r in rows
        if r["family"] == MONEY_FLOW and r["vocabulary"] not in {KERNEL_MONEY_VERBS}
    ]
    spellings = {
        c: len({t.split(":", 1)[1].upper() for t in terms}) for c, terms in by_concept.items()
    }
    counts: dict[str, int] = defaultdict(int)
    for row in rows:
        counts[row["match"]] += 1
    total = sum(len(t) for t in inventory["vocabularies"].values())
    return {
        "schema_version": "relationship_vocabulary_crosswalk_v1",
        "vocabularies": {v: len(t) for v, t in inventory["vocabularies"].items()},
        "terms_total": total,
        "terms_mapped": len(rows),
        "match_counts": dict(sorted(counts.items())),
        "unclassified": sorted(unclassified),
        "stale_mappings": sorted(stale),
        "dynamic_sites": inventory["dynamic_sites"],
        "unaccounted_dynamic_sites": unaccounted_dynamic,
        "conserved": not unclassified and not unaccounted_dynamic and len(rows) == total,
        "write_time_violations": write_time_violations,
        "write_time_exceptions": {
            loc: n
            for loc, terms in written.items()
            if (n := sum(1 for term in terms if term in excepted.get(loc, [])))
        },
        "concepts": {
            c: {"family": concepts[c]["family"], "terms": sorted(by_concept.get(c, []))}
            for c in sorted(concepts)
        },
        "same_term_different_concepts": homonyms,
        "money_movement_terms_outside_kernel": sorted(money_edges),
        "inverse_mappings": sum(1 for r in rows if r["inverse"]),
        "spellings_per_concept": dict(sorted(spellings.items(), key=lambda kv: (-kv[1], kv[0]))),
        "code_term_locations": inventory["code_term_locations"],
        "rows": rows,
    }


# --- rendering ----------------------------------------------------------------------


def render_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Relationship vocabulary crosswalk v1",
        "",
        "_Generated by `scripts/build_relationship_vocabulary_crosswalk.py`. Do not hand-edit._",
        "",
        f"{report['terms_total']} terms across {len(report['vocabularies'])} vocabularies; "
        f"{report['terms_mapped']} accounted for, {len(report['unclassified'])} unclassified, "
        f"{len(report['unaccounted_dynamic_sites'])} unaccounted dynamic sites. "
        f"Conserved: {'yes' if report['conserved'] else 'no'}.",
        "",
        "## Vocabularies",
        "",
        "| Vocabulary | Terms |",
        "|---|---:|",
    ]
    lines += [f"| `{v}` | {n} |" for v, n in report["vocabularies"].items()]
    lines += ["", "## Match types", ""]
    lines += [f"- {m}: {n}" for m, n in report["match_counts"].items()]
    many = {c: n for c, n in report["spellings_per_concept"].items() if n >= 3}
    lines += [
        "",
        f"{report['inverse_mappings']} mappings point the opposite way from their concept "
        "(for example `SUBSIDIARY_OF` against `PARENT_OF`). "
        f"{len(many)} concepts are spelled three or more different ways:",
        "",
    ]
    lines += [f"- `{c}`: {n} spellings" for c, n in many.items()]
    lines += ["", "## Canonical concepts", "", "| Concept | Family | Terms |", "|---|---|---|"]
    for concept, info in report["concepts"].items():
        terms = ", ".join(f"`{t}`" for t in info["terms"]) or "none"
        lines.append(f"| `{concept}` | {info['family']} | {terms} |")
    lines += [
        "",
        "## Same term, different concepts",
        "",
        "Identical spellings that map to different concepts across vocabularies:",
        "",
    ]
    lines += [
        f"- `{t}`: {', '.join(f'`{c}`' for c in cs)}"
        for t, cs in report["same_term_different_concepts"].items()
    ] or ["None."]
    lines += ["", "## Money-movement terms used as relationship edges", ""]
    lines += [
        "The kernel keeps money movement out of the relationship graph (`MoneyFlowObservation`). These terms are used as edges elsewhere:",
        "",
    ]
    lines += [f"- `{t}`" for t in report["money_movement_terms_outside_kernel"]] or ["None."]
    lines += ["", "## Unmapped and conflicting terms", ""]
    flagged = [r for r in report["rows"] if r["match"] in {"UNMAPPED", "CONFLICT"}]
    lines += [f"- `{r['vocabulary']}:{r['term']}` ({r['match']}): {r['note']}" for r in flagged]
    if not flagged:
        lines.append("None.")
    excepted = report["write_time_exceptions"]
    lines += [
        "",
        "## Write-time vocabulary check",
        "",
        "A canonical term is the id of the concept it maps to, in the same direction, or an "
        "EXACT `canonical_v1` edge type. A money-movement concept is never canonical as a "
        "relationship term. "
        f"{sum(excepted.values())} non-canonical terms are written at {len(excepted)} sites "
        "listed as exceptions in the registry. A non-canonical term at any other site fails "
        f"the check; {len(report['write_time_violations'])} do now.",
        "",
        "| Write site | Non-canonical terms |",
        "|---|---:|",
    ]
    lines += [f"| `{loc}` | {n} |" for loc, n in excepted.items()]
    lines += [f"- Not excepted: `{v}`" for v in report["write_time_violations"]]
    lines += ["", "## Dynamic sites", ""]
    lines += [
        "Code that sets a relationship term from a computed value. Each is accounted for in the crosswalk registry by the vocabulary it draws from.",
        "",
    ]
    lines += [f"- `{s}`" for s in report["dynamic_sites"]]
    return "\n".join(lines) + "\n"


def main(argv: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(list(argv) if argv is not None else None)
    report = build_report(extract(), load_crosswalk())
    rendered_json = json.dumps(report, indent=2, sort_keys=True) + "\n"
    # Render from the serialized form so the Markdown matches what the JSON file reloads as.
    report = json.loads(rendered_json)
    rendered_md = render_markdown(report)
    if args.check:
        ok = (
            report["conserved"]
            and not report["write_time_violations"]
            and not report["stale_mappings"]
            and OUT_JSON.exists()
            and OUT_JSON.read_text(encoding="utf-8") == rendered_json
            and OUT_MD.exists()
            and OUT_MD.read_text(encoding="utf-8") == rendered_md
        )
        if not report["conserved"]:
            print("unclassified:", *report["unclassified"], sep="\n  ")
            print("unaccounted dynamic sites:", *report["unaccounted_dynamic_sites"], sep="\n  ")
        if report["write_time_violations"]:
            print(
                "non-canonical terms at new write sites:",
                *report["write_time_violations"],
                sep="\n  ",
            )
        if report["stale_mappings"]:
            print("stale mappings:", *report["stale_mappings"], sep="\n  ")
        print("current" if ok else "stale")
        return 0 if ok else 1
    OUT_JSON.write_text(rendered_json, encoding="utf-8")
    OUT_MD.write_text(rendered_md, encoding="utf-8")
    print(f"wrote {OUT_JSON.relative_to(REPO_ROOT)} and {OUT_MD.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
