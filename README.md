# Assistant de nettoyage de données

[**Tester la démo en ligne**](https://assistant-nettoyage-donnees-rvkcz6hfujhmmfp6pxobsy.streamlit.app/)

Application Python qui détecte et corrige les erreurs d'un fichier CSV ou Excel, et garde la trace de chaque modification.

## Fonctionnalités
- Valeurs manquantes : médiane ou mode, avec confirmation au-delà de 30 %
- Suppression des doublons exacts et signalement des conflits de clé
- Normalisation des dates, nombres, e-mails et booléens
- Harmonisation de la casse, et correction orthographique avec Claude (facultative)
- Valeurs aberrantes : bornes métier et écart interquartile
- Rapport, journal des modifications et export CSV ou Excel

## Installation
    pip install -r requirements.txt

## Utilisation
Interface web :

    python -m streamlit run app.py

Ligne de commande :

    python assistant_nettoyage.py donnees.csv --sans-ia

## Confidentialité
Avec l'option IA, les valeurs distinctes des colonnes catégorielles sont envoyées à l'API Anthropic.

## Limites
Les quasi-doublons, la conversion d'unités et la normalisation des téléphones ne sont pas traités.

## Technologies
Python, pandas, Streamlit, API Claude

## Aperçu
![Interface](capture.png)
