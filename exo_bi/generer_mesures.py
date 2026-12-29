# generer_mesures.py - jeu simulé UrbanHub
import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

random.seed(42)  # résultats reproductibles

CITY = "paris"
JOURS = 7
PAS_MIN = 15
DEBUT = datetime(2026, 11, 2, 0, 0, tzinfo=timezone.utc)
SORTIE = Path("data")

# trafic = niveau de base en véhicules/h par section
ZONES = {
    "nord": {
        "lat": 48.89,
        "lon": 2.35,
        "trafic": 900,
        "sections": [("N1", "rue de Clignancourt"), ("N2", "boulevard Ornano")],
    },
    "sud": {
        "lat": 48.83,
        "lon": 2.34,
        "trafic": 600,
        "sections": [("S1", "avenue d'Italie"), ("S2", "rue de Tolbiac")],
    },
    "est": {
        "lat": 48.86,
        "lon": 2.40,
        "trafic": 750,
        "sections": [("E1", "rue de Charonne"), ("E2", "cours de Vincennes")],
    },
    "ouest": {
        "lat": 48.87,
        "lon": 2.27,
        "trafic": 800,
        "sections": [("O1", "avenue de la Grande Armée"), ("O2", "rue de Passy")],
    },
    "centre": {
        "lat": 48.86,
        "lon": 2.35,
        "trafic": 1500,
        "sections": [("C1", "rue de Rivoli"), ("C2", "boulevard de Sébastopol")],
    },
}

# pollution = base + k * trafic moyen + bruit ; seuils fictifs
POLLUANTS = {
    "no2": {
        "unit": "µg/m3",
        "base": 20,
        "k": 0.040,
        "bruit": 4,
        "warning": 40,
        "critical": 90,
    },
    "pm10": {
        "unit": "µg/m3",
        "base": 15,
        "k": 0.025,
        "bruit": 3,
        "warning": 45,
        "critical": 90,
    },
    "pm25": {
        "unit": "µg/m3",
        "base": 8,
        "k": 0.012,
        "bruit": 2,
        "warning": 22,
        "critical": 50,
    },
}


def profil_horaire(heure: float) -> float:
    """Deux pointes de trafic : 8h et 18h."""
    return 0.3 + 0.7 * (
        math.exp(-((heure - 8) ** 2) / 4) + math.exp(-((heure - 18) ** 2) / 4)
    )


def abimer(valeur, aberrante):
    """~1 % de valeur manquante, ~0,5 % de valeur aberrante."""
    r = random.random()
    if r < 0.010:
        return None
    if r < 0.015:
        return aberrante
    return valeur


def iso(t: datetime) -> str:
    return t.isoformat().replace("+00:00", "Z")


def main():
    SORTIE.mkdir(exist_ok=True)
    mesures, alertes = [], []
    fin = DEBUT + timedelta(days=JOURS)
    t = DEBUT

    while t < fin:
        heure = t.hour + t.minute / 60
        facteur = profil_horaire(heure) * (0.7 if t.weekday() >= 5 else 1.0)

        for zone, z in ZONES.items():
            # trafic par section
            q_sections = []
            for section_id, rue in z["sections"]:
                q = round(z["trafic"] * facteur * random.uniform(0.8, 1.2), 1)
                q_sections.append(q)
                mesures.append(
                    {
                        "type": "traffic",
                        "city": CITY,
                        "zone": zone,
                        "street": rue,
                        "section_id": section_id,
                        "q": abimer(q, random.choice([-50.0, 99999.0])),
                        "latitude": z["lat"],
                        "longitude": z["lon"],
                        "timestamp": iso(t),
                    }
                )
            q_moyen = sum(q_sections) / len(q_sections)

            # pollution par polluant, liée au trafic de la zone
            for nom, p in POLLUANTS.items():
                valeur = round(
                    max(
                        0.0, p["base"] + p["k"] * q_moyen + random.gauss(0, p["bruit"])
                    ),
                    1,
                )
                valeur_brute = abimer(valeur, random.choice([-10.0, 5000.0]))
                mesures.append(
                    {
                        "type": "pollution",
                        "city": CITY,
                        "zone": zone,
                        "pollutant": nom,
                        "value": valeur_brute,
                        "unit": p["unit"],
                        "traffic_mean": round(q_moyen, 1),
                        "latitude": z["lat"],
                        "longitude": z["lon"],
                        "timestamp": iso(t),
                    }
                )

                # alerte seulement sur une valeur plausible
                if valeur_brute is not None and 0 <= valeur_brute <= 1000:
                    niveau = None
                    seuil = None
                    if valeur_brute >= p["critical"]:
                        niveau, seuil = "CRITICAL", p["critical"]
                    elif valeur_brute >= p["warning"]:
                        niveau, seuil = "WARNING", p["warning"]
                    if niveau:
                        alertes.append(
                            {
                                "type": "pollution",
                                "level": niveau,
                                "title": f"Seuil {nom.upper()} dépassé",
                                "message": f"{nom.upper()} = {valeur_brute} {p['unit']} en zone {zone}",
                                "city": CITY,
                                "zone": zone,
                                "pollutant": nom,
                                "value": valeur_brute,
                                "unit": p["unit"],
                                "timestamp": iso(t),
                                "source": "detection-service",
                                "metadata": {"seuil": seuil},
                            }
                        )
        t += timedelta(minutes=PAS_MIN)

    # seuils au format du référentiel (avec une version remplacée)
    seuils, id_seuil = [], 1
    for nom, p in POLLUANTS.items():
        for niveau in ("warning", "critical"):
            seuils.append(
                {
                    "id": id_seuil,
                    "key": f"{nom}_{niveau}",
                    "value": p[niveau],
                    "pollutant": nom,
                    "metric": "concentration",
                    "unit": p["unit"],
                    "description": f"Seuil {niveau} {nom}",
                    "version": 1,
                    "active": True,
                    "created_at": iso(DEBUT),
                    "updated_at": iso(DEBUT),
                }
            )
            id_seuil += 1
    # démonstration : le seuil no2_warning passe de 50 à 40 (ancienne version désactivée)
    seuils.insert(
        0,
        {
            "id": 0,
            "key": "no2_warning",
            "value": 50,
            "pollutant": "no2",
            "metric": "concentration",
            "unit": "µg/m3",
            "description": "Ancien seuil warning no2",
            "version": 0,
            "active": False,
            "created_at": iso(DEBUT - timedelta(days=90)),
            "updated_at": iso(DEBUT),
        },
    )

    with open(SORTIE / "mesures_brutes.jsonl", "w", encoding="utf-8") as f:
        for m in mesures:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    with open(SORTIE / "alertes.jsonl", "w", encoding="utf-8") as f:
        for a in alertes:
            f.write(json.dumps(a, ensure_ascii=False) + "\n")
    with open(SORTIE / "seuils.json", "w", encoding="utf-8") as f:
        json.dump(seuils, f, ensure_ascii=False, indent=2)

    print(
        f"{len(mesures)} mesures, {len(alertes)} alertes, {len(seuils)} seuils -> {SORTIE}/"
    )


if __name__ == "__main__":
    main()
