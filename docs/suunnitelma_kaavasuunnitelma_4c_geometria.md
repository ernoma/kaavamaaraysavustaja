# Suunnitelma: kaavasuunnitelman osa 4C, geometria ja topologia

- Tila: **hyväksytty 14.12.2026**. Käyttäjä hyväksyi suositukset K-1–K-9; K-10:ssä viejä
  korjaa kelvottoman geometrian käyttäjän hyväksynnällä, ja ohjeena on myös QGISin työkalut
  käsin korjaamiseen (luku 3.4, luku 11). Osa 4C-2 toteutettu 15.12.2026 (versio 0.9.1). Osa 4C-1 toteutettu 14.12.2026 (versio 0.9.0, ADR-0025
  *Toteutus 4C-1*); seuraavaksi 4C-2 (telakka).
- Vaihe: toteutussuunnitelman vaihe 4, [kaavasuunnitelman suunnitelman](suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md)
  osa **4C** (luku 10): topologiatarkistukset, karttataso, kytketty GeoPackage ja Syken
  havaintojen kohdistus kohteisiin. Hyväksymiskriteeri: tahallaan rikotun aineiston virheet
  löytyvät, ja ne voi paikantaa kartalla.
- Päätökset: [ADR-0025](adr/0025-kaavasuunnitelman-ryhti-json-paikkatietoaineistosta.md) (4A
  versiossa 0.6.0 ja 4B versiossa 0.7.0), ADR-0024 (vaatimusten lähteet), ADR-0017 (telakan
  logiikka ytimessä), ADR-0012 (ei Arhoa). Nykyinen versio 0.8.8.
- Lähteet: Syken toleranssikokeet 14.12.2026 (luku 2, tietopohjassa
  [`knowledge/ryhti/geometria.yaml`](../knowledge/ryhti/geometria.yaml), toisto
  `tools/syke_toleranssikoe.py`); Ryhdin viestiluettelo `knowledge/ryhti/validation_messages.csv`.

**Miksi oma tiedosto eikä uusi luku pääsuunnitelmaan.** Pääsuunnitelma on hyväksytty, ja sen
kysymykset K-1–K-10 on ratkaistu. Osalla 4C on omat kokeet, uudet havainnot Syken toiminnasta ja
omat avoimet kysymykset, kuten palautesuunnitelmalla ([suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md))
ja kaavakohdepohjilla. Pääsuunnitelman lukuihin 3.2 ja 10 lisätään vain viittaus tähän.

## 1 Lähtötilanne: mitä 4A ja 4B jo tekevät geometrialle

| Asia | Missä | Mitä tehdään |
|---|---|---|
| Koordinaattijärjestelmä | R-25 (`core/rules/plan_checks.py`), `linking/layers.py` | sallittu (`kaava.sallitut_srid`) ja yhtenäinen SRID (Ryhti `req-geom-coord-system-not-allowed`, `req-geom-plansrid-mismatch`); QGIS muuntaa lähdetasot viennin järjestelmään (`QgsCoordinateTransform`), komentorivi vie lähdetason järjestelmässä |
| Geometriatyyppi ja rakenne | R-25 (`geometry_problems`) | tyyppi sopii kohdetyyppiin (alue/viiva/piste), renkaat suljettuja ja vähintään 4 pistettä, viivassa 2 pistettä, ei tyhjiä |
| Z- ja M-arvot | `linking/layers.to_geojson`, `core/gpkg.py` | pudotetaan, ja käyttäjälle kerrotaan tasoittain (Ryhti `req-geom-2d-z-value-not-allowed`) |
| Kaaret | `to_geojson` | murretaan viivoiksi (`segmentize`) |
| Toistuvat pisteet | `exporters/ryhti_plan.clean_geometry` | koordinaatit pyöristetään millimetreihin ja sen jälkeen toistuvat pisteet poistetaan (Ryhti `req-geom-secondary-coordinates-not-allowed`; Syke hylkää toistuvan pisteen, luku 2) |
| Geometriaton kohde | `to_geojson`, `read` | jätetään pois ja kerrotaan |
| Kohteiden valinta kartalla | `linking/layers.select_features` | ryhmän kohteet valitaan ja kartta kohdistetaan (vaihe 2) |
| Syken vastaus kaavasta | `core/plan.syke_plan` | koko kaava todellisine geometrioineen; havainnot näytetään tekstinä (sääntö ja viesti), **ei kohteittain** |

**Puuttuu:** geometrian kelvollisuus (itseleikkaus, reiät, yhtenäisyys), aluevarausten
peittävyys (aukot) ja päällekkäisyys, kohteiden pysyminen aluerajauksen sisällä, karttataso
virheiden paikantamiseen ja Syken havaintojen kohdistus kohteisiin. Nyt telakka ja raportti
sanovat, että nämä jäävät Syken tarkistettaviksi (`core/plan.checks_html`,
`exporters/ryhti_plan.report_markdown`, `kma kaava`). Lisäksi Syken suomenkielinen viesti
(`localizedMessage.fi`) dekoodautuu väärin (ä → �), koska vastaus ei ole UTF-8:aa; avustaja
näyttää yleensä tietopohjan viestin, joten vika on piilossa.

