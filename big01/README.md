# Oulun aseman junien myöhästymiset

Leviävätkö myöhästymiset Oulun asemalla junasta toiseen, ja pohjoisen ja
eteläisen liikenteen välillä?

Tehtävään kulunut aika: 13h.

## 1. Aloitus ja tavoite

**Bisnesongelma:** Oulun asema on Pohjois-Suomen rataverkon solmukohta, jossa
pohjoisesta (muun muassa Kemin ja Rovaniemen suunnasta) tuleva liikenne kohtaa
eteläisen pääradan liikenteen. Ongelma on selvittää:

- Kuinka paljon Oulusta lähtevät junat myöhästyvät, ja lisääkö asema itse
  myöhästymistä (lähtömyöhästyminen miinus saapumismyöhästyminen)?
- Leviävätkö myöhästymiset vastakkaisesta suunnasta saapuvista junista
  lähteviin juniin? Jos vastakkaisen suunnan juna saapuu myöhässä, viivästykö
  lähtevä juna sitä enemmän? Placebovertailu (2–3 tuntia aiemmin saapunut juna)
  erottaa sattuman oikeasta yhteydestä.

**Data-lähde ja REST API -päätepiste:** Digitrafficin avoin rata-data
(<https://rata.digitraffic.fi/api/v1>, Fintraffic, CC BY 4.0). Projektissa
käytetyt päätepisteet:

| Päätepiste                                                                      | Käyttö                                              |
| ------------------------------------------------------------------------------- | --------------------------------------------------- |
| `GET https://rata.digitraffic.fi/api/v1/trains/{departureDate}`                 | Yhden päivän kaikkien junien aikataulut toteumineen |
| `GET https://rata.digitraffic.fi/api/v1/metadata/stations`                      | Asemien lyhytkoodit ja nimet                        |
| `GET https://rata.digitraffic.fi/api/v1/metadata/detailed-cause-category-codes` | Myöhästymisen syiden koodit ja nimet                |

Tarkastelujakso on 2026-11-01 ... 2026-12-30 (60 valmista päivää).

## Arkkitehtuuri

Yksi kone, yksi data-lähde:

    API -> staging (raaka JSON) -> bronze -> silver (train_timetable, f_stop, d_train) -> gold -> CSV -> Tableau Public

## 2. Raakadatan nouto (ingestion tool)

Ingestiotyökalu on [`src/ingestor/rata.py`](src/ingestor/rata.py). Se hakee
jokaiselta päivältä `trains/{departureDate}`-päätepisteestä JSON-taulukon ja
metadata-endpointeista asemat ja syykoodit, ja tallentaa vastauksen
muuttumattomana Datalaken staging-kansioon `data/lake/staging/rata/`.

```python
BASE = "https://rata.digitraffic.fi/api/v1"
STAGING = Path(__file__).resolve().parents[2] / "data" / "lake" / "staging" / "rata"

def fetch(path: str, target: Path) -> None:
    """Write the response bytes once. Existing files are never overwritten."""
    if target.exists():
        print(f"skip   {target.name}")
        return
    response = requests.get(f"{BASE}/{path}", headers=HEADERS, timeout=60)
    response.raise_for_status()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(response.content)
    tmp.rename(target)
    time.sleep(1.1)  # stay under 60 requests per minute

def main() -> None:
    day = args.start
    while day <= args.end:
        fetch(f"trains/{day}", STAGING / "trains" / f"{day}.json")
        day += timedelta(days=1)
    for name, path in METADATA.items():
        fetch(path, STAGING / "metadata" / f"{name}.json")
```

Koko putki ajetaan skriptillä `./scripts/update_data.sh`, joka kutsuu
ingestoria, ajaa dbt-mallit ja vie lopuksi gold-taulut CSV:ksi.

**Onnistumisen demonstrointi** — staging-kansiossa on raakadata:

    data/lake/staging/rata/
    ├── trains/          # 60 päivittäistä JSON-tiedostoa, yhteensä n. 1,2 Gt
    │   ├── 2026-11-01.json
    │   ├── ...
    │   └── 2026-12-30.json
    └── metadata/
        ├── stations.json
        └── causes_detailed.json

Esimerkiksi `trains/2026-12-01.json` sisältää 1 774 junaa, ja yhden junan
rakenne näyttää tältä ( junan tunnistetiedot + sisäkkäinen `timeTableRows`-
taulukko, jossa jokaisella saapumisella ja lähdöllä on aikataulu, toteuma ja
myöhästyminen minuutteina):

```json
{
  "departureDate": "2026-12-01",
  "trainNumber": 1,
  "operatorShortCode": "vr",
  "trainType": "IC",
  "trainCategory": "Long-distance",
  "cancelled": false,
  "timeTableRows": [
    {
      "type": "DEPARTURE",
      "stationShortCode": "HKI",
      "commercialTrack": "7",
      "scheduledTime": "2026-12-01T04:54:00.000Z",
      "actualTime": "2026-12-01T04:54:43.000Z",
      "differenceInMinutes": 1,
      "causes": [],
      "trainStopping": true
    },
    ...
  ]
}
```

## 3. Bronze (dbt & DuckDB)

dbt lukee raaka-JSON:n suoraan stagingista DuckDB:n `read_json`-funktiolla
DuckDB-tietovarannan (`data/warehouse/warehouse.duckdb`) `bronze`-skeemaan.
Tavoitteena on tallentaa data "as is" yhtenä tauluna per lähde ilman
muunnoksia; vain avain lisätään.

[`dbt_warehouse/models/bronze/rata/rata_trains.sql`](dbt_warehouse/models/bronze/rata/rata_trains.sql):

```sql
-- One row per train per departure date, nested timetable kept as is.
SELECT
    {{ dbt_utils.generate_surrogate_key(['trainNumber', 'departureDate']) }} AS sk_train,
    *
FROM read_json(
    '../data/lake/staging/rata/trains/*.json',
    format = 'array',
    maximum_object_size = 100000000,
    filename = true,
    columns = {
        trainNumber: 'INTEGER', departureDate: 'DATE', operatorShortCode: 'VARCHAR',
        trainType: 'VARCHAR', trainCategory: 'VARCHAR', cancelled: 'BOOLEAN',
        timeTableRows: 'STRUCT(stationShortCode VARCHAR, "type" VARCHAR, trainStopping BOOLEAN, cancelled BOOLEAN, commercialTrack VARCHAR, scheduledTime TIMESTAMPTZ, actualTime TIMESTAMPTZ, differenceInMinutes INTEGER, causes JSON)[]'
    }
)
```

Vastaavasti `rata_stations.sql` ja `rata_causes.sql` lukevat metadata-JSON:t
`read_json_auto`-funktiolla. DuckDB-kysely (esim. DuckDB UI:ssä tai
komentoriviltä) osoittaa, että Bronze-taulut syntyivät:

    SELECT count(*) FROM dev_bronze.rata_trains;     -- 100 628 junaa (junat x päivät)
    SELECT count(*) FROM dev_bronze.rata_stations;   -- 565 asemaa
    SELECT count(*) FROM dev_bronze.rata_causes;     -- 47 syykoodia

## 4. Silver- ja Gold-mallinnus (dbt)

### Silver: dimensionaalinen malli

Silver-taso puhdistaa ja normalisoi Bronzen sisäkkäisen JSON-rakenteen
relaatiomalliksi. Kolme mallia:

1. **`train_timetable`** — purkaa `timeTableRows`-taulukon
   (`unnest` + `generate_subscripts`): yksi rivi per aikataulutapahtuma
   (saapuminen tai lähtö). Peruutetut junat ja peruutetut tapahtumat
   suodatetaan pois.
   [`dbt_warehouse/models/silver/train_timetable.sql`](dbt_warehouse/models/silver/train_timetable.sql):

   ```sql
   WITH u AS (
       SELECT sk_train, trainNumber AS train_number, departureDate AS departure_date,
              unnest(timeTableRows) AS r, generate_subscripts(timeTableRows, 1) AS seq
       FROM {{ ref('rata_trains') }}
       WHERE NOT coalesce(cancelled, false)
   )
   SELECT
       {{ dbt_utils.generate_surrogate_key(['sk_train', 'seq']) }} AS sk_timetable,
       sk_train, train_number, departure_date, seq,
       r.stationShortCode AS station_code,
       r."type" AS event_type,
       r.scheduledTime AS scheduled_at,
       r.actualTime AS actual_at,
       r.differenceInMinutes AS delay_min,
       json_extract_string(r.causes, '$[0].detailedCategoryCode') AS cause_code
   FROM u
   WHERE NOT coalesce(r.cancelled, false)
   ```

2. **`f_stop` (faktataulu)** — yhdistää jokaisen aseman saapumis- ja
   lähtötapahtuman vierekkäin (`visit_seq = seq - 1` lähdölle) yhdeksi
   riviksi: yksi rivi per junan asemapysähdys, kentteinä mm.
   `scheduled_arrival`, `actual_arrival`, `arrival_lateness`,
   `scheduled_departure`, `actual_departure`, `departure_lateness`,
   `departure_cause_code`. Avaimena surrogate key
   `sk_stop = (sk_train, station_code, visit_seq)`.

3. **`d_train` (dimensio)** — yksi rivi per junanumero: `train_type`,
   `train_category` ja `operator` junan uusimmalta ajokerralta
   (`arg_max(..., departureDate)`). `f_stop.train_number` viittaa tähän
   dimensioon (dbt `relationships`-testi varmistaa viite-eheyden).

DuckDB:ssa Silver-tasolla on nyt 4 046 328 aikataulutapahtumaa ja
2 119 038 asemapysähdystä, ja dimensiossa 4 640 junaa.

### Gold: lopputuloksen aggregaatiotaulu

Gold-taso kokoaa Silver-mallit liiketoimintakysymyksen mukaisiksi tauluiksi:

1. **`oulu_departures`** — "one big table": yksi rivi per lähtö Oulun
   asemalta. Se liittää `f_stop`:n `d_train`-dimensioon, päättelee junan
   suunnan (etelä/pohjoinen/itä) Limingan, Haukiputaan ja Muhoksen
   ankkuriasemien perusteella sekä etsii vastakkaisesta suunnasta saapuvan
   junan, joka oli lähdön aikana myöhässä (`other_train`) tai ei
   (`other_train_placebo`). Lisäksi mukana on lähtömyöhästyminen,
   saapumismyöhästyminen, Oulussa lisätty myöhästyminen
   (`added_at_oulu`) ja myöhästymisen syy.

2. **`oulu_weekly_lateness`** — lopullinen aggregaatiotaulu, yksi rivi per
   viikko, suunta ja junaryhmä:

   ```sql
   -- One row per week, direction and train group.
   SELECT
       week_monday, direction, train_group,
       count(DISTINCT departure_day) AS days_with_departures,
       count(*) AS departures,
       sum(greatest(departure_lateness, 0)) AS total_departure_lateness,
       median(departure_lateness) AS p50_departure_lateness,
       quantile_cont(departure_lateness, 0.9) AS p90_departure_lateness,
       sum(added_at_oulu) AS total_added_at_oulu,
       median(added_at_oulu) AS p50_added_at_oulu,
       quantile_cont(added_at_oulu, 0.9) AS p90_added_at_oulu
   FROM {{ ref('oulu_departures') }}
   GROUP BY week_monday, direction, train_group
   ```

   Esimerkki tuloksesta (DuckDB-kysely `dev_gold.oulu_weekly_lateness`,
   148 riviä):

   | week_monday | direction      | train_group | departures | p50_departure_lateness | p90_departure_lateness |
   | ----------- | -------------- | ----------- | ---------- | ---------------------- | ---------------------- |
   | 2026-10-26  | north -> south | main        | 6          | 3,0                    | 12,5                   |
   | 2026-10-26  | south -> north | main        | 4          | 1,5                    | 4,1                    |
   | ...         |                |             |            |                        |                        |

   `oulu_departures` sisältää 1 900 lähtöä Oulusta jakson aikana.

Molemmat gold-taulut viedään CSV-muotoon (`scripts/export_csv.py`) kansioon
`data/export/` Tableau Public -visualisointia varten.

## 5. Visualisoinnit (Tableau)

Tableau-workbookissa on kolme kuvaa, jotka vertailevat `oulu_departures.csv`-
datalähteen sarjoja. Kukin kuva vastaa yhtä projektin bisneskysymystä.
(Kaikkiin lukuihin pohdistuvat arvot on varmistettu suoraan
`oulu_departures`-taulusta.)

### Kuva 1: Oulussa kertynyt lisäviive

![Oulussa kertynyt lisäviive](data/export/viive.png)

Interaktiivinen versio Tableau Publicissa:
[Oulussa kertynyt lisäviive](https://public.tableau.com/views/OuluDataPlatform/Oulussakertynytlisviive)

Viivakaavio: x-akselilla tarkasteluviikko (Tableaun "Day of week_monday",
jokainen piste on yksi maanantai — 26.10., 2.11., 9.11., 16.11., 23.11.,
30.11., 7.12., 14.12., 21.12. ja 28.12.), y-akselilla keskimääräinen
`added_at_oulu` eli lähtömyöhästyminen miinus saapumismyöhästyminen
(minuuttia). Pisteviiva y = 0 erottaa viivettä kerryttävät ja
palauttavat viikot. Värit: vihreä = north -> south (etelään), turkoosi =
south -> north (pohjoiseen).

Mitä kuva näyttää:

- **North -> south on lähes joka viikko nollan alapuolella** (n. −2,7 ...
  +1,8 min): etelään lähtevät junat ajavat Oulussa aikataulua etuajassa
  tai tasan, ja asema palauttaa viivettä pikemminkin kuin lisää sitä.
- **South -> north on joka viikko nollan yläpuolella** (+1,0 ... +4,2 min):
  pohjoiseen lähtevät junat kerryttävät Oulussa systemaattisesti
  lisäviivettä — jopa yli 4 minuutin viikkokeskiarvolla.
- Molemmilla suunnilla on yhteinen piikki viikolla 21.12. (juhlaliikenne)
  ja viimeinen piste (28.12.) on matala, koska kyseinen viikko on
  datassa osittainen.

Tulos: viiveen kertyminen Oulussa ei ole satunnaista vaan suuntasidonnaista
— ongelma keskittyy pohjoiseen liikenteeseen.

### Kuva 2: Vastasuunnan juna samaan aikaan

![Vastasuunnan juna samaan aikaan](data/export/vastasuunta.png)

Interaktiivinen versio Tableau Publicissa:
[Vastasuunnan juna samaan aikaan](https://public.tableau.com/views/OuluDataPlatform/Vastasuunnanjunasamaanaikaan)

Ryhmitelty pylväskaavio, kaksi paneelia (pohjoiseen ja etelään lähtevät
junat). Pylväät jakautuvat sen mukaan, oliko vastakkaisesta suunnasta
lähdön aikoihin (20 min ennen – 5 min jälkeen) saapunut juna myöhässä
(`other_train` = "late", ≥ 5 min) vai ajallaan ("on time").
Y-akseli on `added_3_min`: lähtöjen osuus, joissa Oulussa kertyi
vähintään 3 minuuttia lisäviivettä (`added_at_oulu >= 3`).

| Lähtösuunta | Vastasuunnan juna | Lähtöjä | Lisäviive ≥ 3 min |
| ----------- | ----------------- | ------- | ----------------- |
| Pohjoiseen  | myöhässä          | 36      | **81 %**          |
| Pohjoiseen  | ajallaan          | 102     | 42 %              |
| Etelään     | myöhässä          | 45      | **42 %**          |
| Etelään     | ajallaan          | 68      | 19 %              |

Kun vastasuunnan juna oli myöhässä, omaan lähtöön kertyi selvästi useammin
lisäviivettä — pohjoisessa 81 % vs. 42 % (n. 1,9-kertainen) ja etelässä
42 % vs. 19 % (n. 2,2-kertainen).

### Kuva 3: Vertailu: junat 2–3 h aiemmin

![Vertailu: junat 2–3 h aiemmin](data/export/vertailu.png)

Interaktiivinen versio Tableau Publicissa:
[Vertailu: junat 2–3 h aiemmin](https://public.tableau.com/app/profile/eveliina.vesala/viz/OuluDataPlatform/Vertailujunat23haiemmin)

Placebo-vertailu, sama muoto kuin kuvassa 2: nyt pylväät jakautuvat sen
mukaan, oliko vastasuunnan juna kulkenut **2–3 tuntia ennen** lähtöä
(`other_train_placebo`). Jos kuvan 2 yhteys olisi pelkkää sattumaa
esimerkiksi vuorokaudenaikojen takia, samanlainen ero pitäisi näkyä
myös tässä vertailussa.

| Lähtösuunta | Juna 2–3 h aiemmin | Lähtöjä | Lisäviive ≥ 3 min |
| ----------- | ------------------ | ------- | ----------------- |
| Pohjoiseen  | myöhässä           | 41      | 61 %              |
| Pohjoiseen  | ajallaan           | 33      | 36 %              |
| Etelään     | myöhässä           | 3       | 0 %               |
| Etelään     | ajallaan           | 16      | 50 %              |

Placebo-ero on selvästi heikompi ja epäjohdonmukaisempi kuin kuvassa 2:
pohjoisessa ero kaventuu (61 % vs. 36 %) ja etelässä suunta jopa kääntyy
(0 % vs. 50 %) — tosin hyvin pienillä havaintomäärillä (3 ja 16 lähtöä).
Tämä tukee tulkintaa, että kuvan 2 yhteys ei ole pelkkä ajankohdan
sattuma, mutta ei todista sitä, koska placeboero ei häviä kokonaan ja
ryhmät ovat pieniä. Yhteenvetona: viiveen leviäminen vastasuunnan junasta
on _todennäköinen mutta ei osoitettu_ mekanismi — vrt. Rajoitteet-osio.

## Ajo

    uv sync
    ./scripts/update_data.sh                      # 2026-11-01 ... 2026-12-30
    ./scripts/update_data.sh --start 2026-12-01   # muu latausjakso

dbt-dokumentaatio ja lineage:

    cd dbt_warehouse
    uv run dbt docs generate
    uv run dbt docs serve

## Laatu ja testit

- Avaimille (`sk_train`, `sk_timetable`, `sk_stop`, `train_number`) on
  dbt:n `unique`- ja `not_null`-testit sekä `f_stop.train_number` ->
  `d_train`-viiteeheystesti.
- `tests/anchor_stations_exist.sql` varmistaa, että suunnan
  määrittämiseen käytetyt ankkuriasemat (Oulu asema, Liminka, Haukipudas,
  Muhos) löytyvät asemametadatasta.

## Rajoitteet

- Vertailut näyttävät yhteyden, eivät todistusta, että yksi juna odotti
  toista.
- Suunta päätellään asemien Liminka, Haukipudas ja Muhos perusteella.
- Myöhästyminen on kokonaisia minuutteja. Ensimmäinen ja viimeinen viikko
  voivat olla osittaisia.
