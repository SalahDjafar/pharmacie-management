# Livrable 1 – Fiche d'analyse et architecture

## 1. Problème
La pharmacie gère à la main médicaments, stocks, ventes et clients : erreurs de saisie, ruptures, ventes incohérentes, rapports peu fiables, produits périmés vendus par erreur.

## 2. Acteurs et rôles
| Acteur | Responsabilités principales |
|---|---|
| Caissière | Rechercher un médicament, constituer une vente, total et monnaie, reçu, historique des ventes |
| Pharmacien | Ajouter/modifier les médicaments (principe actif, dosage, forme), surveiller les péremptions, consulter stocks, ventes et rapports |
| Magasinier | Entrées/sorties de stock, fournisseurs, historique des mouvements, alertes de seuil |
| Gestionnaire des clients | Créer/modifier/rechercher les clients, historique d'achats, statistiques |
| Gérant | Tableau de bord, comptes et rôles, rapports (accès à tout) |

## 3. Besoins fonctionnels
BF1 authentification et rôles · BF2 CRUD médicaments + recherche · BF3 entrées/sorties de stock + historique · BF4 vente avec total et monnaie · BF5 déduction automatique du stock · BF6 blocage si quantité > stock (ou médicament périmé) · BF7 gestion des clients et historique · BF8 tableau de bord et rapports · BF9 gestion des utilisateurs.

## 4. Besoins non fonctionnels
- **Sécurité** : mots de passe hachés (Werkzeug), session signée, rôles contrôlés côté serveur sur chaque route, requêtes SQL paramétrées, échappement HTML côté client.
- **Fiabilité** : vente en transaction atomique, contraintes SQL (`stock >= 0`, `quantity > 0`).
- **Ergonomie** : menu par rôle, messages d'erreur explicites, saisie rapide à la caisse.
- **Performance** : SQLite suffisante pour une pharmacie.
- **Maintenabilité** : trois couches, API REST, tests automatisés, documentation.

## 5. Fonctionnalités retenues (MVP)
Connexion + 5 rôles, médicaments (ajout, modification, recherche, filtres), stocks (entrées/sorties, historique, fournisseurs), vente (panier, total, monnaie, reçu, historique), clients (CRUD, historique, stats), tableau de bord, rapports, utilisateurs.

## 6. Architecture : client-serveur en trois couches (monolithe)
**Justification** : 4 h, un développeur, périmètre modéré → un monolithe est le plus rapide à livrer, tester et maintenir. Microservices et SOA ajouteraient réseau, déploiement et cohérence distribuée sans bénéfice à cette échelle. La séparation présentation / API et règles métier / données permet d'évoluer (PostgreSQL, application mobile sur la même API).

```
 ┌──────────────────────┐   HTTP/JSON (REST)   ┌────────────────────────────┐   SQL    ┌──────────────┐
 │ FRONTEND             │ ───────────────────► │ BACKEND (Flask)            │ ───────► │ BASE SQLite  │
 │ HTML + CSS + JS      │ ◄─────────────────── │ routes, rôles, règles de   │ ◄─────── │ users, meds, │
 │ (SPA, menu par rôle) │                      │ gestion (vente atomique)   │          │ sales, stock │
 └──────────────────────┘                      └────────────────────────────┘          └──────────────┘
```

## 7. Modèle de données
`users` · `medicines` (code, nom, principe actif, dosage, forme, prix, stock, seuil, péremption) · `suppliers` · `stock_movements` (IN/OUT) · `customers` · `sales` · `sale_items`. Voir `database/schema.sql`.

## 8. Règle de gestion essentielle
Une vente est validée dans **une transaction** : contrôle de chaque ligne (existence, non périmé, quantité ≤ stock) → insertion de la vente et des lignes → `UPDATE stock = stock - q WHERE stock >= q` → mouvement de sortie. Si une ligne échoue, rien n'est enregistré.
