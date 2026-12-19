# Suunnitelma: omat paneelit teemaprojektille ja kaavan kokoamiselle

- Tila: **hyväksytty 17.12.2026**: käyttäjä hyväksyi suositukset K-1–K-11 (luku 11, tehtävä
  T-55). Päätös on kirjattu ADR:ksi
  [ADR-0029](adr/0029-roolien-paneelit-teemaprojekti-ja-kaavan-kokoaminen.md), joka muuttaa
  ADR-0028:n kohtia 6 ja 7 (teemataulukko ja teemaprojektit näkymässä *Kaava aineistosta*),
  ADR-0028:n päätöstä K-18 (*Kokoa uudelleen*) ja ADR-0025:n telakkaa. **Osa R1 toteutettu
  17.12.2026 (0.12.1)**: istunto `plugin/session.py` ja kysymys- ja muokkausosa
  `plugin/review_panel.py` ilman näkyvää muutosta (ADR-0029, *Toteutus R1*). **Osa R2 toteutettu
  17.12.2026 (0.13.0)**: paneeli *Teemaprojekti*, valmius ja luovutus (ADR-0029, *Toteutus R2*).
  **Osa R3 toteutettu 17.12.2026 (0.13.1)**: paneeli *Kaavan kokoaminen*, suhteelliset polut ja
  *Kaava aineistosta* pois telakasta (ADR-0029, *Toteutus R3*). **Osa R4 toteutettu 19.12.2026
  (0.13.2)**: palaute teemaprojekteille (ADR-0029, *Toteutus R4*). Kaikki osat on toteutettu;
  kokeilu T-56 odottaa käyttäjää.
- Tavoite: kaavasuunnittelijalla ja paikkatietoasiantuntijalla on lisäosassa kummallakin oma
  QGIS-paneeli, jossa on vain hänen työnsä vaiheet:
  - **Teemaprojekti** (kaavasuunnittelija). Hän muuntaa omien teemojensa paikkatietoaineistosta
    teeman Ryhti-yhteensopivat kaavakohteet, kaavamääräysryhmät ja yleismääräykset. Aineistossa
    on teemoittain kaavan rajaus (mahdollisine yleismääräyksineen) sekä mahdolliset
    aluevaraukset, täydentävät aluekohteet, viivakohteet ja pistekohteet kaavamääräyksineen.
    Hän tarkistaa tuloksen ja luovuttaa sen teemaprojektina (`*.kma.json`).
  - **Kaavan kokoaminen** (paikkatietoasiantuntija). Hän seuraa ja yhdistää teemaprojektit,
    ratkaisee erot, antaa kaavan tiedot, tarkistaa koko kaavan ja vie kaavasuunnitelman
    Ryhti-JSONin Ryhtiin toimitettavaksi. Lisäksi hän antaa palautetta kaavasuunnittelijoille.
- Painotus: käyttöliittymä (päätös 6.12.2026); kielimallityötä ei tarvita. Ensisijainen
  loppukäyttäjä on kaavasuunnittelija (ADR-0027). Kokeilut tehdään yleiskaavalla (päätös
  30.11.2026).
- Ei edellytä Arhoa eikä kaavoittajia (ADR-0012). Kumpikin paneeli toimii QGISissa ilman Arhoa.
- Rajaus: ydin, joka yhdistää teemaprojektit (ADR-0028, osa T3, versio 0.12.0), on valmis ja
  pysyy. Tämä suunnitelma koskee käyttöliittymää ja sen tarvitsemaa ydinlogiikkaa (valmius,
  teemaprojektien tila ja palaute). Toimitus Ryhtiin rajapinnan kautta ei kuulu tähän: tulos on
  Ryhti-JSON-tiedosto kuten nyt.
- Lähteet: käyttäjän pyyntö 17.12.2026; ADR-0017, ADR-0025, ADR-0027 ja ADR-0028;
  [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md)
  luku 4.11; käyttöohjeen luku *Teemaprojektit ja niiden yhdistäminen*; lisäosa 0.12.0
  (`plugin/dock.py`, `plugin/plan_page.py`, `plugin/merge_dialog.py`).

## 1 Nykytila ja ero tarpeeseen

Lisäosassa on yksi telakka, *Kaavamääräysavustaja*, ja siinä viisi välilehteä: tekstimuunnoksen
*1 Syöte*, *2 Ehdotus* ja *3 Vienti* sekä *Kaava aineistosta* (vaiheet *1 Tasot* – *6 Vienti*) ja
*Kaavakohdepohjat*. Teemaprojekti ja yhdistetty kaava tehdään samassa näkymässä *Kaava
aineistosta*:

