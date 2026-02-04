# 05 — Webhooks sortants Odoo 19 Online : notifier un système externe (Studio)

## Objectif

Quand un événement arrive dans Odoo (création, changement d’état, validation…), envoyer un `POST` JSON à un système externe (ERP, CRM, Make/Zapier, API maison…).

## Point clé (Odoo 19)

En Odoo 19, **tu n’as pas besoin de `requests`** : utilise l’action Studio :

- **Automations → Add an action → Send Webhook Notification**

Référence : doc Odoo 19 “Automation rules” → action **Send Webhook Notification**.

## 1) Où cliquer (menus exacts Odoo 19)

- Ouvre l’app + le modèle cible (ex : **Ventes** → Devis/Commandes)
- Clique **Studio**
- **Automations → New**
- Configure Trigger + Conditions
- Onglet **Actions To Do** → **Add an action** → **Send Webhook Notification**

Astuce : tu peux aussi créer l’automatisation depuis une colonne kanban (icône ⚙ sur l’étape → **Automations**).

## 2) Ce que l’action “Send Webhook Notification” envoie

L’action envoie une requête `POST` avec :

- une URL (champ **URL**)
- les valeurs des **Fields** sélectionnés
- un **Sample Payload** pour prévisualiser le JSON

Important : ce mécanisme est “simple” (parfait pour 80% des cas). Si tu as besoin de headers custom / signatures avancées / retries complexes, ça bascule vers une approche plus “intégration” (Make / middleware / module sur Odoo.sh).

## 3) Design de payload (niveau dev confirmé)

Même si Odoo génère le JSON depuis les **Fields**, vise une structure exploitable côté récepteur :

- inclure au minimum : `id`, `display_name`, `write_date`, `company_id` (si multi-company), `state` (si pertinent)
- éviter d’envoyer des gros blobs (chatter, lignes complètes) si inutile
- prévoir une **idempotency key** côté récepteur :
  - ex : `model:id:write_date` (ou `model:id:state` si événement métier)

## 4) Sécurité (réaliste sur Online)

L’action ne documente pas l’ajout de headers : donc la pratique la plus simple est :

- URL HTTPS avec **secret dans l’URL**
  - ex: `https://api.exemple.com/odoo/hooks/<secret>`
  - ou `https://api.exemple.com/odoo/hooks?token=<secret>`
- côté récepteur : rate limit + validation stricte du JSON

Si tu veux une vraie signature (HMAC header) : fais-le dans ton middleware/récepteur (ou Odoo.sh).

## 5) Fiabilité (retries)

Selon le cas, tu as 3 options :

- **Option A (simple)** : le récepteur répond `2xx` et gère ses propres retries (file/queue)
- **Option B (Odoo)** : ajouter des champs Studio `x_webhook_state/x_last_error/x_attempts` + un cron de relance (voir `examples/server_action_webhook_retry_pattern.md`)
- **Option C (pro)** : middleware (queue) entre Odoo et le système final

## 6) Exemple concret : “Commande confirmée” → notifier l’ERP externe

### Automatisation

- Modèle : `sale.order`
- Trigger :
  - soit “Values Updated” sur `state`
  - soit “Custom → On create and edit” avec “When updating = state”
- Apply on : `state = sale` (ou le state correspondant à “Confirmé” dans ta base)

### Action : Send Webhook Notification

- URL : endpoint externe (avec secret)
- Fields : `name`, `state`, `amount_total`, `currency_id`, `partner_id`, `write_date`

### Côté récepteur (contrat minimal)

- Répond `200 OK` rapidement
- Stocke l’événement + idempotency key
- Traite en async (queue) si besoin
