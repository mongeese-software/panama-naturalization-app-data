#!/usr/bin/env python3
"""Builds content/authorities.json: who represents each corregimiento.

DON'T RE-RUN THIS. authorities.json is now maintained by hand (see README):
this script rebuilds the whole file and would erase every correction made
since 2026-11-30. It's kept as a record of how the data was first built.

The study guide asks applicants to learn "las autoridades políticas de la
República en la circunscripción electoral en que reside (presidente, diputado,
gobernador, alcalde y representante de corregimiento)".

Inputs (Tribunal Electoral, 2024 general election, CC0, from datosabiertos.gob.pa):
  1. cuadro-13-representantes-proclamados.csv  (dataset te-proclamados-representantes-2024)
  2. cuadro-10-alcaldes-proclamados.csv        (dataset te-proclamados-alcaldes-2024)
  3. cuadro-06-diputado-proclamados.csv        (dataset te-proclamados-diputados-2024)

Usage: python3 scripts/build-authorities.py REPRESENTANTES.csv ALCALDES.csv DIPUTADOS.csv

Not in those files, so maintained below by hand, with sources:
  - which districts/corregimientos form each electoral circuit (Ley 299 de 2022)
  - governors, who are appointed rather than elected
  - the president

All of this goes stale: officials resign, alternates (suplentes) take over,
governors are replaced. The app tells users to verify before the exam.
"""
import csv
import io
import json
import pathlib
import sys
import unicodedata

OUT = pathlib.Path(__file__).resolve().parent.parent / "content" / "authorities.json"
AS_OF = "2026-11-30"

PRESIDENT = {"name": "José Raúl Mulino", "term": "2024–2029"}

# Governors appointed by President Mulino and sworn in on 3 July 2024.
# Sources: Telemetro, TVN, La Prensa, La Estrella de Panamá (June–July 2024).
GOVERNORS = {
    "Bocas del Toro": "Eddy Ibarra",
    "Coclé": "Irving González",
    "Colón": "Julio Hernández Gregoire",
    "Chiriquí": "Aixa Santamaría Muñoz",
    "Darién": "Arnulfo Díaz de León",
    "Herrera": "Elías Corro Cano",
    "Los Santos": "Fernando González B.",
    "Panamá": "Omaira \"Mayín\" Correa Delgado",
    "Panamá Oeste": "Marylín Vallarino B. de Sellhorn",
    "Veraguas": "Hildemarta Riera Díaz",
    "Comarca Kuna Yala": "Elizandro Hernández Morales",
    "Comarca Emberá Wounaán": "Raquela Carpio Degaiza",
    "Comarca Ngäbe-Buglé": "Ramón Mendoza",
}
GOVERNORS_AS_OF = "2024-07-03"