| Nyt (0.12.0) | Tarve |
|---|---|
| Vaiheessa *1 Tasot* ovat rinnakkain kaavasuunnittelijan rasti *Teemaprojekti* sekä yhdistäjän *Yhdistä teemaprojektit…* ja *Päivitä yhdistelmä* | Kumpikin näkee vain oman työnsä |
| Kaavasuunnittelija näkee vaiheet, joita hän ei tarvitse: yhdistämisen, koko kaavan tiedot (*4 Kaava*) ja viennin, joka on teemaprojektissa vain teemaote | Teemaprojektin vaiheet päättyvät tarkistukseen ja luovutukseen |
| Yhdistäjä näkee teemojen ja tasojen teon, kentät ja *Kokoa kaavamääräykset*, vaikka yhdistäminen käyttää tallennettuja kohteita ilman tasoja (K-18) | Kokoamisen vaiheet alkavat teemaprojekteista |
| Kaavan kysymykset ja kaavamääräysryhmien muokkaus ovat toisella välilehdellä (*2 Ehdotus*), joka on yhteinen tekstimuunnoksen kanssa | Muunnos, kysymykset ja muokkaus samassa paneelissa |
| Telakassa on yksi projekti kerrallaan: tekstimuunnos tai kaava. Teemaprojekti ja yhdistetty kaava eivät voi olla auki yhtä aikaa, vaan roolia vaihdettaessa näkymä tyhjennetään (T-54: *Resetoi lomake*) | Kummallakin paneelilla oma projekti; molemmat voivat olla auki samassa QGISissa |
| Teemaprojektit valitaan modaalisessa ikkunassa. Yhdistämisen jälkeen niiden tila näkyy vain tekstirivinä (*Muuttuneet teemaprojektit: …*) | Pysyvä luettelo teemaprojekteista ja niiden tilasta |
| Kaavasuunnittelija ei näe, onko teemaprojekti valmis yhdistettäväksi (avoimet kysymykset, virheet, puuttuvat kirjaintunnukset tai kansalliset kaavoitusteemat) | Valmius näkyy, ja luovutus kirjataan |
| Yhdistäjä löytää virheitä, jotka voi korjata vain teeman tekijä (lähdetasot ovat hänen), mutta hän ei voi osoittaa niitä teemaprojekteittain | Palaute teemaprojekteittain kaavasuunnittelijalle |

## 2 Käyttäjät ja työnkulku

### 2.1 Roolit

- **Kaavasuunnittelija** (ensisijainen loppukäyttäjä, ADR-0027) vastaa yhdestä tai useammasta
  teemasta: tasoista ja niiden kaavamääräyksistä, kansallisista kaavoitusteemoista, muunnoksen
  ratkaisuista ja muokkauksista sekä teeman tarkistuksesta. Tulos on teemaprojekti. Hän ei tee
  toimitettavaa Ryhti-JSONia.
- **Paikkatietoasiantuntija** (kokoaja) kokoaa teemaprojektit yhdeksi kaavaksi. Hän seuraa
  projekteja, ratkaisee erot, antaa kaavan tiedot ja pääteeman, tarkistaa koko kaavan ja vie
  kaavasuunnitelman Ryhti-JSONin. Teemojen sisällön (lähdetasot ja kaavamääräykset) korjaa
  kaavasuunnittelija palautteen perusteella (K-4).
- Sama henkilö voi toimia kummassakin roolissa (esim. kokeiluissa tai pienessä kunnassa), joten
  molemmat paneelit voivat olla auki yhtä aikaa.

### 2.2 Työnkulku

```text
Kaavasuunnittelija: paneeli Teemaprojekti           Paikkatietoasiantuntija: paneeli Kaavan kokoaminen
─────────────────────────────────────────           ──────────────────────────────────────────────────
1 Teemat: omat teemat, tasot, kansalliset teemat    1 Teemaprojektit: lisää, tila, Yhdistä / Päivitä
2 Määräykset: kokoa, ryhmät, aineiston huomiot      2 Erot: kortit ja aineiston huomiot
3 Muunnos: kysymykset, muokkaus, kirjaintunnukset   3 Kaava: kaavan tiedot ja pääteema
4 Tarkistus: säännöt, geometria, teemaote (Syke)    4 Tarkistus: säännöt, geometria, Syke, palaute
5 Luovutus: valmius → Luovuta kokoajalle ─────────▶ 5 Vienti: kaavasuunnitelman Ryhti-JSON
       ▲            (*.kma.json jaettuun kansioon)          │
       └───────────── palaute teemaprojekteittain ◀─────────┘
```

Teemaprojektit siirtyvät tiedostoina, esimerkiksi verkkolevyn jaetussa kansiossa. Palvelinta tai
tietokantaa ei tarvita (CLAUDE.md, sääntö 8).

## 3 Reunaehdot

- **Sama ydin ja sama tulos.** Paneelit käyttävät nykyisiä ydinmoduuleja (`core/plan.py`,
  `core/themes.py`, `core/merge.py`, `core/geometry.py`). Kokoamisen paneelin Ryhti-JSON on merkki
  merkiltä sama kuin `kma kaava yhdista` -komennon ja sama kuin saman kaavan yhdessä projektissa
  (ADR-0028, *Toteutus T3*). Vaatimukset tulevat edelleen Ryhdistä, koodistoista ja
  kaavatietomallista (ADR-0024).
- **Logiikka ytimessä** (arkkitehtuurisääntö 1, ADR-0017). Valmius, teemaprojektien tila,
  palaute ja projektin roolin päättely ovat QGISista riippumattomassa ytimessä, ja ne testataan
  CI:ssä. Paneelit vain kokoavat widgetit ja ajavat työn `QgsTask`issa.
- **Ei uusia riippuvuuksia** eikä taustapalvelua.
- **Salaisuudet** kuten nyt: Syken avain on `QgsAuthManager`issa.
- **Henkilötiedot.** Teemaprojektiin ei tallenneta tekijän nimeä automaattisesti. Luovutuksen
  muistiinpano on käyttäjän kirjoittamaa vapaata tekstiä, eikä se mene Ryhti-JSONiin. Säilöön
  tulee vain synteettistä testiaineistoa (ADR-0028, K-12).

## 4 Käsitteet

Sanastoon (CLAUDE.md) lisätään toteutuksen alussa:

- **Kaavan kokoaminen (plan assembly)**: paikkatietoasiantuntijan työ, jossa teemaprojektit
  yhdistetään yhdeksi kaavaksi ja kaava viedään Ryhti-JSONina toimitettavaksi. Yhdistäminen
  (`merge`) on sen yksi vaihe. Koodissa `assembly`.