`validation/syke_public_api.PLAN_LEVEL_RULE_PARTS` suodattaa kaavatason havainnot vain
**ryhmien** tarkistuksesta synteettisessä kaavassa (Muunnos-välilehti, `kma validate --syke`,
kaavakohdepohjat). Kaavan näkymän Syke-validointi ei suodata mitään, eikä tämä muutu.

## 2 Toleranssikoe Sykessä (T-26, 14.12.2026)

Tekoäly ajoi kokeet kehitysavaimella Syken testiympäristössä. Synteettinen kaava: kaksi
aluevarausta (pääkäyttötarkoitus, ryhmät testikaavasta) vierekkäin 1000 m × 500 m:n
aluerajauksessa (EPSG:3067), elinkaari 03. Tulos on kirjattu tietopohjaan
(`knowledge/ryhti/geometria.yaml`, TP-2026.12-9), ja koe toistuu komennolla
`python tools/syke_toleranssikoe.py [--kaavalaji 21] [--koko]`.

| Tapaus | Kaavalaji 22 (vaiheyleiskaava) | Kaavalaji 21 (yleiskaava; samoin 23, 25) |
|---|---|---|
| Rako, päällekkäisyys tai ylitys 0,1–9 mm | hyväksyy | hyväksyy |
| Päällekkäisyys ≥ 10 mm (myös 2 m:n reunalla) | hylkää: `…area-reservation-prohibited-cutting` molemmille kohteille | hylkää: sama + `…area-reservation-cover` |
| Aluevaraus tai viiva aluerajauksen yli ≥ 10 mm | hylkää: `…spatialplan-spatialplanobject-prohibited-cutting` | hylkää: sama (+ cover, jos aluevaraus) |
| Rako ≥ 10 mm … 100 m, puolet kaava-alueesta tyhjänä, reikä | **hyväksyy** | hylkää: `…area-reservation-cover` |
| Itseleikkaava alue (rusetti) | hylkää: `req-geom-is-valid-detail` *Self-intersection* | sama |
| Toistuva piste | hylkää: `req-geom-secondary-coordinates-not-allowed` | sama |
| Koko testikaava | hyväksyy | **hylkää** cover: *Selvitysalue* ilman pääkäyttötarkoitusta (R-26-varoitus) jättää 51 ha:n aukon |
| Koko testikaava, Selvitysalue pääkäyttötarkoituksen ryhmään | hyväksyy | hyväksyy (kolme alle 0,2 m²:n kapeaa aukkoa ja 1,5 m² ylitystä ovat toleranssin sisällä) |

Johtopäätökset:

1. **Toleranssi on noin 1 cm leveys**, ei pinta-ala: 9 mm hyväksytään ja 10 mm hylätään, ja
   raja on sama 500 m:n ja 2 m:n reunalla. Ryhdin viestiluettelon lause *"Validointi sallii
   0.5mm alueiden päällekkäisyyden"* ei vastaa validointipalvelun toimintaa. ADR-0024:n mukaan
   palvelu ratkaisee: tietopohjan `toleranssi_m: 0.01`. Tämä ei ole Ryhdin ja koodiston
   ristiriita (koodisto ei sano toleranssista mitään).
2. **Peittävyyssääntöä ei sovelleta vaiheyleiskaavaan (22)**, mutta sovelletaan yleiskaavaan
   (21), osayleiskaavaan (23) ja maanalaiseen yleiskaavaan (25). Kuntien yhteistä yleiskaavaa
   (24) ei voitu kokeilla yhdellä kunnalla. Testikaava läpäisee vain siksi, että se on
   vaiheyleiskaava.
3. **Kohdistus:** leikkaus- ja rajasäännön havainnoissa on `instance` (`planObjects[n]` tai
   `planObjects[n].geometryData`) ja `classKey` = kohteen `planObjectKey`; kelvollisuussäännöissä
   `instance` on `plan.planObjects[n].geometry.geometry` ilman `classKey`tä. **Peittävyyssäännön
   havainnossa `instance` on tyhjä**: aukkoa ei voi paikantaa Syken vastauksesta, vaan se on
   laskettava itse.
