# Scénario 01 — Webhook entrant : mettre à jour la devise d’une commande (Odoo 19 Online)

## Résultat attendu

Depuis un système externe, un `POST` sur un webhook Odoo met la **devise** d’une commande `sale.order` à `USD`.

## Pré-requis

- Odoo 19 Online, droits admin/Studio
- App **Ventes** installée
- Mode développeur activé (recommandé)
- Un outil de test : Postman (ou équivalent)

## Étapes (menus exacts Odoo 19)

### 1) Créer le webhook

- Ouvre **Ventes**
- Ouvre **Studio**
- Studio → **Webhooks** → **New**

Paramètres :

- **Name** : `Webhook - Update SO currency`
- **Model** : *Sales Order* (technique `sale.order`) — sélectionné par défaut dans Ventes
- **Log Calls** : ON (au moins pendant les tests)

### 2) Définir le “Target Record”

Dans **Target Record**, mets :

```python
model.env[payload.get('_model')].browse(int(payload.get('_id')))
```

Pourquoi :

- `payload.get('_model')` vaut `sale.order`
- `payload.get('_id')` vaut l’id numérique Odoo (ex: `7`)

### 3) Ajouter l’action “Update Record”

Actions To Do → **Add an action**

- Type : **Update Record**
- Champ : **Currency**
- Valeur : **USD**

Enregistre : **Save & Close**

### 4) Tester dans Postman

- Méthode : `POST`
- URL : copier l’URL du webhook (icône lien)
- Body → raw → JSON :

```json
{"_model":"sale.order","_id":"7"}
```

Important : dans l’exemple doc Odoo, si la commande est `S00007`, l’id numérique est `7`.

### 5) Vérifier

Dans Odoo :

- ouvre la commande
- vérifie que la devise est passée en USD

Et côté webhook :

- bouton **Logs** (si Log Calls activé) : vérifier le `200 OK` / `status: ok`

## Erreurs fréquentes (diagnostic rapide)

- **500 Internal Server Error**
  - `_id` non numérique (ex: `S00007` au lieu de `7`)
  - `_model` incorrect (`sale.order` attendu)
  - devise non disponible / multi-société / droits
- **Pas d’effet visible**
  - l’action Update Record pointe le mauvais champ
  - la devise est verrouillée par le workflow (selon config)

## Hardening prod

- **Rotate Secret** lors d’une suspicion de fuite
- **Log Calls** : activer selon besoin audit/diagnostic
- **Idempotence** : ce scénario est idempotent (mettre USD deux fois ne casse rien)

