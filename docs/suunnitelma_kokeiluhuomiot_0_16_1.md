# Suunnitelma: kokeiluhuomiot versiosta 0.16.1 (Tekstimuunnos ja Teemaprojekti)

- Tila: **hyväksytty 22.12.2026** (P-a–P-d ja K-1–K-5 suositusten mukaan, tehtävä T-62). Osat A
  (0.16.2), B (0.17.0), C (0.17.1), D (0.17.2), E (0.18.0) ja F (0.19.0) toteutettu.
- Lähde: käyttäjän huomiot kokeilusta 22.12.2026 ja vastaukset neljään tarkennukseen (luku 2).
- Liittyy: ADR-0028 (teemat), ADR-0029 (paneelit), ADR-0030 (tallennusikkuna, luovutus),
  ADR-0031 (Tekstimuunnos). Päätökset: ADR-0032.
- Rajaus: kielimallin kehotteisiin ja tallenteisiin ei kosketa.

## 1 Selvityksessä löytyneet virheet

Kaikki neljä on toistettu säilön testikaavalla (`tests/data/kaava_asetukset.yaml`).

| # | Virhe | Syy |
|---|---|---|
| V-1 | **Tyypiksi valittu Aluevaraus ei vaikuta.** Ryhmä näkyy valmiina, vaikka pääkäyttötarkoitus puuttuu, ja Ryhti-JSONissa on yhä `osaAlue`. | (1) `editor.set_group_type` vaihtaa vain tyypin ja geometrian, ei lisätietoa. (2) `versions.to_proposal` sulkee avoimen kysymyksen kaavamääräyslajista aina, kun ryhmä tallennetaan. (3) Puute näkyy vain koko kaavan tarkistuksessa (R-26, varoitus), ei ryhmän tilassa. (4) Lomakkeen tyyppi päätellään lisätiedoista, ei tasosta: aluevaraustason ryhmälle lomake ehdotti tyyppiä *Osa-alue*. |
| V-2 | **Vaihtoehto *Kehittämisvyöhyke ja käyttötarkoituskohdistus* ei tee mitään.** Kysymys sulkeutuu, mutta ryhmän rakenne ei muutu. Vaihtoehto näkyy myös viivoille, pisteille ja aluevarauksille. | Muunnos lukee kortin vastauksesta vain itse valitun koodin (`convert.user_code_choice`). `k5_question` ei katso kohdetyyppiä. |
| V-3 | **`kuvaus_teksti` tunnistuu kaavamääräyksen tekstiksi**, jos se on tasolla ennen varsinaista tekstikenttää tai jos tekstikentän nimessä ei ole sanaa *teksti*. Sitomaton kuvaus päätyisi silloin määräykseksi. | `plan.guess_fields` ottaa ensimmäisen kentän, jonka nimessä on *teksti*. |
| V-4 | **HTML-merkinnät päätyvät sellaisinaan Ryhti-JSONiin** (`<p>`, `<b>`, `&nbsp;`). | Lähdetekstin normalisointi ei tunne HTML:ää. |

**Tarkista nykyiset teemaprojektisi V-3:n osalta:** *1 Teemat* → *Kentät…* → *Teksti* ei saa olla
`kuvaus_teksti`.

## 2 Käyttäjän päätökset 22.12.2026

- **P-a Geometria.** Teemaprojektissa ei ole geometrian välilehteä eikä virheluetteloa, vain rivi
  *Geometriahavaintoja n: kokoaja käsittelee ne*. Havainnot eivät vaikuta valmiuteen.
- **P-b `kuvaus_teksti`** näytetään vain paneelissa muunnoksen taustatietona. Sitä ei viedä
  Ryhti-JSONiin.
- **P-c Arhon tyylit** näytetään väliaikaisilla karttatasoilla. Uusia tiedostoja ei synny.
- **P-d Aluevaraus ilman pääkäyttötarkoitusta** voidaan tallentaa, mutta ryhmä jää avoimeksi.
  `osaAlue` poistuu, ja aluevarausten haku avautuu heti.