4. **Kaksi Syken toimintatapaa, jotka eivät seuraa säännön kuvauksesta** (kaavalaji 21):
   - **GH-01:** aluevaraus, jossa on kaksi tai useampia erillisiä osia (MultiPolygon), saa
     peittävyysvirheen, vaikka aluevaraukset peittävät kaava-alueen tarkasti. Yksiosainen
     MultiPolygon hyväksytään. Tämä koskee pääsuunnitelman päätöstä K-9 (moniosainen lähdekohde
     on yksi kaavakohde).
   - **GH-02:** samat aluevaraukset hylätään tai hyväksytään **kohteiden järjestyksen mukaan**:
     jos kaksi toisiaan koskematonta aluevarausta ovat kohdeluettelossa peräkkäin, Syke antaa
     peittävyysvirheen; jos jokainen kohde koskettaa jotakin aiempaa, kaava hyväksytään.
     Todennäköisesti Syke yhdistää aluevaraukset järjestyksessä ja menettää moniosaisen
     välituloksen osia. Testikaava hyväksyttiin myös käänteisessä järjestyksessä.

   Molemmat ilmoitetaan Sykelle (T-43). Siihen asti avustajan on otettava ne huomioon (luku 3.3).

## 3 Tarkistukset

### 3.1 Säännöt ja vakavuudet

Uudet säännöt `rules_v1.yaml`:n uuteen osaan `geometrian_saannot` (versio 9; seuraava vapaa
tunnus on R-32). Kaikkien peruste on Ryhdin sääntö, ja vakavuus on **virhe**, koska Syke hylkää
kaavan. Virheet eivät estä vientiä (pääsuunnitelma luku 4.5): viesti kertoo, että Ryhti hylkää
kaavan.

| Sääntö | Tarkistus | Ryhdin sääntö | Kaavalajit | Vakavuus |
|---|---|---|---|---|
| R-32 | Aluevaraukset peittävät kaava-alueen: aukot (aluerajaus − pääkäyttötarkoituksen aluevarausten yhdiste). Viesti kertoo, jos aukossa on aluevaraustason kohde ilman pääkäyttötarkoitusta (R-26), kuten testikaavan *Selvitysalue*. | `req-geom-spatialplan-area-reservation-cover` | `geometria.yaml`: 21, 23, 25 (ja 24 oletuksena, K-1) | virhe |
| R-33 | Aluevaraukset (pääkäyttötarkoitus) eivät ole päällekkäin; pari kerrallaan | `…area-reservation-prohibited-cutting` (ja 21:ssä myös cover) | kaikki | virhe |
| R-34 | Kaavakohde (alue, viiva, piste) ei ulotu aluerajauksen ulkopuolelle | `req-geom-spatialplan-spatialplanobject-prohibited-cutting` | kaikki | virhe |
| R-35 | Kelvollinen geometria: itseleikkaus, reiän tai renkaan leikkaus, reikä ulkorenkaan ulkopuolella, sisäosa ei yhtenäinen, liian vähän pisteitä viennin pyöristyksen jälkeen. Korjattavissa viennissä käyttäjän hyväksynnällä (luku 3.4) | `req-geom-is-valid-detail`, `req-geom-self-intersection-prohibited`, `req-geom-area-prohibited-cutting`, `req-geom-unity-area`, `req-geom-linestring-prohibited-cutting` | kaikki | virhe |

Kaikki tarkistetaan **vietävistä geometrioista** (viennin koordinaatisto, millimetripyöristys ja
toistuvien pisteiden poisto tehtynä), jotta tarkistus koskee täsmälleen sitä, mitä Syke saa.
R-25 (SRID ja rakenne) jää ytimeen ennalleen.

Pääsuunnitelman luvun 4.5 kohta 5 (*osa-alueet, jotka eivät ole minkään aluevarauksen päällä*)
jätetään pois: sille ei ole perustetta Ryhdissä (ADR-0024, K-8).

### 3.2 Toleranssi dataksi

`knowledge/ryhti/geometria.yaml` (tehty tässä, TP-2026.12-9) sisältää `toleranssi_m: 0.01`,
säännöt kaavalajeineen (`kaavalajit`, `ei_sovelleta`, `ei_testattu`), kohdistustavan
(`kohdistus: kohde | ei`), havainnot GH-01 ja GH-02 sekä päivätyt testit. Rakentaja tarkistaa
rakenteen. Osassa 4C-1 `KnowledgeBase` lukee sen (`kb.geometry`), eikä koodissa ole lukuja.

Leveysraja lasketaan samalla tavalla kaikille tarkistuksille: aukko, päällekkäisyys tai ylitys on
virhe, jos se ei häviä sisäpuskurilla 0,45 × toleranssi (eli sen leveys on noin 9 mm tai enemmän);
viivan tai pisteen ylitys on virhe, jos kohde ei ole aluerajauksen 0,9 × toleranssin puskurin
sisällä. Kerroin on perusteltu kokeella (9 mm hyväksytään, 10 mm hylätään) ja kirjataan
tietopohjaan (`leveyskerroin`). Kapeat alle toleranssin raot eivät näy käyttäjälle lainkaan
(K-2).

### 3.3 Vienti Syken toiminnan mukaiseksi (GH-01, GH-02)

