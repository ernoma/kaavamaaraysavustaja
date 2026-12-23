# ADR-0032 Kokeiluhuomiot 0.16.1: aluevarauksen pääkäyttötarkoitus, lähdeaineisto, luovutus ja kansallinen kaava kartalla

- Tila: hyväksytty 22.12.2026 (käyttäjän päätökset P-a–P-d ja K-1–K-5, tehtävä T-62). Toteutettu:
  osa A 0.16.2, osa B 0.17.0, osa C 0.17.1, osa D 0.17.2, osa E 0.18.0, osa F 0.19.0.
- Lähde: [suunnitelma_kokeiluhuomiot_0_16_1.md](../suunnitelma_kokeiluhuomiot_0_16_1.md)
- Muuttaa: ADR-0022 (käyttäjän version tallennus ei enää sulje kysymystä pääkäyttötarkoituksesta),
  ADR-0025 K-6 (kohteen nimi ja kuvaus), ADR-0029 ja ADR-0030 (luovutus, tallennusikkuna, teeman
  Ryhti-JSON).

## Tausta

Käyttäjän kokeilussa versiolla 0.16.1 löytyi neljä virhettä (V-1–V-4) ja joukko käytettävyyden
puutteita. Virheet toistettiin testikaavalla ennen suunnitelmaa.

## Päätös

### Osa A: virheet

1. **Aluevaraus ilman pääkäyttötarkoitusta on avoin (V-1, P-d).** Ryhmä, jonka tyyppi on
   aluevaraus, tarvitsee kaavamääräyksen, jolla on lisätieto pääkäyttötarkoitus. Jos sitä ei ole,
   kysymys *Valitse pääkäyttötarkoitus* (K17) on avoinna, kunnes koodi on valittu. Käyttäjän version
   tallennus ei sulje sitä. Vastauksen voi antaa kysymyskortissa tai Muokkaa-välilehdellä.
   Avoin K5 muuttuu samaksi kysymykseksi, koska sen vaihtoehdoista ei synny pääkäyttötarkoitusta.
2. **Tyyppi ja lisätiedot vaihtuvat yhdessä.** Aluevaraus: osa-alue pois ja pääkäyttötarkoitus
   koodeille, jotka kuuluvat Aluevaraus-määrityshierarkiaan. Osa-alue: päinvastoin. Viiva ja piste:
   kumpaakaan ei ole (Ryhti, R-08). Kaavassa ryhmän tyyppi tulee tason kohdetyypistä, ei
   lisätiedoista. Koodissa `core/main_use.py`.
3. **Ryhmän tila ottaa huomioon koko kaavan tarkistuksen** ryhmää koskevat virheet ja varoitukset
   (`plan.group_severities`).
4. **Kehittämisvyöhyke (V-2, K-4)** tarjotaan vain osa-alueille. Valinta tekee rakenteen, ja
   käyttötarkoituksen, johon vyöhyke kohdistuu, voi valita samassa kortissa. Vastaus on
   `kehittamisvyohyke` tai `kehittamisvyohyke:<koodi>`.
5. **Kuvauskenttä ei ole määräysteksti (V-3).** Kenttää, jonka nimessä on *kuvaus*, ei valita
   tekstiksi. Jos projektissa on näin valittu, siitä huomautetaan.

### Osa B: lähdeaineisto

1. **HTML poistetaan ennen normalisointia (V-4)** otsikosta, määräystekstistä, yleismääräyksistä ja
   liitetystä tekstistä (`core/html_text.py`). Vain tunnetut elementit, joiden määritteillä on arvo,
   poistetaan. Lohkoelementit ja kaksi peräkkäistä `<br>`-merkintää ovat kappalerajoja, merkkiviittaukset
   muutetaan merkeiksi, ja numeroiden ylä- ja alaindeksit vastaaviksi merkeiksi (m² ei saa muuttua
   muotoon m2). Rivinvaihto tavuviivan jälkeen on väli: "melu-<br>ja" ei ole tavutettu sana.
   Alkuperäinen teksti säilyy (`raw_text`), poisto kirjataan normalisointeihin (laji `html`), ja
   R-19 vertaa tekstiin, josta merkinnät on poistettu. Koosteessa (monta merkintää) merkinnät
   poistetaan koko tekstistä ennen jakoa, joten yksikön alkuperäisteksti on ilman niitä.