- **Luovutus (handover)**: kaavasuunnittelijan kirjaus siitä, että teemaprojekti on valmis
  yhdistettäväksi (aika, muistiinpano kokoajalle ja valmiuden yhteenveto). Koodissa `Handover`.
- **Valmius (readiness)**: teemaprojektin tarkistuslista ennen luovutusta (luku 5.2, vaihe 5).
  Lista on neuvoa-antava, eikä se estä luovutusta (K-9). Koodissa `readiness`.
- **Palaute teemaprojektille (feedback)**: kokoajan havainnot, jotka koskevat yhden
  teemaprojektin kohteita tai ryhmiä (luku 5.4). Koodissa `Feedback`.

## 5 Ratkaisu

### 5.1 Paneelit QGISissa

- Lisäosaan tulee kaksi uutta QGIS-paneelia (`QgsDockWidget`). Ne näkyvät QGISin valikossa *Näytä
  → Paneelit* nimillä **Kaavamääräysavustaja: teemaprojekti** ja **Kaavamääräysavustaja: kaavan
  kokoaminen** (nimet K-11). Kummallakin on oma painike lisäosan työkalupalkissa ja valikossa.
- Nykyinen telakka **Kaavamääräysavustaja** jää tekstimuunnokselle (laadinta ja VOOKA) ja
  kaavakohdepohjille (K-1). Sen välilehti *Kaava aineistosta* poistuu, kun molemmat paneelit
  ovat valmiit (osa R3, K-2).
- **Oma projekti kummallakin paneelilla.** Paneelilla on oma muunnosprojekti, ratkaisut,
  muokkaukset, tallentamattomien muutosten seuranta, palautustiedosto ja *Tallenna*-polku.
  Paneelit eivät vaikuta toisiinsa. Kokoamisen paneeli lukee teemaprojektit tiedostoista eikä
  koskaan kirjoita niihin.
- **Otsikkorivi** kertoo tehtävän, tuloksen ja projektin, esimerkiksi *Teemaprojekti · tulos:
  teemaprojekti kokoajalle · viherverkko.kma.json ● tallentamaton* tai *Kaavan kokoaminen ·
  tulos: kaavasuunnitelman Ryhti-JSON · vaiheyleiskaava.kma.json*.
- **Sijoitus.** Ensimmäisellä avauksella paneeli sijoitetaan oikeaan reunaan välilehdeksi avoimen
  avustajapaneelin kanssa (`tabifyDockWidget`), jotta kapea reuna ei jakaudu kolmeen osaan.
  Käyttäjä voi siirtää paneelit, ja QGIS muistaa niiden sijainnin.
- **Työkalupalkki:** *Kaavamääräysavustaja* (tekstimuunnos), *Teemaprojekti*, *Kaavan
  kokoaminen*, *Resetoi lomake* (koskee tekstimuunnosta kuten ennen kaavan näkymää),
  *API-avaimet…* ja *Tietoja*. Paneelin oma *Uusi* aloittaa uuden projektin siinä paneelissa.
- **Avaus väärässä paneelissa.** Avustaja päättelee projektin roolin (`project_role`):
  yhdistetty kaava (`merged_from`) kuuluu kokoamiseen, muut kaavaprojektit teemaprojektiin ja
  tekstimuunnos telakkaan. Jos käyttäjä avaa projektin väärässä paneelissa, avustaja tarjoaa
  oikeaa paneelia.

### 5.2 Paneeli Teemaprojekti (kaavasuunnittelija)

