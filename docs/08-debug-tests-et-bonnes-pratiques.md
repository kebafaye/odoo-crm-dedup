# 08 — Debug, tests, check-list avant mise en prod

## Objectif

Diagnostiquer rapidement une personnalisation Studio/Automatisation/Action serveur et éviter les incidents en production.

## 1) Mode développeur : indispensable

Active le mode développeur pour :

- identifier le modèle (`_name`)
- voir les IDs techniques
- accéder aux menus “Technique”
- analyser les vues et actions

## 2) Debug “fonctionnel” (sans code)

Quand “ça ne se déclenche pas” :

- vérifie le **déclencheur** (create vs write vs cron)
- vérifie le **domaine** (est-il vrai au moment du trigger ?)
- vérifie les **droits** (l’utilisateur qui déclenche a-t-il le droit ?)
- vérifie les **record rules** (records invisibles)

## 3) Debug actions serveur (Python)

### Symptômes

- erreur popup côté UI
- action silencieuse (rien ne se passe)
- boucle (actions répétées)

### Approche

- commence par ajouter un log minimal
- protège les parties “fragiles” avec try/except
- stocke un statut dans un champ (x_last_run_status) si besoin

Exemple :

```python
for rec in records:
    try:
        # ... ton code ...
        rec.x_last_run_status = "OK"
    except Exception as e:
        rec.x_last_run_status = "ERR: %s" % (str(e)[:180])
        raise
```

## 4) Webhooks : diagnostic

### Sortant

Vérifie :

- URL correcte (https)
- timeout
- code HTTP renvoyé (200/201 ok)
- logs côté récepteur

Conseil : mets une **idempotency key** et loggue-la côté récepteur.

### Entrant

Vérifie :

- token/signature
- CSRF désactivé (`csrf=False`)
- réponse JSON claire (ok/error)
- droits (sudo vs non-sudo)

## 5) Tests “simples” avant prod (check-list)

- **Cas nominal** : tout fonctionne
- **Cas négatif** : condition non remplie (rien ne se passe)
- **Cas erreur** : webhook down / exception Python (comportement attendu ?)
- **Double exécution** : pas de doublons (idempotence)
- **Perf** : sur un lot de N records, temps acceptable

## 6) Bonnes pratiques de gouvernance

- Documente : “quoi déclenche quoi” (1 page)
- Centralise les URLs/tokens (pas 15 endroits)
- Évite d’empiler des règles qui se contredisent
- Si ça devient trop complexe : passe à un module (tests/migrations)

