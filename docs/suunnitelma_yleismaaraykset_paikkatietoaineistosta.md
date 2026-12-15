# Suunnitelma: yleismääräykset paikkatietoaineistosta

- Tila: **hyväksytty 15.12.2026**: käyttäjä hyväksyi suositukset K-1–K-9 (tehtävä T-46).
  **Osa Y1 toteutettu 15.12.2026** (versio 0.10.0, ADR-0025 *Toteutus Y1*); Syken testiympäristö
  hyväksyi testikaavan yleismääräyksineen 15.12.2026 (HTTP 200, ei havaintoja). **Osa Y2
  toteutettu 15.12.2026** (versio 0.10.1, ADR-0025 *Toteutus Y2*); kokeilu on käyttäjän tehtävä
  T-47.
- Tausta: kaavasuunnitelman paikkatietoaineistosta (ADR-0025) ensimmäinen versio ei vie
  yleismääräyksiä (päätös K-7, 6.12.2026). Saman päätöksen mukaan yleismääräykset tulevat
  myöhemmin **aluerajaustason mukana (otsikko- ja tekstikentät)**, ja niiden jälkeen
  kaavoitusteemat. Tämä suunnitelma koskee yleismääräyksiä; teemat ovat oma suunnitelmansa.
- Painotus: yleiskaavat. Yleiskaavassa on lähes aina yleismääräyksiä, joten ilman niitä koko
  kaavan Ryhti-JSON on puutteellinen.
- Ei edellytä Arhoa eikä kaavoittajia. Arhon latautumistesti (T-27) kattaa myöhemmin myös
  yleismääräykset, mutta se ei ole tämän työn hyväksymiskriteeri.

## 1 Nykytila

| Osa | Tila |
|---|---|
| Tekstimuunnos | Valmis. `ingest` tunnistaa *YLEISMÄÄRÄYKSET*-lohkon, `convert.propose_general` tekee yleismääräysryhmän (`kind: yleismaarays`), L-03 päättää pilkkomisen ja L-05 osaa alueista koskevan määräyksen (kysymys K3). `ingest.single_unit` osaa tehdä yksikön lajilla `yleismaarays`. |
| Säännöt | Valmiit: tyhjä ryhmä ja pääkäyttötarkoitus tai osa-alue yleismääräyksessä (Ryhti `req-generalregulationgroup-…-not-empty`, `req-codelist-generalregulationgroup-additionalinfotype-not-allowed`), R-16 kohdistus vain osaan merkinnöistä. |
| Viejä (`ryhti_json.group_json`) | Valmis: `generalRegulationGroupKey`, `titleOfPlanRegulation`, `planRegulations`, `planRecommendations`, `groupNumber`. |
| Kaava paikkatietoaineistosta | **Puuttuu.** Aluerajaukselta luetaan vain nimi ja numero (`BoundarySource`), `plan_checks.is_exported` hyväksyy vain kaavakohderyhmät, ja `ryhti_plan.plan_json` ei kirjoita `generalRegulationGroups`-osaa. Telakan *4 Kaava* kertoo, ettei yleismääräyksiä vielä viedä. |
| Testiaineisto | Aluerajauksella (`tests/data/kaavarajaus.gpkg`) on vain kentät `kaavan_nimi` ja `kunnan_kaava_nro`. |

## 2 Vaatimukset (ADR-0024)

Ryhti-skeema (`knowledge/ryhti/schema_2026-release-11.json`), `GeneralRegulationGroup`:

- pakolliset `generalRegulationGroupKey` (UUID) ja `titleOfPlanRegulation` (vähintään yksi kieli);
- `planRegulations`, `planRecommendations`, `groupNumber` valinnaisia.

Ryhdin validointisäännöt (`knowledge/ryhti/validation_messages.csv`):

- rivi 78: ryhmässä vähintään yksi kaavamääräys tai kaavasuositus;
- rivi 79: kaavamääräyksellä vähintään yksi kaavamääräyslaji;
- rivi 102: yleismääräys ei voi olla pääkäyttötarkoitus eikä osa-alue.

Kaavatietomalli: yleismääräysryhmä koskee koko kaava-aluetta, eikä sitä liitetä kaavakohteisiin
(ei `planRegulationGroupRelations`-kytkentää).

