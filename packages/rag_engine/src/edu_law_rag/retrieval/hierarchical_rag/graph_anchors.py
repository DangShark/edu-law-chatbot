"""Text-free anchors of the Hierarchical branch (ADR-0115, profile ``GRAPH_NATIVE_V1``).

The branch never queries the regulation text (no dense, BM25 or RRF over passages, families or
rule cards); the Hybrid branch does that. Anchors come from the graph:

1. Link — ``ConceptIndex``: exact label/alias matches (the BookIndex linker) united with dense
   neighbours over **concept nodes**, each represented only by graph data (label, aliases and the
   labels of the concepts it shares rules with), embedded with the pinned serving encoder
   (``AITeamVN/Vietnamese_Embedding``, the one both branches use). The two concept rankings are
   fused by RRF.
2. Score — ``GraphAnchorOperators``: a provision scores the weight of every linked concept its
   own rules are about, times the concept's specificity (the fewer Articles hold it, the more it
   tells). Article-level rules lend half their score to the Article's families (Tree). PPR on the
   Legal Rule Graph only breaks ties.
3. A query is ``weak`` when it links no specific concept and the planner chose no section; the
   engine then hands the question to the Hybrid branch instead of answering from weak anchors.

Nothing here calls an LLM or reads evaluation labels.
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

from edu_law_rag.retrieval.hierarchical_rag.bookindex import BookIndex
from edu_law_rag.retrieval.hierarchical_rag.bookindex_operators import BookIndexOperators, Origin
from edu_law_rag.retrieval.hierarchical_rag.concept_linking import ConceptLinker
from edu_law_rag.retrieval.hierarchical_rag.heading_index import HeadingIndex
from edu_law_rag.retrieval.hierarchical_rag.operators import PaperStyleRetriever
from edu_law_rag.retrieval.hierarchical_rag.rule_facets import HOLDS, RuleFacet
from edu_law_rag.retrieval.rule_graph.concept_aliases import with_aliases
from edu_law_rag.retrieval.rule_graph.concept_equivalence import without_aliases
from edu_law_rag.retrieval.rule_graph.contracts import RuleType, normalize_term

DENSE_TOP_K = 3
# Dense links compare short planner phrases (subqueries, entities) with concept names; a long
# question scores ~0.3 against every concept, so it is matched only exactly (T163F F1 v1).
DENSE_MIN_SIMILARITY = 0.45
SHORT_PHRASE_WORDS = 16
SIBLING_SHARE = 0.5
# ADR-0115 A: Qwen's choice ranks first; the deterministic Link stays as the complement. Using
# the choice alone dropped the secondary concepts a computation needs (T163F: R4 0.91 -> 0.74).
CHOICE_BOOST = 2.0
CHOICE_REPLACES_LINK = False
# Tree: a provision no rule card annotates inherits this share of its Article's best family
# (GT-Link gaps such as Article 21 clause 1 of 2022 held no concept, T163F).
INHERIT_SHARE = 0.5
# T163F 1a: every family of an Article Qwen chose from the table of contents gains this share
# of the best family score, divided by the square root of the Article's rank; the concept
# scores still order the provisions inside it. Measured on dev (v10 replay): 1.0 and 0.5
# 0.929 / 0.859, 0.25 and 0.1 0.936 / 0.882; 0.1 keeps the most recall at 12 KB (0.777).
ARTICLE_CHOICE_SHARE = 0.1
# T164-R (27/10, ADR-0117 Macro Recall@k): dividing a family's concept score by the square root of
# the concepts it carries (hub normalisation) and/or raising this share to 0.5 were measured on the
# 137 gold-Hierarchical cases; every variant lowered the top-5 (0.699 -> 0.626-0.652); removed.
# Rule-threshold anchors (a stated decimal such as "2,50" -> provisions whose thresholds hold
# it) were measured in T163F and changed nothing on dev (0.9324 / 0.8588 either way); removed.
# The packer takes a doubled ranking under a graph-pool profile; T163F F1 measured it (recall
# 0.878 -> 0.900). Round-robin seats per concept were measured and rejected (0.801 / 0.852).
POOL_FACTOR = 2
RRF_CONSTANT = 60
NEIGHBOUR_LABELS = 5
# Lending a linked concept's weight to its Graph co-occurrence neighbours was measured in T163F
# 1c and diluted the ranking (share 0.15-0.5: 0.92-0.91 / 0.86-0.82 vs 0.947 / 0.882); removed.
# A concept held by more Articles than this is generic: it cannot anchor a question alone.
GENERIC_ARTICLES = 20
ARTICLE_SHARE = 0.5
# T164 P2 (ADR-0116) DEFINES: a provision whose DEFINITION/COMPUTATION rule is about a concept
# defines it. The most weighted specific concepts of a query seat the families that define them
# in the asked regulations (the cumulative GPA of 2022 Article 42.5 for a GPA computation).
DEFINING_RULES = frozenset({RuleType.DEFINITION, RuleType.COMPUTATION})
DEFINES_CONCEPTS = 3
DEFINES_PER_CONCEPT = 2
DEFINES_SEATS = 4
# Seated at the head limit, a defining family fell past 36 KB once the subquery rankings were
# merged (bench-291: 2022 Article 42.5); it takes this rank in every query ranking instead.
DEFINES_AT = 5
# F38.2: the Hybrid branch's first families follow the first SEEDS_AT families of the concept
# ranking. On dev (F37) the anchors Hierarchical lost were Hybrid ranks 0-5 in 7 of 9 cases.
TEXT_SEEDS = 6
SEEDS_AT = 5
# T164 P4: an enumeration by a rule property lists the families whose rules hold it, right
# after the head; ``topicOnly`` keeps rules about one of the query's top specific concepts.
FACET_TOPIC_CONCEPTS = 8
# An enumeration lists several provisions; a topic leaving fewer than this many is too narrow
# (bench-341: the only chosen concept, "quy chế đào tạo", kept one family of 61) and is dropped.
MIN_LISTING = 3

Embed = Callable[[Sequence[str]], Sequence[Sequence[float]]]
QueryVector = Callable[[str], Any]


# T164 P4: the regulations write a zero mark as "điểm không (0)"; a question says "điểm 0".
_ZERO = re.compile(r"(?<![\d,.])0(?![\d,.])")


def spoken_numerals(text: str) -> str:
    """A standalone digit 0 read as the word the regulations use ("không")."""
    return _ZERO.sub("không", text)


def _contains(words: Sequence[str], part: Sequence[str]) -> bool:
    size = len(part)
    return any(list(words[i:i + size]) == list(part) for i in range(len(words) - size + 1))


def _normalized(rows: Sequence[Sequence[float]]) -> Any:
    matrix: Any = np.asarray(rows, dtype=np.float32)
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if matrix.ndim != 2 or not np.isfinite(matrix).all() or (norms <= 0).any():
        raise ValueError("Concept embeddings must be finite and non-zero")
    return matrix / norms


class ConceptIndex:
    """Link of ADR-0115: query text -> weighted concepts, over graph nodes only."""

    def __init__(self, index: BookIndex, linker: ConceptLinker, embed: Embed,
                 query_vector: QueryVector,
                 aliases: Mapping[str, Sequence[str]] | None = None,
                 *, alias_link: bool = True,
                 definitions: Mapping[str, str] | None = None,
                 equivalents: Mapping[str, Sequence[str]] | None = None,
                 alias_removals: Mapping[str, Sequence[str]] | None = None) -> None:
        self.index = index
        # T164-R A2: aliases the equivalence review flagged as naming another notion leave every
        # use of a concept's names (exact candidates, dense representation, Qwen's offer), not
        # only the deterministic Link ("Môn học điều kiện" stayed on "Môn học tiên quyết").
        removals = {c: tuple(a) for c, a in (alias_removals or {}).items()}
        self.vocabulary = without_aliases(index.graph.vocabulary.concepts, removals)
        self.names = {c.concept_id: c.aliases for c in self.vocabulary}
        # T164 P1: concepts of one equivalence class ("rút bớt môn học" / "rút bớt học phần")
        # are linked together, each at the full weight of the best linked member.
        self.equivalents = {c: tuple(o) for c, o in (equivalents or {}).items()}
        self.spoken_zero = False  # T164 P4 (with ADAPTIVE_RULE_FACETS)
        # T163F 1d: released concept cards add a short definition to the representation.
        self.definitions = dict(definitions or {})
        # ADR-0115 B: released concept aliases join exact matching and the representation.
        # ``alias_link=False`` (T163F 1b; audited alias precision 0.78 < 0.90) keeps them out of
        # the deterministic Link: they only widen the candidates Qwen chooses from.
        self.aliases = {c: tuple(a for a in names if a not in set(removals.get(c, ())))
                        for c, names in (aliases or {}).items()}
        self.candidate_linker = (
            ConceptLinker(with_aliases(self.vocabulary, self.aliases))
            if self.aliases else linker)
        self.alias_link = alias_link or not self.aliases
        self.linker = self.candidate_linker if self.alias_link else linker
        self.query_vector = query_vector
        self._neighbours: dict[str, list[str]] = {}
        self.concept_ids = sorted(index.concepts)
        articles: dict[str, set[str]] = defaultdict(set)
        for concept_id, nodes in index.concept_nodes.items():
            for node in nodes:
                articles[concept_id].add(index.ancestor(node, "ARTICLE") or node)
        total = len({a for held in articles.values() for a in held}) or 1
        self.articles = {c: len(articles.get(c, ())) for c in self.concept_ids}
        self.specificity = {
            c: math.log((total + 1) / (self.articles[c] + 1)) / math.log(total + 1)
            for c in self.concept_ids}
        self.texts = {c: self.representation(c) for c in self.concept_ids}
        # Dense candidates: every concept. Restricting them to concepts a rule is about linked more
        # real concepts and crowded gold out of the 36 KB pack (T163F F1 v5: 0.849 vs 0.900).
        self.anchorable = list(self.concept_ids)
        self.candidate_matrix = _normalized(embed([self.texts[c] for c in self.anchorable]))
        self.matrix = (self.candidate_matrix if self.alias_link else _normalized(embed(
            [self.representation(c, aliases=False) for c in self.anchorable])))
        self.siblings = self._siblings()

    def _siblings(self) -> dict[str, tuple[str, ...]]:
        """Concepts whose names contain one another word for word ("bảo lưu" / "bảo lưu kết quả
        học tập"): the vocabulary splits one notion into near-duplicates."""
        words = {c: normalize_term(self.index.concept_label(c)).split() for c in self.concept_ids}
        # Excluding one-syllable names here lost two R5 gold nodes on dev (T163F F1 v6); kept.
        found: dict[str, set[str]] = defaultdict(set)
        for a in self.concept_ids:
            for b in self.concept_ids:
                if a != b and len(words[a]) < len(words[b]) and _contains(words[b], words[a]):
                    found[a].add(b)
                    found[b].add(a)
        return {c: tuple(sorted(found[c])) for c in found}

    def neighbours(self, concept_id: str) -> list[str]:
        """Concepts most often named by the same rules (graph co-occurrence), by id on ties."""
        cached = self._neighbours.get(concept_id)
        if cached is not None:
            return cached
        counts: Counter[str] = Counter()
        for rules in self.index.graph.rules_by_node.values():
            for rule in rules:
                about = rule.concept_ids()
                if concept_id in about:
                    counts.update(c for c in about if c != concept_id and c in self.index.concepts)
        found = [c for c, _ in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
                 ][:NEIGHBOUR_LABELS]
        self._neighbours[concept_id] = found
        return found

    def representation(self, concept_id: str, *, aliases: bool = True) -> str:
        concept = self.index.concepts[concept_id]
        related = ", ".join(self.index.concept_label(c) for c in self.neighbours(concept_id))
        released = self.aliases.get(concept_id, ()) if aliases else ()
        names = "; ".join(dict.fromkeys(
            (concept.label, *self.names.get(concept_id, ()), *released)))
        definition = self.definitions.get(concept_id)
        if definition:
            names = f"{names}. {definition.rstrip('.')}"
        return f"{names}. Liên quan: {related}" if related else names

    def nearest(self, text: str, top_k: int, floor: float, *,
                candidates: bool = False) -> list[str]:
        """The ``top_k`` concept nodes most similar to ``text``, at least ``floor``;
        ``candidates`` compares with the alias-widened representation Qwen chooses from."""
        vector: Any = np.asarray(self.query_vector(text), dtype=np.float32)
        matrix = self.candidate_matrix if candidates else self.matrix
        similarity = matrix @ (vector / np.linalg.norm(vector))
        order = sorted(range(len(self.anchorable)),
                       key=lambda i: (-float(similarity[i]), self.anchorable[i]))
        return [self.anchorable[i] for i in order[:top_k] if float(similarity[i]) >= floor]

    def dense(self, query: str) -> list[str]:
        return self.nearest(query, DENSE_TOP_K, DENSE_MIN_SIMILARITY)

    def link(self, query: str, entities: Sequence[str] = ()) -> dict[str, float]:
        """Concept -> weight: RRF over the exact ranking and one dense ranking per short phrase,
        plus half of a specific concept's weight to its siblings; in weight order.

        A one-syllable exact match ("đơn" inside "đơn vị") counts only when a dense ranking
        also holds it: Vietnamese compounds make single syllables ambiguous."""
        if self.spoken_zero:
            query, entities = spoken_numerals(query), [spoken_numerals(e) for e in entities]
        phrases = [t for t in (query, *entities) if len(t.split()) <= SHORT_PHRASE_WORDS]
        dense = [self.dense(phrase) for phrase in phrases]
        confirmed = {c for ranking in dense for c in ranking}
        exact = [link.concept_id for link in self.linker.link(query, entities)
                 if len(link.term.split()) > 1 or link.concept_id in confirmed]
        fused: dict[str, float] = defaultdict(float)
        for ranking in (list(dict.fromkeys(exact)), *dense):
            for rank, concept_id in enumerate(ranking, 1):
                fused[concept_id] += 1 / (RRF_CONSTANT + rank)
        return self._with_siblings(fused)

    def weighted(self, chosen: Sequence[str],
                 linked: Mapping[str, float] | None = None) -> dict[str, float]:
        """ADR-0115 A: concepts Qwen chose, ``CHOICE_BOOST`` x their rank weight, on top of the
        deterministic ``linked`` weights (when kept), plus siblings."""
        fused: dict[str, float] = defaultdict(float, linked or {})
        for rank, concept_id in enumerate(dict.fromkeys(chosen), 1):
            fused[concept_id] += CHOICE_BOOST / (RRF_CONSTANT + rank)
        return self._with_siblings(fused)

    def _with_siblings(self, fused: dict[str, float]) -> dict[str, float]:
        for concept_id, weight in list(fused.items()):
            for other in self.equivalents.get(concept_id, ()):
                if other in self.index.concepts:
                    fused[other] = max(fused.get(other, 0.0), weight)
        for concept_id, weight in list(fused.items()):
            if self.specific(concept_id):
                for sibling in self.siblings.get(concept_id, ()):
                    if self.articles.get(sibling, 0) > 0:
                        fused[sibling] = max(fused.get(sibling, 0.0), SIBLING_SHARE * weight)
        return dict(sorted(fused.items(), key=lambda item: (-item[1], item[0])))

    def specific(self, concept_id: str) -> bool:
        """Held by at least one Article and by at most ``GENERIC_ARTICLES`` of them."""
        return 0 < self.articles.get(concept_id, 0) <= GENERIC_ARTICLES


def defines(index: BookIndex) -> dict[str, tuple[str, ...]]:
    """Concept -> provisions defining it: the ``about`` of a DEFINITION rule, then of a
    COMPUTATION rule (2022 Article 42.5 defines the cumulative GPA; Article 43.2 computes
    with it), each group in id order."""
    found: dict[str, dict[str, int]] = defaultdict(dict)
    for node_id, rules in index.graph.rules_by_node.items():
        for rule in rules:
            if rule.rule_type in DEFINING_RULES:
                rank = 0 if rule.rule_type is RuleType.DEFINITION else 1
                for concept_id in rule.about:
                    if concept_id in index.concepts:
                        held = found[concept_id]
                        held[node_id] = min(held.get(node_id, rank), rank)
    return {c: tuple(sorted(nodes, key=lambda n: (nodes[n], n)))
            for c, nodes in sorted(found.items())}


class GraphAnchorOperators(BookIndexOperators):
    """BookIndex operators whose families are chosen by Graph + Tree + Link, never by text."""

    strategy = "graph_native_v1"

    def __init__(self, base: PaperStyleRetriever, index: BookIndex, linker: ConceptLinker,
                 concepts: ConceptIndex) -> None:
        super().__init__(base, index, linker)
        self.concepts = concepts
        self._weights: dict[str, dict[str, float]] = {}
        self._chosen: list[str] | None = None  # set per request when Qwen chose the concepts
        self._articles: list[str] = []  # set per request when Qwen chose Articles (1a)
        self._text_seeds: list[str] = []  # F38.2, set per request from the Hybrid ranking
        self.anchored = False  # T163F A1 (``ADAPTIVE_GRAPH_NATIVE_PACK=ANCHORED_V1``)
        self.definitions: dict[str, tuple[str, ...]] = {}  # T164 P2, set when DEFINES is on
        self._facets: list[RuleFacet] = []  # T164 P4, set per request when Qwen chose facets
        self._facet_topic_only = True
        # T163F C: Articles whose Tree heading is nearest to a planner phrase (seats only).
        self.headings: HeadingIndex | None = None
        self._heading_articles: list[str] = []
        annotated = {n for nodes in index.concept_nodes.values() for n in nodes}
        self._unannotated = {
            family_id for family_id, family in base.family_index.families.items()
            if not any(member in annotated for member in family.member_node_ids)}
        self._family_article = {f: article for article, families in self._article_families.items()
                                for f in families}

    def link_concepts(self, query: str, entities: Sequence[str]) -> list[str]:
        if self._chosen is None:
            weights = self.concepts.link(query, entities)
        else:
            linked = None if CHOICE_REPLACES_LINK else self.concepts.link(query, entities)
            weights = self.concepts.weighted(self._chosen, linked)
        self._weights[query] = weights
        return list(weights)

    def concept_families(self, weights: dict[str, float],
                         allowed: set[str]) -> dict[str, dict[str, float]]:
        """Concept -> family -> the score its rules give the family (Tree: an Article-level
        rule lends ``ARTICLE_SHARE`` of it to every family of the Article)."""
        top = max(weights.values(), default=0.0) or 1.0
        result: dict[str, dict[str, float]] = {}
        for concept_id, weight in weights.items():
            gain = weight / top * self.concepts.specificity.get(concept_id, 0.0)
            families: dict[str, float] = defaultdict(float)
            for node in self.index.concept_nodes.get(concept_id, ()):
                tree_node = self.index.tree.nodes.get(node)
                if tree_node is not None and tree_node.node_type == "ARTICLE":
                    for family in self._article_families.get(node, ()):
                        if family in allowed:
                            families[family] += ARTICLE_SHARE * gain
                    continue
                owner = self._family_of.get(node)
                if owner is not None and owner in allowed:
                    families[owner] += gain
            if families:
                result[concept_id] = dict(families)
        return result

    def family_scores(self, weights: dict[str, float], allowed: set[str]) -> dict[str, float]:
        totals: dict[str, float] = defaultdict(float)
        for families in self.concept_families(weights, allowed).values():
            for family, score in families.items():
                totals[family] += score
        best: dict[str, float] = defaultdict(float)
        for family, score in totals.items():
            article = self._family_article.get(family)
            if article is not None:
                best[article] = max(best[article], score)
        for article, score in best.items():
            for family in self._article_families.get(article, ()):
                if family in self._unannotated and family in allowed:
                    totals[family] = max(totals.get(family, 0.0), INHERIT_SHARE * score)
        top = max(totals.values(), default=0.0) or 1.0
        for rank, article in enumerate(self._articles, 1):
            prior = ARTICLE_CHOICE_SHARE * top / math.sqrt(rank)
            for family in self._article_families.get(article, ()):
                if family in allowed:
                    totals[family] = totals.get(family, 0.0) + prior
        return dict(totals)

    def defining_families(self, weights: Mapping[str, float], allowed: set[str]) -> list[str]:
        """Families defining the ``DEFINES_CONCEPTS`` most weighted concepts that have a
        definition, ``DEFINES_PER_CONCEPT`` each in the asked regulations. Specificity is not
        required: the most defined notions (the cumulative GPA, in 28 Articles) are exactly the
        ones a computation needs spelled out."""
        concepts = [c for c in weights if self.definitions.get(c)][:DEFINES_CONCEPTS]
        families: list[str] = []
        for concept_id in concepts:
            held = [self._family_of.get(n, n) for n in self.definitions[concept_id]]
            families += [f for f in dict.fromkeys(held) if f in allowed][:DEFINES_PER_CONCEPT]
        return list(dict.fromkeys(families))[:DEFINES_SEATS]

    def facet_families(self, weights: Mapping[str, float], scores: Mapping[str, float],
                       allowed: set[str]) -> list[str]:
        """Families whose rules hold a chosen facet: those holding every chosen facet first,
        then by concept score, then by id.

        The topic is the specific concepts Qwen chose (else the most weighted linked ones); a
        question whose chosen concepts are all generic ("quy chế đào tạo" for "các trường hợp
        đặc biệt") has no topic and lists every rule with the facet (bench-341: the linked
        concepts were unrelated, so a topic built from them hid every Article)."""
        source = self._chosen if self._chosen is not None else list(weights)
        topic = set([c for c in dict.fromkeys(source)
                     if self.concepts.specific(c)][:FACET_TOPIC_CONCEPTS])
        held: dict[str, int] = {}
        on_topic: set[str] = set()
        for node_id, rules in self.index.graph.rules_by_node.items():
            family = self._family_of.get(node_id, node_id)
            if family not in allowed:
                continue
            for rule in rules:
                count = sum(HOLDS[facet](rule) for facet in self._facets)
                if count:
                    held[family] = max(held.get(family, 0), count)
                    if rule.concept_ids() & topic:
                        on_topic.add(family)
        if self._facet_topic_only and topic and len(on_topic) >= MIN_LISTING:
            held = {f: n for f, n in held.items() if f in on_topic}
        return sorted(held, key=lambda f: (-held[f], -scores.get(f, 0.0), f))

    def _seat_anchors(self, ranking: list[str], sections: Sequence[str], allowed: set[str], *,
                      limit: int, cap: int, defining: Sequence[str] = ()) -> list[str]:
        """T163F A1: families of the chosen sections and Articles get seats in the pool.

        They were appended after a full concept ranking and cut at ``cap`` (held-out bench-218:
        both chosen Articles, 0 of 12 gold provisions packed). A missing anchored family takes
        the seat of the lowest-ranked unanchored one; at most ``limit`` seats are reserved and
        the concept order of the head (first ``limit``) never changes."""
        chosen = [f for article in (*self._articles, *self._heading_articles)
                  for f in self._article_families.get(article, ()) if f in allowed]
        anchored = list(dict.fromkeys([*sections, *defining, *chosen]))[:limit]
        # T164 P2: a defining family ranked low is cut by the byte budget (2010 Article 48.1
        # for a GPA computation); it moves up to the seats right after the head.
        ranking = [f for f in ranking if f not in defining or f in ranking[:limit]]
        missing = [f for f in anchored if f not in ranking]
        if not missing:
            return ranking
        seats = set(anchored)
        kept = list(ranking)
        while len(kept) + len(missing) > cap:
            drop = next((f for f in reversed(kept[limit:]) if f not in seats), None)
            if drop is None:
                break
            kept.remove(drop)
        head, tail = kept[:limit], kept[limit:]
        return [*head, *missing, *tail][:cap]

    def rank_query(
        self, query: str, concepts: Sequence[str], sections: Sequence[str], allowed: set[str],
        *, limit: int, filter_range: bool = False,
    ) -> dict[str, Any]:
        weights = self._weights.get(query) or {c: 1.0 for c in concepts}
        scoped_sections = self.select_by_section(sections, allowed)
        graph = self.graph_scores(list(concepts), allowed)
        # The packer accepts a doubled ranking when the ranking profile pools graph families.
        cap = limit * (POOL_FACTOR if self.base.ranking.graph_pool else 1)
        scores = self.family_scores(weights, allowed)
        ranking = sorted(scores, key=lambda f: (-scores[f], -graph.get(f, 0.0), f))[:cap]
        origins: dict[str, Origin] = {family: Origin.ENTITY_SELECT for family in scores}
        for family in scoped_sections:
            origins.setdefault(family, Origin.SECTION_SELECT)
        if self.anchored:
            defining = self.defining_families(weights, allowed) if self.definitions else []
            ranking = self._seat_anchors(ranking, scoped_sections, allowed, limit=limit,
                                         cap=cap, defining=defining)
            if defining:
                early = [f for f in defining if f in ranking[DEFINES_AT:]]
                head = [f for f in ranking[:DEFINES_AT]]
                ranking = [*head, *early, *(f for f in ranking[DEFINES_AT:] if f not in early)]
            seeds = [f for f in self._text_seeds if f in allowed]
            if seeds:
                head = ranking[:SEEDS_AT]
                early = [f for f in seeds if f not in head]
                ranking = [*head, *early,
                           *(f for f in ranking[SEEDS_AT:] if f not in early)][:cap]
            if self._facets:
                listing = [f for f in self.facet_families(weights, scores, allowed)
                           if f not in ranking[:limit]][:cap - limit]
                ranking = [*ranking[:limit], *listing,
                           *(f for f in ranking[limit:] if f not in listing)][:cap]
            for family in ranking:  # a heading-found Article has no concept score
                origins.setdefault(family, Origin.SECTION_SELECT)
        else:
            ranking = [*ranking, *(f for f in scoped_sections if f not in ranking)][:cap]
        if filter_range and scoped_sections:
            head = scoped_sections[:limit]
            ranking = [*head, *(family for family in ranking if family not in head)][:cap]
        return {
            "familyIds": ranking,
            "scores": [{"familyId": f, "dense": None, "graph": graph.get(f, 0.0),
                        "text": None, "anchor": round(scores.get(f, 0.0), 6),
                        "skylineLayer": -1, "origin": origins[f].value} for f in ranking],
            "candidateCount": len(origins),
        }

    def retrieve(self, question: str, plan: dict[str, Any], *, family_limit: int = 24,
                 context_bytes: int = 36000, document_ids: tuple[str, ...] = ()) -> dict[str, Any]:
        chosen = plan.get("concepts") if plan.get("concept_selection") == "CHOSEN" else None
        self._chosen = [str(c) for c in chosen] if chosen is not None else None
        facets = plan.get("facets") if plan.get("facet_selection") == "CHOSEN" else None
        self._facets = [RuleFacet(f) for f in facets or ()]
        self._facet_topic_only = bool(plan.get("facet_topic_only", True))
        articles = plan.get("articles") if plan.get("article_selection") == "CHOSEN" else None
        self._articles = [str(a) for a in articles or () if str(a) in self._article_families]
        families = self.base.family_index.families
        self._text_seeds = [str(f) for f in plan.get("text_seeds") or () if str(f) in families]
        if self.headings is not None:
            phrases = [question, *map(str, plan.get("subqueries", [])),
                       *map(str, plan.get("entities", []))]
            self._heading_articles = [a for a in self.headings.nearest(phrases, document_ids)
                                      if a not in self._articles]
        result = super().retrieve(question, plan, family_limit=family_limit,
                                  context_bytes=context_bytes, document_ids=document_ids)
        linked = {c for weights in self._weights.values() for c in weights}
        specific = sorted(c for c in linked if self.concepts.specific(c))
        sections = [str(s) for s in plan.get("sections", [])]
        result["bookIndex"]["anchor"] = {
            "linkedConcepts": sorted(linked), "specificConcepts": specific,
            "weak": not specific and not sections and not self._articles
            and not self._heading_articles,
            "weights": {q: {c: round(w, 6) for c, w in ws.items()}
                        for q, ws in self._weights.items()},
        }
        result["bookIndex"]["anchor"]["conceptSelection"] = plan.get("concept_selection")
        if plan.get("article_selection") is not None:
            result["bookIndex"]["anchor"]["articles"] = list(self._articles)
            result["bookIndex"]["anchor"]["articleSelection"] = plan.get("article_selection")
        if self.headings is not None:
            result["bookIndex"]["anchor"]["headingArticles"] = list(self._heading_articles)
        if self._text_seeds:
            result["bookIndex"]["anchor"]["textSeeds"] = list(self._text_seeds)
        if plan.get("facet_selection") is not None:
            result["bookIndex"]["anchor"]["facets"] = [f.value for f in self._facets]
        self._weights, self._chosen, self._articles = {}, None, []
        self._facets, self._facet_topic_only = [], True
        self._heading_articles, self._text_seeds = [], []
        return result
