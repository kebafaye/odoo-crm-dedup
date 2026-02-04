# Scénario 04 — Round-trip : Odoo → externe → ACK vers Odoo (Odoo 19 Online)

## Résultat attendu

1) Odoo envoie un webhook sortant “commande confirmée”.  
2) Le système externe traite et renvoie un `POST` vers un webhook entrant Odoo pour “accuser réception”.  
3) Odoo marque la commande comme “ACK reçu” (champ Studio).

## Pré-requis

- Scénario 03 en place (webhook sortant)
- Un champ Studio sur `sale.order` :
  - `x_external_ack` (booléen)
  - optionnel : `x_external_ack_at` (datetime), `x_external_ack_ref` (texte)

## Partie A — Webhook entrant ACK

### 1) Créer le webhook entrant

- Ouvre **Ventes** → **Studio** → **Webhooks** → **New**

Paramètres :

- Name : `Webhook - External ACK on Sales Order`
- Model : Sales Order (`sale.order`)
- Log Calls : ON (tests)

### 2) Target Record (par id numérique)

```python
model.env[payload.get('_model')].browse(int(payload.get('_id')))
```

### 3) Action : Update Record

Actions To Do → Add an action → **Update Record**

- Update `x_external_ack` = True
- (optionnel) `x_external_ack_ref` = valeur fixe ou via “Compute” selon besoin

## Partie B — Payload ACK côté externe

Après traitement, le système externe POST sur l’URL du webhook entrant Odoo :

```json
{"_model":"sale.order","_id":"7","ack_ref":"EXT-2026-000123"}
```

## Variante “Execute Code” (si tu veux écrire ack_ref/ack_at)

Au lieu d’Update Record, utilise Execute Code :

```python
rec = model.env[payload.get('_model')].browse(int(payload.get('_id')))
if not rec:
    raise ValueError("Record not found")

vals = {
    "x_external_ack": True,
    "x_external_ack_ref": (payload.get("ack_ref") or "").strip() or False,
}
rec.write(vals)
```

## Check-list “prod”

- idempotent (réception 2 fois du même ACK ne casse rien)
- logs activés au moins en recette
- rotation du secret si fuite

