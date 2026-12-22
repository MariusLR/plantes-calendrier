#!/usr/bin/env python3
"""Génère plantes.ics (abonnement iPhone) et planning.json à partir de plantes.json.

Usage : python3 build_ics.py
Canicule : ajouter {"du": "AAAA-MM-JJ", "au": "AAAA-MM-JJ"} dans "canicules".
Arrosage réel différent du prévu : ajouter "arrose": "AAAA-MM-JJ" à la plante.
"""
import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ICI = Path(__file__).parent
CFG = json.loads((ICI / "plantes.json").read_text(encoding="utf-8"))
PARIS = ZoneInfo("Europe/Paris")
J = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
D = date.fromisoformat


def saison(d):
    if any(D(c["du"]) <= d <= D(c["au"]) for c in CFG["canicules"]):
        return "canicule"
    return "hiver" if d.month in (11, 12, 1, 2) else "ete" if d.month in (6, 7, 8) else "mi_saison"


def passage(d):
    s = saison(d)
    return s == "canicule" or J[d.weekday()] in CFG["jours"][s]


def fiche(p, d):
    e = p.get("ensuite")
    return {**p, **e} if e and d >= D(e["des"]) else p


def planning():
    debut, fin = D(CFG["depart"]), D(CFG["fin"])
    jours = [debut + timedelta(i) for i in range(1, (fin - debut).days + 10)]
    jours = [d for d in jours if passage(d)]
    dernier = {p["id"]: D(p.get("arrose", CFG["depart"])) for p in CFG["plantes"]}
    nb = dict.fromkeys(dernier, 0)
    out = []
    for d, suivant in zip(jours, jours[1:]):
        if d > fin:
            break
        s, liste = saison(d), []
        for p0 in CFG["plantes"]:
            if "jusqu_au" in p0 and d > D(p0["jusqu_au"]):
                continue
            p = fiche(p0, d)
            mini, maxi = p[s]
            e, e2 = (d - dernier[p["id"]]).days, (suivant - dernier[p["id"]]).days
            if e >= mini:
                du = e2 > maxi or e >= (mini + maxi) / 2
            else:  # trop tôt aujourd'hui, trop tard au prochain passage : au plus proche
                du = e2 > maxi and (mini - e <= e2 - maxi if p.get("soif") else mini - e < e2 - maxi)
            if du:
                r = p.get("regle_" + s, p["regle"])
                if "alterne" in p:
                    r = p["alterne"][nb[p["id"]] % 2]
                liste.append({"id": p["id"], "nom": p["nom"], "piece": p["piece"],
                              "pluie": p.get("pluie", False), "regle": r, "ecart": e})
                dernier[p["id"]] = d
                nb[p["id"]] += 1
        if liste:
            out.append({"date": d.isoformat(), "saison": s, "plantes": liste})
    return out


def texte(j):
    t = ["Vérifie le terreau avant d'arroser. Encore humide ? Laisse, et regarde de nouveau au prochain passage."]
    if any(p["pluie"] for p in j["plantes"]):
        t.append("💧 = eau de pluie, déminéralisée ou osmosée uniquement, jamais l'eau du robinet.")
    for piece in CFG["pieces"]:
        ps = [p for p in j["plantes"] if p["piece"] == piece]
        if ps:
            t += ["", piece.upper()] + [f"• {'💧 ' if p['pluie'] else ''}{p['nom']} : {p['regle']}" for p in ps]
    return "\n".join(t)


def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def plier(l):
    out, cur = [], ""
    for c in l:
        if len((cur + c).encode()) > 73:
            out.append(cur)
            cur = " "
        cur += c
    return out + [cur]


def evenement(uid, d, titre, desc, maintenant):
    h, m = map(int, CFG["heure"].split(":"))
    deb = datetime.combine(d, time(h, m), PARIS).astimezone(timezone.utc)
    f = "%Y%m%dT%H%M%SZ"
    return ["BEGIN:VEVENT", f"UID:{uid}@plantes-calendrier", f"DTSTAMP:{maintenant:{f}}", f"LAST-MODIFIED:{maintenant:{f}}",
            f"DTSTART:{deb:{f}}", f"DTEND:{deb + timedelta(minutes=30):{f}}", f"SUMMARY:{esc(titre)}",
            f"DESCRIPTION:{esc(desc)}", "TRANSP:TRANSPARENT", "BEGIN:VALARM", "ACTION:DISPLAY",
            f"DESCRIPTION:{esc(titre)}", "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]


def main():
    now = datetime.now(timezone.utc)
    pl = planning()
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Plantes//Arrosage//FR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Plantes", "X-WR-TIMEZONE:Europe/Paris", "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for j in pl:
        n = len(j["plantes"])
        noms = ", ".join(p["nom"] for p in j["plantes"][:2]) + ("…" if n > 2 else "")
        titre = f"🌿 {'Canicule · ' if j['saison'] == 'canicule' else ''}{n} plante{'s' * (n > 1)} à vérifier · {noms}"
        L += evenement(j["date"], D(j["date"]), titre, texte(j), now)
    for i, r in enumerate(CFG["rappels"]):
        L += evenement(f"rappel-{r['date']}-{i}", D(r["date"]), r["titre"], r["texte"], now)
    L.append("END:VCALENDAR")
    (ICI / "plantes.ics").write_bytes(("\r\n".join(x for l in L for x in plier(l)) + "\r\n").encode())
    (ICI / "planning.json").write_text(json.dumps(pl, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(pl), "passages")


if __name__ == "__main__":
    main()