```text
┌ Kaavamääräysavustaja: teemaprojekti ─────────────────────────────────────────────────┐
│ Teemaprojekti · tulos: teemaprojekti kokoajalle                                      │
│ viherverkko.kma.json ● tallentamaton          [Tallenna ▾] [Avaa…] [Uusi]            │
│ Valmius: ✔ kysymykset · ⚠ 2 kirjaintunnusta · ✔ kansalliset teemat · ✖ 1 virhe       │
│ [1 Teemat] [2 Määräykset] [3 Muunnos] [4 Tarkistus] [5 Luovutus]                     │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

Valmiusrivi on aina näkyvissä. Sen kohdan napsautus vie vaiheeseen, jossa asian voi korjata.

1. **Teemat** (nykyinen *1 Tasot* ilman yhdistämistä): *+ Uusi teema…*, teemataulukko (rajaus,
   aluevaraukset, täydentävät, viivat, pisteet, kansalliset), *Kentät (kaikki tasot)*, *Päivitä
   tasot* ja pääteeman rivi. Rasti *Teemaprojekti* poistuu, koska paneelin projekti on aina
   teemaprojekti (`theme_project`). Pääteeman rivi kertoo, että kokoaja vahvistaa pääteeman.
   *Tuo asetukset…* ja *Vie asetukset…* toimivat kuten nyt (esim. kansalliset teemat toisen
   projektista), mutta niitä ei tarvita (K-15 b).
2. **Määräykset** kuten nyt: ryhmät kohdemäärineen ja teemoineen, kopiot, yleismääräysrivit
   teemoittain, lähes samat tekstit (K16), Aineiston huomiot ja valinta kartalla sekä *Muunna ja
   tarkista →*.
3. **Muunnos**: sääntöjen tulokset, puuttuvat kirjaintunnukset sekä **tulkintakysymykset ja
   kaavamääräysryhmän muokkaus samassa paneelissa** (luku 5.5, K-3). Tekstitelakan välilehdelle
   *2 Ehdotus* ei enää siirrytä.
4. **Tarkistus**:
   - teemaprojektin säännöt (nykyinen *Tarkista* ilman vientiä)
   - geometria (nykyinen *5 Geometria*); aluevarausten peittävyys tarkistetaan vasta kootusta
     kaavasta, ja vaihe kertoo sen (ADR-0028, luku 4.8)
   - **tarkistuksen kaavatiedot**: kaavalaji (se vaikuttaa koodien määrityshierarkioihin ja siten
     sääntöihin), kunta ja elinkaaren tila; muut kaavan tiedot antaa kokoaja (K-8)
   - *Tarkista Sykellä* (valinnainen): teemaote validoidaan kirjoittamatta tiedostoja
   - *Vie teemaote…* (valinnainen): Ryhti-JSON ja raportti tiedostonimen lopulla `_teemaote`
     kuten nyt (K-19).
5. **Luovutus**:
   - valmiuslista (`readiness`): projekti on tallennettu; teemat ja tasot ovat samat kuin
     muunnoksessa; tulkintakysymykset on ratkaistu; sääntöjen virheitä ei ole; jokaisella
     pääkäyttötarkoituksen ryhmällä on kirjaintunnus; jokaisella teemalla on kansallinen
     kaavoitusteema; geometria on tarkistettu ilman virheitä; Syken tulos ja päivä, jos
     tarkistettu. Kohdan merkki on ✔, ⚠ tai ✖, ja kohdasta pääsee vaiheeseen. Lista on
     neuvoa-antava (K-9).
   - *Muistiinpano kokoajalle* (vapaa teksti, esim. *Viherverkon aluevaraustaso on mukana
     kansallisten teemojen vuoksi*).
   - **Luovuta kokoajalle…** tallentaa teemaprojektin (oletuksena viimeksi käytettyyn jaettuun
     kansioon) ja kirjaa luovutuksen: aika, muistiinpano, valmiuden yhteenveto sekä lisäosan ja
     tietopohjan versio.
   - **Palaute kokoajalta** (osa R4): kokoajan palaute tälle teemaprojektille. Rivin valinta
     valitsee kohteet lähdetasoilla.

Teemaprojekti-paneelista puuttuvat *Yhdistä teemaprojektit…*, *Päivitä yhdistelmä*, erojen
kortit, koko kaavan lomake (*4 Kaava*) ja toimitettava vienti.

### 5.3 Paneeli Kaavan kokoaminen (paikkatietoasiantuntija)

```text
┌ Kaavamääräysavustaja: kaavan kokoaminen ─────────────────────────────────────────────┐
│ Kaavan kokoaminen · tulos: kaavasuunnitelman Ryhti-JSON                              │
│ vaiheyleiskaava.kma.json                      [Tallenna ▾] [Avaa…] [Uusi]            │
│ [1 Teemaprojektit] [2 Erot] [3 Kaava] [4 Tarkistus] [5 Vienti]                       │
│ ┌──────────────────────────┬────────────────┬─────────┬────────────┬──────────────┐  │
│ │ Teemaprojekti            │ Teemat         │ Valmius │ Luovutettu │ Tila         │  │
│ ├──────────────────────────┼────────────────┼─────────┼────────────┼──────────────┤  │
│ │ kaupunkirakenne.kma.json │ ★ Kaupunkirak. │ ✔       │ 16.12 14.02│ ajan tasalla │  │
│ │ viherverkko.kma.json     │ Viherverkko    │ ⚠ 2     │ 17.12 9.40 │ muuttunut    │  │
│ │ liikenne.kma.json        │ Liikennejärj.  │ –       │ –          │ uusi         │  │
│ └──────────────────────────┴────────────────┴─────────┴────────────┴──────────────┘  │
│ [Lisää teemaprojekteja…] [Lisää kansiosta…] [Poista]       [Päivitä yhdistelmä]      │
│ • Kaavan tiedot eroavat: kaavanumero …                                               │
│ ★ Pääteema [Kaupunkirakenne ▾]                                                       │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

1. **Teemaprojektit** (korvaa ikkunan *Yhdistä teemaprojektit…*):
   - Pysyvä luettelo: tiedosto, teemat (★ pääteema), valmius (luettuna tiedostosta),
     luovutusaika ja tila. Tila on *uusi* (ei vielä yhdistetty), *ajan tasalla*, *muuttunut*
     (luovutettu uudelleen yhdistämisen jälkeen), *keskeneräinen* (tallennettu luovutuksen
     jälkeen ilman uutta luovutusta), *ei luovutettu*, *puuttuu* tai *ei luettavissa* (syy
     vihjeessä). Vihjeessä ovat myös lisäosan, tietopohjan ja muodon versio ja
     kaavasuunnittelijan muistiinpano.
   - *Lisää teemaprojekteja…*, *Lisää kansiosta…* (kansion kaikki teemaprojektit, K-6) ja
     *Poista*.
   - **Yhdistä** (ensimmäisellä kerralla) tai **Päivitä yhdistelmä**: sama toiminto kuin nyt
     (`merge_projects`, `update_merge`), ja kokoajan valinnat säilyvät.
   - Tarkistusten tulos (`check_projects`: versiot, kaavan tiedot, sama teema kahdessa
     projektissa ja koordinaattijärjestelmät) luettelon alla.
   - Teemat taulukkona, jota ei muokata (teema, projekti, kansalliset teemat, kohteita, kopioita),
     ja pääteeman valinta.