## 3 Ratkaisu

### 3.1 Lähde ja asetukset

Aluerajaustasolle kaksi uutta valinnaista kenttää (K-1):

```yaml
aluerajaus:
  tiedosto: kaavarajaus.gpkg
  nimikentta: kaavan_nimi
  numerokentta: kunnan_kaava_nro
  yleismaaraysotsikkokentta: yleismaaraykset_otsikko   # uusi, valinnainen
  yleismaaraystekstikentta: yleismaaraykset_teksti     # uusi, valinnainen
```

- Tekstikenttä riittää; ilman sitä yleismääräyksiä ei ole (nykyinen toiminta).
- Tyhjä otsikko → oletusotsikko *Yleismääräykset* ja huomio (K-3).
- Kenttien arvaus nimestä kuten kohdetasoilla (K-4): *yleismaarays* ja *otsikko* → otsikko,
  *yleismaarays* ilman *otsikkoa* → teksti.
- Asetukset kulkevat kuten nyt: muunnosprojekti (`BoundarySource`), *Vie asetukset…* /
  *Tuo asetukset…* ja `kma kaava`.

### 3.2 Muunnos

- Aluerajauksen teksti tehdään yksiköksi `ingest.single_unit(otsikko, teksti,
  kind="yleismaarays")` ja muunnetaan samassa `convert_units`-ajossa kuin kohteiden ryhmät.
  Tunnus jatkaa kohteiden yksiköiden numerointia (esim. `u015`).
- Teksti on VOOKA-tilassa koskematon. Pilkkominen kaavamääräyksiksi noudattaa linjausta L-03
  kuten tekstimuunnoksessa (K-2).
- Osaa alueista koskeva lause (L-05, kysymys K3) ja *Määräys vai suositus?* toimivat sellaisinaan.
- Kohdetyypin vaatimuksia (`apply_feature_type`) ei sovelleta; yleismääräyksellä ei ole kohteita.

### 3.3 Vienti ja tarkistukset

- `ryhti_plan.plan_json`: `generalRegulationGroups` kaikista vietävistä yleismääräysryhmistä;
  ei kytkentöjä kohteisiin. Ryhmänumerot jatkavat kaavamääräysryhmien numerointia (K-9).
- Avain: `uuid5(kaavan nimiavaruus, "yleismaarays/<n>")`, jotta uudelleenvienti antaa saman
  avaimen (kuten kaavan ja kohteiden avaimet).
- `plan_checks.is_exported` erotetaan kahdeksi: kohderyhmät (nykyinen, R-23 koskee vain niitä)
  ja yleismääräysryhmät. Tyhjä tai hylätty yleismääräysryhmä jää pois ja siitä kerrotaan.
- Raportti: uusi luku *Yleismääräykset* (otsikko, määräysten ja suositusten määrä).
- Paikallinen skeematarkistus ja Syken validointi kattavat ryhmän sellaisinaan.

### 3.4 Telakka (*Kaava aineistosta*)

| Vaihe | Muutos |
|---|---|
| 1 Tasot | Aluerajauksen riville kaksi kenttävalintaa: *Yleismääräysten otsikko* ja *Yleismääräysten teksti* (tyhjä = ei yleismääräyksiä). |
| 2 Määräykset | Taulukkoon rivi kohdetyypillä *Yleismääräys* ja kohdemäärällä *koko kaava-alue*. Rivin valinta näyttää aluerajauksen kartalla. |
| 3 Muunnos | Ei muutosta: kortit, kysymykset ja Ehdotus-välilehti toimivat yleismääräysryhmälle jo nyt. Muokkaa-välilehti toimii kuten tekstimuunnoksessa (K-5). |
| 4 Kaava | Teksti *Yleismääräyksiä … ei vielä viedä* korjataan: kerrotaan yleismääräysryhmien määrä ja lähdekentät. |
| 5 Geometria, 6 Vienti | Ei muutosta; vienti sisältää yleismääräykset. |
| Kaavakohdepohjat | *Tee pohjat muunnoksesta…* jättää yleismääräysryhmät pois, koska Arhon kirjastoissa ei ole yleismääräyksiä (K-7). |