## 3 Vastaukset kysymyksiin

1. **Voivatko kaikki muut kuin aluevaraukset olla kehittämisvyöhykkeitä?** Eivät. Koodiston
   kuvauksen mukaan kehittämisvyöhyke on alue, joten vaihtoehto kuuluu vain osa-alueille. Ryhti
   hyväksyy sen viivana ilman osa-aluetta (testi 30.11.2026, RK-05), mutta se on ristiriidassa
   koodiston kanssa, joten sitä ei tarjota. *Käyttötarkoituskohdistus* on eri asia: lisätieto, joka
   rajaa määräyksen tiettyyn käyttötarkoitukseen. Koodisto ei rajaa sitä kohteen geometrian mukaan.
2. **Tarkoittaako haun *aluevaraus*, että koodia voi käyttää vain alueille?** Ei. Se tarkoittaa,
   että koodi **voi olla** alueen pääkäyttötarkoitus. Samaa koodia voi käyttää myös pisteellä ilman
   pääkäyttötarkoitusta: testikaavassa jätevedenpuhdistamo on piste ja koodi
   `yhdyskuntateknisenHuollonAlue`. Toisin päin rajaus pitää: pääkäyttötarkoitukseksi kelpaa vain
   näin merkitty koodi.
3. **Tekeekö *Tallenna ja luovuta…* saman kuin *Tallenna*?** Se tallentaa saman tiedoston ja kirjaa
   lisäksi luovutuksen: ajan, muistiinpanon, valmiuden ja versiot. Kokoaja näkee kirjauksesta, että
   projekti on valmis. Jos projektia muutetaan ja tallennetaan luovutuksen jälkeen, kokoaja näkee
   sen keskeneräisenä, kunnes se luovutetaan uudelleen.

## 4 Muutokset osittain

### A Virheet (0.16.2)

1. **Aluevarauksen tyyppi (V-1, P-d).**
   - Lomakkeen tyyppi tulee tason kohdetyypistä, kun ryhmällä ei ole käyttäjän versiota.
   - Tyypin vaihto muuttaa lisätiedot. *Aluevaraus*: `osaAlue` pois, ja `paakayttotarkoitus`
     niille määräyksille, joiden koodi voi olla pääkäyttötarkoitus. *Osa-alue*: päinvastoin.
     *Viiva* ja *Piste*: molemmat pois.
   - Jos pääkäyttötarkoitusta ei synny, haku avautuu aluevarauksiin rajattuna, ja kysymys
     *Valitse pääkäyttötarkoitus* on avoinna myös tallennuksen jälkeen. Tallennus ei sulje sitä.
   - Ryhmän tila ottaa huomioon myös koko kaavan tarkistuksen kyseistä ryhmää koskevat rivit.
     Aluevaraustason ryhmä ilman pääkäyttötarkoitusta ei siis näy valmiina, vaikka sitä ei
     olisi muokattu.
2. **Kortin vaihtoehdot (V-2).** *Kehittämisvyöhyke* vain osa-alueille, ja valinta tekee
   rakenteen (K-4). Ensimmäisen vaihtoehdon teksti kertoo, mitä syntyy: ehdotetun koodin nimen
   tai *Vain sanallinen määräys*.
3. **Kentän tunnistus (V-3).** `kuvaus_teksti` ei koskaan ole määräystekstin oletus. Jos avatussa
   projektissa se on valittuna tekstiksi, siitä huomautetaan.

### B Lähdeaineisto (0.17.0)

