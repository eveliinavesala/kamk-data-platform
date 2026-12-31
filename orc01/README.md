# orc01 – Airflow-harjoitusympäristö

Tämä projekti on Apache Airflow 3 -ympäristön harjoitustyö, joka on toteutettu Docker Composella. Ympäristö on tarkoitettu paikalliseen kehitykseen ja opiskeluun.

## Sisältö

- **`airflow-harjoitus/`** – Varsinainen Airflow-projekti
  - **`docker-compose.yaml`** – Määrittelee koko Airflow-klusterin:
    - **postgres** (PostgreSQL 16) – Airflow'n metatietokanta
    - **redis** (Redis 7.2) – Celeryn viestinvälittäjä (broker)
    - **airflow-apiserver** – REST API ja käyttöliittymä (portti 8080)
    - **airflow-scheduler** – Ajastaa ja käynnistää DAG-tehtäviä
    - **airflow-dag-processor** – Parsii ja lataa DAG-tiedostot
    - **airflow-worker** – Celery-työntekijä, joka suorittaa tehtävät
    - **airflow-triggerer** – Hoitaa deferrable-tehtävät
    - **airflow-init** – Alustaa tietokannan ja luo oletuskäyttäjän
    - Valinnaiset profiilit: **flower** (Celeryn valvonta, portti 5555) ja **debug** (airflow-cli)
  - **`dags/`** – DAG-määrittelyt
    - **`penguins.py`** – Noutaa Palmer Penguins -aineiston verkosta, lisää sarakkeen `body_mass_kg` ja tallentaa CSV-tiedoston. Julkaisee tuloksen Airflow-assetina (`penguins_csv`). Käyttää `@task.virtualenv`-dekoraattoria, joka asentaa pandasin eristettyyn virtuaaliympäristöön.
    - **`penguins_summary.py`** – Käynnistyy edellisen DAG:n julkaiseman assetin perusteella (data-driven scheduling) ja laskee lajikohtaisen keskimääräisen painon.
    - **`copycat.py`** – Airflown virallinen tutorial-DAG (BashOperator-esimerkkejä).
  - **`config/`**, **`logs/`**, **`plugins/`**, **`data/`** – Konfiguraatio, lokit, liitännäiset ja tuotettu data (jaetut volumet)
- **`compose.yml`** – Tyhjä/varalla oleva Compose-tiedosto projektin juuressa

## Arkkitehtuuri

Ympäristö käyttää **CeleryExecutor**-suoritinta: scheduler jakaa tehtävät Redis-brokerin kautta työntekijöille ja suoritustulokset tallentuvat PostgreSQL:ään. DAG:t luetaan `dags/`-kansiosta ja lokit kirjoitetaan `logs/`-kansioon.

DAG:t `penguins.py` ja `penguins_summary.py` demonstroivat Airflow 3:n **asset-pohjaista ajastusta**: yhteenveto-DAG käynnistyy automaattisesti, kun datasetti päivittyy – ajastimen sijaan data itse laukaisee putken.

## Käyttöönotto

```bash
cd airflow-harjoitus
docker compose up airflow-init   # alustaa tietokannan ja luo käyttäjän
docker compose up                # käynnistää koko klusterin
```

Käyttöliittymä avautuu osoitteessa <http://localhost:8080> (oletustunnukset: `airflow` / `airflow`).

Huomiot:

- Suositellut resurssit: vähintään 4 GB RAM, 2 CPU ja 10 GB levytilaa.
- Esimerkki-DAG:t ovat oletuksena tauolla (`DAGS_ARE_PAUSED_AT_CREATION`); ota ne käyttöön käyttöliittymästä.
- `penguins.py` vaatii, että Airflow-ympäristössä on asennettuna `virtualenv`-paketti.
- Kokoonpano on tarkoitettu vain paikalliseen kehitykseen – ei tuotantokäyttöön.