- **Järjestys (GH-02, K-4):** viejä järjestää aluevaraukset niin, että jokainen koskettaa
  jotakin aiempaa (leveyshaku naapuruusverkossa, alkaen suurimmasta). Naapuruus lasketaan
  ytimessä yhteisistä pisteistä (pyöristetyt koordinaatit, stdlib), ja QGIS-osa tarkentaa sen
  geometrialla (kohteet koskettavat ilman yhteistä pistettä). Järjestyksellä ei ole merkitystä
  Ryhdille eikä Arholle; avaimet pysyvät.
- **Moniosainen aluevaraus (GH-01, K-3 = a):** viejä jakaa vain peittävyyssäännön
  kaavalajeissa (21, 23, 24, 25) moniosaisen aluevarauksen osiin, joista kukin on oma kaavakohde
  samalla ryhmällä. Ensimmäinen osa pitää kohteen avaimen, ja muut saavat avaimen
  `uuid5(…, taso/fid/osa n)`. Raportti ja telakka kertovat jaosta. Lähdetasoa ei muuteta.
  Tämä on poikkeus pääsuunnitelman päätökseen K-9, ja se poistetaan, kun Syke korjaa GH-01:n.

### 3.4 Kelvottomien geometrioiden korjaus viennissä (K-10)

Kelvottoman geometrian (R-35) voi korjata kahdella tavalla, ja telakka kertoo molemmat:

1. **Viejä korjaa käyttäjän hyväksynnällä.** *5 Geometria* -välilehdellä R-35-rivin kohdalla
   (ja yhteisesti kaikille) on *Korjaa viennissä…*. Avustaja laskee korjauksen QGISissa
   (`QgsGeometry.makeValid`, menetelmä *Structure*, joka säilyttää pinta-alan; vanhemmassa
   GEOSissa *Linework*) vietävästä geometriasta ja näyttää ennen hyväksyntää kohteittain, mitä
   muuttuu: pinta-ala ennen ja jälkeen, osien määrä ja korjattu geometria väliaikaisella
   karttatasolla. Tuloksesta otetaan vain kohdetyypin geometriat (aluekohteesta alueet,
   viivasta viivat); jos korjaus muuttaa geometriatyyppiä, kadottaa osan tai muuttaa
   pinta-alaa yli toleranssin verran (leveys × piiri), se merkitään selvästi, eikä sitä tarjota
   oletuksena hyväksyttäväksi. Hyväksyntä tallentuu projektiin kohteen avaimella ja geometrian
   tiivisteellä (`PlanSource.geometry_fixes`, projektin muoto 8); jos lähdegeometria muuttuu,
   hyväksyntä raukeaa ja kysytään uudelleen. Korjaus tehdään vain vietävään geometriaan,
   **lähdetasoa ei muuteta**. Korjattu kohde tarkistetaan uudelleen (R-32–R-35), ja raportti
   luettelee korjatut kohteet. Jos korjaus jakaa aluevarauksen moniosaiseksi, siihen
   sovelletaan luvun 3.3 jakoa.
2. **Käsin QGISissa.** Viesti ja käyttöohje neuvovat QGISin työkalut: *Tarkista kelvollisuus*
   (Processing `qgis:checkvalidity`) virheiden löytämiseen, *Korjaa geometriat*
   (`native:fixgeometries`) uudeksi tasoksi ja *Geometrian tarkistin* (Geometry Checker)
   lähdetason korjaamiseen kohde kohteelta; sen jälkeen *Tarkista geometriat* uudelleen.

Komentorivi (`kma kaava`) ei korjaa, koska ydin ei laske geometriaa (K-7). Se käyttää
projektiin tallennettuja korjauksia vain, jos ne on tehty QGISissa; muuten se kertoo
kelvottomuudesta Syken havaintona.

## 4 Syken havaintojen kohdistus

Ytimessä (`core/geometry.py`, uusi):

1. `SykeFinding` saa kentät `instance` ja `class_key` (`details`-kentästä) ja ominaisuuden
   `object_index` (säännöllinen lauseke `planObjects\[(\d+)\]`).
2. `syke_plan` säilyttää lähetetyn kaavan kohdeavainten järjestyksen. Kohdistus:
   `class_key` → `PlanFeature.key` → (taso, fid); muuten `object_index` → avain samasta
   listasta; ilman kumpaakaan havainto koskee koko kaavaa. Jaetun moniosaisen kohteen osa (K-3)
   kohdistuu alkuperäiseen lähdekohteeseen.
3. Peittävyyshavainnolla ei ole kohdetta: rivi kertoo, että Syke löysi aukon, ja viittaa
   paikalliseen R-32:n tulokseen (aukot ovat karttatasolla). Jos paikallinen tarkistus ei löydä
   aukkoa, viesti kertoo GH-01/GH-02-mahdollisuudesta.
