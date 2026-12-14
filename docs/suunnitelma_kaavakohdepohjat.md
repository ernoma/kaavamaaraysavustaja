# Suunnitelma: kaavakohdepohjat Arhon muodossa

- Tila: **hyväksytty 13.12.2026**: käyttäjä hyväksyi luvun 11 suositukset K-1–K-10. Päätös on
  [ADR-0026](adr/0026-kaavakohdepohjat-arhon-muodossa.md); toteutus alkoi osasta 5A (luku 9).
- Vaihe: toteutussuunnitelman vaiheen 6 Arho-yhteensopivuus tiedostomuodon kautta, ilman
  Arhoa ja ilman muutoksia Arhoon (ADR-0012). Kuten kaavamääräysryhmäkirjasto (ADR-0011),
  kaavakohdepohjakirjasto on valinnainen muoto; mikään toiminto ei edellytä Arhoa.
- Lähteet:
  - Arhon lähdekoodi, [GispoCoding/arho-qgis-plugin](https://github.com/GispoCoding/arho-qgis-plugin),
    `main` commit `c7371a61b141848494f695c4b16ac83558a126de` (8.12.2026), luettu 13.12.2026
    (GPL-2.0, ei kopioitu säilöön):
    `plugin/arho_feature_template/core/template_manager.py` (muoto, versiopäivitys, kirjoitus),
    `core/models.py` (`PlanObjectLibrary`, `PlanObject`, `RegulationGroup`, `Regulation`,
    `AdditionalInformation`, `AttributeValue`), `resources/libraries/plan_objects/__init__.py`
    (kirjastopolut asetuksissa), `project/layers/plan_layers.py` (kohdetasojen nimet),
    `project/layers/code_layers.py` (maanalaisuus), `gui/dialogs/manage_libraries.py` ja
    `gui/docks/new_plan_object_dock.py` (käyttö) sekä `plugin/tests/test_library_format.py`.
  - Nykyinen kaavamääräysryhmäkirjaston viejä `exporters/arho_yaml.py` ja sen lähteet
    (`lahtoaineistot/arho/LAHDE.md`, commit `fe456a8`).
  - Kaava aineistosta: [ADR-0025](adr/0025-kaavasuunnitelman-ryhti-json-paikkatietoaineistosta.md)
    ja säännöt R-23–R-29 (`knowledge/rules/rules_v1.yaml`, osa `kaavan_saannot`).

## 1 Tavoite ja rajaus

**Kaavakohdepohja** (Arho *plan object template*) on nimetty, uudelleenkäytettävä kaavakohteen
malli ilman geometriaa: kohdetyyppi (Arhon kohdetaso), maanalaisuus, nimi, kuvaus ja
**yksi tai useampi kaavamääräysryhmä**. Pohjia kootaan **kaavakohdepohjakirjastoksi**, joka on
YAML-tiedosto. Arhossa pohja valitaan *Uusi kaavakohde* -telakasta ja piirretään kartalle, jolloin
kohde saa pohjan ryhmät.

**Tavoite.** Käyttäjä voi avustajassa

1. **tehdä** pohjia: valita kohdetyypin, antaa nimen ja kuvauksen ja koota pohjaan ryhmiä
   avustajan muunnoksista (tekstimuunnos, *Kaava aineistosta*) tai ladatusta kirjastosta,
2. **tallentaa** pohjat kirjastoksi Arhon muodossa (`format_version: 2`,
   `library_type: plan_object`), jonka Arho lataa sellaisenaan *Hallitse kirjastoja* →
   *Kaavakohdepohjat* -dialogissa, ja
3. **ladata** Arhon tai avustajan tekemän kirjaston, tarkistaa sen pohjat (Ryhdin säännöt,
   koodistot, valinnaisesti Syke), muuttaa niitä ja tallentaa uudelleen niin, ettei mikään
   tieto katoa.

**Rajaus.**

- Arhoa ei tarvita eikä siihen tehdä muutoksia. Avustaja ei kirjoita Arhon asetuksiin
  (kirjaston rekisteröinti, K-9).
- Kirjastotiedosto on pohjien **ainoa tallennusmuoto**: avustaja ei tee omaa rinnakkaista muotoa.
  Muunnosprojekti (`.kma.json`) ei muutu.
- Kielimallityötä ei tarvita (painopistepäätös 6.12.2026). Pohjien tarkistus on Ryhti-validointi
  mekaanisin säännöin.
- Sanallinen teksti siirtyy merkki merkiltä (sääntö 6). Ladatun kirjaston tekstiä ei muuteta.
- Yleismääräyksiä ei ole Arhon kirjastomuodoissa, joten niitä ei ole pohjissakaan.

## 2 Kaavakohdepohjat Arhossa

- *Hallitse kirjastoja* -dialogissa on välilehdet *Kaavamääräysryhmäpohjat* ja
  *Kaavakohdepohjat*. Kaavakohdepohjakirjastot ovat aina käyttäjän omia (Arhossa ei ole
  oletuskirjastoa, `resources/libraries/plan_objects/` sisältää vain koodia). Polut tallennetaan
  Arhon asetukseen `arho/user_plan_object_library_paths` (`;`-eroteltu luettelo).
- *Uusi kaavakohde* -telakassa valitaan kirjasto ja pohja. Pohjat suodatetaan aktiivisen
  kohdetason mukaan kentällä `layer_name`, joten kohdetyyppi on pohjassa olennainen.
- Arho voi tallentaa piirretyn kohteen kirjastoon (*tallenna kirjastoon*). Se ohittaa pohjan,
  joka on jo kirjastossa (`data_hash`: sama sisältö), ja kirjoittaa koko kirjaston uudelleen.
- **Ryhmät ovat pohjassa kokonaisina** (upotettuina), eivät viittauksina
  kaavamääräysryhmäkirjastoon. Sama ryhmä kahdessa pohjassa on kirjoitettu kahteen kertaan.
- Lataus on tiukka: `Regulation.from_template_dict` nostaa `TemplateSyntaxError`in, jos
  kaavamääräyslajin koodi ei ole Arhon koodistotaulussa. **Yksi tuntematon koodi estää koko
  kirjaston latautumisen** (luku 10).

## 3 Tiedostomuoto

Muoto on sama kuin kaavamääräysryhmäkirjastossa, mutta juuressa on `plan_objects`
(`TemplateManager`, `LIBRARY_FORMAT_VERSION = 2`):

```yaml
format_version: 2
name: Tampereen yleiskaavan kaavakohdepohjat
version: 3
description: Kaavamääräysavustaja 0.8.0 · tietopohja TP-2026.12-1 · …
library_type: plan_object
plan_objects:
  - type_of_underground: '02'        # RY_MaanalaisuudenLaji, koodiarvo (02 maanpäällinen)
    layer_name: Aluevaraus           # Aluevaraus | Osa-alue | Viivat | Pisteet
    name: {fin: Työpaikkojen alue}   # kielistetty
    description: {fin: …}            # kielistetty, valinnainen
    regulation_groups:               # kuten kaavamääräysryhmäkirjastossa
      - heading: {fin: Työpaikkojen alue}
        letter_code: TP
        group_number: 1
        category: Aluevaraukset
        plan_regulations:
          - regulation_code: tyopaikkojenAlue
            additional_information:
              - type: paakayttotarkoitus
        plan_propositions: []
```

Havainnot Arhon koodista:

| Kohta | Arhon käytös | Avustajan ratkaisu |
|---|---|---|
| `format_version` | puuttuva = 1; muoto 1 nimitti juuren `plan_features` ja tyypin `plan_feature`, ja ne päivitetään luettaessa; uudempi hylätään | luetaan 1 ja 2 samoin kuin Arho; kirjoitetaan aina 2 ensimmäiselle riville |
| `library_type` | väärä tai puuttuva → kirjasto hylätään | ryhmäkirjasto (`regulation_group`) tunnistetaan ja tarjotaan ryhmien lähteeksi (luku 5.3) |
| tyhjät arvot | `_clean_data` poistaa `None`, `""` ja `[]` | sama `clean()` kuin nyt |
| `file_path` | Arho kirjoittaa kirjaston oman polun tiedostoon, mutta ei lue sitä | **ei kirjoiteta**: polku paljastaa koneen kansiorakenteen eikä ole tarpeen |
| `version` | kokonaisluku, ei tulkita | kasvatetaan yhdellä, kun kirjasto tallennetaan muuttuneena |
| `type_of_underground` | koodiarvo (`value`) koodistosta RY_MaanalaisuudenLaji; Arho vaatii sen kirjoittaessaan | oletus `02` maanpäällinen (K-6; `01` on koodistossa *maanalainen*); koodisto tietopohjaan (luku 7) |
| `layer_name` | Arhon kohdetason nimi | avustajan kohdetyypit (ADR-0025) → `Aluevaraus`, `Osa-alue`, `Viivat`, `Pisteet`; nimet tietopohjaan dataksi |
| `name`, `description` | kielistetty; vanha merkkijono luetaan suomenkielisenä | kirjoitetaan kielistettynä |
| ryhmän kentät | `heading`, `letter_code`, `color_code`, `group_number`, `category`, `plan_regulations`, `plan_propositions`; tuntemattomat (esim. `geometry`) ohitetaan | nykyinen `group_dict()` sellaisenaan |
| määräyksen kentät | myös `regulation_number`, `subject_identifiers`, `text_syntax`, `height_reference_point`, `code_title`, joita avustajan malli ei tunne | säilytetään ladatusta tiedostosta muuttumattomina (K-4) |
| aikaväli | ei kenttää | jätetään pois ja kerrotaan kuten nyt (`notes()`, R-29) |

## 4 Vaatimukset ja tarkistukset

Peruste on aina Ryhti, kansallinen koodisto tai kaavatietomalli (ADR-0024). Arhon koodiin
perustuvat havainnot ovat Arho-huomioita (vakavuus `arho`), eivät virheitä (ADR-0025).

Pohja tarkistetaan kuten yksi kaavakohde **synteettisessä kaavassa**: avustaja kokoaa pohjista
kaavan, jossa on yksi kohde kutakin pohjaa kohden paikkageometrialla (sama menetelmä kuin
vaiheen 1 `synthetic_plan`, joka on läpäissyt Syken validoinnin), ja ajaa nykyiset tarkistukset:

| Tarkistus | Peruste | Vakavuus |
|---|---|---|
| Ryhmäkohtaiset säännöt R-01… (sama kuin nyt muunnoksessa) | Ryhti, koodistot | kuten nyt |
| Pohjassa on vähintään yksi ryhmä (R-23) | `req-spatialplanobject-spatialplanregulationgroup-not-empty` | virhe |
| Kohdetyypin vaatimukset: aluemaisen pohjan ryhmissä pääkäyttötarkoitus tai osa-alue, viivalla ja pisteellä ei (R-24); aluevarauksella pääkäyttötarkoitus, osa-alueella ei (R-26) | kuten ADR-0025 | virhe / varoitus |
| Pohjassa enintään yksi pääkäyttötarkoituksen ryhmä (R-31) | `req-planobject-multiple-principalintendeduse-not-allowed`: Syken testiympäristö 14.12.2026 (T-35) hylkäsi kohteen, jolla on kaksi pääkäyttötarkoituksen ryhmää (HTTP 422), ja hyväksyi vertailun, jossa on yksi pääkäyttötarkoitus ja sanallinen ryhmä (HTTP 200); ajo `kma pohjat tarkista tests\data\pohjat_t35_*.yaml --syke` | virhe |
| Koodi on koodistossa ja voimassa; poistunut koodi | koodisto; tunnetut ristiriidat `ristiriidat.yaml` | virhe / `ristiriita` |
| Värikoodi, aikaväli eivät siirry (R-29), ryhmä useammalle kohdetyypille (R-27) | Arho | `arho` |
| Kaksi samaa pohjaa kirjastossa | Arho ohittaa saman sisällön (`data_hash`) | `arho` |
| Valinnaisesti Syke | synteettinen kaava Syken julkiseen validointiin | kuten nyt |

Koska Arho ei lataa kirjastoa lainkaan, jos yksikin koodi on tuntematon, **tuntematon tai
koodistosta puuttuva koodi estää tallennuksen** (ei valintaruutua). Muut virheet noudattavat
nykyistä kirjastoviennin käytäntöä (K-5).

## 5 Työnkulku ja käyttöliittymä

### 5.1 Telakan uusi välilehti *Kaavakohdepohjat* (K-1)

```
[Avaa kirjasto…] [Uusi kirjasto] [Tallenna] [Tallenna nimellä…]     Kirjasto: Tampereen pohjat (v3)
┌ Pohjat ─────────────────────┐ ┌ Pohja ──────────────────────────────────────────────┐
│ Aluevaraus                  │ │ Nimi:        [Työpaikkojen alue           ]          │
│   TP Työpaikkojen alue   ✔  │ │ Kuvaus:      [                            ]          │
│   C  Keskustatoim. alue  ⚠  │ │ Kohdetyyppi: [Aluevaraus ▾]  Maanalaisuus: [01 ▾]    │
│ Osa-alue                    │ │ Ryhmät:                                               │
│   kk Kehittämisvyöhyke   ✔  │ │   1. TP Työpaikkojen alue          [↑][↓][Poista]    │
│ Pisteet …                   │ │   2. sv-1 Suojeltava …             [↑][↓][Poista]    │
│ [Uusi pohja] [Kopioi] [Poista]│ │ [Lisää ryhmä…]                                      │
└─────────────────────────────┘ │ Tarkistus: ✔ Ryhti-säännöt · ⚠ 1 Arho-huomio [Näytä] │
                                └──────────────────────────────────────────────────────┘
[Tarkista Sykellä]   [Tee pohjat muunnoksesta…]
```

- Pohjaluettelo on ryhmitelty kohdetyypeittäin kuten Arhon *Uusi kaavakohde* -telakka; merkki
  kertoo tarkistuksen tuloksen (virhe, varoitus, ristiriita, Arho-huomio).
- *Lisää ryhmä…* avaa valintaluettelon ryhmistä, joiden lähde näkyy: nykyinen tekstimuunnos,
  *Kaava aineistosta* -muunnos tai ladattu ryhmä- tai pohjakirjasto. Ryhmä kopioidaan pohjaan
  (Arho upottaa ryhmät).
- Kohdetyypin vaihto tarkistaa pohjan heti uudelleen (esim. aluevarauksesta pisteeksi →
  pääkäyttötarkoitus on poistettava, R-24) ja kertoo, mitä pitää muuttaa. Avustaja ei poista
  lisätietoja itse.
- Tallennus ei korvaa olemassa olevaa tiedostoa kysymättä, ja keskeneräinen kirjasto kuuluu
  samaan säilytykseen kuin muukin keskeneräinen työ (H6: sulkemiskysymys, palautus).

### 5.2 Pohjat muunnoksesta

*Tee pohjat muunnoksesta…* tekee nykyisestä muunnoksesta pohjan kutakin
(kohdetyyppi, ryhmä) -paria kohden (K-7): nimi on kirjaintunnus ja otsikko (esim.
*TP Työpaikkojen alue*, K-8), kohdetyyppi tulee *Kaava aineistosta* -tasolta tai käyttäjän
versiosta (`group_type`), tekstimuunnoksessa geometriasta (alue → aluevaraus, jos ryhmällä on
pääkäyttötarkoitus, muuten osa-alue). Käyttäjä valitsee rasteilla, mitkä pohjat lisätään
avoimeen tai uuteen kirjastoon. Yhdistelmäpohjat (esim. aluevaraus + suojelumääräys) käyttäjä
kokoaa itse *Lisää ryhmä…* -painikkeella.

### 5.3 Lataus

- *Avaa kirjasto…* lukee kaavakohdepohjakirjaston (muodot 1 ja 2). Jos tiedosto on
  kaavamääräysryhmäkirjasto, avustaja kertoo sen ja tarjoaa sen ryhmät *Lisää ryhmä…*
  -luetteloon.
- Koodiarvot muunnetaan URI:ksi ja koodistoversioksi tietopohjan hakemistosta (sääntö 3).
  Tuntematon koodi ei kaada latausta: pohja näytetään virheellisenä ja koodi nimetään.
- Ladattu ryhmä on luettavissa ja tarkistettavissa, mutta sitä ei muunneta uudelleen eikä
  muokata pohjan sisällä ensimmäisessä versiossa (K-2, K-3). Ryhmän voi vaihtaa toiseen
  (*Lisää ryhmä…* ja *Poista*).
- **Kenttiä ei katoa** (K-4): ladatun pohjan ja ryhmän alkuperäinen sanakirja säilytetään, ja
  muuttamaton ryhmä kirjoitetaan takaisin sellaisenaan. Muuttuneeseen pohjaan kirjoitetaan
  avustajan mallin kentät ja säilytetyt tuntemattomat kentät.

## 6 Komentorivi

Logiikka on ytimessä, joten se testataan CI:ssä ja on käytettävissä ilman QGISia:

| Komento | Tehtävä |
|---|---|
| `kma pohjat tee <projekti>.kma.json [--kaava] --ulos pohjat.yaml [--nimi …]` | pohjat muunnoksesta (luku 5.2), kaikki tai `--valitse` |
| `kma pohjat tarkista pohjat.yaml [--syke]` | lataus ja tarkistus (luku 4), raportti |
| `kma pohjat lisaa pohjat.yaml --ryhmat ryhmat.yaml --tunnus TP --kohdetyyppi aluevaraus` | pohja ryhmäkirjastosta (valinnainen, jos tarvitaan) |

## 7 Arkkitehtuuri ja muutokset koodiin

- **`core/templates.py`** (uusi, ei QGISia): mallit `PlanObjectTemplate` (kohdetyyppi,
  maanalaisuus `CodeRef`, nimi, kuvaus, ryhmät `GroupProposal`, säilytetty alkuperäinen
  sanakirja) ja `TemplateLibrary` (nimi, versio, kuvaus, pohjat, polku); pohjat muunnoksesta;
  synteettisen kaavan kokoaminen tarkistusta varten; telakan logiikka (luettelon ryhmittely,
  tilat, tallennettavuus) kuten `core/plan.py`:n osa *telakka* (ADR-0017).
- **`core/arho_library.py`** (uusi): Arhon kirjastojen lukija molemmille tyypeille: muoto,
  versiopäivitys, `library_type`, ja käänteismuunnos `group_dict()`ille
  (`regulation_code` → `CodeRef`, arvokentät → `Value`, kielistetyt tekstit).
- **`exporters/arho_yaml.py`**: `plan_object_library()` ja `template_dict()` nykyisten
  `group_dict()`- ja `clean()`-funktioiden päälle; yhteinen `dumps()`. Lähdecommit päivitetään
  `c7371a6`:ksi ja `lahtoaineistot/arho/LAHDE.md`:hen kirjataan uudet luetut tiedostot.
- **Tietopohja**: koodisto **RY_MaanalaisuudenLaji** `knowledge/codelists/`-kansioon
  (rakentajan koodistoluetteloon) ja Arhon kohdetasojen nimet `rules_v1.yaml`:n osaan `arho`
  (`kohdetasot: {aluevaraus: Aluevaraus, osa-alue: Osa-alue, viiva: Viivat, piste: Pisteet}`),
  ei kovakoodattuna. Rakennus `tools/build_knowledge.py`.
- **`plugin/templates_page.py`** (uusi): välilehti; vain widgetit ja `QgsTask` (Syke).
- **`cli.py`**: `kma pohjat`.
- Ei uusia riippuvuuksia.

## 8 Testaus

- Yksikkötestit: Arhon muodon luku (muoto 1 → 2, uudempi hylätään, väärä tyyppi, ryhmäkirjasto
  tunnistetaan), kirjoitus (`format_version` ensimmäisenä, ei `file_path`ia, tyhjät pois),
  **edestakainen kierros** (luku → kirjoitus → luku ilman muutoksia tavu tavulta samaksi
  avustajan omalle tiedostolle ja sisällöltään samaksi Arhon kirjoittamalle), tuntemattomien
  kenttien säilyminen, sanallisen tekstin koskemattomuus (myös rivinvaihdot ja pitkät rivit),
  pohjat muunnoksesta, tarkistukset (R-23, R-24, R-26, tuntematon koodi estää tallennuksen).
- Testiaineisto: omatekoinen pieni kirjasto `tests/data/kaavakohdepohjat.yaml` Arhon muodossa
  (Arhosta ei kopioida tiedostoja; Arhossa ei ole oletuskirjastoa).
- Golden: testikaavan (`tests/data/kaava_asetukset.yaml`) pohjat tallennettuna.
- Syke: synteettinen kaava pohjista testiympäristössä (päivä ja tulos kirjataan) ja kahden
  pääkäyttötarkoituksen koe (T-35, tehty 14.12.2026: hylätään, sääntö R-31).
- QGIS-savutesti: välilehti avautuu, kirjasto latautuu ja tallentuu.
- Arhon latautumistesti on käyttäjän tehtävä (T-36).

## 9 Vaiheistus

| Osa | Sisältö | Versio |
|---|---|---|
| 5A | ydin ja CLI: lukija, kirjoittaja, mallit, pohjat muunnoksesta, tarkistukset, tietopohja | 0.8.0 |
| 5B | telakan välilehti *Kaavakohdepohjat*, käyttöohjeen luku, kokeiluohje (T-37) | 0.8.6 (toteutettu 13.12.2026) |
| 5C | Syke-kokeet (T-35) ja niiden mukainen sääntö; Arho-testin (T-36) havainnot | 0.8.8 (toteutettu 14.12.2026: R-31; Syke-korjaukset; ryhmän korvaus kaikissa pohjissa; T-36 ilman korjattavaa) |

Osa 5A ei muuta käyttöliittymää, joten se ei häiritse avoimia kokeiluja T-30–T-33.

## 10 Riskit

| Riski | Torjunta |
|---|---|
| Arhon muoto muuttuu (`format_version` 3) | lukija hylkää uudemman selkeästi kuten Arho; lähdecommit kirjattu; muutos tarkistetaan ennen julkaisua |
| Yksi tuntematon koodi estää koko kirjaston latautumisen Arhossa | tallennus estetään, jos koodi puuttuu tietopohjan koodistosta; poistuneet koodit näytetään ristiriitoina |
| Arhon koodistotaulu on eri versiota kuin avustajan tietopohja | kuvaukseen tietopohjan tunnus; Arho-testi (T-36) onnistui 14.12.2026; toistetaan, kun koodisto tai Arho päivittyy |
| Ryhmä upotetaan moneen pohjaan, ja muutos yhteen ei näy muissa | *Lisää ryhmä…* tunnistaa saman kirjaintunnuksen ja otsikon ryhmän eri sisällöllä ja kysyy, korvataanko se kaikissa pohjissa (osa 5C, 0.8.8) |
| Edestakaisessa kierroksessa katoaa tietoa | alkuperäinen sanakirja säilytetään; testi |
| Arhon tallentama kirjasto sisältää käyttäjän polun (`file_path`) | avustaja ei kirjoita sitä; testiaineistoon ei tallenneta Arhon kirjoittamia tiedostoja tarkistamatta |

## 11 Kysymykset käyttäjälle

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Missä pohjat tehdään? | a) oma välilehti *Kaavakohdepohjat* (luku 5.1); b) osa *3 Vienti*- ja *Kaava aineistosta* → *Vienti* -vaiheita (vain tallennus) | **a**: lataus ja kokoaminen tarvitsevat oman näkymän |
| K-2 | Voiko ryhmää muokata pohjan sisällä? | a) ei ensimmäisessä versiossa: ryhmä muokataan lähteessään ja lisätään uudelleen; b) kyllä, Muokkaa-lomakkeella | **a**; b myöhemmin palautteen mukaan |
| K-3 | Mitä ladatuille ryhmille tehdään? | a) tarkistetaan (säännöt, valinnaisesti Syke), ei muunneta; b) ajetaan myös muunnos sanallisesta tekstistä ja näytetään erot | **a** |
| K-4 | Säilytetäänkö kentät, joita avustaja ei tunne (esim. `subject_identifiers`, `regulation_number`)? | a) kyllä, sellaisinaan; b) ei, kerrotaan mitä jää pois | **a** |
| K-5 | Tallennetaanko pohjat, joissa on Ryhdin sääntövirheitä? | a) kuten ryhmäkirjasto: ei oletuksena, valintaruudulla kyllä; b) aina varoituksin; c) ei koskaan | **a** (tuntematon koodi estää aina, luku 4) |
| K-6 | Maanalaisuuden oletus | a) maanpäällinen, valittavissa pohjittain; b) aina kysytään | **a** (koodi `02`, ks. korjaus alla) |
| K-7 | Pohjat muunnoksesta | a) yksi pohja kutakin (kohdetyyppi, ryhmä) -paria kohden, yhdistelmät käsin; b) myös päällekkäisten kohteiden yhdistelmät *Kaava aineistosta* -aineistosta | **a** |
| K-8 | Pohjan nimi | a) kirjaintunnus ja otsikko (*TP Työpaikkojen alue*); b) pelkkä otsikko | **a** |
| K-9 | Rekisteröidäänkö tallennettu kirjasto Arhoon (Arhon asetus `arho/user_plan_object_library_paths`), jos Arho on asennettu? | a) ei: käyttöohje neuvoo lisäämään kirjaston Arhon *Hallitse kirjastoja* -dialogissa; b) valinnainen painike | **a** (ei Arho-riippuvuutta eikä toisen lisäosan asetusten muuttamista) |
| K-10 | Milloin aloitetaan? | a) osa 5A heti (ei vaikuta avoimiin kokeiluihin); b) vasta kokeilujen T-30–T-33 jälkeen | **a** |

Käyttäjä hyväksyi kaikki suositukset 13.12.2026.

**Korjaus 13.12.2026.** Koodiston RY_MaanalaisuudenLaji (haettu koodistopalvelusta 13.12.2026)
koodi `01` on *Maanalainen* ja `02` *Maanpäällinen*. Luonnoksessa oletus oli väärin päin, ja
samoin kaavan viennin oletuksessa (`rules_v1.yaml`, `kaava.oletukset.maanalaisuus`) ja
synteettisessä testikaavassa, jotka merkitsivät kohteet maanalaisiksi. Ne korjattiin osassa 5A
koodiin `02` (ADR-0026).