2. **Erot**: kortit *Kaksi muunnosta samasta kaavamääräyksestä* ja *Sama teema kahdessa
   teemaprojektissa* (nyt vaiheessa *3 Muunnos*) sekä yhdistetyn kaavan Aineiston huomiot
   (kopiot eri projekteista, eroavat rajaukset K-6, aluevaraus ilman paria K-3). Kortti näyttää
   projektien luovutusajat ja muistiinpanot.
3. **Kaava**: kaavan tiedot (nykyinen *4 Kaava*), teemaprojektit ja yleismääräysryhmät
   teemoittain sekä puuttuvat kirjaintunnukset (kokoajan antamat säilyvät päivityksessä, T3).
   *Tuo asetukset…* ottaa kaavan tiedot ja korttien valinnat tiedostosta kuten
   `kma kaava yhdista --asetukset`.
4. **Tarkistus**: koko kaavan säännöt ja geometria (myös peittävyys) sekä Syke. Tuloksissa on
   sarake **Teemaprojekti**: minkä projektin kohteesta tai ryhmästä havainto on (kopioiden vuoksi
   niitä voi olla useampi). **Palaute teemaprojekteille…** (osa R4, luku 5.4).
5. **Vienti**: koordinaattijärjestelmä, kansio, tiedostonimi ja Syke kuten nyt. Vienti on
   toimitettava kaavasuunnitelma. Vaihe kertoo, jos teemaprojekteja on muuttunut tai jokin kortti
   on valitsematta.

Kokoamisen paneelissa ei tehdä teemoja eikä lueta lähdetasoja, koska kohteet tulevat
teemaprojekteista (K-18). Nykyinen *Kokoa uudelleen* yhdistetyssä kaavassa poistuu (K-7).
Kysymyksiin ja muokkaukseen kokoaja pääsee vain poikkeuksena (K-4).

### 5.4 Palaute teemaprojekteille (K-5)

- Kokoaja painaa vaiheessa *4 Tarkistus* **Palaute teemaprojekteille…**. Avustaja kokoaa
  havainnot teemaprojekteittain (`core/panels.py`, `feedback`):
  - sääntöjen virheet ja varoitukset ryhmistä, joiden kohteet tai kopiot ovat projektin teemoilla
  - geometrian virheet (esim. kahden projektin kohteiden päällekkäisyys kummallekin projektille)
  - puuttuvat kirjaintunnukset ja kansalliset kaavoitusteemat
  - kortit, joissa kokoaja valitsi toisen projektin muunnoksen (*tarkista, muutetaanko omasi*)
  - kokoajan omat korjaukset (K-4 b), jotta kaavasuunnittelija tekee saman teemaprojektiinsa.
- Kohteet yksilöidään kaavasuunnittelijan lähteen mukaan (teema, taso ja fid;
  `PlanFeature.copies`) eikä yhdistetyn kaavan avaimilla, jotta kaavasuunnittelija löytää ne
  omilta tasoiltaan.
- Palaute kirjoitetaan teemaprojektin viereen koneluettavaan tiedostoon
  `<teemaprojekti>.palaute.json`, ja sen tiivistelmä tulee raporttiin. Teemaprojekti-paneeli
  näyttää palautteen vaiheessa *5 Luovutus*, ja rivin valinta valitsee kohteet kartalla.
- Palaute on tilannekuva: seuraava palaute korvaa edellisen. Kun kaavasuunnittelija luovuttaa
  projektin uudelleen, kokoaja päivittää yhdistelmän ja tarkistaa kaavan.

### 5.5 Yhteinen kysymys- ja muokkausosa

Kysymykset, Muokkaa-lomake, lisätietojen paneeli ja ryhmän Ryhti-JSON ovat nyt telakan
välilehdellä *2 Ehdotus* (`plugin/dock.py`, noin 1 200 riviä), ja ne käyttävät telakan ainoaa
projektia. Ne erotetaan **uudelleenkäytettäväksi osaksi** (`plugin/review_panel.py`). Osa saa
projektinsa paneelin **istunnosta** (`plugin/session.py`): projekti, edellinen projekti
kielimallin vastauksia varten, ratkaisut, muokkaukset, linjausvalinnat, tehtävät, tilarivi ja
ilmoitukset. Tekstitelakalla ja kummallakin paneelilla on oma istunto ja oma osa. Logiikka on jo
ytimessä (`core/workflow.py`, `core/editor.py`, `core/plan.py`), joten siirto koskee vain
Qt-koodia, ja käytös pysyy samana (osa R1).

Kaavan näkymän vaiheet (`plugin/plan_page.py`) saavat roolin. Teemaprojekti näyttää vaiheet
*Teemat*–*Tarkistus* ja luovutuksen, ja kokoaminen teemaprojektit, erot, kaavan, tarkistuksen ja
viennin. Vaiheiden widgetit erotetaan omiksi luokikseen vain siltä osin kuin roolit niitä
tarvitsevat (CLAUDE.md, sääntö 8).

### 5.6 Yhden tekijän kaava (K-2)

Kun yksi henkilö tekee koko kaavan paikkatietoaineistosta (ADR-0025, esim. testiaineisto
`tests/data/kaava_asetukset.yaml`), hän tekee teemaprojektin kaikista teemoista ja kokoaa sen
kokoamisen paneelissa yhtenä projektina. Yhden projektin yhdistäminen on jo tuettu, ja tuloksen
on oltava sama kuin yhden projektin kaavassa (testi, luku 8). Kokoamisen paneelin painike
**Kokoa avoimesta teemaprojektista** ottaa teemaprojekti-paneelin tallennetun projektin ilman
tiedostoikkunaa.

