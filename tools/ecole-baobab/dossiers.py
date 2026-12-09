"""Dossiers de candidature fictifs de l'Institut Supérieur Baobab (établissement fictif).

Chaque pièce porte :
  - `lignes` : le texte tel qu'il figure sur le document (page, texte), c'est-à-dire ce que
    Docling restituerait après lecture ;
  - `champs` : l'extraction simulée (ce que renverrait le LLM).
Toutes les personnes, adresses et numéros sont inventés.
"""

FORMULAIRE, IDENTITE, RELEVE, DOMICILE = (
    "formulaire_inscription", "piece_identite", "releve_notes", "justificatif_domicile")

FICHIERS = {FORMULAIRE: "formulaire.pdf", IDENTITE: "cni.pdf", RELEVE: "releve-bac.pdf",
            DOMICILE: "justificatif-domicile.pdf"}


def _date_fr(iso: str) -> str:
    a, m, j = iso.split("-")
    return f"{j}/{m}/{a}"


def formulaire(nom, prenom, naissance, adresse, filiere, diplome="Baccalauréat", **surcharge):
    lignes = [
        (1, "INSTITUT SUPÉRIEUR BAOBAB — FORMULAIRE D'INSCRIPTION 2027 (document fictif)"),
        (1, f"Nom : {nom}"),
        (1, f"Prénom(s) : {prenom}"),
        (1, f"Date de naissance : {_date_fr(naissance)}"),
        (1, f"Adresse : {adresse}"),
        (1, f"Diplôme d'accès : {diplome}"),
        (1, f"Filière demandée : {filiere}"),
        (2, "Je certifie l'exactitude des informations fournies. Signature du candidat."),
    ]
    champs = {"nom": nom, "prenom": prenom, "date_naissance": naissance, "adresse": adresse,
              "diplome": diplome}
    champs.update(surcharge)
    return {"type": FORMULAIRE, "lignes": lignes, "champs": champs}


def identite(nom, prenom, naissance, numero, **surcharge):
    lignes = [
        (1, "RÉPUBLIQUE FICTIVE — CARTE NATIONALE D'IDENTITÉ (spécimen)"),
        (1, f"NOM : {nom.upper()}"),
        (1, f"Prénoms : {prenom}"),
        (1, f"Né(e) le : {_date_fr(naissance)}"),
        (1, f"N° : {numero}"),
    ]
    champs = {"nom": nom, "prenom": prenom, "date_naissance": naissance, "numero_piece": numero}
    champs.update(surcharge)
    return {"type": IDENTITE, "lignes": lignes, "champs": champs}


def releve(nom, prenom, annee, moyenne, serie="S2", moyenne_lue=None, **surcharge):
    lignes = [
        (1, "OFFICE FICTIF DU BACCALAURÉAT — RELEVÉ DE NOTES"),
        (1, f"Candidat : {nom.upper()} {prenom}"),
        (1, f"Série : {serie} — Session {annee}"),
        (1, "Mathématiques 15/20 · Sciences physiques 14/20 · Français 12/20 · Anglais 13/20"),
        (1, f"Moyenne générale : {str(moyenne).replace('.', ',')}/20 — Admis"),
    ]
    champs = {"nom": nom, "prenom": prenom, "diplome": "Baccalauréat", "annee_obtention": annee,
              "moyenne": moyenne if moyenne_lue is None else moyenne_lue}
    champs.update(surcharge)
    return {"type": RELEVE, "lignes": lignes, "champs": champs}


def domicile(nom, prenom, adresse, mois="mai 2027", **surcharge):
    lignes = [
        (1, "SOCIÉTÉ FICTIVE DES EAUX — FACTURE"),
        (1, f"Titulaire : {prenom} {nom}"),
        (1, f"Adresse de consommation : {adresse}"),
        (1, f"Période : {mois} — Montant : 8 450 F CFA"),
    ]
    champs = {"nom": nom, "prenom": prenom, "adresse": adresse}
    champs.update(surcharge)
    return {"type": DOMICILE, "lignes": lignes, "champs": champs}


ILLISIBLE = {
    "type": FORMULAIRE,
    "lignes": [(1, "▒▒▒ ▓▓ ░░▒ ▓▒░ — scan flou, contraste insuffisant ▒▒▓░")],
    "champs": {"nom": None, "prenom": None, "date_naissance": None, "adresse": None,
               "diplome": None},
}