1. **HTML pois kansallisesta muodosta (V-4).** Koskee otsikkoa, määräystekstiä ja
   yleismääräyksiä sekä Tekstimuunnokseen liitettyä tekstiä.
   - Vain tunnetut HTML-elementit poistetaan, jotta esim. ”< 50 m” säilyy. Merkkiviittaukset
     (`&nbsp;`, `&sup2;`) muutetaan merkeiksi.
   - `<p>`, `<br><br>`, `<div>` ja `<li>` ovat kappalerajoja. Esimerkkitekstin lihavoitu alku on siis
     oma kappaleensa, ja *Tekstin jako* -kortti toimii.
   - Sanat eivät muutu (arkkitehtuurisääntö 6). Alkuperäinen teksti säilyy projektissa, ja
     poisto kirjataan normalisointeihin.
   - Lähdeteksti näytetään paneelissa muotoiltuna (kappaleet, lihavointi, luettelot).
   - **Seuraus:** HTML-tekstisen ryhmän aiemmin tallennettu käyttäjän versio näkyy viestillä
     *Lähdeteksti on muuttunut*. Sen voi ottaa käyttöön painikkeella *Käytä silti*.
2. **Kohteen nimi.** `paikan_nimi_julkinen` tunnistetaan kohteen nimeksi kaikilla tasoilla ja
   viedään kaavakohteen nimeksi. Tämä muuttaa aiempaa päätöstä, ettei nimeä päätellä. Kenttien nimet ovat
   dataa (`rules_v1.yaml`).
3. **Taustakuvaus (P-b).** Uusi kenttä *Kuvaus (ei viedä)*, oletuksena `kuvaus_teksti`. Teksti
   näkyy ryhmän tiedoissa lähdetekstin alla merkinnällä *ei oikeudellisesti sitova, ei viedä
   Ryhtiin*. Eri kohteiden eri kuvaukset luetellaan. Tekstiä ei lähetetä kielimallille.
   Projektin muotoversio nousee yhdellä.
4. **Kansallinen teema nimestä.** Kun teeman nimen sana on sama kuin kansallisen teeman nimen
   sana, teema valitaan: *Yhdyskuntarakenne* → 01, *Liikenne* → 12. Sidesanat ja yleiset sanat
   (*ja*, *muu*, *käyttö*, *ohjaus*) ohitetaan. Taulukossa lukee *päätelty nimestä*. Käyttäjän
   omaa valintaa tai tyhjennystä ei korvata.

### C Tiedostoikkunat ja luovutus (0.17.1)

1. **Järjestelmän omat ikkunat** kaikissa paneeleissa (*Avaa…*, *Tallenna nimellä…*, *Lisää
   teemaprojekteja…*). Esikatselu poistuu.
   - *Vain asetukset* siirtyy painikkeiden nuolivalikkoon: *Tallenna vain asetukset…* ja *Avaa
     vain asetukset…*. YAML-tiedosto avautuu aina asetuksina.
   - Korvaamisesta kysyy järjestelmän ikkuna, eikä paneeli kysy toista kertaa.
2. **Kansio.** Paneeli muistaa yhden kansion: sen, jota käytettiin viimeksi joko tallennuksessa
   tai avauksessa. Tämä toteuttaa toivotun järjestyksen. Luovutuksen jaettu kansio muistetaan
   erikseen, jotta luovutus ei siirrä omaa työkansiota.
3. **5 Luovutus.**
   - *Tallenna ja luovuta…* avaa järjestelmän tallennusikkunan. Muistiinpano kokoajalle on
     välilehdellä suljetun *Lisävalinnat*-kohdan takana. Rasti *Valmis kokoajalle* poistuu
     tallennusikkunasta, joten luovutus tehdään vain täällä.
   - Jos tulkintakysymyksiä on avoinna, ensin kysytään: *Tulkintakysymyksiä on ratkaisematta n.
     Ne on tarkoitettu kaavasuunnittelijan ratkaistaviksi. Luovutetaanko silti?* Painikkeet:
     *Näytä kysymykset* (oletus), *Luovuta silti*, *Peruuta*.
   - Ohjeteksti painikkeen alla: *Tallentaa saman tiedoston kuin Tallenna ja merkitsee sen valmiiksi
     kokoajalle. Voit avata luovutetun projektin myöhemmin (Avaa…), jatkaa sitä ja luovuttaa
     uudelleen.*

### D Paneelien pienet muutokset (0.17.2)