### 5.7 Tiedostot, tallennus ja yhteensopivuus

- **Muotoversio 12**: `PlanSource.handover` (luovutus: aika, muistiinpano ja valmiuden
  yhteenveto). Vanhat projektit avautuvat. Teemaprojekti ilman luovutusta näkyy kokoajalle
  tilassa *ei luovutettu*.
- **Suhteelliset polut.** Yhdistetty kaava tallentaa teemaprojektien polut suhteessa omaan
  tiedostoonsa, kun ne ovat samalla levyllä, ja lisäksi absoluuttisen polun. Jaetun kansion voi
  silloin siirtää tai avata toisella koneella eri levytunnuksella.
- **Turvallinen tallennus.** Projekti kirjoitetaan ensin väliaikaiseen tiedostoon ja nimetään
  sitten, jottei kokoaja lue puoliksi kirjoitettua tiedostoa. Lukuvirhe näkyy luettelon rivillä
  (*ei luettavissa*) eikä kaada luetteloa.
- **QGIS-projektin mukana tallennus ja palautustiedosto** (T-28 H6) paneeleittain: teemaprojekti
  tallennetaan nimellä `<qgis-projekti>.kma.json` kuten nyt ja koottu kaava nimellä
  `<qgis-projekti>.kokoaminen.kma.json`. Kummallakin on oma avain QGIS-projektissa ja omat
  palautustiedostot. QGISin sulkeminen kysyy jokaisesta paneelista, jossa on tallentamattomia
  muutoksia, ja nimeää paneelin.
- **Kaavakohdepohjat** (tekstitelakka) ottavat ryhmät nyt telakan projektista. Jatkossa lähteeksi
  valitaan tekstimuunnos, teemaprojekti, koottu kaava tai tiedosto.
- **Komentorivi** ei muutu: `kma kaava` (teemaote tai yhden projektin kaava) ja `kma kaava
  yhdista`.

## 6 Mistä luovutaan tai mikä muuttuu

| Nykyinen | Muutos | Peruste |
|---|---|---|
| Telakan välilehti *Kaava aineistosta* | Poistuu osassa R3; tilalle paneelit *Teemaprojekti* ja *Kaavan kokoaminen* | roolit erilleen |
| Rasti *Teemaprojekti* | Poistuu: teemaprojekti-paneelin projekti on aina teemaprojekti | ei valittavaa |
| Ikkuna *Yhdistä teemaprojektit…* | Kokoamisen vaihe *1 Teemaprojektit* (pysyvä luettelo) | tila näkyy koko ajan |
| Erojen kortit vaiheessa *3 Muunnos* | Kokoamisen vaihe *2 Erot* | kortit ovat kokoajan |
| *Kokoa uudelleen* yhdistetyssä kaavassa | Poistuu (K-7) | sisältö tulee teemaprojekteista |
| Kaavan kysymykset ja muokkaus tekstitelakan välilehdellä *2 Ehdotus* | Paneelin omassa vaiheessa *3 Muunnos* (K-3) | ei hyppyä toiseen näkymään |
| Teemaprojektin koko kaavan lomake *4 Kaava* | Vain tarkistuksen kaavatiedot (K-8) | kokoaja antaa kaavan tiedot |
| Teemaprojektin *6 Vienti* | *Vie teemaote…* vaiheessa *4 Tarkistus* | teemaote ei ole toimitettava |
| *Resetoi lomake* tyhjentää myös kaavan | Koskee tekstimuunnosta; paneeleissa on *Uusi* | paneelilla oma projekti |

Säilyvät: tekstimuunnos, kaavakohdepohjat, ydin (`core/merge.py` ym.), komentorivi,
asetustiedoston versio 2, avaimet ja Ryhti-JSON.

## 7 Arkkitehtuuri ja muutokset koodiin

Ydin pysyy ilman QGISia (sääntö 1). Uusia riippuvuuksia ei tule.

| Osa | Muutos |
|---|---|
| `core/panels.py` (uusi) | roolit ja niiden vaiheet, `project_role`, teemaprojektin `readiness`, kokoamisen luettelon rivit ja tilat (`project_rows`), palaute teemaprojekteittain (`feedback`) sekä palautetiedoston luku ja kirjoitus |
| `core/model.py` | `Handover` ja `PlanSource.handover`; `MergedProject`: suhteellinen polku; muotoversio 12 |
| `core/merge.py` | polut suhteessa yhdistettyyn kaavaan; projektin tila luovutuksineen; havaintojen kytkentä teemaprojekteihin (`theme_files`, `copies`) |
| `core/plan.py`, `core/geometry.py` | sääntö- ja geometriahavaintoihin kohteiden teemat ja lähteet palautetta varten; teemaprojektin tarkistuksen kaavatiedot |
| `core/recovery.py` | paneelin tunniste palautustiedostoon ja QGIS-projektin avaimeen; tallennus väliaikaisen tiedoston kautta |
| `plugin/session.py` (uusi) | paneelin istunto: projekti, ratkaisut, muokkaukset, linjausvalinnat, tehtävät, tila ja muutosten seuranta |
| `plugin/review_panel.py` (uusi) | kysymykset, Muokkaa, lisätiedot ja ryhmän Ryhti-JSON telakasta erotettuna |
| `plugin/plan_page.py` | rooli (teemaprojekti tai kokoaminen) ja istunto telakan sijaan; vaiheiden widgetit erikseen tarpeen mukaan |
| `plugin/theme_project_panel.py`, `plugin/assembly_panel.py` (uudet) | paneelit, otsikkorivi, valmiusrivi, luovutus, teemaprojektien luettelo ja palaute |
| `plugin/merge_dialog.py` | poistuu; luettelo siirtyy kokoamisen vaiheeseen 1 |
| `plugin/dock.py` | *Kaava aineistosta* pois (R3); *2 Ehdotus* käyttää osaa `review_panel` |
| `plugin/templates_page.py` | ryhmien lähteen valinta |
| `plugin/plugin.py` | kolme paneelia, työkalupalkki ja valikko, sijoitus välilehdiksi sekä sulkeminen ja palautusten tarjous paneeleittain |
| `tests/` | `tests/unit/test_panels.py`; savutesti `tests/qgis/qgis_panels_smoke.py`; nykyiset savutestit (kaava, geometria, teemat, yhdistäminen) uusiin paneeleihin |
| `docs/` | käyttöohje rooleittain (*Kaavasuunnittelija: teemaprojekti* ja *Paikkatietoasiantuntija: kaavan kokoaminen*), README, CLAUDE.md (sanasto ja komennot), ADR-0029 |