4. Viesti on tietopohjan suomenkielinen viesti (`kb.ryhti_message`) ja raakavirhe suomeksi
   (esim. *Self-intersection* → *alue leikkaa itseään*). Vastaus dekoodataan sen merkistön
   mukaan, ja varalla UTF-8 → Latin-1.

Kohdistetut Syken rivit näkyvät samassa luettelossa kuin paikalliset (luku 5), lähteenä *Syke*.
Komentorivi (`kma kaava --syke`) tulostaa saman: *taso/fid* ja viesti.

## 5 Käyttöliittymä

**Uusi välilehti *5 Geometria*** kaavan näkymään (*Vienti* siirtyy kuudenneksi, K-6):

```text
┌ 5 Geometria ───────────────────────────────────────────────────────────┐
│ Kaavalaji vaiheyleiskaava: Syke ei tarkista aluevarausten peittävyyttä.│
│ Virheitä 4, varoituksia 0. Ryhti hylkää kaavan, kunnes virheet on      │
│ korjattu. Tarkistettu 14.12.2026 12.05, koordinaatisto EPSG:3067.      │
│ [Tarkista geometriat]  [☑ Näytä virheet kartalla]                      │
│ Vakavuus │ Taso                 │ Kohde │ Kuvaus                 │Lähde│
│ virhe    │ kaava_aluevaraukset  │ fid 3 │ Päällekkäin kohteen    │avust│
│          │                      │       │ fid 7 kanssa 2,4 m²    │     │
│ virhe    │ kaava_viivakohteet   │ fid 2 │ Ulottuu 3,1 m          │Syke │
│          │                      │       │ aluerajauksen yli      │     │
│ virhe    │ (aluerajaus)         │ –     │ Aukko 51 ha; alueella  │avust│
│          │                      │       │ Selvitysalue ilman     │     │
│          │                      │       │ pääkäyttötarkoitusta   │     │
└────────────────────────────────────────────────────────────────────────┘
```

- **Luettelo:** *vakavuus · taso · kohde · kuvaus · lähde (avustaja / Syke)*, järjestys:
  virheet ensin, sitten taso ja fid. Kuvaus selkokielellä ilman sääntötunnistetta; sääntö
  (R-nn ja Ryhdin tunniste) työkaluvihjeessä. Pinta-alat ja pituudet pyöristettyinä (m², ha, m).
- **Rivin valinta** valitsee kohteen sen lähdetasolla (`select_features`) ja kohdistaa kartan
  virheen sijaintiin (aukon, päällekkäisyyden tai ylityksen osa; kelvottomuuden piste);
  kaava-alueen rivi kohdistaa virheen osaan.
- **Korjaa viennissä…** R-35-riveillä (luku 3.4): esikatselu, muutokset kohteittain ja
  hyväksyntä; ohjeteksti QGISin työkaluista käsin korjaamiseen.
- **Väliaikainen karttataso** (K-9): QGIS-projektiin ryhmä *Ryhti-tarkistus* ja siihen
  muistitasot *alueet* (aukot, päällekkäisyydet, ylittävät osat), *viivat* (ylittävät viivan
  osat) ja *pisteet* (kelvottomuuden sijainnit, rajan ulkopuolella olevat pisteet), vain
  tarpeelliset. Kentät: sääntö, vakavuus, taso, fid, kuvaus, pinta-ala/pituus. Punainen tyyli,
  ryhmä kartan päälle. Uusi tarkistus korvaa tasot; tasoja ei tallenneta (QGISin *Tee
  pysyväksi* riittää, jos käyttäjä haluaa).
- **Milloin ajetaan** (K-6): automaattisesti `QgsTask`issa muunnoksen jälkeen (R-32 ja R-33
  tarvitsevat tiedon, millä ryhmillä on pääkäyttötarkoitus) ja *Vienti*-välilehden *Tarkista*-
  ja *Vie*-painikkeissa ennen vientiä, sekä painikkeesta. Tulos merkitään vanhentuneeksi, jos
  geometrioiden tai ryhmien tiiviste muuttuu (sama tiiviste kuin `SourceData.digest`).
- **Vienti-välilehti:** yhteenvetoon rivi *Geometria: virheitä N (ks. 5 Geometria)*; Syken
  havainnot lisätään 5 Geometria -luetteloon ja vientitulokseen linkki sinne.
- Tarkistus koskee vietävää koordinaatistoa. Jos käyttäjä vaihtaa viennin koordinaatiston,
  tulos vanhenee (geometriat luetaan uudelleen kuten nyt).

## 6 Kytketty GeoPackage

