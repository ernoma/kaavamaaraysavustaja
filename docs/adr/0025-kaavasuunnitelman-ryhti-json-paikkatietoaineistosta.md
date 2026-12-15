# ADR-0025 Kaavasuunnitelman Ryhti-JSON paikkatietoaineistosta

- Tila: hyväksytty 6.12.2026 (käyttäjän päätökset K-1–K-10); toteutus alkaa osasta 4A (ydin ja
  CLI).
- Lähde: [suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md](../suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md)
  (hyväksytty 6.12.2026); toteutussuunnitelman vaihe 4; ADR-0007, ADR-0012, ADR-0024.

## Tausta

Avustaja on tähän asti muuntanut sanallisia määräyksiä kaavamääräysryhmiksi ja tarkistanut ne
synteettisessä testikaavassa (`synthetic_plan`). Käyttäjällä on QGISissa kaavan aluerajaus ja
kaavakohteet tasoina, joiden ominaisuustiedoissa on kaavamääräyksen otsikko ja teksti.
Tavoitteena on viedä niistä koko kaavasuunnitelma Ryhti-JSONina, joka läpäisee Syken validoinnin
ja jonka voi tuoda Arhoon *Tuo kaavasuunnitelma* -toiminnolla ilman muutoksia Arhoon.

## Päätös

1. **Koko kaavasuunnitelma (`Plan`) paikkatietoaineistosta.** Uusi viejä
   (`exporters/ryhti_plan.py`) kokoaa aluerajauksen, kaavakohteet, kaavamääräysryhmät ja
   kytkennät. Kaava-asiaa ei tehdä eikä mitään toimiteta Ryhtiin (ADR-0007, ADR-0012).
   Validointi tehdään Syken julkisella validointirajapinnalla.
2. **Kohdetyypit** ovat Arhon kaavakohdetasojen mukaiset: **aluevaraus**, **osa-alue**, **viiva**
   ja **piste**. Kohdetyyppi annetaan tasolle (aluetasolla aluevaraus tai osa-alue). Kohteet
   ryhmitellään avaimella *(kohdetyyppi, normalisoitu otsikko, normalisoitu teksti)*: sama
   määräys eri kohdetyypeillä on eri ryhmä. Lähes samoista teksteistä kysytään aina
   tulkintakysymyksellä (K16), oletuksena erilliset ryhmät (K-4). Kohdetyypin vaatimukset:
   aluevaraukselle pääkäyttötarkoitus, osa-alueelle lisätieto *osa-alue* (avustaja lisää ja
   kertoo, K-5), viivalta ja pisteeltä ne poistetaan. Moniosainen lähdekohde on yksi kaavakohde
   (K-9). Kohteen nimi (`name`) vain, jos nimikenttä on valittu (K-6). Yleismääräykset ja
   kaavoitusteemat eivät ole ensimmäisessä versiossa (K-7).
3. **Koordinaattijärjestelmä valitaan viennissä, oletus 3067** (K-2). Vaihtoehtoina ovat muut
   Ryhdin sallimat järjestelmät (3873–3885). Kaikki geometriat viedään samassa järjestelmässä.
   Koordinaattimuunnos ja topologiatarkistukset tehdään QGIS-osassa (`linking`); ydin ei tuo
   QGISia. Komentorivi (`kma kaava`) lukee GeoPackagen stdlibillä ja vie lähdetason
   järjestelmässä, jonka on oltava Ryhdin sallima, ja kertoo, että muunnos ja topologia tehdään
   QGISissa.
4. **Pysyvät avaimet**: `uuid5` muunnosprojektin nimiavaruudessa (kaava, kohde `taso/fid`,
   ryhmä yksikön avaimesta). Sama aineisto tuottaa samat avaimet, joten Arhon uudelleentuonti
   korvaa saman kaavan.
5. **Arho-huomiot ovat oma luokkansa** (vakavuus `arho`). Ne perustuvat Arhon koodiin
   (`cd05b8c`), eivät Ryhtiin: ne eivät ole virheitä, varoituksia eivätkä huomioita, eivätkä
   ne estä vientiä (ADR-0024: vaatimukset tulevat Ryhdistä, koodistoista ja kaavatietomallista).
   Esimerkkejä: viennin koordinaattijärjestelmä ei ole 3067, ryhmässä on värikoodi tai
   aikaväliarvo, ryhmä on useammalle kohdetyypille.
6. **Kaavan tiedot** (kaavalaji, elinkaaren tila, oikeusvaikutteisuus, mittakaava, kuvaus)
   annetaan asetuksissa; kaavalaji luetaan koodistosta RY_Kaavalaji (tietopohja TP-2026.12-1),
   ei kovakoodata. Oletukset: elinkaari 03 valmistelu, oikeusvaikutteinen, mittakaava 8 000.