## 4 Osat ja hyväksymiskriteerit

| Osa | Sisältö | Hyväksymiskriteeri | Arvio |
|---|---|---|---|
| **Y1 Ydin ja komentorivi** | asetukset, luku GeoPackagesta, muunnos, vienti, tarkistukset, raportti, testiaineisto, testit | `kma kaava` vie testiaineiston kaavan yleismääräyksineen; skeema, paikalliset säännöt ja Syken validointi hyväksyvät (Syke: tekoäly ajaa kehitysavaimella ja kirjaa päivän ja tuloksen) | 1–2 pv |
| **Y2 Telakka** | kenttävalinnat, taulukon rivi, kaavan tiedot, pohjat, käyttöohje, QGIS-savutesti | paikkatietoasiantuntija tekee testikaavan yleismääräyksineen QGISissa ilman kehittäjää (kokeilu, uusi T-tehtävä) | 1–2 pv |

Versio 0.10.0 (Y1) ja 0.10.1 (Y2). Toteutuksen jälkeen ADR-0025:een lisätään kohta
*Yleismääräykset* (tai uusi ADR, jos päätökset poikkeavat ADR-0025:stä).

## 5 Riskit

| Riski | Hallinta |
|---|---|
| Aineistossa yleismääräykset ovat muualla kuin aluerajauksella (erillinen taulu, asiakirja) | K-1 b myöhemmin; sillä välin tekstin voi muuntaa tekstimuunnoksena |
| Yksi tekstikenttä sisältää useita otsikoituja kokonaisuuksia | L-03 pilkkoo määräyksiksi; jos tarve on useampi ryhmä, K-1 b |
| Arho ei tuo yleismääräyksiä odotetusti | ei hyväksymiskriteeri; tarkistetaan T-27:ssä |
| Testiaineiston synteettinen teksti johtaa harhaan | merkitään synteettiseksi tiedostoon ja kenttään; korvataan todellisella, jos käyttäjä toimittaa (K-8) |

## 6 Kysymykset käyttäjälle (T-46)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Mistä yleismääräykset luetaan? | a) aluerajaustason otsikko- ja tekstikenttä, yksi yleismääräysryhmä; b) lisäksi erillinen taso tai taulu, jossa rivi on yksi yleismääräysryhmä; c) vain b | **a** nyt (K-7, 6.12.2026), b myöhemmin palautteen mukaan |
| K-2 | Pilkotaanko teksti useaksi kaavamääräykseksi? | a) linjauksen L-03 mukaan kuten tekstimuunnoksessa (VOOKA-oletus: ei pilkota); b) aina kappaleittain | **a** |
| K-3 | Otsikko puuttuu tai kenttää ei ole valittu | a) oletusotsikko *Yleismääräykset* ja huomio; b) virhe, ryhmää ei viedä | **a** |
| K-4 | Arvataanko kentät nimestä? | a) kyllä, kuten kohdetasoilla, ja tila kertoo arvauksen; b) ei, käyttäjä valitsee aina | **a** |
| K-5 | Muokkaa-välilehti yleismääräysryhmälle | a) kuten tekstimuunnoksessa nyt (sanallisia määräyksiä ei muokata, korjaus lähteeseen); b) muokkaus avataan nyt (muokkaussuunnitelman vaihe D) | **a** |
| K-6 | Kysytäänkö, jos teksti koskee vain osaa alueista (L-05)? | a) kyllä, nykyinen kysymys K3; b) ei kysytä paikkatietoaineistossa | **a** |
| K-7 | Kaavakohdepohjat ja Arho-kirjasto | a) yleismääräysryhmät jätetään pois ja siitä kerrotaan; b) tarjotaan silti | **a** |
| K-8 | Testiaineisto | a) synteettinen yleismääräysteksti testiaineiston aluerajaukselle, merkitty synteettiseksi; b) käyttäjä toimittaa testikaavan todelliset yleismääräykset (julkaisulupa säilöön); c) a nyt ja b, kun saatavilla | **c** |
| K-9 | Ryhmänumerot | a) jatkavat kaavamääräysryhmien numerointia (kuten tekstimuunnoksen vienti); b) oma numerointi 1:stä | **a** |
