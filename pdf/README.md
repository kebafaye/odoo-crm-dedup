# PDFs — génération locale

Ce dossier contient des PDFs générés depuis les sources Markdown de `docs/`.

## Générer / régénérer

Dans un terminal à la racine du dossier :

```powershell
python scripts/build_pdfs.py
```

## Notes

- La génération utilise **ReportLab** (déjà disponible dans ton Python).
- Si tu modifies `docs/`, relance simplement le script.