2. **Kentät tunnistetaan koko nimestä** (`rules_v1.yaml` `kaava.kenttien_nimet`): kohteen nimi
   `paikan_nimi_julkinen` ja taustakuvaus `kuvaus_teksti`. `None` = päätellään, tyhjä = jätetty
   tarkoituksella pois. Asetustiedoston kentät `nimikentta` ja `taustakuvauskentta` voivat olla
   myös yhteisissä kentissä.
3. **Taustakuvaus** on kaavakohteen tieto (`background`), ei yksikön: siksi se ei päädy vientiin
   eikä kielimallin pyyntöön. Projektin muoto 16.
4. **Kansallinen teema nimestä** (`themes.guess_national`): sama sana, ohitettavat sanat ovat
   dataa. `ThemeSource.national_from` kertoo, onko valinta päätelty vai käyttäjän. Komentorivi ei
   päättele teemaa.

### Osa C: tiedostoikkunat ja luovutus

1. **Järjestelmän omat tiedostoikkunat** (`plugin/file_dialog.py`), ilman esikatselua. Korvaa
   ADR-0030:n kohdan 3.12 ikkunat. *Vain asetukset* on painikkeiden nuolivalikoissa. Järjestelmän
   ikkuna kysyy korvaamisesta. Paneeli kysyy vain, jos kirjoitettava nimi on eri kuin ikkunassa
   valittu, eli kun pääte on lisätty (`SaveChoice.asked`).
2. **Yksi työkansio paneelia kohden** (QGISin asetukset, `<paneeli>/tyokansio`): viimeksi tallennus-
   tai avausikkunassa käytetty. Luovutuskansio ja kokoajan teemaprojektien kansio ovat erikseen,
   koska ne ovat tavallisesti jaettuja.
3. **Luovutus vain vaiheessa 5.** Korvaa ADR-0030:n päätöksen K-10 a (rasti *Valmis kokoajalle*
   tallennusikkunassa). Avoimista tulkintakysymyksistä kysytään ennen tallennusikkunaa.
4. **Muistiinpanon luonnos tallentuu projektiin** (`plan_source.handover_note`, muoto 17), jotta
   kirjoitettu teksti ei katoa, jos projektia ei luovuteta heti.

### Osa D: paneelien pienet muutokset

1. **Ohjetekstit paneelin fontilla** (K-1 a): himmeämpi väri, ei pienempää kokoa. Väri lasketaan
   teemasta (`plugin/widgets.py`: `<dim>`, `DimLabel`, `DimBrowser`). Pisimmät ohjeet ovat vihjeissä (ⓘ).
2. **Laajuuden oletus on *Kaikki samankaltaiset*** (K-3 a), ja kortti kertoo ryhmien määrän
   (`workflow.decision_units`). Koodistosta valittu kaavamääräyslaji (K5, K17) sovelletaan
   samankaltaisuuden perusteella vain ryhmiin, joilla on sama kysymys (`convert.drop_unasked_codes`).
   Aiemmin se korvasi myös ryhmän, jonka koodi oli jo löytynyt (esim. R-2 ryhmän R-1 vieressä).
3. **Yleismääräysryhmät** ovat kirjaintunnustaulukon lopussa viivalla, ei muokattavina.
4. **Tekstitiedosto** luetaan ytimessä (`workflow.read_text_file`): väärä merkistö, Word ja PDF
   kerrotaan selvästi.

### Osa E: kokoajan asiat pois Teemaprojektista

1. **Teemaprojektin 4 Tarkistus on yksi näkymä.** Geometrian luettelo, teeman Ryhti-JSONin vienti ja
   Ryhti-JSON-välilehti ovat vain kokoajalla. Geometriasta näkyy yksi rivi, eikä se ole
   valmiuslistassa (P-a). Korvaa ADR-0029:n ja ADR-0030:n kohdat, joissa ne ovat Teemaprojektissa.
2. **Syken havainnot jaetaan aiheittain** säännön tunnuksen mukaan
   (`rules_v1.yaml` `syken_havaintojen_aiheet`: `kaavamaaraykset`, `geometria`, `kaavan_tiedot`).
   Aihe tulee säännön sisällöstä, ei nimestä: `req-geom-codelist-additionalinfotype-mainuseclass-section-area`
   koskee kaavamääräystä. Sääntö, jota luettelossa ei ole, näytetään aina kaikille. Rakentaja
   tarkistaa tunnukset Ryhdin sääntöluettelosta.
