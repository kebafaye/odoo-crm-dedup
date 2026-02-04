# 02 — Studio : vues (form/list/kanban) & UX

## Objectif

Améliorer l’ergonomie sans “casser” les vues ni rendre l’app difficile à maintenir.

## 1) Les vues principales et quand les utiliser

- **Liste (tree/list)** : productivité (tri, filtres, éditions rapides)
- **Formulaire (form)** : saisie/validation d’un enregistrement
- **Kanban** : pipeline/états (CRM, projets, tickets)
- **Recherche (search)** : filtres, group by, favoris

## 2) Règles d’or UX dans Odoo

- **Moins d’infos, mieux placées** : mets l’essentiel en haut
- **Sections** : 5–8 champs max par section visuelle
- **Onglets** : “Détails”, “Facturation”, “Livraison”, “Technique”
- **Libellés** : orientés métier (“Date de relance”) plutôt que technique (“x_next_date”)

## 3) Vues liste : ce qui fait gagner du temps

### Colonnes utiles

- Ajoute les champs clés (state, responsable, échéance…)
- Évite 25 colonnes : ça ralentit et ça devient illisible

### Édition en ligne

Pratique pour des champs simples (sélection, booléen)  
À éviter pour des champs avec logique complexe (calculs, dépendances).

### Tri et group by

Si tu fais souvent “Group by Responsable” :

- assure-toi que le champ est stocké
- évite les champs calculés non stockés

## 4) Vues recherche : les “Favoris” bien pensés

Crée des filtres “métier” :

- “À relancer cette semaine”
- “En retard”
- “À valider”

Bonnes pratiques :

- les filtres doivent avoir des noms compréhensibles
- limite les domaines très complexes (difficiles à relire)

## 5) Règles conditionnelles (visible/readonly/required)

### Exemple : champ “Date de livraison” visible seulement si “Livraison requise”

- Champ `x_delivery_required` (bool)
- Champ `x_delivery_date` (date)
- Règle : `x_delivery_date` invisible si `x_delivery_required = False`

Conseil : préfère des booléens “drapeaux” plutôt que de baser la condition sur un texte.

## 6) Pièges fréquents

- **Dupliquer la même info** : 3 champs “Téléphone” dans 3 onglets
- **Formulaire trop long** : l’utilisateur ne sait plus où saisir
- **Conditions illisibles** : maintenance pénible après 3 mois
- **Champs calculés non stockés** utilisés partout : lenteur (listes, group by)

## 7) Routine d’amélioration continue

- Observe 2–3 utilisateurs en action (5 min chacun)
- Note les clics inutiles, les champs jamais remplis
- Simplifie : supprime ou déplace, au lieu d’ajouter toujours plus