DOSSIERS = [
    {
        "id": "ISB-2027-0001", "candidat": "Awa Ndiaye", "filiere": "Licence Data et IA",
        "depose": "2027-05-04 09:12", "scenario": "Dossier complet et cohérent",
        "pieces": [
            formulaire("Ndiaye", "Awa", "2006-02-03", "5 rue des Manguiers, Dakar", "Licence Data et IA"),
            identite("Ndiaye", "Awa", "2006-02-03", "FICTIF-1001"),
            releve("Ndiaye", "Awa", 2026, 14.25),
            domicile("Ndiaye", "Awa", "5 rue des Manguiers, Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0002", "candidat": "Mariama Sène", "filiere": "Licence Génie logiciel",
        "depose": "2027-05-06 17:40", "scenario": "Variantes d'écriture tolérées (Sène / SENE, ponctuation)",
        "pieces": [
            formulaire("Sène", "Mariama", "2005-11-21", "Cité Keur Gorgui, villa 12, Dakar", "Licence Génie logiciel"),
            identite("SENE", "Mariama", "2005-11-21", "FICTIF-1002"),
            releve("Sène", "Mariama", 2025, 13.5),
            domicile("Sène", "Mariama", "Cite Keur Gorgui villa 12 Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0003", "candidat": "Moussa Diallo", "filiere": "Licence Réseaux et cybersécurité",
        "depose": "2027-05-07 11:03", "scenario": "Pièce d'identité manquante",
        "pieces": [
            formulaire("Diallo", "Moussa", "2006-07-14", "Quartier Escale, rue 3, Thiès", "Licence Réseaux et cybersécurité"),
            releve("Diallo", "Moussa", 2026, 12.75),
            domicile("Diallo", "Moussa", "Quartier Escale, rue 3, Thiès"),
        ],
    },
    {
        "id": "ISB-2027-0004", "candidat": "Khady Fall", "filiere": "Licence Data et IA",
        "depose": "2027-05-09 08:55", "scenario": "Nom différent sur la pièce d'identité",
        "pieces": [
            formulaire("Fall", "Khady", "2006-01-30", "Sicap Liberté 4, n° 210, Dakar", "Licence Data et IA"),
            identite("Faye", "Khady", "2006-01-30", "FICTIF-1004"),
            releve("Fall", "Khady", 2026, 15.0),
            domicile("Fall", "Khady", "Sicap Liberté 4, n° 210, Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0005", "candidat": "Ibrahima Ba", "filiere": "Licence Génie logiciel",
        "depose": "2027-05-11 14:27", "scenario": "Date de naissance incohérente",
        "pieces": [
            formulaire("Ba", "Ibrahima", "2005-04-12", "Médina, rue 22 x 15, Dakar", "Licence Génie logiciel"),
            identite("Ba", "Ibrahima", "2005-12-04", "FICTIF-1005"),
            releve("Ba", "Ibrahima", 2025, 11.8),
            domicile("Ba", "Ibrahima", "Médina, rue 22 x 15, Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0006", "candidat": "Cheikh Diop", "filiere": "Licence Data et IA",
        "depose": "2027-05-12 10:18", "scenario": "Adresse différente sur le justificatif (hébergement)",
        "pieces": [
            formulaire("Diop", "Cheikh", "2006-09-02", "Parcelles Assainies, unité 14, Dakar", "Licence Data et IA"),
            identite("Diop", "Cheikh", "2006-09-02", "FICTIF-1006"),
            releve("Diop", "Cheikh", 2026, 13.0),
            domicile("Diop", "Cheikh", "12 avenue Lamine Guèye, Saint-Louis"),
        ],
    },
    {
        "id": "ISB-2027-0007", "candidat": "Aminata Gueye", "filiere": "Licence Réseaux et cybersécurité",
        "depose": "2027-05-15 16:02", "scenario": "Année d'obtention dans le futur",
        "pieces": [
            formulaire("Gueye", "Aminata", "2007-03-18", "HLM Grand Yoff, villa 87, Dakar", "Licence Réseaux et cybersécurité"),
            identite("Gueye", "Aminata", "2007-03-18", "FICTIF-1007"),
            releve("Gueye", "Aminata", 2028, 14.0),
            domicile("Gueye", "Aminata", "HLM Grand Yoff, villa 87, Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0008", "candidat": "Fatou Binetou Mbaye", "filiere": "Licence Génie logiciel",
        "depose": "2027-05-18 12:44", "scenario": "Moyenne mal lue par l'extraction (provenance introuvable)",
        "pieces": [
            formulaire("Mbaye", "Fatou Binetou", "2006-06-25", "Ouakam, cité Comico, Dakar", "Licence Génie logiciel"),
            identite("MBAYE", "Fatou  Binetou", "2006-06-25", "FICTIF-1008"),
            releve("Mbaye", "fatou binetou", 2026, 12.5, moyenne_lue=17.5),
            domicile("Mbaye", "Fatou Binetou", "Ouakam, cité Comico, Dakar"),
        ],
    },
    {
        "id": "ISB-2027-0009", "candidat": "Ousmane Faye", "filiere": "Licence Data et IA",
        "depose": "2027-05-20 09:31", "scenario": "Formulaire illisible et nom incohérent entre identité et relevé",
        "pieces": [
            ILLISIBLE,
            identite("Faye", "Ousmane", "2006-10-08", "FICTIF-1009"),
            releve("Sarr", "Ousmane", 2026, 12.0),
            domicile("Faye", "Ousmane", "Keur Massar, cité Aldiana, Dakar"),
        ],
    },
]
