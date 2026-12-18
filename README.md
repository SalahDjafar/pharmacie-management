# PharmaGest – Application de gestion de pharmacie

Prototype web de gestion d'une pharmacie (médicaments, stocks, ventes, clients, rapports, utilisateurs).
Contrôle continu – UE Conception des applications IA – PIGIER MAROUA.

**Auteur :** SALAH ADDIN DJAFAR – Licence 3, parcours Intelligence Artificielle et Intelligence Économique

## Problématique et objectifs
Les opérations manuelles d'une pharmacie provoquent erreurs de saisie, ruptures, ventes incohérentes et rapports peu fiables.
Objectif : un MVP sécurisé, simple et évolutif qui centralise le travail quotidien et garantit la cohérence du stock.

## Fonctionnalités réalisées
- Authentification, 5 rôles (caissière, pharmacien, magasinier, gestionnaire clients, gérant), menu et API protégés par rôle
- Médicaments : ajout, modification, recherche (nom, code, principe actif), filtre par état, dosage, forme
- Stocks : entrées/sorties, fournisseurs, historique des mouvements, alertes de seuil
- Vente : panier, total automatique, monnaie à rendre, reçu imprimable, historique
- **Règle essentielle** : vente atomique, déduction automatique du stock, refus si quantité > stock ou médicament périmé
- Clients : création, modification, recherche, historique d'achats, statistiques
- Tableau de bord, rapports (ventes par jour, top médicaments, valeur du stock, alertes), gestion des comptes

## Technologies et architecture
Client-serveur en trois couches (détails : `documentation/analyse.md`).

```
Frontend (HTML/CSS/JS) --HTTP JSON--> Backend Flask (routes, rôles, règles métier) --SQL--> SQLite
```

## Installation et exécution
```bash
git clone <url-du-depot> && cd pharmacie-management
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r backend/requirements.txt
python backend/app.py                                  # http://127.0.0.1:5000
```
La base `database/pharmacie.db` est créée avec des données d'exemple au premier lancement.

| Compte | Mot de passe | Rôle |
|---|---|---|
| caissiere | caisse123 | Caissière |
| pharmacien | pharma123 | Pharmacien |
| magasinier | stock123 | Magasinier |
| clients | clients123 | Gestionnaire clients |
| gerant | gerant123 | Gérant (accès complet) |

Comptes de démonstration : à changer, et définir `SECRET_KEY`, avant tout usage réel.

## Tests
```bash
python -m unittest discover tests -v      # 9 tests automatisés
```
Tests manuels : `tests/TESTS_MANUELS.md`.

## Structure et livrables
```
frontend/  backend/  database/  documentation/  maquettes/  tests/  README.md  .gitignore
```
Analyse et architecture : `documentation/analyse.md` · Maquettes : `maquettes/maquettes.html` · Note IA : `documentation/utilisation_ia.md`

## Utilisation de l'IA
Outil : Claude (Anthropic). Prompts, contributions et vérifications : `documentation/utilisation_ia.md`.

## Personnaliser l'apparence
Interface verte et blanche. Pour afficher une vraie photo (pharmacie, médicaments) sur la page de connexion et le bandeau du tableau de bord, déposez une image HD nommée `frontend/img/photo-pharmacie.jpg` (par exemple depuis Unsplash ou Pexels, en respectant la licence). Sans photo, l'illustration vectorielle `img/hero.svg` est utilisée.
