#!/usr/bin/env python3
"""Génère plantes.ics (abonnement iPhone) et planning.json à partir de plantes.json et meteo.json.

Usage : python3 build_ics.py [--tout]
Les passages jusqu'à demain ne bougent plus, pour laisser à l'iPhone le temps de se mettre à jour (--tout les recalcule).

Principe : chaque jour compte pour plus ou moins d'un jour de séchage selon la température.
- Dedans : sous 20 °C dehors, il fait la température du radiateur ; au-dessus, celle de dehors en journée.
- 10 °C de plus que la normale de la saison = la terre sèche deux fois plus vite.
- Au-delà des prévisions, on suppose un temps normal pour la saison.
Plante arrosée à une autre date que prévu : ajouter "arrose": "AAAA-MM-JJ" à sa fiche.
"""
import json
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ICI = Path(__file__).parent
CFG = json.loads((ICI / "plantes.json").read_text(encoding="utf-8"))
M = CFG["meteo"]
PARIS = ZoneInfo("Europe/Paris")
J = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]
D = date.fromisoformat
UN = timedelta(1)


def lire(nom, defaut):
    f = ICI / nom
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else defaut


METEO = lire("meteo.json", {})


def jours_canicule():
    """Au moins canicule_jours de suite à canicule_max ou plus, et le lendemain, le temps que l'appartement refroidisse."""
    out, suite = set(), []
    for d in sorted(map(D, METEO)) + [date.max]:
        if d != date.max and METEO[d.isoformat()][1] >= M["canicule_max"] and (not suite or d - suite[-1] == UN):
            suite.append(d)
            continue
        if len(suite) >= M["canicule_jours"]:
            out |= set(suite) | {suite[-1] + UN}
        suite = [d] if d != date.max and METEO[d.isoformat()][1] >= M["canicule_max"] else []
    return out


CANICULE = jours_canicule()


def saison(d, avec_canicule=True):
    if avec_canicule and (d in CANICULE or any(D(c["du"]) <= d <= D(c["au"]) for c in CFG["canicules"])):
        return "canicule"
    return "hiver" if d.month in (11, 12, 1, 2) else "ete" if d.month in (6, 7, 8) else "mi_saison"


def passage(d):
    s = saison(d)
    return s == "canicule" or J[d.weekday()] in CFG["jours"][s]


def fiche(p, d):
    e = p.get("ensuite")
    return {**p, **e} if e and d >= D(e["des"]) else p


def sechage(p, d):
    """Combien de jours de séchage normal représente la journée d pour cette plante."""
    m, s = METEO.get(d.isoformat()), saison(d)
    if not m or s == "canicule":  # pas de prévision, ou rythme de canicule déjà adapté
        return 1
    moyenne, maxi, _ = m
    dehors = p.get("dehors", False)
    t = (moyenne + maxi) / 2
    if not dehors:
        t = M["radiateur"] if maxi < M["seuil_radiateur"] else max(M["radiateur"], t)
    return min(2.5, max(0.5, 2 ** ((t - M["reference"][s]["dehors" if dehors else "dedans"]) / 10)))


def ecoule(p, dernier, d):
    """Jours de séchage cumulés depuis le dernier arrosage."""
    u, x = 0, dernier
    while x < d:
        x += UN
        pluie = METEO.get(x.isoformat(), [0, 0, 0])[2] if p.get("pluie_compte") else 0
        u = 0 if pluie >= 5 else u if pluie >= 2 else u + sechage(p, x)
    return round(u, 2)


def planning(aujourdhui, fige):
    """fige : passages déjà annoncés, qu'on ne touche plus."""
    dernier = {p["id"]: D(CFG["depart"]) for p in CFG["plantes"]}
    nb = dict.fromkeys(dernier, 0)
    for j in fige:
        for p in j["plantes"]:
            if p["id"] in dernier:
                dernier[p["id"]] = D(j["date"])
                nb[p["id"]] += 1
    for p in CFG["plantes"]:
        if "arrose" in p:
            dernier[p["id"]] = max(dernier[p["id"]], D(p["arrose"]))
    debut = max([aujourdhui] + [D(j["date"]) + UN for j in fige])
    jours = [debut + timedelta(i) for i in range(CFG["horizon_jours"] + 10)]
    jours = [d for d in jours if passage(d) and d > D(CFG["depart"])]
    out = list(fige)
    for d, suivant in zip(jours, jours[1:]):
        if d > aujourdhui + timedelta(CFG["horizon_jours"]):
            break
        s, liste = saison(d), []
        for p0 in CFG["plantes"]:
            if "jusqu_au" in p0 and d > D(p0["jusqu_au"]):
                continue
            p = fiche(p0, d)
            mini, maxi = p[s]
            e, e2 = ecoule(p, dernier[p["id"]], d), ecoule(p, dernier[p["id"]], suivant)
            if e >= mini:
                du = e2 > maxi or e >= (mini + maxi) / 2
            else:  # trop tôt aujourd'hui, trop tard au prochain passage : au plus proche
                du = e2 > maxi and (mini - e <= e2 - maxi if p.get("soif") else mini - e < e2 - maxi)
            if du:
                r = p.get("regle_" + s, p["regle"])
                if "alterne" in p:
                    r = p["alterne"][nb[p["id"]] % 2]
                liste.append({"id": p["id"], "nom": p["nom"], "court": p["court"], "besoin": p["besoin"],
                              "pluie": p.get("pluie", False), "regle": r, "ecart": (d - dernier[p["id"]]).days})
                dernier[p["id"]] = d
                nb[p["id"]] += 1
        if liste:
            out.append({"date": d.isoformat(), "saison": s, "plantes": liste})
    return out


