# Scénario 03 — Webhook sortant : commande confirmée → notifier un système externe (Odoo 19 Online)

## Résultat attendu

Quand une commande passe à l’état “confirmée” (`sale`), Odoo envoie un `POST` JSON à un endpoint externe.

## Étapes (menus exacts Odoo 19)

### 1) Créer l’automatisation

- Ouvre **Ventes**
- Ouvre **Studio**
- Studio → **Automations** → **New**

### 2) Trigger + conditions (robuste)

Option recommandée (évite les déclenchements multiples) :

- Trigger : **Custom → On create and edit**
- **When updating** : sélectionne `state` (critique)
- **Apply on** : `state = sale`

### 3) Action : Send Webhook Notification

Actions To Do → **Add an action** → **Send Webhook Notification**

- **URL** : ton endpoint externe (HTTPS). Recommandation : inclure un secret dans l’URL.
  - ex: `https://api.exemple.com/odoo/hooks/<secret>`
- **Fields** : sélectionne un sous-ensemble utile :
  - `name`, `state`, `amount_total`, `currency_id`, `partner_id`, `write_date`, `company_id`
- Vérifie le **Sample Payload**

Sauvegarde : **Save & Close**

## Contrat côté récepteur (minimum “prod”)

- Répond rapidement `2xx` (idéalement `200`)
- Traite ensuite en asynchrone si nécessaire
- Déduplique (idempotency) :
  - clé simple : `sale.order:<id>:<write_date>` ou `sale.order:<name>:confirmed`

## Pièges fréquents

- **Déclenchement en boucle**
  - si une autre automatisation réécrit `state`/champs liés
  - solution : “When updating = state” + conditions strictes
- **Données trop volumineuses**
  - évite d’envoyer trop de champs ou des relations lourdes
- **Sécurité**
  - endpoint public sans secret = risque (token dans URL + rate limit)

## Variante “accusé de réception”

Si tu veux un ACK, fais un scénario “round-trip” :

- le système externe traite, puis appelle un **webhook entrant Odoo** (Scénario 04) pour marquer `x_acked = True` sur la commande.