3. **Kaavasuunnittelijalle ei sanota hyväksytty, jos muita havaintoja on.** Hän näkee määräysten
   havainnot ja muiden määrän.
4. **Syke tarkistaa määräykset myös, kun geometria on virheellinen, mutta topologian vasta viimeisenä**
   (GH-04, todettu Syken testiympäristössä 22.12.2026). Kokoajalle kerrotaan, että peittävyys,
   päällekkäisyys ja ylitykset tarkistetaan vasta, kun muita havaintoja ei ole.
5. **Teeman Ryhti-JSONin vie kokoaja** luettelosta valitusta teemaprojektista (K-2 a). Vienti ei muuta
   teemaprojektia.
6. **Ryhti-JSON-välilehti** kokoajan vaiheessa 4: koko kaava on sama teksti kuin viety tiedosto, ja ryhmä
   on viedyn kaavan ryhmä samoin avaimin (`plan.json_view`). Tekstimuunnoksen välilehti säilyy.

### Osa F: kansallinen kaava kartalla

1. **Väliaikaiset tasot, ei tiedostoja (P-c).** Ryhmässä *Kansallinen kaava* on neljä muistitasoa
   (`linking/national_map.py`). Uusi muunnos päivittää samat tasot, joten niiden paikka ja näkyvyys
   säilyvät. Ryhmä on yhteinen molemmille paneeleille, ja viimeksi käytetty omistaa sen. Käyttäjän
   pysyväksi tekemää tasoa ei muuteta eikä poisteta.
2. **Kohteet ovat viedyn kaavan kohteet** (`geometry.export_objects`): hyväksytyt korjaukset ja jaetut
   aluevaraukset mukana.
3. **QGISin väliaikainen taso tukee tyylien kenttiä sellaisinaan** (koodikartat, kokeiltu QGIS 3.44).
   Kentät lasketaan ytimessä (`core/national_map.py`) samassa muodossa kuin Arhon tietokannassa.
4. **Tyylit ovat muuttamattomia kopioita** Arhon julkisesta säilöstä (GPL v2, commit `072fb47`),
   lähde ja lisenssi `plugin/arho_tyylit/LAHDE.md`. Vain tasolle ladatun tyylin viimeinen sääntö (kohde
   ilman tyyliä) vaihdetaan punaisesta harmaaksi. Arhoa ei tarvita (arkkitehtuurisääntö 10).
5. **Harmaan syy kerrotaan**: vain sanallinen määräys tai avoin kysymys, tai koodiyhdistelmällä ei ole
   tyyliä. Testikaavassa harmaita on 20/38: kysymyksiä on siinä paljon avoinna, ja sekoittuneille alueille
   ei ole tyyliä.

### Korjaukset 0.20.2 (käyttäjän huomiot 23.12.2026)

1. **Nimiehdotuksissa on tämän päivän päivämäärä.** Aiemmin tallennetun projektin *Tallenna nimellä…*
   ehdotti vanhaa nimeä vanhoine päivämäärineen, teeman Ryhti-JSON vietiin teemaprojektin tiedoston
   nimellä, ja viennin ehdotus jäi edelliselle päivälle, jos QGIS oli auki yön yli. *Tallenna* ja
   uudelleenluovutus pitävät nimen (ADR-0030 K-8 a).
2. **Teemaprojekti kokoamisen *Avaa…*-toiminnossa:** jos sitä ei avata Teemaprojektissa, viesti neuvoo
   lisäämään sen painikkeella *Lisää teemaprojekteja…*.

## Seuraukset

- Aluevaraustason ryhmä, jonka koodi ei voi olla pääkäyttötarkoitus (esim. selvitysalue), näkyy nyt
  avoimena kysymyksenä. Aiemmin se näkyi valmiina, ja vain koko kaavan tarkistus varoitti siitä.
- Aiemmin tallennettu käyttäjän versio, jonka tyyppi on aluevaraus mutta jolla on osa-alue,
  korjautuu seuraavassa muunnoksessa: osa-alue poistuu ja kysymys avautuu.
- **Tunnettu rajaus:** ratkaisu ja käyttäjän versio kohdistuvat ryhmään otsikon ja kirjaintunnuksen perusteella.
  Jos kahdella ryhmällä on sama otsikko, ne kohdistuvat ensimmäiseen.
