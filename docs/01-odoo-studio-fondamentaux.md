# 01 — Odoo Studio : fondamentaux (propre et maintenable)

## Objectif

Créer une personnalisation **Studio** propre : champs + vues + menus, sans casser les upgrades ni ralentir la base.

## Pré-requis

- Mode développeur activé (Paramètres → Activer le mode développeur).
- Droits : administration ou au moins accès à Studio.

## 1) Comprendre la “cible” : modèle, vue, action, menu

Dans Odoo, une page que tu vois dans le navigateur est généralement :

- un **menu** (ir.ui.menu)
- qui ouvre une **action** (souvent ir.actions.act_window)
- qui affiche des **vues** (form, list, kanban…)
- sur un **modèle** (ex: `crm.lead`, `sale.order`, `res.partner`)

Studio te permet surtout de :

- ajouter/modifier des **champs**,
- adapter des **vues**,
- ajouter des **règles** simples (obligatoire, invisible, readonly),
- créer des **menus** et actions.

## 2) Ajouter un champ : bonnes décisions AVANT de cliquer

Quand tu ajoutes un champ dans Studio, choisis consciemment :

- **Type**
  - Texte vs Sélection vs Many2one/Many2many/One2many
  - Date vs Datetime (attention aux fuseaux)
  - Monétaire (prévoir devise)
- **Stocké ou calculé**
  - Calculé non stocké = recalcul à l’affichage (peut coûter cher)
  - Calculé stocké = écrit en base (meilleures perfs en recherche/filtre)
- **Indexation / recherche**
  - Si tu filtres souvent : privilégier un champ stocké et simple (et index si possible via dev)
- **Nommage**
  - Un libellé clair côté utilisateur
  - Évite de multiplier les champs “temporaire”, “test”, etc.

### Règle simple

Si le champ sert à filtrer, grouper, automatiser, faire des stats → **stocke** (quand c’est possible).

## 3) Mettre le champ au bon endroit (UX)

Sur une vue formulaire :

- regroupe par **section métier** (bloc “Facturation”, “Livraison”, etc.)
- évite d’ajouter 15 champs dans le header : mets l’essentiel, le reste dans des onglets
- pour les champs “techniques”, crée un onglet **Technique** visible seulement aux admins

## 4) Rendre un champ obligatoire/invisible/readonly

Studio permet des règles conditionnelles sans code (selon version) :

- **Obligatoire** si (ex : type = “Client”)
- **Invisible** si (ex : pas de livraison)
- **Readonly** si (ex : état = “Confirmé”)

Bonnes pratiques :

- base-toi sur des champs stables (state, type, bools métier)
- évite des conditions “fragiles” sur du texte libre

## 5) Créer un menu et une action (vue liste)

Cas typique : tu crées un modèle (ou tu veux un menu sur un modèle existant).

- Menu : “Mon Suivi”
- Action : ouvre `model` avec une vue liste + formulaire
- Ajoute des **filtres par défaut** (domain) si nécessaire

Règle : garde les domaines simples, et évite les domaines qui obligent à parcourir des millions de lignes.

## 6) Bien gérer les droits (souvent oublié)

Studio crée/modifie des éléments visibles, mais :

- les utilisateurs doivent avoir les **droits d’accès** (ACL) au modèle
- et parfois des **règles d’enregistrement** (record rules) peuvent cacher des données

Si un utilisateur “ne voit pas” :

- vérifie son groupe,
- vérifie les record rules,
- vérifie que le menu est dans un groupe autorisé.

## 7) Check-list “propre” avant de livrer

- Pas de champs “test” laissés en prod
- Les champs clés sont **stockés** si utilisés en recherche/filtre
- Les règles conditionnelles sont compréhensibles (pas 10 conditions imbriquées)
- Les vues restent lisibles (pas de formulaire interminable)
- Les droits utilisateurs sont validés (admin + utilisateur standard)

