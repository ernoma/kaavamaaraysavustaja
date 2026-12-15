# Suunnitelma: kaavasuunnitelman Ryhti-JSON paikkatietoaineistosta

- Tila: **hyväksytty 6.12.2026**, toteutus alkaa osasta 4A ennen vaiheen 3
  käyttöliittymäpalautetta (K-10). Käyttäjä ratkaisi kysymykset K-1–K-10 6.12.2026 (luku 12).
  Toteutuksen alussa päätös kirjataan ADR:ksi (ehdotus ADR-0025) ja
  käyttäjän tehtävät tiedostoon [`kayttajan_tehtavat.md`](kayttajan_tehtavat.md).
- Vaihe: toteutussuunnitelman **vaihe 4** (kytkentä vektoriaineistoon ja koko kaavan vienti,
  [luku 9](Toteutussuunnitelma_Kaavamaaraysavustaja.md#9-kaavakohteiden-kytkentä-vektoriaineistoon))
  sekä vaiheen 6 Arho-yhteensopivuus siltä osin kuin se onnistuu tiedostomuotojen kautta ilman
  muutoksia Arhoon.
- Lähteet:
  - testiaineisto `F:\tyo\Arho_ja_tekoaly\kaavamaaraysavustaja_testailua\*.gpkg`, luettu 6.12.2026
    (luku 2);
  - Ryhdin julkisen validointirajapinnan OpenAPI (`lahtoaineistot/ryhti-openapi/`) ja skeema
    `2026-release-11` (`knowledge/ryhti/`);
  - Ryhdin validointisääntöjen paluuarvoluettelo Arhon mukana (`validointisaantojen_paluuarvot.csv`);
  - Arhon lähdekoodi, [GispoCoding/arho-qgis-plugin](https://github.com/GispoCoding/arho-qgis-plugin),
    `origin/main` commit `cd05b8c` (4.12.2026, monorepo: `plugin/` ja `backend/`), luettu 6.12.2026:
    *Tuo kaavakohteita* (`plugin/.../gui/dialogs/import_features_form.py`), *Tuo kaavasuunnitelma*
    (`import_plan_form.py`, `core/plan_importer.py`) ja taustapalvelun Ryhti-JSON-tuonti
    (`backend/lambdas/ryhti_client/ryhti_client/deserializer.py`);
  - nykyinen synteettinen testikaava `exporters/ryhti_json.py: synthetic_plan`, joka on jo
    läpäissyt Syken validoinnin (vaihe 1).

## 1 Tavoite ja rajaus

**Tavoite.** Käyttäjällä on QGISissa kaavan aluerajaus ja kaavakohteet tasoina, joiden
ominaisuustiedoissa on kaavamääräyksen otsikko ja (osalla) määräysteksti. Avustaja

1. kokoaa kohteista kaavamääräysryhmät (sama määräys → sama ryhmä, vaikka kohteita on monta),
2. muuntaa ryhmät kaavamääräyksiksi nykyisellä muunnosputkella (sääntöpohjainen, hyväksytyt
   muunnokset, valinnaisesti kielimalli; tarkistus ja muokkaus telakassa kuten nyt),
3. tarkistaa geometriat ja kytkennät Ryhdin sääntöjä vasten,
4. vie **koko kaavasuunnitelman Ryhti-JSONina** (`Plan`: aluerajaus, kaavakohteet,
   kaavamääräysryhmät, yleismääräykset ja kytkennät), joka läpäisee Syken validoinnin, ja
5. tekee tuloksesta mahdollisimman **Arho-yhteensopivan**: avustajan tuottaman Ryhti-JSONin voi
   tuoda Arhoon sellaisenaan Arhon *Tuo kaavasuunnitelma* -toiminnolla (toiminto tuo valmiin
   Ryhti-JSON-tiedoston), ja vaihtoehtoisesti ryhmät saa Arhon kirjastoksi
   *Tuo kaavakohteita* -toimintoa varten.

**Rajaus.**

- Kaava-asiaa (`PlanMatter`) ei tehdä, eikä mitään toimiteta Ryhtiin (ADR-0007, ADR-0012).
  Validointi tehdään Syken julkisella validointirajapinnalla, joka validoi yksittäisen kaavan.
- Avustaja ei digitoi eikä korjaa geometrioita omin päin. Se näyttää virheet kohteittain ja
  tarjoaa yksiselitteiset korjaukset (esim. toistuvien pisteiden poisto) käyttäjän hyväksyttäviksi.
- Arhoon ei tehdä muutoksia. Arhon puutteet kirjataan ehdotuksiksi Gispolle (luku 7.3).
- Sanallinen teksti siirtyy merkki merkiltä (VOOKA-periaate, sääntö R-19), vaikka kaava on uusi:
  testiaineiston määräykset ovat voimassa olevia määräyksiä.

**Suhde aiempiin päätöksiin.** [Muokkaussuunnitelman](suunnitelma_kaavamaaraysryhman_muokkaus.md)
periaate "Ei kaavan laatimista: kaavakohteet ja geometriat kuuluvat Arholle" koski
kaavamääräysryhmän muokkausta. Tämä suunnitelma toteuttaa toteutussuunnitelman vaiheen 4, jossa
koko kaavan vienti oli alun perinkin mukana, ilman Arhoa. Kaavan laatiminen (piirtäminen,
elinkaari, kaava-asia) jää edelleen Arholle. Painopistepäätös 6.12.2026 (käyttöliittymä ja
palaute) pysyy: työ tehdään käyttöliittymä edellä, kielimallityötä ei tarvita.

## 2 Testiaineisto ja havainnot

| Taso | Geometria | SRID | Kohteita | Kentät |
|---|---|---|---|---|
| `kaavarajaus` | MultiPolygon | 3878 (ETRS-GK24) | 1 | `kaavan_nimi` = *Eteläinen vaiheyleiskaava 2025-2029*, `kunnan_kaava_nro` = *yk053* |
| `kaava_aluevaraukset` | MultiPolygon | 3878 | 15 (14 eri otsikkoa) | `kaavamaarays_otsikko`, `kaavamaarays_teksti` |
| `kaava_taydentavat_aluekohteet` | MultiPolygon | 3878 | 9 | samat |
| `kaava_viivakohteet` | MultiLineString | 3878 | 6 | samat |
| `kaava_pistekohteet` | MultiPoint | 3878 | 8 | samat |

Havainnot, jotka suunnitelman on ratkaistava:

1. **Sama määräys usealla kohteella.** *KESKUSTATOIMINTOJEN JA VIRKISTYKSEN SEKOITTUNUT ALUE* on
   kahdella aluevarauksella (fid 3 ja 15). Tekstit eroavat **yhdellä merkillä**: fid 15:ltä puuttuu
   loppupiste. Ryhmittely ei siis voi perustua pelkkään tarkkaan tekstivertailuun eikä pelkkään
   otsikkoon; lähes samat on näytettävä käyttäjälle päätettäviksi (luku 4.2).
2. **Otsikoissa on rivinvaihtoja** (PDF-kopioinnin jälki, esim. `ASUMISEN JA VIRKISTYKSEN
   SEKOITTUNUT\nALUE`) ja **teksteissä rivinvaihtoja ja tavutusjälkiä** (`vapaaajan`).
   Nykyinen normalisointi (`core/ingest.py`) ja sen erolista hoitavat nämä; ryhmittely tehdään
   normalisoidulla tekstillä.
3. **Määräykset ilman tekstiä:** aluevarauksista 3 (*PUOLUSTUSVOIMIEN ALUE*, *VESIALUE*,
   *SELVITYSALUE*), täydentävistä 1, viivoista 4 ja pisteistä 3. Nämä muunnetaan pelkän otsikon
   perusteella kuten nyt (esim. VESIALUE).
4. **Otsikko, joka sopii sekä alueelle että kohteelle** (*LUONNONSUOJELUALUE TAI -KOHDE*,
   *PALVELUJEN JA TYÖPAIKKOJEN SEKOITTUNUT ALUE TAI KOHDE*). Jos sama otsikko esiintyy eri
   geometriatyypeillä, ryhmiä on oltava yksi kohdetyyppiä kohden (Arho, luku 3.3), ja pisteeltä
   puuttuu pääkäyttötarkoitus (Ryhti).
5. **Täydentävät aluekohteet tarvitsevat osa-alueen.** Ryhti vaatii jokaiselle aluemaiselle
   kohteelle pääkäyttötarkoituksen tai osa-alueen (`req-geom-areaobject-additionalinfo-mainuseclass-section-area-mandatory`).
   Täydentävät aluekohteet eivät ole aluevarauksia, joten niiden ryhmiin tarvitaan `osaAlue`.
   Nykyinen sääntö R-08 tarkistaa tämän, kun geometriatyyppi tiedetään; nyt se tiedetään tasosta.
6. **Aluevarausten on peitettävä kaava-alue eivätkä ne saa leikata toisiaan** (Ryhdin säännöt
   `req-geom-spatialplan-area-reservation-cover` ja `…-area-reservation-prohibited-cutting`).
   Aineiston topologia on tarkistettava ennen vientiä (luku 4.5).
7. **Kaavan tiedot puuttuvat aineistosta** lukuun ottamatta nimeä ja kunnan kaavanumeroa:
   kaavalaji, elinkaaren tila, oikeusvaikutteisuus, mittakaava ja kuvaus kysytään (luku 4.4).
8. **Koordinaattijärjestelmä 3878.** Ryhti hyväksyy sen (sallitut: 3067, 3873–3885, 4326), mutta
   Arhon taustapalvelu hylkää tuonnin, jos SRID ei ole sen `PROJECT_SRID` (oletus 3067; luku 3.3).
   Oletetaan, että Arhossa on käytössä 3067 (K-2): viennissä valitaan koordinaattijärjestelmä, ja
   avustaja muuntaa geometriat tarvittaessa.

**Termi kohdetyyppi.** Suunnitelma käyttää Arhon termiä **kohdetyyppi** (Arhon lomakkeella
*Kaavakohteen tyyppi*). Kohdetyypit ovat Arhon kaavakohdetasojen mukaiset: **aluevaraus**,
**osa-alue**, **viiva** ja **piste** (Arhon tasot *Aluevaraus*, *Osa-alue*, *Viivat*, *Pisteet*).
Testiaineiston täydentävät aluekohteet ovat kohdetyypiltään osa-alueita.

## 3 Vaatimukset koottuna

### 3.1 Ryhti: kaavan rakenne

Pohjana on nykyinen `synthetic_plan`, joka on läpäissyt Syken validoinnin. Siitä vaihdetaan
synteettiset geometriat ja ryhmät todellisiin:

| Kenttä | Lähde |
|---|---|
| `planKey` | pysyvä UUID (luku 4.6) |
| `lifeCycleStatus` | kaavan tiedot (oletus 03 valmistelu, kuten nyt) |
| `legalEffectOfLocalMasterPlans` | kaavan tiedot (yleiskaava; oletus oikeusvaikutteinen `oikeusvaik_YK/code/1`) |
| `scale` | kaavan tiedot |
| `geographicalArea` | aluerajaustaso (`srid` + GeoJSON) |
| `planDescription` | kaavan tiedot (oletus kaavan nimi ja kunnan kaavanumero) |
| `planObjects[]` | kohdetasot: `planObjectKey`, `lifeCycleStatus` (= kaavan), `undergroundStatus` (oletus `RY_MaanalaisuudenLaji/code/01`), `geometry`, valinnaisesti `name`, `description`, `objectNumber` |
| `planRegulationGroups[]` | nykyinen `group_json` |
| `generalRegulationGroups[]` | valinnaiset yleismääräykset (luku 4.4) |
| `planRegulationGroupRelations[]` | kohde ↔ ryhmä |

Validoinnin kaavalaji (`planType`) ja kunta (`administrativeAreaIdentifiers`, 837) annetaan
rajapinnan parametreina kuten nyt.

### 3.2 Ryhti: geometria- ja kytkentäsäännöt

Arhon sääntöluettelosta (tunnisteet Ryhdin):

| Ryhdin sääntö | Sisältö | Avustajan tarkistus |
|---|---|---|
| `req-spatialplanobject-spatialplanregulationgroup-not-empty` | kohteella vähintään yksi ryhmä | kokoamisessa |
| `req-spatialplanregulationgroup-spatialplanobject-not-empty` | ryhmällä vähintään yksi kohde | kokoamisessa (käyttämättömät ryhmät jätetään pois) |
| `req-spatialplanregulationgrouprelations-key-not-found` | kytkentöjen avaimet löytyvät | viejässä |
| `req-geom-areaobject-additionalinfo-mainuseclass-section-area -mandatory` | aluemaisella kohteella pääkäyttötarkoitus tai osa-alue | R-08 tason kohdetyypin mukaan |
| `req-geom-codelist-additionalinfotype-mainuseclass-section-area` | ne vain aluemaisille | R-08 |
| `req-geom-spatialplan-area-reservation-cover` | aluevaraukset peittävät kaava-alueen | topologia (QGIS) |
| `req-geom-spatialplanobject-spatialplanregulationtype-area-reservation-prohibited-cutting` | aluevaraukset eivät leikkaa toisiaan | topologia (QGIS) |
| `req-geom-spatialplan-spatialplanobject-prohibited-cutting` | kohteet kaava-alueen sisällä | topologia (QGIS) |
| `req-geom-coord-system-not-allowed`, `req-geom-plansrid-mismatch` | sallittu ja yhtenäinen SRID | viejässä |
| `req-geom-is-valid-detail`, `req-geom-self-intersection-prohibited`, `req-geom-unity-area` ym. | kelvollinen geometria | QGIS (`QgsGeometry.validateGeometry`) |
| `req-geom-2d-z-value-not-allowed`, `req-geom-secondary-coordinates-not-allowed` | ei Z-arvoja eikä toistuvia pisteitä | viejä pudottaa Z:n ja toistuvat pisteet pyöristyksen jälkeen ja kertoo siitä |

Peittävyyden ja leikkaamisen toleranssia Ryhti ei kerro. Se selvitetään Syken testiympäristössä
testiaineistolla (pieni rako ja pieni päällekkäisyys), ja tulos kirjataan tietopohjaan
(`knowledge/ryhti/`) päivämäärineen kuten ristiriidat (ADR-0024).

**Tulos 14.12.2026 (T-26):** toleranssi on noin 1 cm leveys (9 mm hyväksytään, 10 mm
hylätään), peittävyyssääntöä ei sovelleta vaiheyleiskaavaan, ja Syken peittävyystarkistus
reagoi moniosaisiin aluevarauksiin ja kohteiden järjestykseen. Ks.
[`knowledge/ryhti/geometria.yaml`](../knowledge/ryhti/geometria.yaml) ja osan 4C suunnitelma
[suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md).

### 3.3 Arho: mitä tuonti edellyttää

Arhon taustapalvelun deserialisoija (`deserializer.py`, `cd05b8c`) määrää, miten Ryhti-JSON
latautuu Arhoon. Havainnot ja niistä seuraavat vaatimukset:

| Arhon toiminta | Seuraus avustajalle |
|---|---|
| SRID:n on oltava `PROJECT_SRID` (ympäristömuuttuja, oletus 3067), muuten tuonti keskeytyy virheeseen *Unsupported SRID* | viennissä valitaan koordinaattijärjestelmä (oletus 3067, K-2); geometriat muunnetaan QGISissa |
| Aluemainen kohde on kohdetyypiltään *aluevaraus* (`LandUseArea`), jos jollakin sen ryhmällä on lisätieto `paakayttotarkoitus`, muuten *osa-alue* (`OtherArea`) | tason kohdetyyppi (aluevaraus / osa-alue) ja ryhmän lisätieto on pidettävä johdonmukaisina (sääntö luvussa 6) |
| Ryhmän tyyppi (aluevaraus-, osa-alue-, viiva- tai pistemääräykset; Arhon *Kaavamääräysryhmän tyyppi*) päätellään sen kohteiden **enemmistöstä** | sama otsikko eri kohdetyypeillä → eri ryhmät (luku 4.2), muuten osa kohteista päätyy Arhossa väärän tyyppiseen ryhmään |
| Ryhti-avaimet (`planKey`, `planObjectKey`, ryhmien ja määräysten avaimet) tallentuvat Arhon tunnisteiksi; sama `planKey` uudelleen → *Plan already exists* ja korvausmahdollisuus | pysyvät UUID:t (luku 4.6), jotta uudelleentuonti korvaa saman kaavan |
| Kaavan nimi tulee tuontidialogista, ei JSONista; `planDescription` tallentuu kuvaukseksi | nimi ohjeistetaan käyttäjälle; kuvaukseen kaavan nimi ja numero |
| Tuonti vaatii aktiivisen kaava-asian (`plan_matter_id`) | käyttöohje: kaava-asia luodaan Arhossa ensin |
| `colorNumber` ei tuonnissa; aikaväliarvot (`TimePeriodDateOnly`) ja tunnistearvot ohitetaan (TODO Arhossa) | Arho-huomio käyttäjälle, jos ryhmässä on niitä; ei estä vientiä |
| Yksiosaiset geometriat muunnetaan moniosaisiksi | ei vaatimusta; viedään sellaisenaan |

**Tuo kaavakohteita** (`import_features_form.py`, `cd05b8c`): käyttäjä valitsee lähdetason,
kohdetason, **nimen ja kuvauksen kentät** sekä yhden joukon kaavamääräysryhmiä, jotka liitetään
**kaikkiin** tuotaviin kohteisiin. Kohdekohtaista ryhmävalintaa kentän perusteella koodissa ei ole
(vahvistettu, K-1). Siksi useita ryhmiä sisältävä taso tuodaan Arhoon ryhmä kerrallaan (luku 7.2).

## 4 Työnkulku

Uusi telakan näkymä **Kaava aineistosta** (työnimi). Vaiheet ovat ohjattuja, ja jokaisen vaiheen
tila tallentuu muunnosprojektiin (`*.kma.json`), joten työn voi keskeyttää ja ajaa uudelleen,
kun aineisto muuttuu.

```text
1 Tasot ja kentät → 2 Kaavamääräykset koottuna → 3 Muunnos ja tarkistus (nykyinen telakka)
  → 4 Kaavan tiedot → 5 Geometriatarkistukset → 6 Vienti → 7 Validointi
```

### 4.1 Tasot ja kentät

- **Aluerajaus:** taso, kaavan nimen kenttä, kaavanumeron kenttä (testiaineistossa
  `kaavan_nimi`, `kunnan_kaava_nro`). Tasolla saa olla vain yksi kohde (tai valittu kohde).
- **Kohdetasot** (yksi tai useampi), kullekin:
  - **kohdetyyppi**: *aluevaraus*, *osa-alue*, *viiva* tai *piste* (Arhon kohdetyypit).
    Oletus päätellään geometriasta; aluetasoilla käyttäjä valitsee aluevarauksen tai osa-alueen.
  - **kaavamääräyksen otsikon kenttä** (pakollinen) ja **määräystekstin kenttä** (valinnainen);
    oletuksena kentät, joiden nimessä on *otsikko* ja *teksti* tai *maarays*;
  - valinnaisesti **kirjaintunnuksen kenttä**, **kaavakohteen nimen kenttä** ja **kuvauksen
    kenttä** (Arhon *Tuo kaavakohteita* -toiminnon tapaan). Ilman nimikenttää kohteelle ei anneta
    nimeä (`name` jätetään pois), mutta nimen antamisen on oltava mahdollista (K-6);
  - "vain valitut kohteet".
- **Moniosaiset kohteet** (MultiPolygon, MultiLineString, MultiPoint) viedään sellaisenaan: yksi
  lähdekohde on yksi kaavakohde, joka voi koostua useasta osasta (K-9).
- **Myöhemmin (K-7):** aluerajaustasolta voidaan valita yleismääräysten otsikko- ja tekstikentät.
- Asetukset tallentuvat muunnosprojektiin tason lähteenä (polku, taso, kentät, kohdetyyppi), ei
  QGIS-projektiin, jotta CLI voi ajaa saman.

### 4.2 Kaavamääräykset koottuna

Kohteet ryhmitellään avaimella **(kohdetyyppi, normalisoitu otsikko, normalisoitu teksti)**.
Jokaisesta ryhmästä tulee yksi määräysyksikkö (`SourceUnit`), jolla on lista kohteista.

- **Kohdetyyppi** = tason kohdetyyppi (aluevaraus, osa-alue, viiva, piste). Sama otsikko ja
  teksti eri kohdetyypeillä on eri ryhmä (Arho, luku 3.3); käyttäjälle näytetään huomio, ja toinen ryhmä saa
  muunnoksen pohjaksi ensimmäisen tuloksen.
- **Lähes samat:** sama otsikko, mutta tekstit eroavat vähän (esim. vain välimerkit, välilyönnit
  tai muutama merkki) → **tulkintakysymys** (uusi kysymystyyppi, esim. K16 *Yhdistetäänkö?*), joka
  näyttää eron korostettuna. Vaihtoehdot: *erilliset ryhmät* / *yksi ryhmä tekstillä A* / *yksi
  ryhmä tekstillä B*. Koska teksti on koskematon, yhdistäminen tarkoittaa toisen tekstin
  valitsemista, ja valinta kirjataan päätöslokiin. Oletuksena erilliset, mutta yhdistämistä
  kysytään aina (K-4).
- **Sama otsikko, selvästi eri teksti** → erilliset ryhmät, ilman kysymystä; otsikkoon ei lisätä
  mitään automaattisesti, mutta näkymä kertoo, että samalla otsikolla on useita ryhmiä.
- **Tyhjä otsikko** → kohde näytetään virheenä (kohteelta puuttuisi ryhmä).

Näkymä: taulukko *otsikko · kohdetyyppi · kohteita · teksti (alku) · tila*, ja rivin
valinta valitsee kohteet kartalla.

### 4.3 Muunnos ja tarkistus

Yksiköt menevät **nykyiseen telakkaan** sellaisenaan: sääntöpohjainen muunnos, hyväksytyt
muunnokset, valinnainen kielimalli kustannusarvioineen, kortit, tulkintakysymykset, muokkaus ja
käyttäjän versiot. Uutta:

- **Geometriatyyppi on tiedossa** (`geometry_hint` / `geometry_types` tasosta), joten säännöt R-08
  ja R-12 toimivat ilman arvausta, ja kielimalli saa geometriatyypin kontekstiksi.
- **Kohdetyypin vaatimukset** muunnokseen: aluevarausryhmälle ehdotetaan pääkäyttötarkoitusta,
  osa-alueryhmälle lisätietoa osa-alue (jos ehdotuksessa ei ole kumpaakaan, avustaja lisää ja kertoo),
  viivoilta ja pisteiltä ne poistetaan (nykyinen automaattinen korjaus).
- **Aiempien muunnosten käyttö:** jos käyttäjällä on jo muunnosprojekteja samoista määräyksistä
  (kuten testiaineiston kansiossa), ne voidaan valita pohjaksi (`--projekti`-toiminnon tapaan);
  täsmäys otsikolla ja tekstin tiivisteellä.
- Kohdemäärä näkyy kortissa ("14 kohdetta"), ja kortista voi valita kohteet kartalla.

### 4.4 Kaavan tiedot

Lomake, joka täytetään aineistosta ja oletuksista:

| Tieto | Oletus |
|---|---|
| Kaavan nimi, kunnan kaavanumero | aluerajaustason kentistä |
| Kaavalaji (`planType`, RY_Kaavalaji) | valinta koodiston yleiskaavalajeista (koodit luetaan tietopohjasta, ei kovakoodata); ehdotus nimen perusteella (*vaiheyleiskaava*, *osayleiskaava* …), käyttäjä vahvistaa. Testikaavalle vaiheyleiskaava tai osayleiskaava (K-3) |
| Elinkaaren tila (kaava ja kohteet) | 03 valmistelu |
| Oikeusvaikutteisuus | oikeusvaikutteinen |
| Mittakaava | 8 000 (K-3; muutettavissa) |
| Koordinaattijärjestelmä (vienti) | 3067 (K-2); valittavissa Ryhdin sallimista (3067, 3873–3885) |
| Maanalaisuus | maanpäällinen |
| Kunta | 837 Tampere (asetuksista) |
| Kuvaus | kaavan nimi ja numero |
| Yleismääräykset | **ei ensimmäisessä versiossa** (K-7). Malli ja viejä varautuvat `generalRegulationGroups`-osaan; myöhemmin yleismääräykset luetaan kaavarajaustason otsikko- ja tekstikentistä ja muunnetaan nykyisellä yleismääräysmuunnoksella |
| Kaavoitusteemat | **ei ensimmäisessä versiossa** (K-7). Yleis- ja kaavamääräyksiin voi liittyä useita omia teemoja, jotka eroavat Ryhdin kaavoitusteemoista osittain tai kokonaan; teemojen muunnos toteutetaan yleismääräysten jälkeen |

### 4.5 Geometriatarkistukset (QGIS)

Tehdään `linking`-moduulissa QGISin geometriatyökaluilla taustatehtävänä:

1. kelvollisuus (`validateGeometry`), itseleikkaukset, Z-arvot, tyhjät ja hyvin pienet osat;
2. aluevarausten keskinäiset päällekkäisyydet (pinta-ala yli toleranssin);
3. aluevarausten peittävyys: aukot (rajaus − aluevarausten yhdiste) ja ylitykset (yhdiste −
   rajaus);
4. kaikkien kohteiden sijainti aluerajauksen sisällä;
5. tiedoksi: osa-alueet, jotka eivät ole minkään aluevarauksen päällä.

Tulos näytetään luettelona (*virhe / varoitus · taso · kohde · kuvaus*) ja väliaikaisena
karttatasona (*Ryhti-tarkistus: aukot ja päällekkäisyydet*). Rivin valinta kohdistaa kartan.
Vienti on mahdollinen myös virheiden kanssa (Ryhti-JSONin voi silti validoida), mutta
viestissä kerrotaan, että Ryhti hylkää sen. Yksiselitteiset korjaukset (toistuvien pisteiden ja
Z:n poisto) tehdään viennissä; geometrian muokkausta lähdetasoon ei tehdä.

### 4.6 Vienti

Ytimen uusi viejä kokoaa `Plan`-JSONin. Geometriat tulevat ytimelle GeoJSON-sanakirjoina, jotka
QGIS-osa on jo muuntanut kohde-SRID:hen (ydin ei tuo QGISia).

- **Koordinaattijärjestelmä valitaan viennissä** (K-2). Oletus on 3067, koska Arhossa oletetaan
  olevan käytössä 3067 ja Ryhti hyväksyy sen. Vaihtoehtoina ovat muut Ryhdin sallimat
  järjestelmät (3873–3885, esim. lähdetason 3878). Jos lähdetasojen järjestelmä on eri, QGIS-osa
  muuntaa geometriat (`QgsCoordinateTransform`) ennen kokoamista, ja kaikki geometriat
  (aluerajaus ja kohteet) viedään samassa järjestelmässä (Ryhdin `req-geom-plansrid-mismatch`).
  Muunnos tehdään ennen geometriatarkistuksia, jotta tarkistukset koskevat vietäviä
  geometrioita. Jos valinta ei ole 3067, raportti antaa Arho-huomion.

- **Pysyvät avaimet:** `uuid5(projektin nimiavaruus, …)`: kaava (`plan`), kohde (`taso/fid`),
  ryhmä (yksikön avain, kuten nyt). Sama aineisto → samat avaimet → Arhon uudelleentuonti korvaa
  ja Syken tulokset ovat vertailukelpoisia. Jos fid ei ole pysyvä (esim. shapefile), avain
  muodostetaan geometriasta ja ominaisuuksista, ja käyttäjälle kerrotaan.
- **Koordinaatit** pyöristetään millimetreihin, ja pyöristyksen jälkeen toistuvat pisteet
  poistetaan.
- **Ryhmänumerot** (`groupNumber`) juoksevina kohdetyyppien järjestyksessä: aluevaraukset,
  osa-alueet, viivat, pisteet.
- **Kohdenumero** (`objectNumber`) tasoittain juoksevana (valinnainen).

Tulosteet:

| Tuloste | Sisältö |
|---|---|
| `<kaava>.ryhti.json` | koko kaavasuunnitelma valitussa koordinaattijärjestelmässä (oletus 3067); sama tiedosto validoidaan Sykellä ja tuodaan Arhoon *Tuo kaavasuunnitelma* -toiminnolla |
| `<kaava>.kma.json` | muunnosprojekti tasoasetuksineen ja kaavan tietoineen |
| `<kaava>_raportti.md/.html` | nykyinen raportti + kaavan tiedot, ryhmät kohdemäärineen, geometriatarkistukset ja Arho-huomiot |
| `<kaava>_kytketty.gpkg` + `_kytkenta.csv` | lähdekohteet, joille lisätty `kma_ryhma_avain`, `kma_ryhma_otsikko`, `kma_kohde_avain` (luku 9 vaihtoehto a) |
| `<kaava>.arho.yaml` (valinnainen) | Arhon kirjasto, kategoriana kaavan nimi (luku 7.2) |

### 4.7 Validointi

1. **Skeema:** Ryhdin `Plan`-skeema (laajennetaan nykyinen ryhmäskeema koko kaavaan).
2. **Paikalliset säännöt:** nykyiset ryhmäsäännöt + uudet kaavatason säännöt (luku 6).
3. **Syke** (oma avain): koko kaava todellisine geometrioineen nykyisellä
   `validation/syke_public_api.validate_plan`-funktiolla, `planType` kaavan tiedoista. Geometria-
   ja kytkentävirheitä **ei enää suodateta pois** kuten synteettisessä kaavassa. Löydökset
   kohdistetaan avaimen perusteella takaisin tasoon ja kohteeseen tai ryhmään, ja kohteen voi
   valita kartalta.

## 5 Arkkitehtuuri ja muutokset koodiin

Ydin pysyy ilman QGISia (arkkitehtuurisääntö 1). Tasojen luku, koordinaattimuunnos ja topologia
ovat QGIS-osassa; kokoaminen, ryhmittely, säännöt ja viejä ytimessä.

| Osa | Muutos |
|---|---|
| `core/model.py` | `PlanSource` (aluerajaus ja kohdetasot: polku, taso, kentät, kohdetyyppi), `PlanInfo` (kaavan tiedot ja viennin koordinaattijärjestelmä), `PlanFeature` (tason tunniste, fid, kohdetyyppi, geometria GeoJSONina, nimi, kuvaus, yksikön avain); `SourceUnit` saa kohdeluettelon. Vanhat `*.kma.json`-tiedostot latautuvat ennallaan. |
| `core/plan.py` (uusi) | ryhmittely (luku 4.2), lähes samojen tunnistus ja kysymykset, kohdetyypin vaatimukset, pysyvät avaimet |
| `core/rules` | uudet kaavatason säännöt (luku 6); R-08 ja R-12 käyttävät tason kohdetyyppiä |
| `exporters/ryhti_plan.py` (uusi) | koko `Plan` (käyttää nykyistä `group_json`ia); `synthetic_plan` jää ryhmätarkistukseen |
| `exporters/report.py` | kaavaluku, kohdemäärät, geometriatarkistukset, Arho-huomiot |
| `validation/schema.py` | `Plan`-skeema |
| `linking/` (QGIS) | tasojen luku ja muunnos GeoJSONiksi, SRID-muunnos, topologiatarkistukset, kytketty GeoPackage, kohdistus kartalla |
| `plugin/` | näkymä *Kaava aineistosta*: vaiheet 4.1–4.7; logiikka `core/workflow.py`:ssä testattavasti kuten nyt (ADR-0017) |
| `cli.py` | `kma kaava <asetukset.yaml>`: lukee GeoPackagen ilman QGISia (stdlib `sqlite3` + pieni GPKG/WKB-lukija pisteille, viivoille ja alueille), muuntaa, vie ja validoi. Ilman QGISia ei koordinaattimuunnosta eikä topologiaa: CLI vie lähdetason järjestelmässä (sen on oltava Ryhdin sallima), topologia jää Syken tarkistettavaksi, ja CLI kertoo molemmista. Koordinaattijärjestelmän vaihto tehdään QGISissa. |

Uusia riippuvuuksia ei tarvita.

## 6 Uudet säännöt

Perusteena Ryhdin säännöt (ADR-0024). Arhon vaatimukset ovat oma luokkansa **Arho-huomio**: ne
eivät ole Ryhdin virheitä eivätkä estä vientiä, mutta ne näytetään, kun käyttäjä on valinnut
Arho-yhteensopivuuden.

| Sääntö | Peruste | Vakavuus |
|---|---|---|
| Kohteella on ryhmä; ryhmällä on kohde | Ryhti (luku 3.2) | virhe |
| Aluemaisen kohteen ryhmissä pääkäyttötarkoitus tai osa-alue | Ryhti | virhe |
| Pääkäyttötarkoitus tai osa-alue vain aluemaisella kohteella | Ryhti (nykyinen R-08) | virhe, automaattinen korjaus |
| Aluevaraukset eivät leikkaa toisiaan ja peittävät kaava-alueen | Ryhti | virhe (QGIS) |
| Kohteet kaava-alueen sisällä | Ryhti | virhe (QGIS) |
| Sallittu ja yhtenäinen SRID, kelvolliset geometriat | Ryhti | virhe |
| Kohdetyypiltään aluevarauksen ryhmällä on pääkäyttötarkoitus; osa-alueen ryhmällä ei | aineiston johdonmukaisuus ja Arhon kohdetyyppi | varoitus |
| Ryhmä vain yhdelle kohdetyypille | Arho | Arho-huomio |
| Viennin koordinaattijärjestelmä ≠ 3067 (Arhon oletettu `PROJECT_SRID`) | Arho | Arho-huomio |
| `colorNumber` tai aikaväliarvo ryhmässä | Arho ei tuo niitä | Arho-huomio |

## 7 Arho-yhteensopivuus: kolme polkua

### 7.1 Suositus: *Tuo kaavasuunnitelma*

Arhon *Tuo kaavasuunnitelma* tuo valmiin Ryhti-JSON-tiedoston. Tiedoston tuottaa
kaavamääräysavustaja:

1. Avustaja vie `<kaava>.ryhti.json` koordinaattijärjestelmässä 3067 (oletus, K-2).
2. Arhossa käyttäjä luo tai valitsee kaava-asian ja tuo tiedoston *Tuo kaavasuunnitelma*
   -toiminnolla (nimi annetaan dialogissa).
3. Arho luo kaavan, aluevaraukset, osa-alueet, viivat, pisteet, ryhmät ja yleismääräykset
   kerralla, ja Arhon oma validointi on käytettävissä.

Tämä on ainoa polku, jossa kohde–ryhmä-kytkennät siirtyvät Arhoon automaattisesti. Toimivuus
testataan Tampereen Arho-ympäristössä (käyttäjän tehtävä, vaihe 6; ADR-0012).

### 7.2 Varapolku: kirjasto ja *Tuo kaavakohteita*

Jos kaavasuunnitelman tuonti ei ole käytettävissä (esim. kaava on jo Arhossa ja siihen lisätään
kohteita):

1. Avustaja vie ryhmät Arhon kirjastoksi (`*.arho.yaml`, nykyinen viejä) ja kytketyn
   GeoPackagen, jossa jokaisella kohteella on ryhmän avain ja otsikko.
2. Avustajan näkymässä on ryhmäluettelo, jonka rivi **valitsee ryhmän kohteet** kytketyltä
   tasolta.
3. Käyttäjä ajaa Arhon *Tuo kaavakohteita* -toiminnon "vain valitut kohteet" -valinnalla,
   valitsee kohdetason ryhmän kohdetyypin mukaan, valitsee tarvittaessa nimen ja kuvauksen
   kentät ja valitsee kirjastosta saman ryhmän. Toistetaan ryhmä kerrallaan.

Testiaineistossa ryhmiä on noin 35, joten polku on työläs ja virhealtis; se on vain varapolku.

### 7.3 Ehdotus Gispolle (vaihe 6)

*Tuo kaavakohteita* -toimintoon kenttä, josta kaavamääräysryhmä luetaan kohteittain (ryhmän
avain tai otsikko → kirjaston tai kaavan ryhmä). Silloin avustajan kytketty GeoPackage ja kirjasto
riittäisivät yhden tuonnin ajoon. Ehdotus kirjataan, ei toteuteta (ei muutoksia Arhoon).

## 8 Käyttöliittymä (luonnos)

```text
┌ Kaava aineistosta ─────────────────────────────────────────────┐
│ 1 Tasot  2 Määräykset  3 Muunnos  4 Kaava  5 Tarkistus  6 Vienti│
├────────────────────────────────────────────────────────────────┤
│ Aluerajaus: [kaavarajaus ▾]  Nimi: [kaavan_nimi ▾]  Nro: [kunnan_kaava_nro ▾]
│ Kohdetasot:                                         [+ Lisää taso]
│  Taso                    Kohdetyyppi    Otsikko            Teksti
│  kaava_aluevaraukset     [Aluevaraus ▾] [kaavamaarays_otsikko ▾] [kaavamaarays_teksti ▾]
│  kaava_taydentavat_...   [Osa-alue ▾]   [kaavamaarays_otsikko ▾] [kaavamaarays_teksti ▾]
│  kaava_viivakohteet      Viiva          …
│  kaava_pistekohteet      Piste          …
│                                         [Kokoa kaavamääräykset →]
└────────────────────────────────────────────────────────────────┘
```

Vaiheessa 2 taulukko ryhmistä ja kysymykset lähes samoista; vaiheessa 3 nykyinen kortti- ja
muokkausnäkymä; vaiheessa 5 tarkistusluettelo ja karttataso; vaiheessa 6 koordinaattijärjestelmän valinta
(oletus 3067), tulosteiden valinta (Ryhti-JSON, raportti, kytketty taso, Arho-kirjasto) ja
Syke-validointi.

## 9 Testaus

- **Yksikkötestit (CI, ilman QGISia):** ryhmittely (fid 3 ja 15: lähes samat → kysymys),
  kohdetyypin vaatimukset, pysyvät avaimet, viejä (skeema), säännöt läpäisevin ja hylkäävin tapauksin,
  GPKG/WKB-lukija. Testiaineisto tallennetaan `tests/data/`-kansioon (K-8).
- **Kultainen tulos:** testiaineiston `*.ryhti.json`, jonka käyttäjä on hyväksynyt; muutokset
  näkyvät erona.
- **Syke (live, `-m live`):** testiaineiston kaava läpäisee validoinnin; toleranssikokeet
  (luku 3.2).
- **QGIS-savutesti:** tasojen luku, koordinaattimuunnos 3878 → 3067 (ja vienti valinnalla 3878
  ilman muunnosta), topologiatarkistukset, kytketty GeoPackage.
- **Arho (käyttäjän tehtävä):** 3067:ssä viety `<kaava>.ryhti.json` latautuu Arhoon, kohteet ovat oikeilla
  tasoilla ja ryhmät oikean tyyppisiä.

## 10 Vaiheistus

| Osa | Sisältö | Hyväksymiskriteeri | Arvio |
|---|---|---|---|
| **4A Ydin ja CLI** | malli, ryhmittely ja lähes samat, kohdetyypin vaatimukset, uudet säännöt, `Plan`-viejä ja -skeema, GPKG-lukija, `kma kaava` | testiaineiston kaava läpäisee skeeman, paikalliset säännöt ja Syken validoinnin komentoriviltä | 1,5–2 vk |
| **4B Telakan näkymä** | vaiheet 4.1–4.4 ja 4.6–4.7 QGISissa nykyisen telakan päälle, koordinaattijärjestelmän valinta ja muunnos viennissä, kohteiden valinta kartalla | paikkatietoasiantuntija tekee testiaineistosta validoidun kaavan QGISissa ilman kehittäjää | 1,5–2 vk |
| **4C Geometria** | topologiatarkistukset, karttataso, kytketty GeoPackage, Syken löydösten kohdistus kohteisiin; tarkennettu suunnitelma [suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md) (14.12.2026; kytketty GeoPackage ehdotetaan 4D:hen) | tahallaan rikotun aineiston virheet löytyvät ja ne voi paikantaa kartalla | 1 vk |
| **4D Arho** | Arho-huomiot, kirjasto ja ryhmän kohteiden valinta, ohje, Gispo-ehdotus | tiedosto latautuu Tampereen Arhoon (käyttäjän testi) | 0,5–1 vk + käyttäjän testi |

Yhteensä noin 4,5–6 kehitysviikkoa (toteutussuunnitelman vaiheen 4 arvio 3–5 vk + Arho-osa).
Palaute 4B:n jälkeen ohjaa 4C:tä ja 4D:tä. Vaihe 4 aloitetaan ennen vaiheen 3
käyttöliittymäpalautetta (K-10).

**Jatkokehitys (ei vaiheessa 4, K-7):** ensin yleismääräysten luku kaavarajaustasolta ja niiden
muunnos (`generalRegulationGroups`), sen jälkeen kaavoitusteemojen muunnos: yleis- ja
kaavamääräyksen useat omat teemat Ryhdin kaavoitusteemoiksi (`planThemes`), kun ne eroavat
Ryhdin teemoista osittain tai kokonaan. Yleismääräysten suunnitelma:
[suunnitelma_yleismaaraykset_paikkatietoaineistosta.md](suunnitelma_yleismaaraykset_paikkatietoaineistosta.md)
(15.12.2026).

## 11 Riskit

| Riski | Hallinta |
|---|---|
| Ryhdin peittävyystoleranssi on tiukka, ja digitoitu aineisto ei läpäise | toleranssi selvitetään Syken testiympäristössä 4A:ssa; tarkistus näyttää raot ennen vientiä |
| Tampereen Arhon `PROJECT_SRID` ei olekaan 3067, tai tuontitoiminto eroaa luetusta koodista | koordinaattijärjestelmä valittavana viennissä; Arho-testi käyttäjän tehtävänä ennen 4D:n valmistumista |
| Lähes samojen tunnistus yhdistää eri määräykset | ei automaattista yhdistämistä; aina tulkintakysymys ja ero näkyvissä |
| Suuri aineisto (tuhansia kohteita) hidastaa | kokoaminen ja tarkistus taustatehtävinä (`QgsTask`); muunnos tehdään ryhmittäin, ei kohteittain |
| Kohteiden fid muuttuu aineiston muokkauksessa | avain fid:stä vain pysyvillä tunnisteilla; muuten varoitus |

## 12 Kysymykset käyttäjälle

### 12.1 Päätetyt (6.12.2026)

| # | Kysymys | Käyttäjän vastaus |
|---|---|---|
| K-1 | Mitä kenttiä Arhon *Tuo kaavakohteita* -toiminnossa valitaan? | kaavakohteen **nimen** ja **kuvauksen** kentät (vastaa koodia `cd05b8c`). Ryhmää ei voi valita kentästä → polku 7.1 ensisijainen, 7.3 ehdotukseksi Gispolle. |
| K-2 | Mikä koordinaattijärjestelmä Arhossa on? | oletetaan 3067. Avustajassa valitaan viennissä käytettävä koordinaattijärjestelmä, ja geometriat muunnetaan tarvittaessa (luku 4.6). |
| K-3 | Testikaavan kaavalaji, elinkaari, oikeusvaikutteisuus ja mittakaava | kaavalaji vaiheyleiskaava tai osayleiskaava (valittavissa), elinkaaren tila valmistelu (03), oikeusvaikutteinen, mittakaava **1:8 000** |
| K-4 | Lähes samat tekstit (fid 3 ja 15, puuttuva piste) | oletuksena **erilliset ryhmät**, mutta avustaja **kysyy aina yhdistämistä** tulkintakysymyksellä (luku 4.2) |
| K-5 | Saavatko kaikki osa-alueet (testiaineiston täydentävät aluekohteet) lisätiedon *osa-alue*? | **kyllä**, avustaja lisää ja kertoo (luku 4.3) |
| K-6 | Annetaanko kaavakohteelle nimi (`name`)? | ei nimeä, ellei nimikenttää valita, mutta **nimen antamisen on oltava mahdollista** (nimikenttä tasolta, luku 4.1) |
| K-7 | Yleismääräykset | **ei aluksi**. Ne voivat tulla myöhemmin **kaavarajaustason mukana** (otsikko- ja tekstikentät). Yleismääräyksiin, kuten kaavamääräyksiinkin, voi liittyä **useita kaavoitusteemoja**, jotka voivat erota Ryhdin kaavoitusteemoista osittain tai kokonaan; niidenkin muunnos voidaan toteuttaa tulevaisuudessa. Järjestys: **ensin yleismääräysten muunnos, sitten teemat** (luku 4.4, jatkokehitys luvussa 10). |
| K-8 | Testiaineisto julkiseen säilöön | **kyllä**, tallennetaan `tests/data/`-kansioon |
| K-9 | Moniosaiset kohteet | **yksi kaavakohde, joka koostuu useasta osasta** (MultiPolygon, MultiLineString, MultiPoint); ei jaeta |
| K-10 | Milloin vaihe 4 aloitetaan? | **nyt**, ennen vaiheen 3 käyttöliittymäpalautetta |

Kaikki kysymykset on ratkaistu. Avoimia ovat vain Syken toleranssikokeet (luku 3.2) ja Arhon
latautumistesti (käyttäjän tehtävä, luku 9). Toleranssikokeet tehtiin 14.12.2026 (luku 3.2);
niistä seuraavat osan 4C kysymykset ovat sen omassa suunnitelmassa.
