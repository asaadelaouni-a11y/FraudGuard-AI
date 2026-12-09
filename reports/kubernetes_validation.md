# Validation Kubernetes - FraudGuard-AI

- Cluster local : kind / fraudguard
- Kubernetes : v1.37.0
- Nombre de noeuds : 1
- Deployment FastAPI : 2 replicas
- Connexions MLflow, PostgreSQL et Redis : OK
- Load Balancing : 100 requetes, 0 erreur
- Pod 1 : 47 requetes
- Pod 2 : 53 requetes
- Self-healing : remplacement automatique valide
- Rolling Update : 586 requetes, 0 erreur
- Version 2.1 defectueuse : CrashLoopBackOff
- Test pendant la panne : 586 requetes, 0 erreur
- Rollback vers 2.0 : reussi
- Le test de trafic pendant la panne a pris fin avant le rollback
- Modele ML actif : Logistic Regression v1
- Architecture hybride : Kubernetes et Docker Compose
- Limite : cluster local mono-noeud