# Electoral circuits for the 2024 election, from Ley 299 de 5 de mayo de 2022
# (Gaceta Oficial 29530-B), as reported by TVN ("Cambios en los circuitos
# electorales: conozca dónde le corresponde votar"). Keys are (area, district);
# a district split between circuits is listed by corregimiento instead.
CIRCUITS_BY_DISTRICT = {
    "1.1": [("Bocas del Toro", d) for d in ("Bocas del Toro", "Changuinola", "Chiriquí Grande", "Almirante")]
    + [("Comarca Naso Tjër Di", None)],
    "2.1": [("Coclé", "Penonomé")],
    "2.2": [("Coclé", "Antón")],
    "2.3": [("Coclé", d) for d in ("La Pintada", "Natá", "Olá")],
    "2.4": [("Coclé", "Aguadulce")],
    "3.1": [("Colón", "Colón")],
    "3.2": [("Colón", d) for d in ("Chagres", "Donoso", "Portobelo", "Santa Isabel", "Omar Torrijos Herrera")],
    "4.1": [("Chiriquí", "David")],
    "4.2": [("Chiriquí", "Barú")],
    "4.3": [("Chiriquí", d) for d in ("Bugaba", "Tierras Altas")],
    "4.4": [("Chiriquí", d) for d in ("Alanje", "Boquerón", "Renacimiento")],
    "4.5": [("Chiriquí", d) for d in ("Boquete", "Dolega", "Gualaca")],
    "4.6": [("Chiriquí", d) for d in ("Remedios", "San Félix", "San Lorenzo", "Tolé")],
    "5.1": [("Darién", "Chepigana"), ("Darién", "Santa Fé"), ("Comarca Emberá Wounaán", "Sambú")],
    "5.2": [("Darién", "Pinogana"), ("Comarca Emberá Wounaán", "Cémaco")],
    "6.1": [("Herrera", "Chitré")],
    "6.2": [("Herrera", d) for d in ("Los Pozos", "Parita", "Pesé")],
    "6.3": [("Herrera", d) for d in ("Las Minas", "Ocú", "Santa María")],
    "7.1": [("Los Santos", d) for d in ("Las Tablas", "Pocrí", "Pedasí", "Guararé")],
    "7.2": [("Los Santos", d) for d in ("Los Santos", "Macaracas", "Tonosí")],
    "8.1": [("Panamá", d) for d in ("Balboa", "Chepo", "Chimán", "Taboga")],
    "8.2": [("Panamá", "San Miguelito")],
    "9.1": [("Veraguas", "Santiago")],
    "9.2": [("Veraguas", d) for d in ("La Mesa", "Soná", "Las Palmas")],
    "9.3": [("Veraguas", d) for d in ("Cañazas", "Calobre", "Santa Fé", "San Francisco")],
    "9.4": [("Veraguas", d) for d in ("Atalaya", "Montijo", "Río de Jesús", "Mariato")],
    "10.1": [("Comarca Kuna de Madugandí", None)],
    "10.2": [("Comarca Kuna de Wargandí", None)],
    "12.1": [("Comarca Ngäbe-Buglé", d) for d in ("Kankintú", "Kusapín", "Jirondai", "Santa Catalina o Calovébora")],
    "12.2": [("Comarca Ngäbe-Buglé", d) for d in ("Besiko", "Mirono", "Nole Duima")],
    "12.3": [("Comarca Ngäbe-Buglé", d) for d in ("Müna", "Ñürün")],
    "13.1": [("Panamá Oeste", "Arraiján")],
    "13.2": [("Panamá Oeste", "Capira")],
    "13.3": [("Panamá Oeste", d) for d in ("Chame", "San Carlos")],
    "13.4": [("Panamá Oeste", "La Chorrera")],
}
CIRCUITS_BY_CORREGIMIENTO = {
    ("Panamá", "Panamá"): {
        "8.3": ["San Felipe", "El Chorrillo", "Santa Ana", "Calidonia", "Curundú", "Ancón", "Bella Vista", "Betania", "Pueblo Nuevo"],
        "8.4": ["Río Abajo", "San Francisco", "Parque Lefevre", "Juan Díaz", "Don Bosco"],
        "8.5": ["Chilibre", "Las Cumbres", "Caimitillo", "Alcalde Díaz", "Ernesto Córdoba Campos"],
        "8.6": ["Pacora", "Pedregal", "San Martín", "Tocumen", "Las Mañanitas", "24 de Diciembre", "Las Garzas"],
    },
    # Ailigandí is split between 10.1 and 10.2 by community, so it gets both.
    ("Comarca Kuna Yala", None): {
        "10.1": ["Narganá", "Ailigandí"],
        "10.2": ["Ailigandí", "Tubualá", "Puerto Obaldía"],
    },
}
SPLIT_NOTES = {
    ("Comarca Kuna Yala", "Ailigandí"): {
        "es": "Ailigandí está dividido entre dos circuitos: Airdirgandí, Irgandí, Playón Chico, Playón Grande y San Ignacio de Tupile votan en el 10.1; el resto, en el 10.2.",
        "en": "Ailigandí is split between two circuits: Airdirgandí, Irgandí, Playón Chico, Playón Grande and San Ignacio de Tupile vote in 10.1; the rest in 10.2.",
    },
}

