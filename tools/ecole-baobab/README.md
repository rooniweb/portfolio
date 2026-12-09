# Institut Supérieur Baobab — données fictives des démos

Une école fictive commune aux démos DocuCheck et Migroo du portfolio.

- `documents/` : règlement d'admission, FAQ, frais, calendrier et note interne (corpus de Migroo).
- `dossiers.py` : dossiers de candidature fictifs (texte des pièces + extraction simulée).

Régénérer les données des démos :

```bash
# DocuCheck : provenance, vérification et décision calculées par le code de DocuCheck
PYTHONPATH=<chemin du dépôt docucheck>:. python build_docucheck_demo.py ../../public/demos/docucheck/resultats.json

# Migroo : lecture et découpage par le code de Migroo, index LSA de démonstration
python build_migroo_demo.py <chemin du dépôt migroo> ../../public/demos/migroo/migroo-index.js reference.json
```

`reference.json` contient les scores BM25 (rank_bm25) et cosinus calculés en Python, pour recouper ceux du navigateur.
Toutes les personnes, adresses et numéros sont inventés.
