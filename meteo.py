#!/usr/bin/env python3
"""Récupère la météo (Open-Meteo, gratuit, sans clé) et met à jour meteo.json : {date: [moyenne, maximum, pluie en mm]}."""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

ICI = Path(__file__).parent
M = json.loads((ICI / "plantes.json").read_text(encoding="utf-8"))["meteo"]
CHAMPS = ["temperature_2m_mean", "temperature_2m_max", "precipitation_sum"]


def main():
    url = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
        "latitude": M["latitude"], "longitude": M["longitude"], "daily": ",".join(CHAMPS),
        "timezone": "Europe/Paris", "past_days": 7, "forecast_days": 10})
    for essai in range(4):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                j = json.load(r)["daily"]
            break
        except Exception as e:
            print("essai", essai + 1, e)
            if essai == 3:
                raise SystemExit("Météo indisponible : le calendrier reste tel quel.")
            time.sleep(20 * (essai + 1))
    f = ICI / "meteo.json"
    jours = json.loads(f.read_text()) if f.exists() else {}
    neufs = {d: list(v) for d, *v in zip(j["time"], *(j[c] for c in CHAMPS)) if None not in v}
    if len(neufs) < 10 or any(not -30 < v[1] < 55 for v in neufs.values()):
        raise SystemExit("Météo incohérente : le calendrier reste tel quel.")
    # On oublie les anciennes prévisions, on garde 60 jours de passé.
    jours = {d: v for d, v in jours.items() if d < min(neufs)} | neufs
    jours = dict(sorted(jours.items())[-70:])
    f.write_text("{\n" + ",\n".join(f'"{d}": {json.dumps(v)}' for d, v in jours.items()) + "\n}\n")
    print(len(neufs), "jours reçus, de", min(neufs), "à", max(neufs))


if __name__ == "__main__":
    main()