## Toteutus 4A (6.12.2026, versio 0.6.0)

- Malli: `BoundarySource`, `LayerSource`, `PlanSource`, `PlanInfo`, `PlanFeature` (muoto 6).
- `core/gpkg.py` (GeoPackage ja WKB stdlibillä), `core/plan.py` (asetukset, ryhmittely, K16,
  kohdetyypin vaatimukset, avaimet, kaavan tiedot), `core/rules/plan_checks.py` (R-23–R-29,
  metatieto `rules_v1.yaml`:n osassa `kaavan_saannot`, versio 6), `exporters/ryhti_plan.py`,
  `validation/schema.validate_plan` (tietopohjan skeemaan juureksi `Plan`) ja `kma kaava`.
- Aluevaraustason ryhmä, jonka kaavamääräyslaji ei kuulu Aluevaraus-määrityshierarkiaan (esim.
  *SELVITYSALUE*), saa lisätiedon osa-alue (Ryhdin hyväksymä muoto) ja varoituksen R-26.
- Asetusten `kirjaintunnukset` (otsikko → tunnus) ryhmille, joille aineistosta ei tule
  kirjaintunnusta (testiaineistossa ei ole kirjaintunnuskenttää).
- Testiaineiston kaava (`tests/data/kaava_asetukset.yaml`, tekoälyn testivalinnat K5:lle ja
  kirjaintunnuksille) läpäisi Plan-skeeman ja paikalliset säännöt, ja **Syken testiympäristö
  hyväksyi sen 6.12.2026** (HTTP 200, ei havaintoja, kaavalaji 22, EPSG:3878).

## Toteutus 4B (10.12.2026, versio 0.7.0)

- Telakkaan välilehti **Kaava aineistosta** (`plugin/plan_page.py`) viidellä vaiheella:
  1 Tasot (rajaus ja kohdetasot projektista, kohdetyyppi ja kentät arvataan; nimikenttää ei
  valita, K-6), 2 Määräykset (ryhmät kohdemäärineen kohdetyypeittäin, K16 erot näkyvissä,
  oletus erilliset; rivin valinta valitsee ja kohdistaa kohteet kartalla), 3 Muunnos
  (kysymykset nykyisillä korteilla ja Muokkaa-välilehdellä, kirjaintunnukset tunnuksettomille
  ryhmille, säännöt vakavuuksittain, Arho-huomiot omana luokkanaan), 4 Kaava (nimi, numero,
  kaavalaji RY_Kaavalajista ehdotettuna, elinkaari ja oikeusvaikutteisuus Ryhti-skeeman
  arvoista, mittakaava, kuvaus, kunta; oletukset `rules_v1.yaml`:n osasta `kaava`) ja
  5 Vienti (koordinaatisto `viennin_srid`-luettelosta, oletus 3067, K-2; `.ryhti.json`,
  `.kma.json` ja raportti; olemassa olevia tiedostoja ei korvata kysymättä; tarkistus
  skeemalla, säännöillä ja valinnaisesti Sykellä).
- Logiikka on ytimessä (`core/plan.py`, osa *telakka*) ja testattu ilman QGISia
  (`tests/unit/test_plan_dock.py`); `plugin/` vain kokoaa widgetit ja ajaa työn `QgsTask`issa
  (ADR-0017).
- `linking/layers.py` lukee QGIS-tasot samaan `SourceData`/`SourceFeature`-muotoon kuin
  GeoPackage-lukija ja muuntaa geometriat `QgsCoordinateTransform`illa. Jos viennin
  koordinaatisto eroaa projektin koordinaatistosta, geometriat luetaan uudelleen ja vaihdetaan
  ilman uutta muunnosta; avaimet pysyvät.
- Kaavan tiedot, kirjaintunnukset ja tasovalinnat tallentuvat projektiin (`PlanSource.plan`,
  `letter_codes`; muoto 7). Avattu projekti palauttaa saman tilan.
- Koodien nimet näytetään vain käyttäjän vahvistamille koodeille (`kaava.koodien_nimet`),
  muuten "koodi NN" (12.12.2026, versio 0.7.1: nimet ja kuvaukset koodistoista kaavaelinkaari ja
  oikeusvaik_YK, TP-2026.12-2; `koodien_nimet` jää varalle); koordinaatistojen nimet `kaava.srid_nimet`.
- QGIS-savutesti `tests/qgis/qgis_plan_smoke.py` käy vaiheet läpi testiaineistolla. Viety
  kaava (EPSG:3067) läpäisi Plan-skeeman ja säännöt, ja **Syken testiympäristö hyväksyi sen
  10.12.2026** (HTTP 200, ei havaintoja, kaavalaji 22).
- Rajattu pois (4C/4D): topologia, karttataso, linkitetty GeoPackage, Syken havaintojen
  kohdistus kohteisiin, Arho-kirjasto, ohje, yleismääräykset ja kaavateemat (K-7).

