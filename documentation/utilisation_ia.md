# Livrable 6 – Note sur l'utilisation de l'IA

**Outil utilisé :** Claude (Anthropic), assistant d'analyse, de conception et de développement.

## Prompts représentatifs
1. **Analyse** : « Voici le sujet du contrôle continu (gestion de pharmacie). Identifie les acteurs, les besoins fonctionnels et non fonctionnels, puis propose une architecture adaptée à 4 heures de travail et justifie-la. »
2. **Maquettes** : « Propose les 8 écrans (connexion, tableau de bord, médicaments, stocks, vente, clients, rapports, utilisateurs) avec un menu qui dépend du rôle, sous forme de wireframes. »
3. **Développement** : « Écris une API Flask + SQLite avec une vente atomique : refuser toute quantité supérieure au stock, refuser les médicaments périmés, calculer la monnaie, déduire le stock et tracer un mouvement de sortie. »

## Contribution de l'IA
- **Interfaces** : structure des écrans, navigation par rôle, wireframes, thème visuel, textes d'interface.
- **Développement / débogage** : squelette de l'API REST, schéma SQL, interface web, tests automatisés.

## Vérification du code généré
Le code a été testé avant intégration : 9 tests automatisés (`python -m unittest discover tests -v`) et tests manuels (`tests/TESTS_MANUELS.md`). Chaque route, la transaction de vente et les contraintes SQL doivent pouvoir être expliquées à l'oral.

## Problème / erreur de l'IA et correction — À COMPLÉTER avec votre cas réel
> Décrivez ici une erreur que vous avez réellement constatée en testant (bug d'affichage, validation manquante, etc.) et comment vous l'avez corrigée. Exemple de forme attendue : « L'IA lisait le stock puis l'écrivait en deux étapes (risque de stock négatif en cas de ventes simultanées). Correction : `UPDATE ... WHERE stock >= ?` avec contrôle de `rowcount` dans la transaction. »
