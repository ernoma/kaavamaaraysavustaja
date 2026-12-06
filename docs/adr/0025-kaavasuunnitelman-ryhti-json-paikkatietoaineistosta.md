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

## Seuraukset

- Malliin tulevat `PlanSource`, `PlanInfo` ja `PlanFeature` (muotoversio 6); vanhat
  `*.kma.json`-tiedostot latautuvat ennallaan.
- Uusia riippuvuuksia ei tule: GeoPackage luetaan `sqlite3`:lla ja pienellä WKB-lukijalla.
- Ryhdin peittävyys- ja leikkaustoleranssi on selvitettävä Syken testiympäristössä (käyttäjän
  tehtävä T-26); tulos kirjataan tietopohjaan päivämäärineen.
- Arhon latautumistesti (*Tuo kaavasuunnitelma*, 3067) on käyttäjän tehtävä T-27.
- Kaavan laatiminen (piirtäminen, elinkaari, kaava-asia) jää Arholle.