Pääsuunnitelman luvussa 4.6 *kytketty GeoPackage* (`<kaava>_kytketty.gpkg` ja
`_kytkenta.csv`) on lähdekohteiden kopio, jossa on kentät `kma_ryhma_avain`, `kma_ryhma_otsikko`
ja `kma_kohde_avain`. Sen tarkoitus on Arhon varapolku (luku 7.2: kirjasto ja *Tuo
kaavakohteita* ryhmä kerrallaan) ja kohteiden yhdistäminen muihin aineistoihin. Geometrian
tarkistus ja virheiden paikannus eivät tarvitse sitä (karttataso ja lähdetason valinta riittävät).
**Suositus: siirretään osaan 4D** Arho-kirjaston ja ryhmän kohteiden valinnan kanssa (K-5).

## 7 Arkkitehtuuri ja muutokset tiedostoittain

Periaate: ydin luokittelee, muotoilee, kohdistaa ja pitää tilan; `linking/` tekee vain
geometrialaskennan QGISin `QgsGeometry`-luokalla (GEOS); `plugin/` kokoaa widgetit ja ajaa työn
`QgsTask`issa (ADR-0017). Laskenta ottaa sisään GeoJSON-sanakirjoja ja palauttaa raakatuloksia
(sääntö, kohdeavaimet, mitta, sijainti GeoJSONina), joten se ei käsittele tasoja ja toimii
taustasäikeessä.

| Tiedosto | Muutos |
|---|---|
| `knowledge/ryhti/geometria.yaml` | tehty (T-26); 4C-1:ssä `leveyskerroin` |
| `knowledge/rules/rules_v1.yaml` | versio 9: osa `geometrian_saannot` (R-32–R-35) |
| `tools/build_knowledge.py` | `geometria.yaml` tehty; uuden osan tarkistus (tunnukset uniikkeja kaikissa osissa, Ryhdin tunnisteet viestiluettelossa tai `ryhti_lisasaannot`issa) |
| `knowledge/base.py` | `kb.geometry` |
| `core/geometry.py` (uusi) | `GeometryIssue` (sääntö, vakavuus, taso, fid, avain, mitta, sijainti, lähde), `RawIssue` → `GeometryIssue` (vakavuus säännöstä, selkokielinen viesti), sovellettavat säännöt kaavalajin mukaan, Syken havaintojen kohdistus (luku 4), luettelon järjestys, yhteenveto, HTML ja raportin osa, naapuruus yhteisistä pisteistä ja vientijärjestys (GH-02), moniosaisen aluevarauksen jako (GH-01, K-3), korjausten hyväksyntä ja voimassaolo tiivisteellä (K-10), tiiviste |
| `core/plan.py` | `SykePlanResult` säilyttää havainnot rakenteisina ja kohdistettuina; `checks_html`in "ei vielä tarkisteta" -lause korvataan geometriarivillä; telakan tila (viimeisin tulos ja tiiviste) |
| `core/model.py` | `PlanSource.geometry_fixes` (hyväksytyt korjaukset: kohteen avain, lähdegeometrian tiiviste, korjattu GeoJSON), projektin muoto 8; tarkistuksen tulosta ei tallenneta (lasketaan uudelleen) |
| `exporters/ryhti_plan.py` | vientijärjestys, jako (K-3), raportin geometriaosa (paikallinen tulos, jos annettu, muuten nykyinen lause), kaavalajin peittävyyshuomautus |
| `validation/syke_public_api.py` | `instance`, `class_key`, `object_index`; merkistön käsittely |
| `linking/geometry.py` (uusi, QGIS) | `run_checks(boundary, features, main_use_keys, tolerance, rules, should_stop)` → raakatulokset (`validateGeometry` GEOS-menetelmällä, `unaryUnion`, `difference`, `intersection`, `QgsSpatialIndex` parien hakuun, puskurit); `neighbours(...)` vientijärjestykseen; `fix_geometry(geojson)` → korjattu GeoJSON ja muutokset (K-10); `issue_layers(issues, crs)` muistitasot (pääsäie); `zoom_to_issue` |
| `plugin/plan_page.py` | välilehti *5 Geometria* (luku 5), automaattiset ajot, Syke-rivit, *Korjaa viennissä…* -dialogi, Vienti 6:ksi |
| `cli.py` | `kma kaava --syke` tulostaa kohdistetut havainnot (taso/fid) ja kaavalajin peittävyyshuomautuksen; viejän järjestys ja jako koskevat myös komentoriviä; paikallista topologiaa ei (K-7) |
| `docs/kayttoohje.md`, ADR-0025 | luku *Geometriatarkistus*; *Toteutus 4C* |

**Kevyt tarkistus ilman QGISia (K-7).** Suositus: ei. Kelvollisuus ja topologia ilman
geometriakirjastoa olisivat oma laskentamoottori (arkkitehtuurisääntö 8), ja Syke tarkistaa
saman komentoriviltä. Komentorivi saa kohdistuksen (taso/fid), joka on ytimessä joka tapauksessa,
sekä vientijärjestyksen. Vaihtoehto b olisi pieni stdlib-tarkistus: pisteet aluerajauksen
ulkopuolella (piste monikulmiossa ja etäisyys reunaan) ja pinta-alojen tase (aluevarausten
pinta-alojen summa vs. aluerajaus), mutta se ei paikanna aukkoja eikä löydä itseleikkauksia.

