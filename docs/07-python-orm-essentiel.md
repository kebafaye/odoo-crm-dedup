# 07 — Python / ORM Odoo : l’essentiel (pratique)

## Objectif

Savoir lire/écrire efficacement en ORM Odoo (utile pour actions serveur, automatisations avancées, modules).

## 1) Recordset : la base

- Un `recordset` peut contenir 0, 1 ou N enregistrements.
- Beaucoup de méthodes acceptent un recordset (ex: `write`, `mapped`).

Exemple :

```python
leads = env["crm.lead"].search([("active", "=", True)], limit=100)
for lead in leads:
    pass
```

## 2) `search` vs `browse`

- `search(domain)` : interroge la base via un domaine
- `browse(ids)` : construit un recordset à partir d’IDs (sans vérifier tout de suite l’existence)

```python
lead = env["crm.lead"].browse(123)
```

## 3) `create`, `write`, `unlink`

Créer :

```python
rec = env["res.partner"].create({"name": "ABC", "email": "a@b.com"})
```

Mettre à jour :

```python
rec.write({"phone": "+33 1 02 03 04 05"})
```

Supprimer (prudence) :

```python
rec.unlink()
```

## 4) `mapped`, `filtered`, `sorted`

Récupérer une liste de valeurs :

```python
emails = records.mapped("email")
```

Filtrer un recordset :

```python
vip = records.filtered(lambda r: r.x_is_vip)
```

Trier :

```python
ordered = records.sorted(key=lambda r: r.create_date or r.id)
```

## 5) Relations

- Many2one : `rec.partner_id` (un record)
- One2many : `rec.order_line` (recordset)
- Many2many : `rec.tag_ids` (recordset)

Écriture sur x2many (commandes) — exemple Many2many :

```python
# Ajouter des tags (ids)
rec.tag_ids = [(4, tag_id)]

# Remplacer tous les tags
rec.tag_ids = [(6, 0, [id1, id2])]
```

## 6) Contexte (`context`) et langue

Le contexte influence :

- langue
- timezone
- comportements (ex: `active_test`)

```python
leads = env["crm.lead"].with_context(active_test=False).search([])
```

## 7) Performance : règles simples

- Évite `search([])` sans domaine/limite sur de gros modèles
- Préfère `search_read` pour récupérer peu de champs
- Évite les boucles avec `search` à l’intérieur (N+1)
- Utilise `mapped` plutôt que boucles manuelles quand possible

Exemple anti N+1 :

```python
partners = env["res.partner"].search([("id", "in", records.mapped("partner_id").ids)])
```

## 8) Multi-société (multi-company)

Attention : le record peut dépendre de `company_id`.

Utilise le contexte si nécessaire :

```python
rec = rec.with_company(env.company)
```

