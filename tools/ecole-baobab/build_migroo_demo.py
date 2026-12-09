"""Prépare l'index de la démo Migroo à partir des documents de l'école fictive.

Usage : python build_migroo_demo.py <dépôt migroo> <sortie.js> [<sortie-reference.json>]

- Lecture et découpage parent/enfant : le vrai code de Migroo (parse_file, chunk_document),
  avec les réglages de config.example.yaml (512 caractères, chevauchement 50, parents ×4).
- BM25 : calculé dans le navigateur, même tokenizer et mêmes formules que rank_bm25 (BM25Okapi).
- Embeddings : en production Migroo utilise BAAI/bge-m3 (1024 dimensions). Ce modèle ne peut
  pas tourner dans une page statique ; la démo utilise une LSA (TF-IDF + SVD, 16 dimensions)
  ajustée sur le corpus, et projette la question dans le même espace côté navigateur.
"""
import json
import math
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np

MIGROO = Path(sys.argv[1])
sys.path.insert(0, str(MIGROO))
from src.ingest.chunker import chunk_document  # noqa: E402
from src.ingest.parsers import parse_file  # noqa: E402

DOCS = Path(__file__).parent / "documents"
TITRES = {
    "reglement-admission-2027.md": ("Règlement d'admission 2027", "global"),
    "faq-candidats.md": ("FAQ des candidats", "global"),
    "frais-de-scolarite.md": ("Frais de scolarité 2027-2028", "global"),
    "calendrier-rentree.md": ("Calendrier de la rentrée", "global"),
    "note-interne-scolarite.md": ("Note interne de la scolarité", "scolarite"),
}
DIMS = 16

STOP = set("""a au aux avec ce ces cet cette d dans de des du elle en et est etre il ils je l la le les leur lui
ma mais me meme mes mon n ne ni nos notre nous on ou par pas pour qu que qui s sa se ses son sur ta te tes
ton tu un une vos votre vous y c j m t sont ont a ete sans peut puis plus tout toute tous toutes chaque
dont entre si ainsi lors apres avant fait faire cela ceci ici""".split())


def lsa_tokens(text: str) -> list[str]:
    """Tokenizer LSA (reproduit à l'identique en JavaScript) : minuscules, sans accents,
    mots alphanumériques de 2 caractères ou plus, mots vides retirés, pluriel en -s retiré."""
    t = unicodedata.normalize("NFD", text.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    out = []
    for w in re.findall(r"[a-z0-9]+", t):
        if len(w) < 2 or w in STOP:
            continue
        if len(w) > 3 and w.endswith("s"):
            w = w[:-1]
        out.append(w)
    return out


def main() -> None:
    out_js = Path(sys.argv[2])
    out_ref = Path(sys.argv[3]) if len(sys.argv) > 3 else None

    parents, children = [], []
    for name, (titre, owner) in TITRES.items():
        doc = parse_file(DOCS / name, source_name=titre)
        for ch in chunk_document(doc, chunk_size=512, chunk_overlap=50, parent_multiplier=4):
            item = {"id": ch.chunk_id, "parent": ch.parent_id, "doc": name, "titre": titre,
                    "owner": owner, "loc": ch.metadata.get("locator", ""),
                    "start": ch.metadata["char_start"], "end": ch.metadata["char_end"],
                    "text": ch.text}
            (parents if ch.is_parent else children).append(item)

    # --- LSA ---
    toks = [lsa_tokens(c["text"]) for c in children]
    vocab = sorted({w for ts in toks for w in ts})
    index = {w: i for i, w in enumerate(vocab)}
    n = len(children)
    df = np.zeros(len(vocab))
    for ts in toks:
        for w in set(ts):
            df[index[w]] += 1
    idf = np.log((1 + n) / (1 + df)) + 1.0

    def tfidf(ts):
        v = np.zeros(len(vocab))
        for w in ts:
            if w in index:
                v[index[w]] += 1
        v = np.where(v > 0, 1 + np.log(np.maximum(v, 1)), 0) * idf
        norm = np.linalg.norm(v)
        return v / norm if norm else v

    X = np.array([tfidf(ts) for ts in toks])
    U, S, Vt = np.linalg.svd(X, full_matrices=False)
    k = min(DIMS, Vt.shape[0])
    comps = Vt[:k]                       # k × V
    # Signe déterministe : la plus grande composante de chaque axe est positive
    for i in range(k):
        if comps[i, np.argmax(np.abs(comps[i]))] < 0:
            comps[i] *= -1

    def embed(ts):
        z = comps @ tfidf(ts)
        nz = np.linalg.norm(z)
        return z / nz if nz else z

    E = np.array([embed(ts) for ts in toks])
    # Carte 2D : ACP des embeddings des extraits
    mu = E.mean(axis=0)
    _, _, pv = np.linalg.svd(E - mu, full_matrices=False)
    P = pv[:2]
    xy = (E - mu) @ P.T

    for c, e, p in zip(children, E, xy):
        c["emb"] = [round(float(x), 5) for x in e]
        c["xy"] = [round(float(x), 5) for x in p]

    data = {
        "dims": k,
        "modele_demo": f"LSA (TF-IDF + SVD) · {k} dimensions",
        "modele_prod": "BAAI/bge-m3 · 1024 dimensions",
        "reglages": {"chunk_size": 512, "chunk_overlap": 50, "parent_multiplier": 4,
                     "top_k_dense": 20, "top_k_bm25": 20, "top_k_final": 5, "rrf_k": 60},
        "stop": sorted(STOP),
        "vocab": vocab,
        "idf": [round(float(x), 6) for x in idf],
        "comps": [[round(float(x), 6) for x in row] for row in comps],
        "pca_mu": [round(float(x), 6) for x in mu],
        "pca": [[round(float(x), 6) for x in row] for row in P],
        "parents": parents,
        "children": children,
    }
    out_js.write_text("window.MIGROO_INDEX = " + json.dumps(data, ensure_ascii=False) + ";\n",
                      encoding="utf-8")
    print(f"{len(parents)} parents, {len(children)} extraits, vocabulaire {len(vocab)}, {k} dimensions")

    if out_ref:
        # Référence Python pour recouper les calculs du navigateur (BM25 via rank_bm25)
        from rank_bm25 import BM25Okapi
        def _tokenize(text):  # copie exacte de src/retrieve/hybrid.py (évite d'importer qdrant_client)
            return re.findall(r"\b\w+\b", text.lower())
        bm = BM25Okapi([_tokenize(c["text"]) for c in children])
        questions = json.loads((Path(__file__).parent / "questions.json").read_text())
        ref = {}
        for q in questions:
            s = bm.get_scores(_tokenize(q))
            qv = embed(lsa_tokens(q))
            cos = (E @ qv).tolist()
            ref[q] = {"bm25": [round(float(x), 6) for x in s], "cos": [round(float(x), 6) for x in cos]}
        out_ref.write_text(json.dumps(ref, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