## Toteutus 4C-1 (14.12.2026, versio 0.9.0)

Geometria ja topologia, ydin ja tarkistukset ([suunnitelma](../suunnitelma_kaavasuunnitelma_4c_geometria.md),
päätökset K-1–K-10):

- Toleranssi ja Syken tapa soveltaa geometriasääntöjä kaavalajeittain ovat dataa
  (`knowledge/ryhti/geometria.yaml`, kokeet T-26 14.12.2026): Syke hyväksyy alle 1 cm:n raon,
  päällekkäisyyden ja ylityksen; peittävyyssääntöä ei sovelleta vaiheyleiskaavaan (22). Havainnot
  GH-01 (moniosainen aluevaraus hylätään peittävyydessä), GH-02 (tulos riippuu kohteiden
  järjestyksestä) ja GH-03 (virheellinen geometria estää topologian tarkistuksen).
- Säännöt R-32–R-35 (`rules_v1.yaml` versio 9, osa `geometrian_saannot`, vakavuus virhe). Laskenta
  QGISissa (`linking/geometry.py`, GEOS): sisäpuskuri 0,45 × toleranssi, ulkopuskuri 0,9 ×
  toleranssi. Kaikki muu ytimessä (`core/geometry.py`) ja testataan CI:ssä.
- Vienti (`exporters/ryhti_plan.py`): peittävyyden kaavalajeissa moniosainen aluevaraus viedään
  osittain (ensimmäinen osa pitää avaimen, muut `uuid5(avain, "osa/n")`) ja aluevaraukset niin,
  että jokainen koskettaa jotakin aiempaa. Muissa kaavalajeissa kohteet ja järjestys ennallaan.
- K-10: viennin korjaus (`makeValid`, Structure) ehdotetaan kohteittain; hyväksytty korjaus
  tallentuu projektiin (`PlanSource.geometry_fixes`, muoto 8) lähdegeometrian tarkistussummalla ja
  vanhenee, kun lähde muuttuu. Lähdetasoa ei muuteta. Komentorivi ei korjaa.
- Syken havainnot kohdistuvat kohteeseen (`classKey`, muuten `instance` → `planObjects[n]`);
  peittävyyshavainnolla ei ole kohdetta. Vastauksen merkistö luetaan otsakkeesta.
- Testiaineisto `tests/data/rikottu/` (`tools/make_broken_plan.py`), odotetut virheet
  `odotetut.yaml`, Syken tallennetut vastaukset `tests/data/syke_geometria/`
  (`tools/record_syke_geometry.py`) ja QGIS-savutesti `tests/qgis/qgis_geometry_smoke.py`.
  Testikaava yleiskaavana (21) antaa vain Selvitysalueen 51 ha:n aukon kuten Sykekin.

## Toteutus 4C-2 (15.12.2026, versio 0.9.1)

Telakan välilehti **5 Geometria**; Vienti on nyt *6 Vienti*:

- Tila, luettelo (kohde, kuvaus, lähde; vakavuus värinä ja vihjeessä) ja valitun rivin kuvaus.
  Rivi valitsee kohteen lähdetasolla (päällekkäisyydessä molemmat) ja kohdistaa kartan virheen
  sijaintiin. Rivien, tilan, karttarivien ja kohdistuksen logiikka on ytimessä (`core/geometry.py`:
  `issue_rows`, `status_text`, `export_line`, `map_rows`, `location_box`, `selection`,
  `with_syke`) ja testataan CI:ssä (`tests/unit/test_geometry_dock.py`).
- Väliaikaiset muistitasot ryhmässä *Ryhti-tarkistus* (`linking/geometry.py`: `issue_layers`,
  `remove_issue_layers`); ei tallenneta projektiin, uusi tarkistus korvaa.
- Tarkistus ajetaan muunnoksen ja viennin taustatyössä (virhe ei estä muunnosta eikä vientiä) ja
  painikkeesta. Syken geometriahavainnot liitetään luetteloon (`with_syke`).
- **Korjaa viennissä…** (K-10): ehdotukset lasketaan QGISissa, näytetään tasona
  *korjausehdotukset* ja hyväksytään dialogissa (suositellut valittuina). Hyväksyntä tallentuu
  projektiin, säilyy tasojen uudelleenluvussa ja uudessa muunnoksessa, ja tarkistus ajetaan
  uudelleen. Ohje käsin korjaamiseen QGISin työkaluilla on välilehdellä ja dialogissa.
- Vienti: yhteenvedossa rivi *Geometria: virheitä N (ks. 5 Geometria)*, linkki välilehdelle;
  raportin osa *Geometria ja topologia* tulee telakan tarkistuksesta.