1. **Tekstimuunnos:**
   - *Siirry Teemaprojektiin* (ennen *Avaa Teemaprojekti*).
   - *Kielimalli* on `QgsCollapsibleGroupBox`, oletuksena suljettu. Jos kielimalli on valittu,
     otsikossa näkyy sen nimi, jotta maksullinen ajo ei yllätä.
   - *Budjettiraja ajoa kohden kielimallia käyttäessä*.
   - *Avaa tekstitiedosto…* saa vihjeen: tekstitiedosto (.txt tai .md, UTF-8), jossa on yhden
     määräyksen teksti tai kooste. Koosteessa jokainen merkintä alkaa otsikolla isoin kirjaimin
     omalla rivillään, ja tyhjä rivi erottaa kappaleet. Esimerkki mukana. Word- ja
     PDF-tiedostot eivät käy. Väärä merkistö antaa selkeän viestin eikä virhettä.
   - *Määräyksen lähde*: ei muutosta nyt. Uusi selite tehdään, kun käyttäjä on kommentoinut
     vastauksessa annettua selitystä.
2. **Fontti.** `<small>` poistuu Teemaprojektista ja Kaavan kokoamisesta (K-1).
3. **Kokoaja.** Ensimmäinen maininta kussakin näkymässä on *kokoaja (pääkäyttäjä)*, otsikossa *tulos:
   teemaprojekti kokoajalle (pääkäyttäjälle)*. Sanastoon lisätään termi.
4. **3 Muunnos:**
   - *Kirjaintunnus* siirtyy tulkintakysymysten alle.
   - Yleismääräysryhmät näkyvät taulukon *Kirjaintunnukset* lopussa tunnuksella *–*. Ryhdissä
     yleismääräysryhmällä ei ole kirjaintunnusta, joten solua ei voi muokata.
   - Laajuuden oletus on *Kaikki samankaltaiset tässä muunnoksessa*, ja valinnan vieressä näkyy, montaako
     ryhmää ratkaisu koskee. Aiemmin tallennetun ratkaisun laajuus ei muutu.
5. **4 Tarkistus:** *Tallenna kaavan tiedot* antaa vihreän ilmoituksen QGISin viestipalkkiin,
   kuten projektin tallennus.

### E Kokoajan asiat pois Teemaprojektista (0.18.0)

1. **Teemaprojektin 4 Tarkistus** on yksi näkymä ilman välilehtiä. *Geometria* poistuu (P-a);
   Kaavan kokoamisessa se on jo. Geometria poistuu myös valmiusriviltä ja -luettelosta.
2. **Ryhti-JSON-välilehti** poistuu Teemaprojektin kysymys- ja muokkausosasta ja tulee Kaavan
   kokoamisen kohtaan *4 Tarkistus* (valittu ryhmä tai koko kaava). Tekstimuunnoksessa se säilyy.
3. **Teeman Ryhti-JSON** siirtyy Kaavan kokoamiseen (K-2).
4. **Syken tulos** jaetaan kolmeen: kaavamääräykset, geometria ja kaavan tiedot.
   - Teemaprojekti näyttää kaavamääräysten havainnot ja lisäksi yhden rivin: *Muita havaintoja n
     (geometria, kaavan tiedot): kokoaja käsittelee ne.* Kokoaja näkee kaikki.
   - Jako on dataa sääntöluettelossa, ei nimestä pääteltyä: esim.
     `req-geom-codelist-additionalinfotype-mainuseclass-section-area` koskee pääkäyttötarkoitusta,
     vaikka nimessä on *geom*. Tuntematon sääntö näytetään aina.
   - Paneeli ei sano Syken hyväksyneen kaavaa, jos muita havaintoja jäi, vaan *Kaavamääräyksistä
     ei havaintoja*.
   - **Selvitettävä ensin testiympäristössä:** tarkistaako Syke kaavamääräykset, kun geometria on
     virheellinen. Peittävyyttä se ei silloin tarkista (GH-03). Jos ei tarkista, rivi kertoo sen.

### F Kansallinen kaava kartalla Arhon tyyleillä (0.19.0, P-c)

