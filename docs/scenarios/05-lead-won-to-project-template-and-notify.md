# Scénario 05 — CRM : opportunité gagnée → dupliquer un projet template + notifier externe (Odoo 19 Online)

## Résultat attendu

Quand une opportunité passe à “Gagnée” :

1) Odoo duplique un **projet template** (avec tâches préconfigurées) et le lie à l’opportunité.
2) Odoo notifie un système externe via webhook sortant (optionnel).

## Pré-requis

- Apps **CRM** + **Projet**
- Un projet “template” existant (ex: `PROJET - TEMPLATE DELIVERY`)
- Studio (pour champs + automatisations)

## Partie A — Modèle de lien (champ Studio)

Pour lier CRM ↔ Projet proprement :

1) Sur **Projet** (`project.project`) ajoute un Many2one :
   - `x_related_lead_id` → Opportunité (`crm.lead`)
2) Sur **Opportunité** (`crm.lead`) ajoute un One2many :
   - `x_related_project_ids` → Projets (inverse `x_related_lead_id`)

## Partie B — Automatisation “Gagnée” → dupliquer le projet

### 1) Créer l’automatisation

- Ouvre **CRM** → Opportunités
- Ouvre **Studio** → **Automations** → **New**

### 2) Trigger (robuste)

- Trigger : **Values Updated** (ou Custom “On create and edit”)
- Condition : étape = “Gagnée” (selon ta config)
- Important : cible une condition stable (ex: `probability = 100` ou `stage_id` “Won”)

### 3) Action : Duplicate Record

Actions To Do → Add an action → **Duplicate Record**

- Record to Create : `project.project`
- Duplicate from : ton projet template
- Link Field : `x_related_project_ids` (le one2many côté lead)

### 4) (Optionnel) Action : Update Record

Pour mettre un champ sur l’opportunité :

- `x_project_created` = True

## Partie C — Notification externe (optionnel)

Ajoute une seconde action :

- **Send Webhook Notification**
- URL : endpoint externe
- Fields : `name`, `stage_id`, `expected_revenue`, `partner_id`, `x_project_created`

## Pièges fréquents

- duplication multiple si l’opportunité repasse plusieurs fois en “Gagnée”
  - solution : bool `x_project_created` + condition “Before Update Domain / Apply on”
- projet template “trop lourd” (beaucoup de tâches) → impacts perf

## Check-list “dev confirmé”

- idempotence (pas de doublons)
- champs de lien corrects (many2one/one2many)
- droits : qui voit le projet lié ?
- notification externe : idempotency key côté récepteur