- QGIS-savutesti `tests/qgis/qgis_geometry_smoke.py` kokeilee välilehden rikotulla kaavalla:
  luettelo, tasot, valinta, korjaus, vienti, tallennus ja avaus. Kokeilu käyttäjällä: T-45.

## Toteutus Y1: yleismääräykset (15.12.2026, versio 0.10.0)

Päätös K-7 täydentyy: yleismääräykset tulevat aluerajaustasolta
([suunnitelma_yleismaaraykset_paikkatietoaineistosta.md](../suunnitelma_yleismaaraykset_paikkatietoaineistosta.md),
käyttäjän päätökset K-1–K-9, T-46). Kaavoitusteemat eivät vielä ole mukana.

- `BoundarySource` saa kentät `general_title_field` ja `general_text_field` (muotoversio 9;
  asetustiedostossa `yleismaaraysotsikkokentta` ja `yleismaaraystekstikentta`). `None` = päätellään
  nimestä (`guess_general_fields`, *yleismääräys* + *otsikko* / *teksti*), `""` = ei valittu.
- `plan.general_unit` tekee aluerajauksen tekstistä yhden yksikön (`kind: yleismaarays`), joka
  muunnetaan samassa ajossa kuin kohteiden ryhmät: pilkkominen L-03:n ja osaa alueista koskeva
  kysymys L-05:n mukaan. Ilman otsikkoa otsikko on *Yleismääräykset* (K-3).
- Avain `uuid5(kaavan nimiavaruus, "yleismaarays/<n>")`, joten uudelleenvienti antaa saman
  avaimen. `ryhti_plan.plan_json` kirjoittaa `generalRegulationGroups`; ei kytkentöjä
  kohteisiin; ryhmänumerot jatkavat kaavamääräysryhmien numerointia (K-9).
- `plan_checks.is_exported_general`; uusi kaavan sääntö R-36 (varoitus): tyhjä tai hylätty
  yleismääräysryhmä jätetään pois ja siitä kerrotaan (Ryhti
  `req-generalregulationgroup-spatialplanregulation-spatialplanrecommendation-not-empty`).
  Ryhmän omat sääntötulokset näkyvät kaavan tarkistuksissa.
- Raportissa luku *Yleismääräykset*; kaavakohdepohjat kertovat, ettei yleismääräyksiä viedä
  pohjiin (K-7).
- Testikaavan aluerajaukselle synteettinen yleismääräysteksti
  (`tools/add_test_general_regulations.py`, kenttä `testiaineiston_lahde`; K-8).
- **Syken testiympäristö 15.12.2026:** testikaava yleismääräyksineen (vaiheyleiskaava 22) HTTP 200,
  ei havaintoja.
- Telakan kenttävalinnat ja taulukon rivi tulevat osassa Y2. Siihen asti telakka päättelee kentät
  nimestä.

## Toteutus Y2: yleismääräykset telakassa (15.12.2026, versio 0.10.1)

- *1 Tasot*: aluerajauksen kohdassa kentät *Yleismääräysten otsikko* ja *Yleismääräysten teksti*.
  Ne päätellään, kun aluerajaustaso vaihtuu; saman tason valinta säilyy (myös *(ei valittu)*,
  joka tallennetaan `""`:nä). Tallennetut ja tuodut asetukset palauttavat valinnan.
- *2 Määräykset*: `plan.general_rows` antaa taulukkoon yleismääräysrivin (kohdetyyppi
  *Yleismääräys*, kohteita *koko kaava-alue*) jo ennen muunnosta; rivin valinta valitsee
  aluerajauksen kartalla. `plan.general_text` kertoo yhteenvedossa ja kohdassa *4 Kaava*, mistä
  kentistä ryhmä tulee tai miksi sitä ei ole.
- Muokkaus kuten tekstimuunnoksessa (K-5): ryhmä on välilehdellä *2 Ehdotus*.
- QGIS-savutesti kattaa päättelyn, rivin, karttavalinnan, kohdan 4 tekstin ja avaimen pysyvyyden
  uudelleenviennissä.

## Seuraukset

- Malliin tulevat `PlanSource`, `PlanInfo` ja `PlanFeature` (muotoversio 6); vanhat
  `*.kma.json`-tiedostot latautuvat ennallaan.
- Uusia riippuvuuksia ei tule: GeoPackage luetaan `sqlite3`:lla ja pienellä WKB-lukijalla.
- Ryhdin peittävyys- ja leikkaustoleranssi on selvitettävä Syken testiympäristössä (käyttäjän
  tehtävä T-26); tulos kirjataan tietopohjaan päivämäärineen.
- Arhon latautumistesti (*Tuo kaavasuunnitelma*, 3067) on käyttäjän tehtävä T-27.
- Kaavan laatiminen (piirtäminen, elinkaari, kaava-asia) jää Arholle.
