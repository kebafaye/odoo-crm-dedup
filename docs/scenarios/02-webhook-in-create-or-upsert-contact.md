# Scénario 02 — Webhook entrant : créer ou mettre à jour un contact (upsert) (Odoo 19 Online)

## Résultat attendu

Un système externe envoie un `POST` JSON et Odoo :

- crée un contact (`res.partner`) si l’email n’existe pas
- sinon met à jour le contact existant

## Pourquoi “upsert”

Un webhook peut être rejoué (retries, doublons). L’upsert par email rend l’intégration **idempotente**.

## Étapes (menus exacts Odoo 19)

### 1) Créer le webhook

- Ouvre **Contacts**
- Ouvre **Studio**
- Studio → **Webhooks** → **New**

Paramètres :

- **Name** : `Webhook - Upsert Contact by Email`
- **Model** : *Contact* (`res.partner`)
- **Log Calls** : ON pendant la mise au point

### 2) Target Record (placeholder)

Pour une création, le “Target Record” sert surtout de placeholder. Mets :

```python
model.browse([2])
```

### 3) Action : Execute Code

Actions To Do → Add an action → **Execute Code**

Colle ce code (valide + idempotent) :

```python
contact_name = (payload.get("name") or "").strip()
contact_email = (payload.get("email") or "").strip().lower()
contact_phone = (payload.get("phone") or "").strip()

if not contact_name or not contact_email:
    raise ValueError("Missing required fields: 'name' and 'email'")

Partner = env["res.partner"]
existing = Partner.search([("email", "=", contact_email)], limit=1)

vals = {
    "name": contact_name,
    "email": contact_email,
    "phone": contact_phone or False,
    "company_type": "person",
    "customer_rank": 1,
}

if existing:
    existing.write(vals)
else:
    Partner.create(vals)
```

Sauvegarde : **Save & Close**

### 4) Test payload (Postman)

```json
{"name":"Ada Lovelace","email":"ada@example.com","phone":"+33 6 00 00 00 00"}
```

Envoie le POST vers l’URL du webhook.

### 5) Vérifier

- Dans **Contacts** : le contact existe (créé ou mis à jour)
- Dans le webhook : **Logs** → `200 OK`

## Durcissement (pro)

- **Clé externe** : si tu as une vraie clé stable côté source, crée un champ Studio `x_external_id` et fais l’upsert dessus (plus fiable que l’email).
- **Validation** : vérifie formats (email), longueur, caractères.
- **Sécurité** : URL secrète (rotate secret) + protections côté système externe (rate limit, allowlist IP).

