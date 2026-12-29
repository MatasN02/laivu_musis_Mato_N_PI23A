# Laivų mūšis

Kompiuterinis „Laivų mūšio“ žaidimas (Python + Pygame): žaidėjas prieš kompiuterį.

## Paleidimas Windows aplinkoje

1. Įdiek priklausomybes: `py -3.12 -m pip install -r requirements.txt`
2. Paleisk žaidimą: `py -3.12 main.py`
3. Nustatymuose galima keisti sąsajos kalbą (lietuvių / anglų), garsą, animacijas, kompiuterio greitį ir viso ekrano režimą. Viso ekrano režimą taip pat įjungia / išjungia `F11`.

## Automatiniai testai

Paleisk atskirai iš projekto aplanko:

`py -3.12 -m unittest discover -s tests -t . -v`

Testai vykdomi be žaidimo lango. Jie patikrina laivų išdėstymą, šaudymą, AI, išsaugojimą, nustatymus, garsus ir animacijas.

## Klasikinio laivyno taisyklės

- 10 × 10 langelių laukas.
- 1 laivas, kurio ilgis 4 langeliai.
- 2 laivai, kurių ilgis 3 langeliai.
- 3 laivai, kurių ilgis 2 langeliai.
- 4 laivai, kurių ilgis 1 langelis.
- Laivai negali persidengti ir negali liestis nei kraštais, nei kampais.

## AI mokymasis

„Mokantis“ AI naudoja tikimybių algoritmą ir ankstesnių žaidėjo laivų išdėstymų atmintį. Atmintis papildoma po kiekvienos užbaigtos partijos – tiek kai laivai išdėstyti rankiniu būdu, tiek kai naudojamas atsitiktinis išdėstymas.

## Pagrindiniai failai

| Failas | Paskirtis |
|---|---|
| `main.py` | Žaidimo eiga, meniu, nustatymai ir piešimas |
| `settings.py` | Žaidimo konstantos ir klasikinio laivyno sudėtis |
| `board.py` | Žaidimo laukas, laivų išdėstymo tikrinimas ir šūviai |
| `ship.py` | Laivo klasė |
| `ai.py` | Keturi kompiuterio sudėtingumo lygiai |
| `memory.py` | AI mokymosi atmintis |
| `i18n.py` | Lietuvių ir anglų kalbų tekstai |
| `storage.py` | Nustatymų, istorijos ir duomenų saugojimas |
| `savegame.py` | Neužbaigtos partijos išsaugojimas |
| `ui.py` | Sąsajos mygtukai |
| `effects.py` | Vaizdo efektai |
| `sound.py` | Garso efektai |
| `tests/` | Automatiniai testai |