Uusia riippuvuuksia ei tarvita: QGIS sisältää GEOSin.

## 8 Testaus

- **Tahallaan rikottu testiaineisto** `tests/data/rikottu/`: pieni synteettinen kaava
  GeoPackageina (aluerajaus 1000 m × 500 m, EPSG:3067, aluevaraus-, osa-alue-, viiva- ja
  pistetasot), asetukset `kaava_rikottu_asetukset.yaml` ja odotetut virheet `odotetut.yaml`
  (sääntö, taso, fid). Virheet: aukko 2 m (R-32), päällekkäisyys 0,5 m (R-33), aluevaraus 1 m
  rajan yli ja viiva 5 m rajan yli sekä piste rajan ulkopuolella (R-34), itseleikkaava osa-alue
  (R-35), moniosainen aluevaraus (GH-01) sekä vertailuksi 5 mm:n rako ja päällekkäisyys, joita ei
  saa ilmoittaa. Aineisto tehdään toistettavasti skriptillä `tools/make_broken_plan.py` (stdlib:
  pieni GeoPackage- ja WKB-kirjoittaja testejä varten, sama muoto, jonka `core/gpkg.py` lukee).
- **Yksikkötestit (CI, ilman QGISia):** Syken havaintojen kohdistus tallennetuista vastauksista
  (`tests/data/syke_geometria/*.json`, 14.12.2026: leikkaus, raja, kelvollisuus, peittävyys
  ilman instancea), kaavalajin mukainen soveltaminen (22 vs. 21), raakatuloksesta viestiksi ja
  vakavuudeksi, luettelon järjestys ja yhteenveto, vientijärjestys (GH-02: neljän kaistan
  tapaus), moniosaisen jako ja avaimet (K-3), korjausten hyväksynnän tallennus ja raukeaminen
  (K-10), projektin muodon 7 → 8 lataus, merkistö, rakentajan tarkistukset ja
  `kb.geometry`.
- **QGIS-savutesti** (`tests/qgis/qgis_plan_smoke.py` laajennettuna tai oma
  `qgis_geometry_smoke.py`): rikottu aineisto → odotetut virheet täsmälleen (ei vääriä
  hälytyksiä 5 mm:stä), muistitasot syntyvät, rivin valinta valitsee oikean kohteen,
  itseleikkaavan osa-alueen korjaus hyväksytään ja R-35 poistuu (lähdetaso ennallaan);
  testiaineisto kaavalajilla 22 ilman virheitä ja kaavalajilla 21 täsmälleen yksi aukko
  (*Selvitysalue*).
- **Syke (live, `-m live`):** rikottu aineisto → Syken havainnot kohdistuvat samoihin kohteisiin
  kuin paikallinen tarkistus; korjattu järjestys ja jako (GH-01, GH-02) läpäisevät.

## 9 Vaiheistus ja arvio

| Osa | Sisältö | Hyväksymiskriteeri | Versio | Arvio |
|---|---|---|---|---|
| **4C-1 Ydin ja tarkistukset** | `geometria.yaml` (tehty), säännöt R-32–R-35, `core/geometry.py`, `linking/geometry.py` (myös korjauksen laskenta), Syken kohdistus, vientijärjestys ja jako, rikottu testiaineisto, yksikkötestit, `kma kaava --syke` kohteittain | rikotun aineiston odotetut virheet löytyvät QGISin Pythonilla (savutesti ilman telakkaa) ja Syken havainnot kohdistuvat komentorivillä | 0.9.0 | 3–4 pv |
| **4C-2 Telakka** | välilehti *5 Geometria*, muistitasot, *Korjaa viennissä…*, rivin valinta ja kohdistus, automaattiset ajot, Syke-rivit, Vienti-yhteenveto, raportti, käyttöohje, ADR-0025 *Toteutus 4C*, savutesti | paikkatietoasiantuntija löytää rikotun aineiston virheet ja paikantaa ne kartalla (T-45) | 0.9.1 | 3–4 pv |

Kytketty GeoPackage siirtyy osaan 4D (K-5).

## 10 Riskit

