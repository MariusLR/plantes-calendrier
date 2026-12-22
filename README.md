# plantes-calendrier

Calendrier d'arrosage, auquel l'iPhone est abonné. Il se recalcule chaque nuit selon la météo.

- `plantes.ics` : le calendrier (abonnement : `webcal://raw.githubusercontent.com/MariusLR/plantes-calendrier/main/plantes.ics`)
- `plantes.json` : les plantes, leurs intervalles par saison `[minimum, maximum]` en jours, et tous les réglages
- `meteo.py` : récupère la météo (Open-Meteo) dans `meteo.json`
- `build_ics.py` : calcule les passages (`planning.json`) et génère `plantes.ics`
- `.github/workflows/meteo.yml` : lance les deux chaque nuit ; bouton « Run workflow » dans l'onglet Actions pour le faire tout de suite

## Règles

- **Saisons** : hiver de novembre à février, été de juin à août, mi-saison le reste.
- **Température dedans** : sous 20 °C dehors, celle du radiateur (19 °C) ; au-dessus, celle de dehors en journée. Chaque écart de 10 °C avec la normale double ou divise par deux la vitesse de séchage.
- **Canicule** : au moins 2 jours de suite à 32 °C ou plus. Passages quotidiens, week-end compris, jusqu'au lendemain.
- **Pluie** : prise en compte seulement pour les plantes marquées `pluie_compte` (5 mm = arrosée).
- **Passages en semaine uniquement**, sauf en canicule. Ceux d'aujourd'hui et de demain ne bougent plus.
- **Emplacement** (`piece`) : dernier emplacement connu, à titre indicatif.

Plante arrosée à une autre date que prévu : ajouter `"arrose": "AAAA-MM-JJ"` à sa fiche, puis `python3 build_ics.py --tout`.
