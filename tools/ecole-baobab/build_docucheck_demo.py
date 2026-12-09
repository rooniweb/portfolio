"""Produit les résultats de la démo DocuCheck avec le vrai code de DocuCheck.

Usage : PYTHONPATH=<dépôt docucheck> python build_docucheck_demo.py <sortie.json>

Pour chaque dossier fictif :
  1. le texte des pièces devient un ParsedDocument (ce que Docling restituerait) ;
  2. l'extraction est simulée (champs fournis dans dossiers.py) ;
  3. la provenance, la vérification et la décision sont calculées par
     api.services.provenance / verifier / decision, sans modification.
"""
import json
import sys
from datetime import date

from api.core.config import settings
from api.models.schemas import (CandidatFields, DoclingElement, DocumentExtraction,
                                DocumentType, ParsedDocument)
from api.services.decision import decide, _WEIGHTS
from api.services.provenance import locate_evidence
from api.services.verifier import verify

from dossiers import DOSSIERS, FICHIERS

# Règle de DocuCheck → article du règlement d'admission (corpus Migroo)
REGLES = [
    ("MISSING_FORMULAIRE_INSCRIPTION", "Formulaire d'inscription présent", "Art. 3"),
    ("MISSING_PIECE_IDENTITE", "Pièce d'identité présente", "Art. 3"),
    ("MISSING_RELEVE_NOTES", "Relevé de notes présent", "Art. 3"),
    ("MISSING_JUSTIFICATIF_DOMICILE", "Justificatif de domicile présent", "Art. 3"),
    ("MISMATCH_NOM", "Même nom sur toutes les pièces", "Art. 4"),
    ("MISMATCH_PRENOM", "Même prénom sur toutes les pièces", "Art. 4"),
    ("MISMATCH_DATE_NAISSANCE", "Même date de naissance (formulaire / identité)", "Art. 4"),
    ("INVALID_ANNEE_DIPLOME", "Année d'obtention non future", "Art. 5"),
    ("MISMATCH_ADRESSE", "Adresse cohérente avec le justificatif", "Art. 6"),
]


def _jsonable(obj):
    return json.loads(obj.model_dump_json())


def traiter(dossier: dict) -> dict:
    extractions, pieces_out = [], []
    for piece in dossier["pieces"]:
        doc_type = DocumentType(piece["type"])
        filename = FICHIERS[piece["type"]]
        parsed = ParsedDocument(
            filename=filename, doc_type=doc_type,
            raw_text="\n".join(t for _, t in piece["lignes"]),
            elements=[DoclingElement(page=p, text=t) for p, t in piece["lignes"]],
        )
        fields = CandidatFields.model_validate(piece["champs"])
        evidence = locate_evidence(parsed, fields)
        extractions.append(DocumentExtraction(
            doc_type=doc_type, filename=filename, fields=fields, raw_response="{}",
            model_used="extraction simulée", evidence=evidence,
        ))
        pieces_out.append({
            "type": piece["type"], "fichier": filename,
            "lignes": [{"page": p, "texte": t} for p, t in piece["lignes"]],
            "champs": {k: v for k, v in fields.model_dump(mode="json").items() if v is not None},
            "provenance": [_jsonable(e) for e in evidence],
        })

    verification = verify(extractions)
    resultat = decide(verification)
    codes = {a.code for a in verification.anomalies}
    presents = {p["type"] for p in dossier["pieces"]}

    controles = []
    for code, libelle, article in REGLES:
        if code.startswith("MISSING_"):
            statut = "ko" if code in codes else "ok"
        elif code == "MISMATCH_DATE_NAISSANCE":
            statut = "ko" if code in codes else ("ok" if {"formulaire_inscription", "piece_identite"} <= presents else "na")
        elif code == "MISMATCH_ADRESSE":
            statut = "ko" if code in codes else ("ok" if {"formulaire_inscription", "justificatif_domicile"} <= presents else "na")
        elif code == "INVALID_ANNEE_DIPLOME":
            statut = "ko" if code in codes else ("ok" if "releve_notes" in presents else "na")
        else:
            statut = "ko" if code in codes else "ok"
        controles.append({"code": code, "libelle": libelle, "article": article, "statut": statut})

    return {
        "id": dossier["id"], "candidat": dossier["candidat"], "filiere": dossier["filiere"],
        "depose": dossier["depose"], "scenario": dossier["scenario"],
        "pieces": pieces_out,
        "anomalies": [_jsonable(a) for a in verification.anomalies],
        "controles": controles,
        "verification": {"complet": verification.is_complete, "coherent": verification.is_consistent},
        "decision": resultat.decision.value,
        "confiance": resultat.confidence,
        "revue_humaine": resultat.needs_human_review,
        "signaux": resultat.score_details,
    }


def main(out: str) -> None:
    data = {
        "ecole": "Institut Supérieur Baobab (établissement fictif)",
        "genere_le": date.today().isoformat(),
        "seuil": settings.confidence_threshold,
        "poids": _WEIGHTS,
        "dossiers": [traiter(d) for d in DOSSIERS],
    }
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for d in data["dossiers"]:
        print(f'{d["id"]}  {d["decision"]:<10} conf={d["confiance"]:.2f} revue={d["revue_humaine"]}  '
              f'{[a["code"] for a in d["anomalies"]]}')


if __name__ == "__main__":
    main(sys.argv[1])