# Areas that the Tribunal Electoral lists on their own but that legally sit
# inside a district: they share that district's mayor and province's governor.
PARENTS = {
    "Comarca Kuna de Madugandí": ("Panamá", "Chepo"),
    "Comarca Kuna de Wargandí": ("Darién", "Pinogana"),
}
AREA_NOTES = {
    "Comarca Kuna de Madugandí": {
        "es": "Es un corregimiento del distrito de Chepo, provincia de Panamá.",
        "en": "It is a corregimiento of Chepo district, Panamá province.",
    },
    "Comarca Kuna de Wargandí": {
        "es": "Es un corregimiento del distrito de Pinogana, provincia de Darién.",
        "en": "It is a corregimiento of Pinogana district, Darién province.",
    },
    "Comarca Naso Tjër Di": {
        "es": "Creada en 2020. No tiene distritos ni gobernador en la lista de 2024.",
        "en": "Created in 2020. It has no districts and no governor on the 2024 list.",
    },
    "Comarca Kuna Yala": {
        "es": "No tiene distritos ni alcalde.",
        "en": "It has no districts and no mayor.",
    },
}

# Spelling fixes, to match the study guide.
AREA_NAMES = {
    "comarca ngabe bugle": "Comarca Ngäbe-Buglé",
    "comarca kuna yala": "Comarca Kuna Yala",
}
PLACE_NAMES = {
    "kuna de wardandi": "Kuna de Wargandí",
    "kuna de madugandi": "Kuna de Madugandí",
    "bocas del toro (cabec)": "Bocas del Toro (cabecera)",
    "santa catalina o calovebora (bledeshia)": "Santa Catalina o Calovébora",
    "nurun": "Ñürün",
}

AREAS = [
    "Bocas del Toro", "Coclé", "Colón", "Chiriquí", "Darién", "Herrera", "Los Santos", "Panamá",
    "Veraguas", "Comarca Kuna Yala", "Comarca Emberá Wounaán", "Comarca Ngäbe-Buglé", "Panamá Oeste",
    "Comarca Kuna de Madugandí", "Comarca Kuna de Wargandí", "Comarca Naso Tjër Di",
]


def key(text):
    """Comparison key: no accents, no case, single spaces."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().replace("-", " ").split())


def clean(text):
    return " ".join((text or "").replace(" ", " ").split())


def read_rows(path):
    """The Tribunal Electoral's CSVs are semicolon-separated, in DOS code page 850."""
    text = pathlib.Path(path).read_bytes().decode("cp850")
    return list(csv.reader(io.StringIO(text), delimiter=";"))


AREA_KEYS = {key(name): name for name in AREAS}
AREA_KEYS.update({k: v for k, v in AREA_NAMES.items()})


def parse_representatives(path):
    """{area: {district or None: [(corregimiento, representative)]}} in file order."""
    areas = {}
    area = district = None
    for row in read_rows(path)[10:]:
        if not row or not row[0].strip():
            continue
        label = row[0]
        name = clean(row[1]) if len(row) > 1 else ""
        if label.startswith(("Nota", "Fuente")):
            break
        if not name:  # a heading: area (no indent) or district (indented)
            indent = len(label) - len(label.lstrip())
            if key(label) in AREA_KEYS and indent <= 1:
                area, district = AREA_KEYS[key(label)], None
                areas.setdefault(area, {})
            else:
                district = PLACE_NAMES.get(key(label), clean(label))
            continue
        place = PLACE_NAMES.get(key(label), clean(label))
        areas[area].setdefault(district, []).append((place, name))
    return areas


def parse_mayors(path):
    """{(area key, district key): mayor}"""
    mayors, area = {}, None
    for row in read_rows(path)[9:]:
        if len(row) < 3 or not row[2].strip():
            continue
        if row[0].strip():
            area = AREA_KEYS.get(key(row[0]), clean(row[0]))
        district = PLACE_NAMES.get(key(row[1]), row[1])
        mayors[(key(area), key(district))] = clean(row[2])
    return mayors