def lien(ancre):
    return f"{CFG['page']}#{ancre}"


def groupes(ps):
    """Regroupe par type d'eau, noms des plantes en premier, en paquets assez courts pour tenir dans un titre.
    Dans chaque groupe, les plantes au même besoin se suivent."""
    ordre = list(CFG["besoins"])
    for pluie in (False, True):
        g = sorted((p for p in ps if p["pluie"] == pluie), key=lambda p: ordre.index(p["besoin"]))
        n = -(-len(g) // CFG["par_evenement"])
        for i in range(n):
            paquet = g[i * len(g) // n:(i + 1) * len(g) // n]
            yield f"{'pluie' if pluie else 'normal'}-{i}", ", ".join(p["court"] for p in paquet), paquet


def texte(ps, canicule=False):
    t = ["Canicule : passage tous les jours jusqu'à ce qu'il fasse moins chaud."] if canicule else []
    t += ["Vérifie la terre avant d'arroser. Encore humide ? Laisse, et regarde de nouveau au prochain passage."]
    for p in ps:
        t += ["", p["nom"], p["regle"][0].upper() + p["regle"][1:], lien("plante-" + p["id"])]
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


def evenement(uid, d, rang, titre, desc, url, maintenant):
    """rang : créneau de 30 min après l'heure de passage. Toutes les alertes sonnent à l'heure de passage."""
    h, m = map(int, CFG["heure"].split(":"))
    deb = datetime.combine(d, time(h, m), PARIS).astimezone(timezone.utc) + timedelta(minutes=30 * rang)
    f = "%Y%m%dT%H%M%SZ"
    return ["BEGIN:VEVENT", f"UID:{uid}@plantes-calendrier", f"DTSTAMP:{maintenant:{f}}", f"LAST-MODIFIED:{maintenant:{f}}",
            f"DTSTART:{deb:{f}}", f"DTEND:{deb + timedelta(minutes=30):{f}}", f"SUMMARY:{esc(titre)}",
            f"DESCRIPTION:{esc(desc)}", f"URL;VALUE=URI:{url}", "TRANSP:TRANSPARENT", "BEGIN:VALARM", "ACTION:DISPLAY",
            f"DESCRIPTION:{esc(titre)}", f"TRIGGER:-PT{30 * rang}M" if rang else "TRIGGER:PT0M", "END:VALARM", "END:VEVENT"]


def sans_dates(b):
    return [l for l in b.split(b"\r\n") if not l.startswith((b"DTSTAMP", b"LAST-MODIFIED"))]


def main():
    now = datetime.now(timezone.utc)
    aujourdhui = now.astimezone(PARIS).date()
    limite = aujourdhui if "--tout" in sys.argv else aujourdhui + 2 * UN
    pl = planning(aujourdhui, [j for j in lire("planning.json", []) if D(j["date"]) < limite])
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Plantes//Arrosage//FR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Plantes", "X-WR-TIMEZONE:Europe/Paris", "REFRESH-INTERVAL;VALUE=DURATION:PT1H", "X-PUBLISHED-TTL:PT1H"]
    for j in pl:
        if D(j["date"]) < aujourdhui - timedelta(60):
            continue
        chaud = j["saison"] == "canicule"
        # Le lien porte la liste du jour : la page affiche ainsi toujours la même chose que l'agenda.
        jour = lien("-".join(["passage", j["date"]] + ["c"] * chaud + [p["id"] for p in j["plantes"]]))
        for rang, (cle, titre, ps) in enumerate(groupes(j["plantes"])):
            L += evenement(f"{j['date']}-{cle}", D(j["date"]), rang, titre, texte(ps, chaud), jour, now)
    for r in CFG["rappels"]:
        u = lien("plante-" + r["plante"])
        L += evenement("rappel-" + r["date"], D(r["date"]), 0, r["titre"], r["texte"] + "\n" + u, u, now)
    L.append("END:VCALENDAR")
    ics, f = ("\r\n".join(x for l in L for x in plier(l)) + "\r\n").encode(), ICI / "plantes.ics"
    change = not f.exists() or sans_dates(f.read_bytes()) != sans_dates(ics)
    if change:
        f.write_bytes(ics)
    (ICI / "planning.json").write_text(json.dumps(pl, ensure_ascii=False, indent=0), encoding="utf-8")
    print(len(pl), "passages,", "calendrier modifié" if change else "rien de neuf")


if __name__ == "__main__":
    main()
