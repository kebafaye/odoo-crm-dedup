# Odoo Studio — Tutos (FR)

Ce dossier contient des tutoriels pratiques (pas-à-pas) sur :

- **Odoo Studio** (champs, vues, règles, bonnes pratiques)
- **Automatisations** (Automated Actions / `base_automation`)
- **Actions serveur** (`ir.actions.server`, code Python)
- **Webhooks** (sortants + entrants)
- **Python / ORM Odoo** (recherches, écritures, contraintes, perf)

## Démarrer

- Ouvre `docs/00-index.md` pour accéder au sommaire.

## Script : nettoyage CRM “pistes similaires”

Le fichier `doublons.py` se connecte à Odoo via **XML-RPC** et peut :

- nettoyer les doublons “**Piste(s) similaire(s)**” (détection par email/téléphone, y compris via contact lié)
- garder 1 enregistrement par groupe (ex: **dernière étape** du pipeline)
- archiver (`active=False`) **ou** supprimer (`unlink`) selon tes droits

### Sécurité

- Ne mets **jamais** de clé API dans le code.
- Utilise des variables d’environnement.

### Exemple (PowerShell)

```powershell
$env:ODOO_URL="https://ton-sous-domaine.odoo.com/odoo"
$env:ODOO_DB="ton-sous-domaine"
$env:ODOO_USERNAME="ton@email"
$env:ODOO_API_KEY="TA_CLE_API"

# Dry-run
python .\doublons.py --dedupe-similars --all-stages --bulk-keep last_stage --include-inactive --include-won
```

## Odoo ciblé

- **Odoo 19 Online (SaaS)** (menus/libellés alignés sur la doc 19.0)

## Pré-requis (généraux)

- Accès à une base Odoo avec droits d’administration (ou au moins “Paramètres”).
- Pour Studio : licence Enterprise (souvent nécessaire).
- Connaissances de base : modèles, champs, vues, actions, enregistrements.

## Note importante

Les menus et libellés peuvent varier selon la version d’Odoo et les apps installées.  
Ici, on vise **Odoo 19 Online**, et on signale les cas où **Odoo.sh / on-prem** est requis.

## PDFs & Notebooks

- **Notebooks** : dossier `notebooks/` (`.ipynb`) pour les snippets et patterns.
- **PDF** : dossier `pdf/` généré via `scripts/build_pdfs.py` (ReportLab, déjà présent sur ta machine).

