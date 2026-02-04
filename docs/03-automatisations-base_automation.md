# 03 — Automatisations Odoo 19 (Studio) : triggers, domaines, fiabilité

## Objectif

Mettre en place une automatisation fiable (déclencheur + conditions + actions) **sans effets de bord**, avec les écrans et concepts d’Odoo 19.

## Où cliquer (menus exacts Odoo 19)

- Ouvre l’app concernée (CRM, Ventes, Projet…)
- Clique **Studio**
- **Studio → Automations → New**

Tip Odoo 19 : tu peux créer une automatisation depuis une colonne kanban (icône ⚙ sur l’étape → **Automations**).

## 1) Triggers (classification Odoo 19)

Odoo 19 regroupe les triggers en 5 catégories :

- **Values Updated** : changements fréquents (tag ajouté, champ défini…)
- **Email Events** : réception/envoi d’emails
- **Timing Conditions** : basé sur date, after creation, after last update (via scheduled action)
- **Custom** : On create / On create and edit / On deletion / On UI change
- **External** : basé sur un événement externe via **webhook** (Studio → Webhooks)

### Trigger “Custom” : règle d’or (évite le multi-trigger)

Si tu choisis **On create and edit** ou **On UI change** :

- tu **dois** renseigner **When updating** (champ(s) qui déclenchent)

Sinon, l’action peut s’exécuter plusieurs fois par record.

## 2) Conditions (domaines) : Before/After (Odoo 19)

Odoo 19 distingue :

- **Before Update Domain** : conditions *avant* le trigger (utile pour détecter un “premier passage”)
  - Note : Odoo 19 précise que le Before Update Domain **n’est pas vérifié à la création**
- **Apply on** : conditions *après* le trigger

Pourquoi c’est “pro” :

- tu peux détecter une transition “Email n’était pas défini” → “Email défini” en combinant Before/After.

## 3) Timing Conditions (cron) : point critique Odoo 19

Pour les triggers “Timing Conditions”, Odoo 19 indique qu’il faut :

- ouvrir la **Scheduled action** (Automation Rules: check and execute)
- cliquer **Run manually** une première fois

Sinon, la règle peut s’appliquer rétroactivement sur l’historique (mauvaise surprise).

## 4) Actions disponibles (Odoo 19)

Odoo 19 propose notamment :

- **Update Record** (Update / Sequence / Compute)
- **Create Record** / **Duplicate Record**
- **Create Activity**
- **Send Email / SMS / WhatsApp**
- **Add/Remove Followers**
- **Execute Code** (Python safe)
- **Send Webhook Notification** (webhook sortant)
- **Multi Actions**

## 5) Pattern “fiabilité” (niveau dev confirmé)

### (A) Idempotence

Une automation doit idéalement être idempotente (si elle rejoue → pas de dégâts) :

- champ bool `x_processed`
- ou logique “upsert” (search + write/create)

### (B) Anti-boucle

Si une action fait un `write()` sur le record :

- tu peux retrigger une autre règle

Contre-mesures :

- When updating strict (champ(s) précis)
- Apply on restrictif
- flag `x_processed`

### (C) Performance

- domaine simple et sélectif
- évite des rules “globales” sur des modèles volumineux si tu peux (préférer timing/batch)

## 6) Exemple : activité quand une opportunité passe en “Proposition”

### Paramétrage conseillé

- Modèle : Opportunité (`crm.lead`)
- Trigger : **Custom → On create and edit**
- When updating : `stage_id` (ou le champ stable utilisé)
- Apply on : `stage_id` = “Proposition”

Action :

- **Create Activity**
  - Type : Appel
  - User type : Dynamic User (based on record) → `user_id`
  - Due Date In : 2 days
  - Title : “Relancer le prospect”

## 7) Check-list avant prod

- When updating renseigné (si nécessaire)
- Apply on restrictif
- Pas de boucle (write → retrigger)
- Test : vrai / faux / edge case

