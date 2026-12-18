# Tests manuels

Lancer `python backend/app.py` puis ouvrir http://127.0.0.1:5000.

| # | Test | Compte | Étapes | Résultat attendu | OK |
|---|---|---|---|---|---|
| 1 | Ajout + recherche | pharmacien | Médicaments > Ajouter (code T001, prix 900, stock 15), rechercher « T001 » | Médicament affiché, stock 15 | ☐ |
| 2 | Entrée de stock | magasinier | Stocks > entrée de 30 sur MED001 | Stock + 30, ligne dans l'historique | ☐ |
| 3 | Vente + stock | caissière | Vente > 4 × MED001, reçu 5000 > Valider | Total 2 000, monnaie 3 000, reçu, stock − 4 | ☐ |
| 4 | Quantité > stock | caissière | MED003 (stock 8), tenter 9 | Quantité plafonnée ou vente refusée, stock inchangé | ☐ |
| 5 | Médicament périmé | caissière | Chercher MED009 | Badge « Périmé », ajout impossible | ☐ |
| 6 | Indicateurs | gérant | Tableau de bord, Rapports | Ventes du jour, top, alertes | ☐ |
| 7 | Droits par rôle | caissière | Ouvrir Utilisateurs | Menu absent, API 403 | ☐ |
