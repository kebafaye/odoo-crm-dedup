# 06 — Webhooks “entrants” Odoo 19 Online : recevoir des événements externes (Studio)

## Objectif

Permettre à un système externe d’appeler **ton Odoo 19 Online** en `POST` JSON pour :

- **mettre à jour** un enregistrement existant (ex: commande, opportunité, ticket)
- **créer** un enregistrement (ex: contact, lead, demande SAV)

## Point clé (Odoo 19)

En **Odoo 19**, tu peux créer des webhooks entrants **nativement dans Studio** (sans module, compatible Online) :

- **Studio → Webhooks → New**

Le webhook génère une **URL secrète** (avec un “secret” intégré) : c’est l’authentification principale.

Référence : doc officielle Odoo 19 “Webhooks” (Studio).  

## 1) Où cliquer (menus exacts Odoo 19)

- **Activer le mode développeur** (recommandé) : Paramètres → (recherche) “mode développeur” → Activer
- Ouvrir l’app cible (ex: **Ventes**, **Contacts**, **CRM**…)
- Cliquer sur **Studio** (icône/entrée Studio)
- Dans la barre latérale Studio : **Webhooks** → **New**

Astuce Odoo 19 : un webhook peut aussi être créé depuis **Studio → Automations** en choisissant le trigger **On webhook**.

## 2) Paramétrage d’un webhook : les champs importants

Dans l’écran du webhook :

- **Name** : nom clair (ex: “POS → Update Currency on Sales Order”)
- **Model** : modèle ciblé (dispo/éditable surtout en mode dev)
- **URL** : générée automatiquement
  - **Rotate Secret** : régénère l’URL (à répercuter côté système externe)
  - **Important** : l’URL est **confidentielle** (si fuite = accès non voulu)
- **Log Calls** : à activer en phase de mise au point (audit + diagnostic)
- **Target Record** : *code* qui dit à Odoo **quel enregistrement** est concerné par le payload
- **Actions To Do** : actions à exécuter (Update Record / Execute Code / etc.)

## 3) Pattern A — Mettre à jour un enregistrement existant (sans code “métier”)

### Cas d’usage

Un système externe envoie `{ "_model": "...", "_id": "..." }` et Odoo met à jour un champ.

### Target Record (recommandé Odoo 19, depuis la doc)

```python
model.env[payload.get('_model')].browse(int(payload.get('_id')))
```

### Payload de test (Postman)

```json
{"_model":"sale.order","_id":"7"}
```

Notes :

- `_model` = nom technique du modèle (ex: `sale.order`)
- `_id` = id numérique (ex: `S00007` devient `7` dans l’exemple doc)

### Action

Dans **Actions To Do** :

- Type: **Update Record**
- Field: ex **Currency**
- Value: ex **USD**

## 4) Pattern B — Créer un enregistrement (ex: Contact/Lead) via “Execute Code”

### Idée

Quand le but n’est pas “update d’un record existant”, tu utilises :

- Target Record “placeholder”
- Action: **Execute Code**

### Target Record (placeholder)

Odoo recommande un placeholder du style :

```python
model.browse([2])
```

### Payload de test

```json
{"name":"CONTACT NAME","email":"contact@email.com","phone":"+33 1 02 03 04 05"}
```

### Code “Execute Code” (version dev confirmé : valide + idempotent)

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

## 5) Tester avec Postman (procédure Odoo 19)

- Méthode : `POST`
- URL : celle du webhook (copier via l’icône “lien”)
- Body → raw → JSON : coller le payload de test

Résultats :

- `200 OK` / `status: ok` : webhook OK côté Odoo
- `500` : souvent un mapping/payload/Target Record incorrect

Si **Log Calls** est activé : bouton **Logs** (smart button) pour voir l’historique et les erreurs.

## 6) Bonnes pratiques “prod” (Online)

- **Sécurité**
  - traite l’URL comme un secret
  - rotation régulière possible (process de rotation + déploiement externe)
  - limite côté externe (allowlist IP, rate limit, WAF) si tu peux
- **Idempotence**
  - toujours prévoir que le webhook peut être rejoué
  - upsert par clé stable (email, external_id, référence)
- **Validation**
  - refuse les payloads incomplets (message clair)
  - normalise (email en lower, trim…)
- **Observabilité**
  - activer Log Calls en mise au point
  - en prod : à activer selon volume / contraintes audit

## 7) Quand un module reste nécessaire

Le webhook Studio couvre beaucoup de besoins **Online**, mais si tu veux :

- endpoints multiples, auth avancée (HMAC headers), files, streaming
- logique très lourde/testée/migrable

… alors il faut **Odoo.sh / on-prem** avec module + contrôleurs HTTP.