def parse_deputies(path):
    """{circuit: [deputy names]}"""
    circuits, current = {}, None
    for row in read_rows(path):
        first = row[0].strip() if row else ""
        if first[:1].isdigit() and "." in first:
            current = first
            circuits[current] = []
        if current and len(row) > 10 and row[7].strip() and not row[7].startswith("Nombre"):
            circuits[current].append(clean(row[7]))
    return circuits


def circuits_for(area, district, corregimiento):
    found = []
    split = CIRCUITS_BY_CORREGIMIENTO.get((area, district))
    if split:
        found = [c for c, places in split.items() if key(corregimiento) in map(key, places)]
    else:
        for circuit, members in CIRCUITS_BY_DISTRICT.items():
            if any(a == area and (d is None or key(d) == key(district)) for a, d in members):
                found.append(circuit)
    return found


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    reps = parse_representatives(sys.argv[1])
    mayors = parse_mayors(sys.argv[2])
    deputies = parse_deputies(sys.argv[3])

    problems = []
    used_circuits, used_mayors = set(), set()
    areas = []
    for area in AREAS:
        if area not in reps:
            problems.append(f"{area}: not in the representatives file")
            continue
        parent_area, parent_district = PARENTS.get(area, (area, None))
        districts = []
        for district, places in reps[area].items():
            mayor_key = (key(parent_area), key(parent_district or district))
            mayor = mayors.get(mayor_key)
            if mayor:
                used_mayors.add(mayor_key)
            elif district is not None:
                problems.append(f"{area} / {district}: no mayor found")
            corregimientos = []
            for place, representative in places:
                circuits = circuits_for(area, district, place)
                if not circuits:
                    problems.append(f"{area} / {district} / {place}: no electoral circuit")
                used_circuits.update(circuits)
                entry = {"name": place, "representative": representative, "circuits": circuits}
                if (area, place) in SPLIT_NOTES:
                    entry["note"] = SPLIT_NOTES[(area, place)]
                corregimientos.append(entry)
            districts.append({"name": district, "mayor": mayor, "corregimientos": corregimientos})
        entry = {
            "name": area,
            "kind": "comarca" if area.startswith("Comarca") else "province",
            "governor": GOVERNORS.get(parent_area),
            "districts": districts,
        }
        if area in AREA_NOTES:
            entry["note"] = AREA_NOTES[area]
        areas.append(entry)

    for circuit in sorted(set(deputies) - used_circuits):
        problems.append(f"circuit {circuit}: no corregimiento belongs to it")
    for circuit in sorted(used_circuits - set(deputies)):
        problems.append(f"circuit {circuit}: no deputies in the deputies file")
    for k in sorted(set(mayors) - used_mayors):
        problems.append(f"mayor {mayors[k]} ({k[1]}): district not found")
    if problems:
        print("Problems:\n  - " + "\n  - ".join(problems))
        sys.exit(1)

    output = {
        "asOf": AS_OF,
        "governorsAsOf": GOVERNORS_AS_OF,
        "president": PRESIDENT,
        "circuits": deputies,
        "areas": areas,
        "sources": [
            "Tribunal Electoral, Elecciones Generales 2024: representantes, alcaldes y diputados proclamados (datosabiertos.gob.pa, CC0). Informe preliminar; no incluye impugnaciones.",
            "Circuitos electorales: Ley 299 de 2022 (Gaceta Oficial 29530-B), según TVN.",
            "Gobernadores: designados y juramentados el 3 de julio de 2024 (Telemetro, TVN, La Prensa, La Estrella de Panamá).",
        ],
    }
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    places = sum(len(d["corregimientos"]) for a in areas for d in a["districts"])
    print(f"Wrote {OUT.name}: {len(areas)} areas, {places} corregimientos, "
          f"{len(used_mayors)} mayors, {sum(len(v) for v in deputies.values())} deputies in {len(deputies)} circuits")


if __name__ == "__main__":
    main()