## 8 Testit

- **Yksikkötestit** (`tests/unit/test_panels.py`, CI):
  - projektin rooli
  - valmius: avoin kysymys, virhe, puuttuva kirjaintunnus, teema ilman kansallista teemaa,
    tallentamaton projekti ja muunnoksen jälkeen muuttuneet tasot
  - luettelon tilat: uusi, ajan tasalla, muuttunut, keskeneräinen, ei luovutettu, puuttuu ja ei
    luettavissa
  - palaute: kopio kahden projektin teemoilla, kahden projektin kohteiden päällekkäisyys ja
    kokoajan valitsema toisen projektin muunnos
  - suhteelliset polut, muotoversio 12 ja vanhat projektit
  - yhden projektin kokoaminen antaa saman kaavan kuin yksi projekti.
- **Savutesti** `tests/qgis/qgis_panels_smoke.py` (paikallinen, ei CI):
  - molemmat paneelit ovat auki yhtä aikaa
  - teemaprojektit A ja B tehdään teemaprojekti-paneelissa (`tests/data/teemat/projektit/`),
    kysymys ja muokkaus paneelissa ja luovutus
  - kokoamisen paneeli lisää ne, yhdistää, kortti valitaan, kaavan tiedot annetaan ja kaava
    viedään; **Ryhti-JSON on merkki merkiltä sama kuin `kma kaava yhdista` -komennon**
  - B:n muutos → tila *muuttunut* → *Päivitä yhdistelmä* säilyttää valinnan
  - rikotun aineiston (`tests/data/teemat/rikottu/`) palaute menee oikealle projektille
  - tallennus ja avaus kummassakin paneelissa.
- **Syke** (testiympäristö): kokoamisen paneelista viety synteettinen kaava. Tekoäly ajaa
  tarkistuksen kehitysavaimella ja kirjaa päivän ja tuloksen.
- Nykyiset savutestit ajetaan ennen ja jälkeen osan R1 (sama tulos) ja siirretään sitten uusiin
  paneeleihin.

## 9 Osat ja hyväksymiskriteerit

| Osa | Sisältö | Hyväksymiskriteeri | Arvio |
|---|---|---|---|
| **R1 Istunto ja yhteinen kysymys- ja muokkausosa** (0.12.1, toteutettu 17.12.2026) | `plugin/session.py`, `plugin/review_panel.py`, kaavan näkymä istunnon varaan; ei näkyvää muutosta | nykyiset yksikkö- ja savutestit menevät läpi muuttamatta, ja vienti on merkki merkiltä sama | 1–2 pv |
| **R2 Teemaprojekti-paneeli** (0.13.0, toteutettu 17.12.2026) | paneeli ja sen vaiheet, valmius, luovutus (muotoversio 12), tarkistuksen kaavatiedot, Syke-tarkistus ilman tiedostoja, työkalupalkki; *Kaava aineistosta* jää vielä telakkaan | synteettiset teemaprojektit A ja B tehdään paneelissa ilman telakan muita välilehtiä, ja teemaote on sama kuin nyt | 2–3 pv |
| **R3 Kaavan kokoaminen -paneeli** (0.13.1, toteutettu 17.12.2026; kokeilu T-56 odottaa käyttäjää) | paneeli ja sen vaiheet, luettelo ja tilat, *Lisää kansiosta…*, *Kokoa avoimesta teemaprojektista*, suhteelliset polut, paneelikohtainen tallennus ja palautus, kaavakohdepohjien lähde, käyttöohje; *Kaava aineistosta* poistuu | koottu kaava on sama kuin `kma kaava yhdista` -komennon, ja Syke hyväksyy sen; paneelit toimivat samassa QGISissa yhtä aikaa; paikkatietoasiantuntija tekee kokeilun T-56 ilman kehittäjää | 2–3 pv |
| **R4 Palaute teemaprojekteille** (0.13.2, toteutettu 19.12.2026; kokeilu T-56 odottaa käyttäjää) | `feedback`, palautetiedosto, sarake *Teemaprojekti*, palaute teemaprojekti-paneelissa ja raportissa | rikotun aineiston havainnot menevät oikeille projekteille, ja kaavasuunnittelija valitsee kohteet kartalla | 1–2 pv |
| **R5 Jatko palautteen mukaan** | esim. kansion seuranta (K-6 b) | kokeilu T-56 ja pilotti T-48 | – |

## 10 Riskit