| Riski | Hallinta |
|---|---|
| Syke muuttaa toleranssia (kuvauksen 0,5 mm) tai korjaa GH-01/GH-02:n | toleranssi ja havainnot ovat dataa; `tools/syke_toleranssikoe.py` toistaa kokeet; testi päivätään uudelleen ennen jokaista julkaisua, jossa geometria muuttuu |
| GEOS (QGIS) ja Syken geometriakirjasto tulkitsevat kelvollisuuden eri tavoin | tarkistus tehdään vietävistä geometrioista; Syken havainnot näkyvät samassa luettelossa, joten ero näkyy heti; erot kirjataan `geometria.yaml`:iin |
| Suuri aineisto (tuhansia kohteita) hidastaa | `QgsTask`, `QgsSpatialIndex`, yhdiste kerran; keskeytys (`should_stop`) |
| Millimetripyöristys tekee kelvottomaksi (esim. hyvin kapea piikki) | tarkistetaan pyöristetyt geometriat; virhe näkyy R-35:nä |
| Kohdistus indeksillä menee pieleen, jos vienti ja validointi eroavat | sama `plan_json`-olio ja avainjärjestys; `classKey` ensisijainen |
| Viejän korjaus (K-10) muuttaa geometriaa tavalla, jota käyttäjä ei odota | esikatselu ja muutokset kohteittain ennen hyväksyntää; tyyppiä tai pinta-alaa muuttavat korjaukset merkitään eikä niitä hyväksytä oletuksena; hyväksyntä raukeaa lähteen muuttuessa; lähdetaso ennallaan |
| Moniosaisen jako (K-3) muuttaa kohdemäärää Arhossa | vain peittävyyssäännön kaavalajeissa ja kerrotaan; poistetaan, kun Syke korjaa GH-01:n |

## 11 Kysymykset käyttäjälle

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Tarkistetaanko aluevarausten peittävyys (R-32) vaiheyleiskaavassa, jota Syke ei tarkista? | a) ei: telakka kertoo, että Syke ei sovella sääntöä vaiheyleiskaavaan; b) huomiona (ei virhe); c) virheenä kuten säännön kuvauksessa. Kuntien yhteinen yleiskaava (24, ei testattu): kuten 21 | **a** (Syke ratkaisee, ADR-0024); 24 kuten 21 |
| K-2 | Mikä toleranssi? | a) Syken mukaan 1 cm: alle toleranssin ei näytetä mitään; b) virhe 1 cm:stä ja huomio 0,5 mm–1 cm (Ryhdin kuvaus); c) 0,5 mm virheenä | **a**; kuvauksen 0,5 mm mainitaan käyttöohjeessa, ja koe uusitaan, jos Syke muuttuu |
| K-3 | Moniosainen aluevaraus (GH-01) yleis-, osa- ja maanalaisessa yleiskaavassa | a) viejä jakaa sen osiin (osat omiksi kaavakohteiksi samalla ryhmällä, lähde ennallaan; poikkeus K-9:ään); b) virhe R-36 ja ohje jakaa kohde QGISissa; c) ei mitään, odotetaan Syken korjausta | **a** (yksiselitteinen viennin korjaus, luku 4.5) |
| K-4 | Järjestetäänkö aluevaraukset viennissä (GH-02)? | a) kyllä, aina; b) vain peittävyyssäännön kaavalajeissa; c) ei | **a** (järjestyksellä ei ole muuta merkitystä) |
| K-5 | Kytketty GeoPackage (`_kytketty.gpkg`, `_kytkenta.csv`) | a) siirretään osaan 4D Arhon varapolun kanssa; b) tehdään 4C:ssä | **a** |
| K-6 | Missä ja milloin tarkistus | a) oma välilehti *5 Geometria*; automaattisesti muunnoksen jälkeen ja ennen vientiä sekä painikkeesta; b) osa Vienti-välilehteä, vain painikkeesta | **a** |
| K-7 | Tarkistus komentorivillä ilman QGISia | a) ei paikallista topologiaa: Syken havainnot kohdistetaan taso/fid-tasolle; b) lisäksi kevyt stdlib-tarkistus (pisteet rajan ulkopuolella, pinta-alojen tase); c) QGISin Python (`qgis_process`) komentoriviltä | **a** |
| K-8 | Osa-alue, joka ei ole minkään aluevarauksen päällä (pääsuunnitelma 4.5 kohta 5) | a) jätetään pois (ei Ryhdin perustetta); b) huomiona | **a** |
| K-9 | Tarkistustason säilyvyys | a) väliaikaiset muistitasot, korvataan uudella ajolla; b) tallennetaan viennin mukana GeoPackageksi | **a** |
| K-10 | Kelvottomat geometriat (R-35) | a) ei automaattista korjausta: ohjeeksi QGISin *Korjaa geometriat* tai *Geometrian tarkistin*; b) viejä korjaa (`makeValid`) käyttäjän hyväksynnällä | **a** (korjaus ei ole yksiselitteinen) |

**Päätökset 14.12.2026:** käyttäjä hyväksyi suositukset K-1–K-9. **K-10: b** – viejä korjaa
kelvottoman geometrian käyttäjän hyväksynnällä, ja käyttäjälle annetaan ohjeeksi QGISin
työkalut, jos hän haluaa korjata käsin (luku 3.4). Koska K-3 = a, sääntöä R-36 ei tehdä.