1. **Painike *Näytä kansallinen kaava kartalla*** Teemaprojektissa (3 Muunnos) ja Kaavan kokoamisessa.
   Se tekee tasoryhmän *Kansallinen kaava* neljällä väliaikaisella tasolla. Uusi muunnos päivittää
   ne. QGIS ei kysy niiden tallentamisesta suljettaessa.
2. **Tyylit** kopioidaan Arhon julkisesta säilöstä (GPL-2.0, tarkistettu versio
   `072fb47`, 22.12.2026) lisäosan mukaan. Arhoa ei tarvita (arkkitehtuurisääntö 10). Lähde, versio ja lisenssi kirjataan.
   Yleiskaavan tyyleissä on 71 aluevarauksen, 81 osa-alueen, 82 viivan ja 265 pisteen sääntöä.
3. **Kentät.** Tyylit lukevat kohteen koodit kentistä `primary_use`, `sub_area`,
   `type_regulations`, `regulation_values` ja `short_names`. Avustaja laskee ne muunnoksen
   koodeista ytimessä (testattava CI:ssä).
4. **Kohde ilman sopivaa tyyliä** piirretään harmaalla, ja paneeli kertoo määrän. Moni tyyli vaatii
   täsmälleen tietyn koodiyhdistelmän, joten näitä voi olla paljon. Määrä mitataan testikaavalla.
5. **Asema- ja maakuntakaava** toimivat samalla tavalla. Asemakaavan tyylejä on vähän (5
   aluevaraukselle).
6. **Ensin kokeillaan**, tukeeko QGISin väliaikainen taso näitä kenttiä sellaisinaan. Se ratkaisee
   osan työmäärän.

### Omat suunnittelutehtävänsä (ei suunnitella tässä)

- **T-63 Kaavamääräysryhmän näkymä:** *3 Muunnos* -välilehden tekstilaatikko, kaavasuunnittelijan tärkein
  näkymä. Osat B ja D tekevät siihen vain yllä mainitut muutokset.
- **T-64 Kaavamääräyslajin haku.** Tässä tehdään vain selvennys (osa A): *aluevaraus* → *voi olla
  pääkäyttötarkoitus*, ja vihje kertoo luvun 3 kohdan 2.

### Testit ja dokumentaatio jokaisessa osassa

Yksikkötestit CI:hin (V-1–V-4 ensin epäonnistuvina testeinä), QGIS-savutestit muutetuille
paneeleille, käyttöohje, CLAUDE.md:n sanasto (luovutus, kokoaja), ADR-0032 ja kokeilutehtävä.

## 5 Avoimet kysymykset (tehtävä T-62)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Pienimmän tekstin koko | a) paneelin tavallinen fontti, ohjetekstit himmeämmällä värillä; b) noin 90 % tavallisesta | **a**: Syöte-välilehdellä ei käytetä pienennettyä tekstiä. Paneeli pitenee hieman, joten pisimmät ohjeet siirretään vihjeisiin |
| K-2 | Teeman Ryhti-JSON kokoajalla | a) *1 Teemaprojektit* -luettelon valitulle projektille *Vie teeman Ryhti-JSON…*; b) poistetaan kokonaan, vain koottu kaava viedään | **a**: kokoaja voi tarkistaa yhden teeman ennen yhdistämistä |
| K-3 | Laajuuden uusi oletus Tekstimuunnoksessa | a) sama kuin Teemaprojektissa; b) vain Teemaprojektissa | **a**: sama kortti toimii samoin kaikkialla |
| K-4 | Kehittämisvyöhyke-vaihtoehto osa-alueille | a) korjataan toimimaan: kehittämisvyöhyke ja osa-alue, ja käyttötarkoituskohdistuksen voi valita samassa kortissa; b) poistetaan, ja koodi valitaan haulla | **a**: kehittämisvyöhyke on yleiskaavan osa-alueilla yleinen |
| K-5 | Järjestys | a) A → B → C → D → E → F; b) Arhon tyylit (F) heti virheiden jälkeen | **a**: virheet ja aineisto vaikuttavat tulokseen, tyylit vain esitykseen |