| Riski | Hallinta |
|---|---|
| Telakan (noin 2 600 riviä) ja kaavan näkymän (noin 2 900 riviä) uudelleenjako rikkoo toimivaa | osa R1 ilman näkyvää muutosta; nykyiset savutestit ja merkki merkiltä sama vienti porttina |
| Kaksi projektia samassa QGISissa: kumpi tallentuu minne? | otsikkorivi kertoo tehtävän ja tiedoston; omat palautustiedostot ja QGIS-projektin avaimet; sulkemiskysymys nimeää paneelin |
| Kolme paneelia vie tilaa | paneelit välilehdiksi oletuksena; käyttäjä avaa vain omansa |
| Kaavasuunnittelija tallentaa, kun kokoaja lukee | tallennus väliaikaisen tiedoston kautta; tarkistussumma; tila *muuttunut* tai *ei luettavissa* |
| Valmiuslista koetaan esteeksi, tai sitä ei katsota | neuvoa-antava (K-9); kokoaja näkee valmiuden luettelossa |
| Palaute ei löydä kohdetta, koska kaavasuunnittelija on muuttanut tasoa | kohde yksilöidään tasolla ja fid:llä; puuttuva kohde kerrotaan rivillä |
| Kaavasuunnittelijoiden näkemys tulee vasta pilotissa (ADR-0027) | selkokieliset tekstit; kokeilu T-56 rooleittain; pilotti T-48 |
| Avoin kokeilu T-54 tehdään käyttöliittymällä, joka muuttuu | K-10 |

## 11 Kysymykset käyttäjälle (T-55)

**Päätetty 17.12.2026: kaikki suositukset hyväksyttiin** (K-1 a, K-2 a, K-3 a, K-4 b, K-5 a,
K-6 a, K-7 a, K-8 a, K-9 a, K-10 a ja K-11 a). Kokeilu T-54 korvautuu kokeilulla T-56.

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Paneelien määrä ja tekstimuunnos | a) kolme: nykyinen telakka tekstimuunnokselle ja kaavakohdepohjille sekä uudet *Teemaprojekti* ja *Kaavan kokoaminen*; b) kaksi roolin paneelia: tekstimuunnos teemaprojekti-paneelin välilehdeksi ja kaavakohdepohjat kokoamiseen; c) yksi telakka, jossa valitaan rooli | **a**: tekstimuunnoksella on oma projektinsa ja käyttönsä (yksittäisen määräyksen laadinta), eikä samaan paneeliin tule kahta projektia |
| K-2 | Yhden tekijän kaava paikkatietoaineistosta | a) teemaprojekti kaikista teemoista ja kokoaminen yhtenä projektina (*Kokoa avoimesta teemaprojektista*); b) *Kaava aineistosta* säilyy kolmantena näkymänä; c) teemaprojekti-paneelista vienti kaavana | **a**: toimitettava kaava tehdään aina samalla tavalla, eikä näkymiä ole päällekkäin |
| K-3 | Kysymykset ja muokkaus teemaprojektissa | a) samassa paneelissa (vaihe *3 Muunnos*); b) tekstitelakan välilehdellä *2 Ehdotus* kuten nyt | **a** |
| K-4 | Saako kokoaja muokata kaavamääräysryhmiä? | a) ei: vain kortit, kaavan tiedot, kirjaintunnukset ja geometriakorjaukset, sisältö palautteena; b) poikkeuksena: *Korjaa kokoajana* avaa ryhmän kysymykset ja muokkauksen, ja korjaus säilyy päivityksessä ja menee palautteeseen; c) vapaasti kuten nyt | **b**: toimitus ei jää odottamaan, mutta vastuu ja korjaus palaavat teemaprojektiin |
| K-5 | Palaute teemaprojekteille | a) palautetiedosto teemaprojektin viereen, ja se näkyy teemaprojekti-paneelissa; b) vain raportin luku, jonka kokoaja lähettää; c) ei nyt | **a** |
| K-6 | Teemaprojektien löytäminen | a) tiedostot ja *Lisää kansiosta…*; b) kokoaminen seuraa kansiota ja kertoo uusista ja muuttuneista projekteista itse; c) vain tiedostot kuten nyt | **a**; b myöhemmin palautteen mukaan (R5) |
| K-7 | *Kokoa uudelleen* tasoilta kokoamisen paneelissa | a) poistuu; b) säilyy | **a** (muuttaa ADR-0028:n kohtaa K-18 vain tältä osin) |
| K-8 | Teemaprojektin kaavan tiedot | a) vain tarkistuksen tarvitsemat (kaavalaji, kunta ja elinkaaren tila); b) koko lomake kuten nyt | **a** |
| K-9 | Luovutus ja valmius | a) *Luovuta kokoajalle* tallentaa ja kirjaa luovutuksen, ja valmius on neuvoa-antava; b) jokainen tallennus on luovutus, eikä luovutusta kirjata; c) luovutus estyy virheiden vuoksi | **a** |
| K-10 | Avoin kokeilu T-54 | a) korvataan uusien paneelien kokeilulla T-56; b) T-54 ensin nykyisellä käyttöliittymällä | **a**, ellei todellisen aineiston yhdistämistä haluta kokeilla heti (ydin on sama) |
| K-11 | Paneelien nimet | a) *Teemaprojekti* ja *Kaavan kokoaminen*; b) *Teemaprojekti* ja *Kaavasuunnitelma*; c) roolin mukaan *Kaavasuunnittelija* ja *Paikkatietoasiantuntija* | **a**: nimi kertoo tehtävän, eikä rooli sido henkilöä; roolit kerrotaan vihjeessä ja käyttöohjeessa |
