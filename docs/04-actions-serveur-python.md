# 04 — Actions serveur : Python (ORM, contexte, logs, erreurs)

## Objectif

Écrire du Python “safe” dans une **action serveur** pour automatiser des cas avancés.

## Où ça se configure

Odoo 19 (Online) :

- **Studio → Automations → New → Add an action → Execute Code**
- **Studio → Webhooks → New → Add an action → Execute Code** (si tu as besoin de logique à l’arrivée d’un webhook entrant)

En mode développeur, tu peux aussi retrouver des écrans techniques liés à `ir.actions.server`, mais sur Online, l’entrée “Studio” est la voie la plus pratique.

## Variables généralement disponibles

Odoo 19 documente explicitement les variables/libraries disponibles dans **Execute Code** :

- `env` : environnement ORM (accès aux modèles)
- `model` : modèle courant
- `record` : enregistrement courant (si action sur un record)
- `records` : recordset (si action sur plusieurs)
- `time`, `datetime`, `dateutil`, `timezone` : libs Python utiles
- `float_compare` : helper de comparaison de floats
- `log(message, level='info')` : log dans `ir.logging`
- `_logger.info(message)` : logger (logs serveur)
- `UserError` : exception utilisateur (message UI)
- `Command` : namespace des commandes x2many
- `action = {...}` : pour retourner une action (ouvrir une vue, etc.)

Astuce : commence par un log minimal (sans données sensibles) et travaille sur `records`.

## 1) Patron de code “propre”

Principes :

- travaille sur `records` (même si 1 record)
- évite les `search([])` sans limite
- garde le code court et lisible
- gère les erreurs (au moins log + fallback)

Exemple (mise à jour simple) :

```python
for rec in records:
    if not rec.user_id:
        rec.user_id = env.user
```

## 1bis) Safe-eval : contraintes Online à connaître

Sur Odoo Online, l’exécution se fait dans un environnement “safe” :

- **tout n’est pas importable**
- certains accès réseau / libs externes ne sont pas disponibles

Conséquence pratique :

- pour des webhooks **sortants**, privilégie l’action **Send Webhook Notification** (Studio) plutôt que d’essayer `requests`
- pour des webhooks **entrants**, utilise **Studio → Webhooks** (Odoo 19)

## 2) ORM essentiel dans une action serveur

- Lire :

```python
partner = rec.partner_id
name = partner.name
```

- Chercher :

```python
leads = env["crm.lead"].search([("active", "=", True)], limit=50)
```

- Créer :

```python
env["mail.activity"].create({
    "res_model_id": env["ir.model"]._get_id(rec._name),
    "res_id": rec.id,
    "activity_type_id": env.ref("mail.mail_activity_data_todo").id,
    "user_id": rec.user_id.id or env.user.id,
    "summary": "Relance automatique",
})
```

- Mettre à jour :

```python
rec.write({"x_done": True})
```

## 3) Éviter les boucles (très important)

Si l’action est appelée par une automatisation “à la mise à jour” et que ton code fait un `write()` :

- tu peux retrigger

Technique simple : flag “déjà traité”

```python
for rec in records:
    if rec.x_processed:
        continue
    rec.write({"x_processed": True})
```

## 4) Logging et diagnostic (Odoo 19)

Options documentées :

- `log("message", level="info")`
- `_logger.info("message")`

Exemple (simple) :

```python
for rec in records:
    log("Server action sur %s(%s)" % (rec._name, rec.id), level="info")
```

## 5) Erreurs : mieux vaut échouer proprement

Si tu dois empêcher une action (validation métier), tu peux lever une exception :

```python
raise UserError("Impossible : condition métier non respectée.")
```

Mais attention : dans une automatisation, ça peut bloquer le flux utilisateur.  
Alternative : log + activité “à corriger”.

## 6) Bonnes pratiques sécurité (webhooks, secrets, données)

- ne loggue pas de tokens, mots de passe, données sensibles
- sur **Online**, privilégie les secrets gérés par les mécanismes Studio (ex: URL secrète des Webhooks entrants) ou une configuration centralisée côté système externe
- évite les URLs hardcodées partout : centralise (une seule config)

## 7) Quand passer à un vrai module (au lieu de Studio)

Si tu as :

- beaucoup de code Python
- des besoins de tests, migrations, perf
- des endpoints HTTP entrants

… alors un module custom est souvent plus robuste qu’un empilement d’actions Studio.

