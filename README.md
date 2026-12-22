# plantes-calendrier

Calendrier d'arrosage, auquel l'iPhone est abonné.

- `plantes.ics` : le calendrier (abonnement : `webcal://raw.githubusercontent.com/MariusLR/plantes-calendrier/main/plantes.ics`)
- `plantes.json` : les plantes, leurs intervalles par saison et les réglages (jours, heure, canicules, rappels)
- `planning.json` : les passages calculés, date par date
- `build_ics.py` : génère `plantes.ics` et `planning.json` à partir de `plantes.json` (`python3 build_ics.py`)

Les plantes sont dans le titre des événements, regroupées par type d'eau (5 au maximum par événement). Toutes les alertes sonnent à l'heure de passage.

Passages en semaine uniquement (réglage `jours`), sauf en canicule où ils sont quotidiens.

Intervalles en jours, `[minimum, maximum]`. Hiver : novembre à février. Été : juin à août. Mi-saison : le reste.

- **Canicule** : ajouter `{"du": "AAAA-MM-JJ", "au": "AAAA-MM-JJ"}` dans `canicules`, puis relancer le script.
- **Plante arrosée à une autre date que prévu** : ajouter `"arrose": "AAAA-MM-JJ"` à sa fiche.
- **Emplacement** (`piece`) : dernier emplacement connu, à titre indicatif. Il n'est pas utilisé pour le calcul des dates.
