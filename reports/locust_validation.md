# Benchmark de performance - FraudGuard-AI

## Configuration
- Locust 2.48.0
- Modele Logistic Regression v1
- PostgreSQL et Redis isoles
- API benchmark : port 8002
- Duree des scenarios principaux : 60 secondes
- Taux de fraude simule : 0.1727 %

## Resultats initiaux - 1 worker

| Users | Requests | Avg ms | P95 ms | P99 ms | Max ms | Errors |
|---|---|---|---|---|---|---|
| 1 | 15 | 30 | 280 | 280 | 281 | 0 |
| 5 | 296 | 32 | 55 | 71 | 80 | 0 |
| 10 | 595 | 68 | 150 | 300 | 341 | 0 |
| 25 | 1450 | 171 | 370 | 1200 | 1321 | 0 |
| 50 | 2775 | 275 | 410 | 460 | 503 | 0 |

## Resultats optimises - 2 workers

| Users | Requests | Avg ms | P95 ms | P99 ms | Max ms | Errors |
|---|---|---|---|---|---|---|
| 10 | 595 | 45 | 88 | 210 | 459 | 0 |
| 25 | 1450 | 84 | 150 | 310 | 335 | 0 |
| 50 | 2775 | 143.4 | 270 | 360 | 444.17 | 0 |

## Conclusion
- Total : 9951 requetes sans erreur.
- Debit maximal mesure : 46.86 requetes/seconde.
- Debit moyen attendu : 1.62 requete/seconde.
- Objectif strict de 100 ms valide avec 5 utilisateurs.
- Amelioration moyenne maximale observee : 50.9 %.
- Le P99 reste superieur a 100 ms sous forte charge.
- Le dernier test presente un retard de fermeture de Locust.
- Les tests utilisent des workers Uvicorn, pas les pods Kubernetes.
- Aucune modification du modele ML actif.
