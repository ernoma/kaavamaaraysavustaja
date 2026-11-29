# Palaute: kokeiluversio 0.3 (vaihe 3a)

Täytä tähän tehtävien T-01 ja T-02 tulokset ([`kayttajan_tehtavat.md`](kayttajan_tehtavat.md)).
Lyhyet ranskalaiset viivat riittävät. Ohje: [`kayttoohje.md`](kayttoohje.md). Älä kirjoita
tähän API-avaimia tai henkilötietoja; säilö on julkinen. Jos esimerkkitekstiä ei saa julkaista,
merkitse se, niin kehittäjä tekee siitä synteettisen vastineen.

- Kokeilija: paikkatietoasiantuntija
- Päivämäärä: 27.11.2026 (ensimmäinen palautekierros)
- QGIS-versio ja työasema: QGIS 3.44, Windows-kehityskone
- Kielimalli käytössä (ei / Claude / Mistral), kokonaiskustannus noin:

## Palautekierros 1 (27.11.2026): havainnot

Kokeiltu [`vaihe3a_raportti.md`](vaihe3a_raportti.md):n kokeiluaskelten mukaan. Kokeilija
antoi palautteen keskustelussa, ja tekoäly kirjasi sen tähän. Kokeilijan havainnot ovat
kohdissa "Havainto". Kohdat "Syy" ja "Korjaussuunta" ovat tekoälyn lisäyksiä, jotka se on
tarkistanut koodista (`plugin/dock.py`, `core/workflow.py`). Korjaukset tehtiin versioon 0.3.1
(27.11.2026), ja sarake "Tehty (0.3.1)" kertoo, mitä kunkin havainnon kohdalla tehtiin.

**Yleisarvio:** käyttöliittymä vaikuttaa kehityskelpoiselta.

| # | Kohta | Havainto | Syy (versio 0.3.0) | Korjaussuunta | Tehty (0.3.1) |
|---|---|---|---|---|---|
| P1-01 | Koko telakka | Käyttöliittymässä näkyy paljon tunnisteita ja lyhenteitä, kuten ADR-0009, L-06, K14 ja 11-3. Käyttäjä ei tiedä, mitä ne tarkoittavat, eikä hänen pitäisi joutua etsimään niitä dokumentaatiosta, joka ei välttämättä ole edes hänen saatavillaan. Jos tunnisteet ovat toteutukselle tarpeellisia, ne saavat näkyä, mutta käyttäjä on silti huomioitava. | Tunnisteita näkyy suoraan useassa kohdassa: syötevalinnassa ("ADR-0009"), linjausvalinnoissa ("L-06 …"), kysymysluettelossa ("K14 …") ja otsakkeessa (tietopohjan versio "TP-2026.11-3" ja kehoteversio "prompts/v3 v3"). | Ensisijaisesti selkokielinen teksti. Tunniste joko poistetaan tai näytetään toissijaisena, ja siihen liitetään lyhyt selitys (työkaluvihje tai sulkeissa). Esimerkiksi "Tietopohja TP-2026.11-3" voisi olla "Koodistot ja säännöt: marraskuu 2026", ja tarkempi tieto näkyisi työkaluvihjeessä. ADR-viitteitä ei näytetä käyttäjälle. | Tunnisteet selitetään. Otsakkeessa tila ja *Koodistot ja säännöt: marraskuu 2026*, tunnukset (tietopohja, kehotteen versio) työkaluvihjeessä. Linjaukset ja kysymykset näkyvät nimillään, ja tunnus on toissijainen: *linjaus Kirjaintunnukset (L-06)*, *Kirjaintunnus (tulkintakysymys K14)*, *tarkistussääntö R-19*. ADR-viitteet poistettu telakasta, Tietoja-ikkunasta ja käyttöohjeesta. Testi tarkistaa, ettei telakan teksteissä ole selittämättömiä tunnisteita (ADR-0018). |
| P1-02 | 1 Syöte: Kartta | Käyttäjälle ei selviä, miksi Kartta-kenttään kannattaisi kirjoittaa jotain. | Kenttä vain välitetään muunnokselle. Selite-syötteessä sen arvosta tulee projektin nimi ja kartan otsikko. | Kenttä selitetään (mihin arvo päätyy ja mihin sitä käytetään), tai se poistetaan tai siirretään lisäasetuksiin, jos sillä ei ole käyttäjälle merkitystä. | Selvitetty: kenttä rajasi liitetyn tekstin yhteen karttaan, kun tekstissä on useita karttoja. Kartan nimi kirjataan raporttiin ja Arho-kirjaston kuvaukseen, ja se ryhmittelee merkinnät kirjastossa. Vapaa tekstikenttä korvattu karttavalinnalla, joka näkyy vain, kun tekstissä on useita karttoja, ja jonka alla on selitys. Tekstin ainoa kartta kirjataan ilman valintaa. |
| P1-03 | 1 Syöte: Kartta | Käyttäjä ihmettelee, miksi Kartta-kenttää ei voi täyttää, kun hän syöttää uutta määräystä. | `_update_input_fields` poistaa kentän käytöstä *Yksi määräys* -syötteessä. Kenttä on käytössä vain *Liitetty selite* -syötteessä. | Käyttäytyminen yhtenäistetään (kenttä joko käytössä molemmissa tai piilotettu), tai syy kerrotaan näkyvästi. | Yksi määräys ei kuulu karttaan, joten valintaa ei näytetä; syy on liitetyn tekstin ohjeessa ja käyttöohjeessa. Liitetyssä tekstissä myös Otsikko, Kirjaintunnus ja Ryhmän tyyppi piilotetaan harmaannuttamisen sijaan, koska ne luetaan tekstistä. |
| P1-04 | 1 Syöte: Linjausvalinnat | Käyttäjälle ei selviä, miten Linjausvalinnat-laatikko vaikuttaa muunnokseen. | Laatikko on oletuksena kiinni. Kunkin rivin otsikko on muotoa "L-nn otsikko", ja selitys näkyy vain työkaluvihjeessä. | Laatikkoon lisätään lyhyt johdanto (mitä linjaus on ja milloin sitä muutetaan). Kunkin valinnan vaikutus kerrotaan selkokielellä näkyvissä, ei vain työkaluvihjeessä. Lukitulle linjaukselle kerrotaan, miksi se on lukittu. | Laatikossa johdanto (näkyy myös kiinni ollessa) ja otsikossa yhteenveto (*kaikki suositellussa oletuksessa* tai *muutettu 1: …*). Jokaisella linjauksella selite, selkokieliset vaihtoehdot ja valitun vaihtoehdon vaikutus näkyvissä; lukitulle kerrotaan, kuka päätti, milloin ja miksi. Tekstit ovat linjauskirjastossa (selite, nimi, vaikutus). Korjattu samalla kaksi vikaa: auki ollut laatikko muutti oletukset käyttäjän valinnoiksi, ja kiinni ollut laatikko esti aiemman muunnoksen linjausvalintojen palautuksen. |
| P1-05 | 1 Syöte: Liitetty selite | Jos käyttäjä valitsee *Liitetty selite*, jotta otsikkoa ja kirjaintunnusta ei tarvitse kirjoittaa erikseen vaan ne tulevat tekstin mukana, voiko silti syöttää vain yhden merkinnän? | Voi, sillä selitteen jäsennin hyväksyy myös yhden merkinnän. Valinnan teksti "(useita merkintöjä, ADR-0009)" antaa kuitenkin ymmärtää muuta. | Valinnan nimi ja ohje muotoillaan uudelleen, esimerkiksi "Liitetty teksti, jossa otsikko ja kirjaintunnus ovat mukana (yksi tai useampi merkintä)". Lyhyt esimerkki muodosta lisätään. Toimivuus varmistetaan testillä. | Valinta on nyt *Liitetty teksti: otsikko ja kirjaintunnus tekstissä (yksi tai useampi merkintä)*. Ohje ja yhden merkinnän esimerkki näkyvät valinnan alla ja tekstikentässä. Testattu yksi merkintä tunnuksen kanssa ja ilman sekä esimerkin kelpoisuus. Jos otsikkoa ei tunnisteta, virhe kertoo muodon, ja ohitetut rivit ilmoitetaan. |
| P1-06 | 2 Ehdotus: ratkaisut | Käyttäjä ihmettelee, miksi osaa tekemistään ratkaisuista ei voi muuttaa ja osaa voi. | Linjauksella ratkaistu kysymys näytetään vain luku -tilassa (`resolved_by` alkaa "linjaus…"), ja ohje on vain pienellä kursiivilla. Ratkaisu muuttuu Syöte-välilehden linjausvalinnalla. Lukittua linjausta ei voi muuttaa lainkaan. | Ero näytetään selkeästi: kuka ratkaisi kysymyksen (käyttäjä, linjaus tai lukittu linjaus) ja miten sitä voi muuttaa. Linjauksen voisi vaihtaa suoraan kysymyskortista, jolloin ratkaisu kirjataan muunnoskohtaisena valintana. Käyttäjän omat ratkaisut ovat aina muutettavissa. | Kortti kertoo ratkaisijan (sinä, kielimalli, linjaus, lukittu linjaus, muunnostila) ja muutostavan. Omat ratkaisut ovat aina muutettavissa, ja uusi painike *Poista oma ratkaisu* palauttaa kysymyksen avoimeksi. Linjauksen voi vaihtaa kortista (*Vaihda linjaus ja aja uudelleen*): vaihto kirjataan muunnoksen linjausvalinnaksi (ADR-0018). Lukittua ei voi vaihtaa. Tallennettu ratkaisu näkyy ⏳-merkillä, kunnes muunnos ajetaan uudelleen. |
| P1-07 | 2 Ehdotus: Ryhti-JSON | Viimeistään silloin, kun kaikki tulkintakysymykset on ratkaistu, käyttäjän pitäisi voida tarkastella syntyvää Ryhti-JSONia suoraan käyttöliittymässä. | Ryhti-JSON näkyy vasta viedyssä tiedostossa. *Tekninen näkymä* on HTML-tiivistelmä. | Lisätään näkymä, joka näyttää valitun yksikön Ryhti-JSONin (luettava, kopioitava). Lisäksi kerrotaan, onko kysymyksiä vielä avoinna. | *2 Ehdotus* → välilehti *Ryhti-JSON*: valitun yksikön tai koko muunnoksen JSON samalla viejällä kuin vienti, painike *Kopioi*. Yläpuolella kerrotaan avoimet kysymykset, sääntövirheet ja uudelleenajoa odottavat ratkaisut; jos yksikköä ei viedä, syy. |
| P1-08 | 3 Vienti: tiedostonimi | Tiedostonimen alun ehdotus tulee ilmeisesti Syöte-välilehden Otsikko-kentästä, vaikka siihen ei olisi syötetty mitään. Ainakaan *Liitetty selite* -syötteessä sitä ei pitäisi käyttää. Ehdotuksen pitäisi tulla Ehdotus-välilehden kaavamääräysryhmän otsikosta. | `set_project` asettaa nimen vain, jos kenttä on tyhjä. Nimi tulee projektin nimestä, joka on Otsikko-kenttä, selitteellä Kartta-kenttä tai "Telakan muunnos". Uusi muunnos ei päivitä vanhaa ehdotusta. | Ehdotus muodostetaan ehdotuksen ensimmäisen kaavamääräysryhmän otsikosta (tai kirjaintunnuksesta), ja se päivitetään jokaisen muunnoksen jälkeen, ellei käyttäjä ole muuttanut nimeä itse. | Ehdotus tulee ensimmäisen kaavamääräysryhmän otsikosta (tai kirjaintunnuksesta) ja päivittyy jokaisen muunnoksen jälkeen, ellei nimeä ole muutettu itse. |
| P1-09 | 3 Vienti: ylikirjoitus | *Vie*-painike tallentaa kansiossa jo olevien tiedostojen päälle kysymättä, saako niin tehdä vai pitäisikö nimen loppuun lisätä esimerkiksi juokseva numero. | `workflow.export` kirjoittaa tiedostot tarkistamatta, ovatko ne jo olemassa. | Ennen vientiä tarkistetaan olemassa olevat tiedostot ja kysytään: korvaa tai lisää juokseva numero (oletus). Logiikka sijoitetaan `core/workflow.py`:hin testattavaksi. | Oletuksena nimeen lisätään juokseva numero (`nimi_2`), ja tulos kertoo sen. *Korvaa samannimiset tiedostot (kysytään ensin)* on erillinen valinta. Logiikka `core/workflow.py`:ssä, testit `tests/unit/test_workflow_palaute.py`. |


## Palautekierros 2 (versio 0.3.1): kokeile korjaukset

Korjaukset on tehty versioon 0.3.1 (27.11.2026). Käynnistä QGIS uudelleen, jotta uusi koodi
latautuu (lisäosa on linkki työhakemistoon). Kirjaa tulos tähän tai kerro se keskustelussa.

| # | Kokeile | Toimiiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|---|
| P1-01 | Otsakkeessa *Koodistot ja säännöt: marraskuu 2026*; tunnisteet vain työkaluvihjeissä tai sulkeissa selityksen kanssa | | |
| P1-02, P1-03 | *Liitetty teksti* ja kaksi `@kartta`-riviä: karttavalinta ja selitys tulevat näkyviin. *Yksi määräys*: karttavalintaa ei ole | | |
| P1-04 | *Linjausvalinnat*: johdanto, yhteenveto otsikossa, selite ja vaikutus jokaiselle linjaukselle | | |
| P1-05 | *Liitetty teksti* yhdellä merkinnällä (esim. `c-1 TÄYDENTYVÄ KESKUSTA` + teksti) | | |
| P1-06 | Kysymyskortti: ratkaisija ja muutostapa; oman ratkaisun muutos ja poisto; linjauksen vaihto kortista | | |
| P1-07 | *2 Ehdotus → Ryhti-JSON*: yksikkö ja koko muunnos, *Kopioi*, avoimien kysymysten tieto | | |
| P1-08 | Tiedostonimi ryhmän otsikosta; päivittyy uuden muunnoksen jälkeen, oma nimi säilyy | | |
| P1-09 | Toinen vienti samaan kansioon: `_2`-nimet; *Korvaa samannimiset tiedostot* kysyy ensin | | |

### Palautekierros 2 (27.11.2026): havainnot

**Yleisarvio:** kokeilu versiolla 0.3.1 meni pääosin hyvin. Kohdat "Syy" ja "Tehty" ovat
tekoälyn lisäyksiä.

| # | Kohta | Havainto | Syy (versio 0.3.1) | Tehty (0.3.2) |
|---|---|---|---|---|
| P2-01 | 1 Syöte: Liitetty teksti | Kun Syöte-kohtaan valitaan *Liitetty teksti*, Kartta-valinnan yläpuolelle jää näkyviin otsikko ja teksti, mahdollisesti aiemmin samalle välilehdelle syötetyt. | Valinnan alla oleva muotoesimerkki (`c-1 TÄYDENTYVÄ KESKUSTA` ja teksti) näytti syötetyltä tiedolta. Lisäksi *Yksi määräys* -syötteeseen kirjoitettu teksti jäi tekstikenttään, vaikka se ei ole liitetyn tekstin muodossa, ja kapeassa telakassa esimerkki levensi välilehteä. | Esimerkki on katkoviivalaatikossa otsikolla "Esimerkki yhdestä merkinnästä (malli, ei syötettä)" ja rivittyy. Kummallakin syötteellä on oma tekstinsä: vaihdettaessa toisen syötteen teksti jää talteen ja palaa takaisin vaihdettaessa. Savutesti tarkistaa tämän. |
| P2-02 | 2 Ehdotus: Ryhti-kelpoisuus | Laadintaesimerkkiä (Pientalovaltainen asuntoalue, 6 000 k-m², suositellaan) ei saanut korjattua Ehdotus-välilehdellä Ryhti-validiksi: jäi epäselväksi, osasiko korjata vai eikö se ollut mahdollista. | Tulos oli jo Ryhti-kelpoinen: paikallinen skeematarkistus ei virheitä ja Syken testiympäristö OK ilman havaintoja sekä ennen että jälkeen *Määräys vai suositus* -ratkaisun (tarkistettu 27.11.2026). Jäljelle jäi vain huomio R-18 (numeroarvo sekä tekstissä että suureena), joka on tiedoksi eikä korjattavissa telakassa. Telakka ei kertonut tätä selvästi, ja viennin "skeemavalidointi ohitettu" näytti ongelmalta. | Ryhti-JSON-välilehti kertoo *Avustajan tarkistussäännöt: ei virheitä* ja huomioiden ja varoitusten määrän selityksineen sekä ohjaa Syken validointiin. Sääntötarkistus selittää, että vain virhe estää Ryhdin hyväksynnän. Vienti kertoo, ettei puuttuva paikallinen skeematarkistus ole virhe, ja Syken hyväksymä ryhmä näkyy muodossa "Ryhti hyväksyi ryhmän, ei havaintoja". |
| P2-03 | Kokeiluohjeet | Kaikkia kokeiluohjeita ei ollut helppo ymmärtää. | Edellisen raportin kokeiluaskeleet olivat englanniksi ja tiiviitä. | Kokeiluaskeleet suomeksi alla (palautekierros 3) ja käyttöohjeessa. |

### Palautekierros 3 (versio 0.3.2): kokeiluaskeleet

Käynnistä QGIS uudelleen ja avaa telakka.

1. *1 Syöte*: valitse **Syöte** *Yksi määräys*, kirjoita **Otsikko** "Pientalovaltainen
   asuntoalue" ja **Määräysteksti** kahtena kappaleena: "Alueelle saa rakentaa enintään 6 000
   k-m² pientaloja." ja tyhjän rivin jälkeen "Pihoille suositellaan hulevesien viivyttämistä."
2. Vaihda **Syöte** *Liitetty teksti*: tekstikentän pitäisi olla tyhjä, otsikkokenttiä ei
   näy, ja esimerkki on katkoviivalaatikossa. Vaihda takaisin *Yksi määräys*: teksti palaa.
3. Paina **Muunna**. *2 Ehdotus*: valitse kysymys "Määräys vai suositus?", valitse
   *Kaavasuositus*, **Tallenna ratkaisu** ja **Aja uudelleen ratkaisuin**. Yksikkö saa merkin ✔.
4. Avaa välilehti **Ryhti-JSON**: sen pitäisi sanoa *Ei avoimia tulkintakysymyksiä* ja
   *Avustajan tarkistussäännöt: ei virheitä, huomioita 1 (tiedoksi, ei korjattavaa)*. Tulos on
   tällöin Ryhti-kelpoinen; huomio koskee numeroarvoa, joka on sekä tekstissä että suureena.
5. *3 Vienti*: paina **Vie** ja halutessasi **Validoi Syken testiympäristössä** (Syken avain
   tarvitaan): tuloksen pitäisi olla "Ryhti hyväksyi ryhmän, ei havaintoja".

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1–2 Syötteen vaihto | kyllä | kokeiltu 27.11.2026 (versio 0.3.2) |
| 3 Ratkaisu ja uudelleenajo | kyllä | |
| 4 Ryhti-JSON ja tarkistussäännöt | kyllä | |
| 5 Vienti ja Syke | kyllä | |

Kokeilija: kaikki askeleet toimivat (keskustelussa 27.11.2026; numerointi keskustelun ohjeen
mukaan 1–6, jossa QGISin käynnistys oli oma askeleensa).

### Palautekierros 3 (27.11.2026): havainnot

| # | Kohta | Havainto | Syy (versio 0.3.2) | Tehty (0.3.3) |
|---|---|---|---|---|
| P3-01 | 2 Ehdotus: Ei sopivaa Katja-koodia | Voimassa olevan määräyksen *TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA YMPÄRISTÖ ASETTAA TOIMINNAN LAADULLE ERITYISIÄ VAATIMUKSIA* sääntöpohjaisessa muunnoksessa kysymystä "Ei sopivaa Katja-koodia" ei pystynyt ratkaisemaan. Käyttäjän pitäisi voida halutessaan valita sopiva koodi kansallisesta kaavamääräyslaji-koodistosta. | Otsikolle ei löytynyt vastinetta liitteestä 4, koodien nimistä eikä sanastosta (lähin olisi liitteen 4 rivi TY *Teollisuusalue, jolla ympäristö asettaa…*), joten ryhmään tuli vain sanallinen määräys ja sääntövirhe R-09. Kysymyksen vaihtoehdot olivat yleisiä ("lähin perusteltu koodi"), eikä niiden valinta muuttanut rakennetta, koska konkreettista koodia ei ollut. | Kortissa on haettava lista kaavatason kaavamääräyslajeista (ei otsikkotason, sanallisia eikä suureita) ja painike *Tallenna koodi ratkaisuksi*. Ratkaisu `koodi:<arvo>` tekee uudelleenajossa ryhmän rakenteen valitusta koodista: esim. *Työpaikkojen alue* → tyopaikkojenAlue + pääkäyttötarkoitus, kirjaintunnus TP liitteestä 4, sääntövirhe poistuu, teksti säilyy. Ryhmää ei lähetetä kielimallille. Ratkaisu on muutettavissa ja poistettavissa. Lisätietojen valinta (esim. *ympäristö asettaa toiminnan laadulle erityisiä vaatimuksia*) tehtiin versioon 0.3.4 (alla, ADR-0019). |

Kokeile (versio 0.3.3): muunna sama määräys (Tila *Voimassa oleva määräys*, Syöte *Yksi
määräys*), valitse kysymys "Ei sopivaa Katja-koodia", kirjoita kenttään *Tai valitse
kaavamääräyslaji…* esim. "työpaikka", valitse *Työpaikkojen alue*, paina **Tallenna koodi
ratkaisuksi** ja **Aja uudelleen ratkaisuin**. Rakenne-osassa pitäisi näkyä *Työpaikkojen alue
(Pääkäyttötarkoitus)* ja yksikössä merkki ✔.

Tulos (27.11.2026, versio 0.3.3): kokeilija vahvisti, että koodin valinta toimii. Lisäksi
kielimalli (Claude) ja Syken testiympäristön validointi toimivat telakasta.

### P3-01 jatko (versio 0.3.4): lisätietojen valinta käsin

Tehty 27.11.2026 ([ADR-0019](adr/0019-lisatietojen-valinta-ja-rakennemuokkaukset.md)):

- *2 Ehdotus* → uusi välilehti **Lisätiedot**: valitun yksikön päämääräys (tai muu ei-sanallinen
  määräys, esim. suure), sen lisätiedot alkuperineen (*avustajan ehdotus*, *lisäsit*) ja
  muutoksen tila (⏳). Lisätiedon laji haetaan kansallisesta koodistosta kuvauksineen kuten
  K5:n koodivalinnassa. Arvollisille lisätiedoille (käyttötarkoituskohdistus, poisluettava
  käyttötarkoitus) arvo valitaan kaavamääräyslajeista. Lisätiedon voi poistaa, myös avustajan
  ehdottaman, ja poistetun voi palauttaa. Muutos odottaa uudelleenajoa (⏳), ja *Aja uudelleen
  muutoksin* tekee sen.
- Muutos toimii rakenteelle, joka tuli liitteestä 4, koodin nimestä, sanastosta tai K5:n
  koodivalinnasta. Se tallentuu muunnosprojektiin omana luettelonaan (ei päätöslokiin) ja
  säilyy uudelleenajoissa, aiempaa muunnosta avattaessa ja komentorivillä (`--projekti`,
  asetustiedoston `muokkaukset`).
- Tarkistussäännöt tarkistavat tuloksen (esim. pääkäyttötarkoituksen poisto → R-08, väärä
  lisätieto suureelle → R-05), ja virhe näkyy selkokielisenä. Perustelu *Käyttäjä lisäsi
  lisätiedon …* näkyy Perustelut-osassa ja raportissa.
- Muokattua ryhmää ei lähetetä kielimallille; aiempi vastaus käytetään uudelleen ilman
  kustannusta. Muiden ryhmien kielimallipyyntö ei muuttunut (testattu).
- Kirjaintunnus: muokatun yhdistelmän liitteen 4 rivi, jos sellainen on (esim. *Teollisuusalue*
  + *ympäristö asettaa …* → TY), muuten rakenteen alkuperäinen rivi (esim. TP) ja kehotus
  tarkistaa tunnus.
- Kapea telakka: Vienti-välilehden valintaruutujen tekstit rivittyvät ja kysymyskortin painikkeet
  ovat kahdella rivillä, joten telakan voi kaventaa noin 320 pikseliin eikä kortti leikkaudu
  (tekoäly tarkisti kuvakaappauksista ilman näkyvää ikkunaa).

Kokeile (versio 0.3.4), käynnistä ensin QGIS uudelleen:

1. *1 Syöte*: **Tila** *Voimassa oleva määräys (VOOKA)*, **Syöte** *Yksi määräys*, **Kielimalli**
   *Ei kielimallia*. **Otsikko**: *TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA YMPÄRISTÖ ASETTAA
   TOIMINNAN LAADULLE ERITYISIÄ VAATIMUKSIA* ja **Määräysteksti** lähteen mukaan. Paina
   **Muunna**.
2. *2 Ehdotus*: valitse kysymys *Ei sopivaa Katja-koodia*, kirjoita kenttään *Tai valitse
   kaavamääräyslaji…* "työpaikka", valitse *Työpaikkojen alue*, paina **Tallenna koodi
   ratkaisuksi** ja **Aja uudelleen ratkaisuin** (kuten versiossa 0.3.3).
3. Avaa yksikkönäkymän välilehti **Lisätiedot**. Siinä pitäisi näkyä *Päämääräys: Työpaikkojen
   alue* ja luettelossa *Pääkäyttötarkoitus (avustajan ehdotus)*.
4. Kirjoita kenttään *Lisää lisätieto* "ympäristö", valitse *Ympäristö asettaa toiminnan
   laadulle erityisiä vaatimuksia* (kuvaus näkyy alla) ja paina **Lisää lisätieto**. Luetteloon
   tulee rivi, jossa on ⏳.
5. Paina **Aja uudelleen muutoksin**. Rivin pitäisi olla nyt *(lisäsit)*, yksikössä merkki ✔ ja
   *Ehdotus*-välilehden rakenteessa *Työpaikkojen alue (Pääkäyttötarkoitus; Ympäristö asettaa
   toiminnan laadulle erityisiä vaatimuksia)*. Perusteluissa lukee *Käyttäjä lisäsi lisätiedon …*,
   ja kirjaintunnus on TP (perustelu kehottaa tarkistamaan sen, koska liitteessä 4 ei ole tätä
   yhdistelmää). *Ryhti-JSON*-välilehdellä on lisätieto
   `…/RY_Kaavamaarayksen_Lisatiedonlaji/code/ymparistoAsettaaToiminnanLaadulleErityisiaVaatimuksia`.
6. Halutessasi: valitse *Pääkäyttötarkoitus*, paina **Poista lisätieto** ja aja uudelleen.
   Yksikkö saa merkin ✖ ja sääntövirheen (tarkistussääntö R-08). Valitse rivi *Pääkäyttötarkoitus
   – poistit*, paina **Palauta lisätieto** ja aja uudelleen.
7. Halutessasi: lisää *Käyttötarkoituskohdistus* ja valitse arvo kentästä *Arvo* (esim.
   *Teollisuusalue*).
8. *3 Vienti*: vie muunnosprojekti ja raportti. Avaa projekti *Uusi muunnos* → *Avaa aiempi
   muunnos*: muutokset palautuvat ilman ⏳-merkkiä.
9. Kavenna telakkaa: tekstien pitäisi rivittyä, eikä mikään saisi leikkautua oikeasta reunasta.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1–3 Koodi ja Lisätiedot-välilehti | kyllä | kokeiltu 29.11.2026 (versio 0.3.4) |
| 4–5 Lisätiedon lisäys ja uudelleenajo | kyllä | |
| 6–7 Poisto, palautus ja arvo | kyllä | |
| 8 Tallennus ja avaus | kyllä | |
| 9 Kapea telakka | kyllä | |

Kokeilija: kaikki askeleet toimivat (keskustelussa 29.11.2026).

### P3-01 jatko 2 (versio 0.3.5): arvot ja useampi kaavamääräys

Kokeilija piti tarpeellisina (keskustelussa 29.11.2026) kahta 0.3.4:stä puuttunutta asiaa:
lisätietoja, joiden arvo on luku, arvoväli tai aikaväli, ja useamman kaavamääräyksen
(esim. kaksi käyttötarkoitusta) valintaa. Laajuutta *kaikki samankaltaiset* ei tarvita.

Tehty 29.11.2026 ([ADR-0020](adr/0020-arvolliset-lisatiedot-ja-kaavamaaraysten-lisays.md)):

- Välilehden nimi on nyt **Muokkaa** (ennen *Lisätiedot*). Siinä on osiot **Kaavamääräykset** ja
  **Lisätiedot**.
- *Kaavamääräykset*: kaavamääräyslajin voi lisätä samasta listasta kuin K5:ssä ja poistaa mikä
  tahansa (myös päämääräys); poistetun voi palauttaa. Lisätty aluevaraus saa saman
  pääkäyttötarkoituksen kuin päämääräys, joten esim. *Työpaikkojen alue* + *Asumisen alue* on
  sääntöjen mukainen.
- *Lisätiedot*: arvoksi voi antaa luvun (esim. *käyttötarkoituksen osuus kerrosalasta* 30 %),
  arvovälin (*kerrokset, joita määräys koskee*, asemakaava) tai aikavälin (*väliaikainen
  määräys*). Uusi luku korvaa vanhan. Lisätiedon voi liittää myös lisättyyn kaavamääräykseen.
- Uusi tarkistussääntö R-21: lisätiedolla on lajinsa edellyttämä arvo ja arvotyyppi.
- Syken testiympäristö hyväksyi 29.11.2026 prosentti-, k-m²- ja aikaväliarvot sekä kaksi
  käyttötarkoitusta ilman havaintoja. Kerroksille Syke hyväksyy vain arvotyypin `NumericRange`,
  ja avustaja käyttää sitä.
- Arho-kirjastoon ei vielä viedä arvovälejä eikä aikavälejä (kentät varmistetaan T-14:ssä).

Kokeile (versio 0.3.5), käynnistä ensin QGIS uudelleen:

1. Muunna sama voimassa oleva määräys kuin edellä ja valitse kaavamääräyslajiksi *Työpaikkojen
   alue* (askeleet 1–2 edellä). Avaa välilehti **Muokkaa**.
2. *Kaavamääräykset*: kirjoita hakukenttään "asumisen", valitse *Asumisen alue* ja paina
   **Lisää kaavamääräys**. Luetteloon tulee rivi, jossa on ⏳.
3. *Lisätiedot*: kirjoita hakukenttään "osuus", valitse *Käyttötarkoituksen osuus kerrosalasta
   (%)*, kirjoita lukukenttään 30 (yksikkö % näkyy vieressä) ja paina **Lisää lisätieto**.
4. Kirjoita "väliaikainen", valitse *Väliaikainen määräys*, anna alkamis- ja päättymispäivä ja
   paina **Lisää lisätieto**.
5. Paina **Aja uudelleen muutoksin**. *Ehdotus*-välilehden rakenteessa pitäisi näkyä
   *Työpaikkojen alue (Pääkäyttötarkoitus; …; Käyttötarkoituksen osuus kerrosalasta (%): 30 %;
   Väliaikainen määräys: …)* ja *Asumisen alue (Pääkäyttötarkoitus)*, eikä sääntövirheitä
   pitäisi olla. Muokkaa-välilehdellä kohdan **Määräys** valikosta voi nyt valita myös *Asumisen
   alue*.
6. *Ryhti-JSON*: lisätiedoilla on arvot (`PositiveNumeric` 30 %, `TimePeriodDateOnly`).
   Halutessasi validoi Syken testiympäristössä (*3 Vienti*).
7. Poista *Asumisen alue* (valitse rivi, **Poista kaavamääräys**) ja aja uudelleen.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1–2 Kaavamääräyksen lisäys | kyllä | kokeiltu 29.11.2026 (versio 0.3.5) |
| 3–4 Luku ja aikaväli | osittain | lisättiin, mutta epäselvää, mihin kaavamääräykseen ne liittyivät (P3-02, P3-04) |
| 5–6 Uudelleenajo, rakenne ja Ryhti-JSON | kyllä | |
| 7 Kaavamääräyksen poisto | osittain | osuus jäi jäljelle (P3-03) |

Huom. askeleessa 3 osuus liittyy päämääräykseen (Työpaikkojen alue), koska lisätty Asumisen
alue on lisätiedon kohteena valittavissa vasta uudelleenajon jälkeen. Kokeiluohje ohjasi tässä
väärin (P3-02).

### Palautekierros 3 (29.11.2026, versio 0.3.5): havainnot

Kokeilija esitti kysymykset keskustelussa. Kohdat "Syy" ja "Jatko" ovat tekoälyn lisäyksiä,
jotka on tarkistettu koodista, Arhon lähdekoodista ja Syken testiympäristöstä. Kokeilija pyysi
suunnitelman, jolla ryhmän muokkaus toimii mahdollisimman samoin kuin Arhossa:
[`suunnitelma_kaavamaaraysryhman_muokkaus.md`](suunnitelma_kaavamaaraysryhman_muokkaus.md).

| # | Kohta | Havainto | Syy (versio 0.3.5) | Jatko |
|---|---|---|---|---|
| P3-02 | Muokkaa: lisätiedon kohde | Kun lisättiin osuus kerrosalasta 30 %, liittyikö se Työpaikkojen alueeseen vai Asumisen alueeseen? | Työpaikkojen alueeseen (päämääräykseen). Lisätty kaavamääräys on kohteena valittavissa vasta uudelleenajon jälkeen, eikä kohde näy selvästi. Osuus kuuluisi sille kaavamääräykselle, jonka käyttötarkoitusta se koskee (tässä Asumisen alue). | Suunnitelma luvut 2 ja 4: lisätiedot kaavamääräyksen kortin sisällä kuten Arhossa. Tehty 0.4.0 (alla) |
| P3-03 | Muokkaa: kaavamääräyksen poisto | Kun Asumisen alue poistettiin, osuus jäi. Eikö sen pitäisi poistua samalla? | Osuus oli Työpaikkojen alueella. Jos se olisi ollut Asumisen alueella, se jäisi nykyisessä toteutuksessa "orvoksi" muutokseksi (perustelussa "ei voitu käsitellä"). Arhossa lisätieto poistuu kaavamääräyksen mukana. | Suunnitelma luku 5: käyttäjän versio, poisto vie lisätiedot mukanaan. Tehty 0.4.0 (alla) |
| P3-04 | Muokkaa: väliaikainen määräys | Mihin kaavamääräykseen väliaikainen määräys liittyy, vai koko ryhmään? | Ryhdissä lisätieto kuuluu aina yhteen kaavamääräykseen. Väliaikainen määräys on tarkoitettu määräaikaisille kaavamääräyksille, joille Ryhti sen vaatii. Syke hyväksyy sen ilman arvoa ja aikavälin kanssa. Arhossa sille ei ole arvokenttää. | Suunnitelma luvut 2 ja 6: aikaväli valinnaiseksi, huomio muussa kuin määräaikaisessa. Tehty 0.3.6 (alla); määräaikaiselle rakentamisrajoitukselle 0.4.0 |

### Suunnitelman vaihe A (versio 0.3.6): arvot, yksiköt ja väliaikainen määräys

Tehty 29.11.2026 ([ADR-0021](adr/0021-arvotyypit-arhosta-yksikot-ja-valiaikainen-maarays.md)):

- Arho-kirjastoon viedään arvovälit (esim. kerrokset 1–2). Aikaväli ei siirry, koska
  kirjastomuodossa ei ole kenttää. Vienti, raportti ja kirjaston kuvaus kertovat sen, ja
  Ryhti-JSONissa aikaväli on mukana.
- Yksiköt kirjoitetaan kuten Arhossa: `k-m2`, `m3` ja `%`, tehokkuusluvulle `k-m2/m2`. Syken
  testiympäristö hyväksyi ne. Se hyväksyi myös keksityn yksikön, eli Ryhti ei tarkista
  kirjoitusasua.
- Väliaikaisen määräyksen aikaväli on valinnainen (P3-04): *Muokkaa*-välilehdellä on valintaruutu
  **Anna aikaväli**. Puuttuva aikaväli on huomio (R-21). Uusi huomio R-22 tulee, kun väliaikainen
  määräys on muulla kuin määräaikaisella kaavamääräyksellä (esim. Työpaikkojen alue).
- Arvotyypit ja yksiköt tulevat Arhon asetuksista (tietopohja TP-2026.11-4).
- Lisätiedon kohde (P3-02) ja poisto kaavamääräyksen mukana (P3-03) korjataan vaiheessa B
  (muokkausikkuna).
- Ei vielä mahdollista: väliaikaisen määräyksen lisäys määräaikaiselle rakentamisrajoitukselle
  telakassa. Rajoitusmerkinnät (esim. *mrr*) muuntuvat vielä puutteellisesti
  ([käyttöohje](kayttoohje.md) luku 10).

Kokeile (versio 0.3.6), käynnistä ensin QGIS uudelleen:

1. Muunna sama voimassa oleva määräys kuin versiossa 0.3.4 ja valitse kaavamääräyslajiksi
   *Työpaikkojen alue* (askeleet 1–2 edellä). Avaa välilehti **Muokkaa**.
2. *Lisätiedot*: kirjoita "väliaikainen" ja valitse *Väliaikainen määräys*. Arvorivillä lukee
   *aikaväli (valinnainen)*, valintaruutu **Anna aikaväli** on tyhjä ja päivämäärät ovat harmaina.
   Paina **Lisää lisätieto** rastimatta ja sitten **Aja uudelleen muutoksin**. Yksikkö saa merkin
   ✔. Tarkistuksessa on kaksi huomiota: R-21 (*… ei ole annettu arvoa: aikaväli …*) ja R-22
   (*Lisätieto väliaikainen määräys on kaavamääräyksessä tyopaikkojenAlue …*). Virheitä ei ole.
3. Valitse uudelleen *Väliaikainen määräys* ja rastita **Anna aikaväli**. Anna 1.1.2027–31.12.2030,
   paina **Lisää lisätieto** ja aja uudelleen. Rakenteessa lukee *Väliaikainen määräys:
   1.1.2027–31.12.2030*. R-21:n huomio poistuu, R-22 jää.
4. Lisää *Käyttötarkoituksen osuus kerrosalasta (k-m2)* (hakusana "osuus"). Yksikkö kentän
   vieressä on **k-m2**. Anna 2000, lisää ja aja uudelleen. *Ryhti-JSON*-välilehdellä lukee
   `"unitOfMeasure": "k-m2"`.
5. *3 Vienti*: rastita **Arhon kaavamääräysryhmäkirjasto** ja paina **Vie**. Tuloksessa lukee
   *Huomautus: Väliaikainen määräys: aikaväli 1.1.2027–31.12.2030 ei siirry Arho-kirjastoon …;
   Ryhti-JSONissa se on mukana*. Raportin kohta *Arho-kirjasto* ja `.arho.yaml`-tiedoston
   `description` kertovat saman. `.ryhti.json`:ssa aikaväli on mukana.
6. Arvoväli Arho-kirjastoon: paina **Uusi muunnos** ja valitse **Kaavataso** *Asemakaava*, *Voimassa
   oleva määräys* ja *Yksi määräys*. Otsikko on *ASUINKERROSTALOJEN KORTTELIALUE*, kirjaintunnus
   *AK* ja teksti *Korttelialueelle saa rakentaa asuinkerrostaloja. Pysäköinti on sijoitettava
   pihakannen alle.* Paina **Muunna**. *Muokkaa → Lisätiedot*: valitse hakusanalla "kerrokset"
   *Kerrokset, jota määräys koskee*, anna 1–2, lisää ja aja uudelleen. Vie Arho-kirjasto.
   `.arho.yaml`:ssa lisätiedolla on `value_data_type: NumericRange`, `numeric_range_min: 1` ja
   `numeric_range_max: 2`.
7. Kavenna telakkaa. Valintaruudun *Anna aikaväli* teksti ja päivämäärät eivät saa leikkautua.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1–3 Väliaikainen määräys ilman aikaväliä ja aikavälin kanssa | kyllä | kokeiltu 30.11.2026 (versio 0.3.6) |
| 4 Yksikkö k-m2 | kyllä | |
| 5 Vienti: aikavälin huomautus | kyllä | |
| 6 Arvoväli Arho-kirjastoon | ei kokeiltu | asemakaavaa koskeva askel jätettiin pois: avustaja on ennen kaikkea yleiskaavoja varten |
| 7 Kapea telakka | kyllä | |

Kokeilija (keskustelussa 30.11.2026): kaikki kokeillut askeleet onnistuivat. Samalla kokeilija
linjasi:

- **Painotus yleiskaavoihin.** Avustaja on ennen kaikkea yleiskaavoja varten (strategiset
  yleiskaavat, vaiheyleiskaavat, osayleiskaavat). Käyttäjätestaus keskittyy nyt niihin, ja asema-
  ja maakuntakaavan askeleet jätetään kokeiluohjeista pois. Kirjattu `CLAUDE.md`:hen,
  käyttöohjeeseen ja suunnitelmaan.
- **Päätökset suunnitelman kohtiin (T-18):**
  - muokkaus telakassa;
  - käyttäjän versio;
  - yksiköt ja aikaväli suosituksen mukaan;
  - ruotsinkielinen otsikko ja teemat vaiheessa D.
- **Kielimalli.** Kaavamääräyksiä ja -ryhmiä on voitava käsitellä kielimallilla myös
  lisätietoineen. Kirjaus tekoälyltä: muokkaamattomat ryhmät lisätietoineen käsitellään jo nyt.
  Vain käyttäjän muokkaamaa ryhmää ei lähetetä, koska mallin vastaus korvaisi muutokset.
  Suunnitelmaa muutettiin (luku 5): vaiheessa B myös muokattu ryhmä lähetetään. Käyttäjän versio
  annetaan mallille vahvistettuna rakenteena, ja mallin vastaus näytetään ehdotuksina, jotka
  käyttäjä ottaa käyttöön.

### Suunnitelman vaihe B (versio 0.4.0): muokkaus Arhon lomakkeen tapaan ja käyttäjän versio

Tehty 30.11.2026 käyttäjän päätösten (T-18) mukaan
([ADR-0022](adr/0022-kayttajan-versio-ja-muokkaus-telakassa.md)):

- *Muokkaa*-välilehti on Arhon kaavamääräysryhmälomakkeen kaltainen. Siinä ovat ryhmän tiedot
  (otsikko, kirjaintunnus, tyyppi), kaavamääräyskortit ja lisätiedot kortin sisällä
  arvoineen. Lisäksi on suureen arvo, sanallisen määräyksen laji ja kaavamääräyslaji, haku
  otsikkotason koodein ryhmiteltynä, elävä tarkistus ja *Ero ehdotukseen*.
- **P3-02**: lisätieto lisätään kortin omalla *+ Lisätieto* -painikkeella, joten kohde on aina
  näkyvissä. Lisätty kaavamääräys on heti kortti, eikä uudelleenajoa tarvita.
- **P3-03**: kaavamääräyksen ✕ vie lisätiedot mukanaan.
- **P3-04**: väliaikainen määräys lisätään sen kaavamääräyksen korttiin, jota se koskee. Se
  tarjotaan ensimmäisenä määräaikaiselle kaavamääräykselle.
- Rajoitusmerkinnät (*rr*, *mrr*, *tr*, *mrk*) korjattiin: rajoitus kantaa lähdetekstin ja
  ottaa osa-alueen, väliaikaisen määräyksen ja sanallisen määräyksen lajin. Syken
  testiympäristö hyväksyi rakenteen 30.11.2026.
- *Tallenna muutokset* tallentaa **käyttäjän version**, joka näkyy heti ilman uudelleenajoa.
  *Peru* hylkää tallentamattomat muutokset, ja *Palauta ehdotus* poistaa version. Versio säilyy
  uudelleenajossa. Muuttunut avustajan ehdotus kerrotaan, ja muuttunut lähdeteksti tekee
  versiosta vanhentuneen (*Käytä silti*).
- **Kielimalli**: myös muokattu ryhmä lähetetään. Painike *Pyydä kielimallin ehdotus* lähettää
  valitun ryhmän kustannusarvion jälkeen. Vastaus näytetään ehdotuksina (*Ota käyttöön* /
  *Hylkää*), eikä se muuta versiota itsestään. Kehote v4. Muokkaamattomien ryhmien pyyntö
  pysyi merkki merkiltä samana.
- Versioiden 0.3.4–0.3.6 projektit avautuvat, ja niiden muutosluettelot muuttuvat käyttäjän
  versioiksi. Projektin muoto on 4.

Kokeile (versio 0.4.0), käynnistä ensin QGIS uudelleen. Esimerkit ovat yleiskaavoista
(esimerkiksi osayleiskaava); kaavataso on *Yleiskaava*.

1. **Uusi muunnos**: *Voimassa oleva määräys*, *Yksi määräys*. Otsikko on *TYÖPAIKKOJEN
   ALUE*, kirjaintunnus *TP* ja teksti *Alue varataan toimisto- ja palvelutyöpaikoille.
   Alueelle voi sijoittaa myös asumista.* Paina **Muunna** ja avaa *2 Ehdotus →* **Muokkaa**.
   Ylimpänä ovat *Ryhmän tiedot* (otsikko, *TP*, tyyppi *Aluevaraus*, lähde). Kortissa
   *Työpaikkojen alue (päämääräys)* on rivi *• ”Pääkäyttötarkoitus”*, ja kortissa *Sanallinen
   määräys* on lukittu teksti. Jos tekstille ei löytynyt lajia, tarkistus kertoo sen
   sanallisen määräyksen kortissa.
2. **Lisää kaavamääräys**: kirjoita "asumisen", valitse *Asumisen alue* ja paina **Lisää
   kaavamääräys**. Uusi kortti *Asumisen alue* näkyy heti, ja siinä on *• ”Pääkäyttötarkoitus”*.
   ⏳-merkkiä ei tule.
3. **Osuus Asumisen alueelle (P3-02)**: paina *Asumisen alue* -kortin **+ Lisätieto**.
   Lisäys avautuu kortin sisään. Kirjoita "osuus", valitse *Käyttötarkoituksen osuus
   kerrosalasta (%)*, anna 30 ja paina **Lisää**. Rivi *”Käyttötarkoituksen osuus kerrosalasta
   (%)” 30 %* on *Asumisen alue* -kortissa.
4. **Sanallisen määräyksen laji**: valitse *Sanallinen määräys* -kortin lajikentästä esim.
   *Kehittämisperiaate* ja paina **+ Laji**. Tarkistus näyttää *✔ ei virheitä*. *Ero
   ehdotukseen* luettelee muutokset. Kirjoita halutessasi perustelu.
5. **Tallenna muutokset**. *Ehdotus*-välilehdellä ryhmä on käyttäjän versio, ja *Ryhti-JSON*
   näyttää osuuden *asumisenAlue*-määräyksen lisätietona. Uudelleenajoa ei tarvita.
6. **Poisto (P3-03)**: paina *Asumisen alue* -kortin **✕**. Kortti ja sen osuus poistuvat
   yhdessä. Paina **Peru**, jolloin tallennettu versio palaa.
7. **Uudelleenajo**: paina *Aja uudelleen ratkaisuin*. Ryhmä on edelleen käyttäjän versio.
8. **Määräaikainen rakentamisrajoitus (P3-04)**: paina **Uusi muunnos**. Otsikko on *ALUE, JOTA
   KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS*, kirjaintunnus *mrr* ja teksti *Alueella on
   voimassa maankäyttö- ja rakennuslain 43 §:n mukainen rakentamisrajoitus.* Muunna ja avaa
   *Muokkaa*.
   - Kortissa *Määräaikainen rakentamisrajoitus (päämääräys)* on teksti ja *Osa-alue*.
     Tarkistus kertoo, että laji ja väliaikainen määräys puuttuvat.
   - Paina **+ Lisätieto**. *Väliaikainen määräys* on listassa ensimmäisenä. Lisää se ilman
     aikaväliä tai rastita *Anna aikaväli*.
   - Lisää laji *Rakentamismääräys*. Tarkistus: *✔ ei virheitä* (aikavälin puuttuminen on huomio).
   - Tallenna ja halutessasi *3 Vienti → Validoi Syken testiympäristössä*.
9. **Kielimallin ehdotus**: valitse *1 Syöte* -välilehdellä *Kielimalli: Claude*. Palaa
   *Muokkaa*-välilehdelle ja paina **Pyydä kielimallin ehdotus**.
   - Kustannusarvio näytetään ennen lähetystä; yksi kutsu maksaa noin 0,05–0,30 $.
   - Ehdotukset näkyvät kohdassa *Kielimallin ehdotukset*. Ota yksi käyttöön (**Ota käyttöön**),
     hylkää toinen (**Hylkää**) ja tallenna.
   - Versiosi ei muutu ilman sinua.
10. **Tallennus ja avaus**: vie muunnosprojekti (*3 Vienti*), paina *Uusi muunnos* ja avaa se
    (*Avaa aiempi muunnos*). Paina **Muunna**: ryhmä on käyttäjän versio. Avaa myös jokin
    0.3.6:lla tallennettu muokattu projekti: muutokset ovat nyt käyttäjän versio.
11. Kavenna telakkaa: kortit, lisäys ja painikkeet eivät saa leikkautua.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1 Lomake: ryhmän tiedot, kortit, lisätieto kortissa | | |
| 2–3 Asumisen alue ja osuus 30 % sen kortille (P3-02) | | |
| 4–5 Laji, tarkistus, ero ja tallennus ilman uudelleenajoa | | |
| 6 Poisto vie osuuden mukanaan (P3-03), Peru | | |
| 7 Uudelleenajo säilyttää version | | |
| 8 Määräaikainen rakentamisrajoitus ja väliaikainen määräys (P3-04) | | |
| 9 Kielimallin ehdotukset | | |
| 10 Tallennus, avaus ja vanha projekti | | |
| 11 Kapea telakka | | |

### Suunnitelman vaihe C (versio 0.4.1): muokkauksesta takaisin muunnokseen

Tehty 30.11.2026
([ADR-0023](adr/0023-muokkauksesta-hyvaksytyiksi-muunnoksiksi-ja-sanastoon.md)):

- **Ehdotus hyväksytyiksi muunnoksiksi**: käyttäjän versiot viedään linjauksista vastaavan
  hyväksyttäviksi (vientivalinta tai `kma learn`). Hyväksytty muunnos lisätään tietopohjaan
  työkalulla `tools/approve_conversions.py`, ja sen jälkeen sama otsikko muuntuu suoraan
  hyväksytyn mukaisesti.
- **Muunnosraportin luku *Muokkaukset ja oppiminen***: mittari (sellaisenaan / muokattu,
  rakenteen lähde, muutosten lajit), ehdotukset sanastoon toistuvista korjauksista ja
  ehdotettavat ryhmät. CSV-raporttiin tulivat sarakkeet `muokattu` ja `muutokset`.
- Muokkaa-välilehti kertoo, että tallennetun version voi ehdottaa hyväksytyksi muunnokseksi, ja
  kun avustajan ehdotus vastaa versiota (esim. hyväksynnän jälkeen).

Kokeile (versio 0.4.1), käynnistä ensin QGIS uudelleen. Kaavataso on *Yleiskaava*.

1. **Muokattu ryhmä**: tee vaiheen B kokeilun askeleet 1–5 (*TYÖPAIKKOJEN ALUE*, *TP*,
   *Asumisen alue* + osuus 30 % + sanallisen määräyksen laji) ja tallenna. Muokkaa-välilehden
   lihavoitu teksti kertoo, että version voi ehdottaa hyväksytyksi muunnokseksi.
2. **Vienti**: rastita *3 Vienti* -välilehdellä *Muunnosraportti (Markdown)* ja *Ehdotus
   hyväksytyiksi muunnoksiksi (YAML)* ja paina **Vie**. Tulos kertoo, että ehdotuksessa on
   1 ryhmä. Avaa `…_hyvaksyttavat.yaml` tekstieditorilla:
   - kommenteissa ovat lähdeteksti, rakenne selkokielellä ja muutoksesi;
   - itse merkinnässä on rakenne (esim. `asumisenAlue` ja osuus 30 %) ilman sanallista tekstiä.
3. **Raportti**: avaa `…_raportti.md`. Luvussa *Muokkaukset ja oppiminen* on *käyttäjän
   muokkaamia 1*, rakenteen lähde (*Katja-liite 4*; versiosta 0.5.0 *vakiomääräysluettelo (liite
   4)*) ja muutokset, esim. *kaavamääräys lisätty*.
4. **Sanastoehdotus**: paina *Uusi muunnos*, valitse *Liitetty teksti* ja liitä:

   ```
   PARANNETTAVA TYÖPAIKKOJEN ALUE
   Alue varataan työpaikoille.

   PARANNETTAVA PALVELUJEN ALUE
   Alue varataan palveluille.
   ```

   Muunna. Lisää kummankin ryhmän päämääräyksen kortille **+ Lisätieto** → *Kehitettävä*, anna
   tarvittaessa sanalliselle määräykselle laji ja tallenna. Vie raportti. Luvussa *Ehdotukset
   sanastoon* on ehdotus: otsikon alun sana *parannettava* → lisätieto *Kehitettävä*.
5. **Valinnainen: hyväksyntä kokeiluna** (muuttaa säilön tietopohjaa, palautetaan lopuksi).
   Aja säilössä PowerShellissä:
   - `.\.venv\Scripts\python tools\approve_conversions.py <polku>\…_hyvaksyttavat.yaml --hyvaksyja kokeilu`
   - `.\.venv\Scripts\python tools\build_knowledge.py`

   Käynnistä QGIS uudelleen ja muunna askeleen 1 määräys uutena muunnoksena. Ryhmässä on heti
   *Asumisen alue* ja osuus 30 %, perusteluna *Tampereen hyväksymä muunnos (kokeilu …)*, ja
   varmuus on korkea. Palauta lopuksi tietopohja: `git checkout -- knowledge` ja käynnistä QGIS
   uudelleen.
6. Kavenna telakkaa: vientivalinnan teksti rivittyy, eikä mikään leikkaudu.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1 Muokattu ryhmä ja Muokkaa-välilehden vihje | | |
| 2 Ehdotus hyväksytyiksi muunnoksiksi (vienti ja tiedosto) | | |
| 3 Raportin mittari | | |
| 4 Sanastoehdotus | | |
| 5 Hyväksyntä ja uusi muunnos (valinnainen) | | |
| 6 Kapea telakka | | |

### ADR-0024 (versio 0.5.0): vaatimukset Ryhdistä, koodistoista ja kaavatietomallista

Tehty 30.11.2026
([ADR-0024](adr/0024-vaatimusten-lahteet-ryhti-koodisto-ja-kaavatietomalli.md)):

- Säännöt perustuvat vain Ryhtiin, kansallisiin koodistoihin ja kansalliseen kaavatietomalliin.
  Oppaaseen perustuneet säännöt R-05, R-13, R-15 ja R-18 poistettiin, ja R-08 ja R-09 rajattiin
  Ryhdin sääntöihin.
- **Ryhdin ja koodiston ristiriita** (⇄) on oma tuloslajinsa: Ryhti hyväksyy muodon, jonka
  koodisto rajaa pois. Se ei ole virhe eikä estä vientiä. Tunnetut ristiriidat RK-01–RK-05 ovat
  tietopohjassa.
- Syken validointi verrataan paikalliseen tarkistukseen: sama tulos, tunnettu ristiriita tai
  tuntematon ero.
- Ryhmän otsikon ratkaisee linjaus L-15 kaikille ryhmille: oletuksena lähteen otsikko säilyy myös
  ilman sanallista määräystä.

Kokeile (versio 0.5.0), käynnistä ensin QGIS uudelleen. Kaavataso on *Yleiskaava*, tila
*Voimassa oleva määräys (VOOKA)* ja syöte *Yksi määräys*. Syken validointiin tarvitaan avain
(käyttöohje luku 2).

1. **Ristiriita 2 Ehdotus -välilehdellä**: paina *Uusi muunnos*. Otsikko *KEHITTÄMISVYÖHYKE*,
   ei kirjaintunnusta eikä tekstiä. Muunna. Ehdotuksessa on kohta **⇄ Ryhdin ja koodiston
   ristiriidat (1)** ennen sääntötarkistusta: *Kehittämisvyöhyke ilman sanallista määräystä
   (RK-04)*, selitys, *Ryhti hyväksyy (Syken testiympäristö 30.11.2026)*, koodiston kuvaus ja
   URI sekä mitä avustaja teki. Yksikkö on ✔, ja tilarivillä lukee *Ryhdin ja koodiston
   ristiriitoja 1 (eivät estä vientiä)*. Ryhti-JSON-välilehti kertoo saman.
2. **Syke: tunnettu ristiriita**: *3 Vienti → Validoi Syken testiympäristössä*. Ryhmä näkyy
   muodossa *✔ … Ryhti hyväksyi ryhmän*, ja kohdassa *Syke ja paikallinen tarkistus* lukee
   *Tunnettu ristiriita RK-04: Syke hyväksyy, kuten luettelossa …*.
3. **Syke: sama tulos**: paina *Uusi muunnos*. Otsikko *ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN
   RAKENTAMISRAJOITUS*, kirjaintunnus *mrr* ja teksti *Alueella on voimassa maankäyttö- ja
   rakennuslain 43 §:n mukainen rakentamisrajoitus.* Muunna ja validoi Syken testiympäristössä
   ennen korjausta. Syke hylkää ryhmän (HTTP 422), ja vertailu sanoo *Sama tulos* säännöille
   R-03 ja R-14.
4. **Ristiriita Muokkaa-välilehdellä**: avaa *Muokkaa*. Paina rajoituksen kortissa **+
   Lisätieto**, valitse *Väliaikainen määräys* **ilman** rastia *Anna aikaväli* ja paina
   *Lisää*. Lisää kortille laji *Rakentamismääräys*. Tarkistus: *✔ ei virheitä · ⇄ Ryhdin ja
   koodiston ristiriitoja 1 (eivät estä vientiä)*, ja kortissa on rivi *⇄ Ryhdin ja koodiston
   ristiriita (RK-02): …*. Tallenna muutokset. *2 Ehdotus* näyttää RK-02:n.
5. **Syke: ristiriita hyväksytään**: validoi uudelleen. Ryhmä on ✔, ja vertailu sanoo
   *Tunnettu ristiriita RK-02*.
6. **Korjaus koodiston mukaiseksi**: lisää väliaikainen määräys uudelleen, nyt rastilla *Anna
   aikaväli* (esim. 1.1.2027–31.12.2028), ja tallenna. Ristiriita poistuu.
7. **Raportti**: vie *Muunnosraportti (Markdown)*. Luvussa *Ryhdin ja koodiston ristiriidat* on
   kerrottu ristiriidat (tai *Ei ristiriitoja tässä muunnoksessa*), ja yksikön kohdalla on oma
   rivi ristiriidalle erillään sääntötarkistuksesta.
8. **Otsikko ilman tekstiä (L-15)**: paina *Uusi muunnos*. Otsikko *HAUTAUSMAA*, ei tekstiä.
   Muunna. Ryhmän otsikko on *Hautausmaa* (lähteen otsikko; ennen versiota 0.5.0
   *Hautausmaa-alue*), ja perusteluissa lukee *Koodiyhdistelmä vastaa vakiomääräysluettelon
   (liite 4) otsikkoa "Hautausmaa-alue" …; lähteen otsikko säilyy*. Tarkista, ettei mikään teksti
   väitä Katja-asetuksen edellyttävän jotain.
9. Kavenna telakkaa: ristiriitarivit rivittyvät, eikä mikään leikkaudu.

| Askel | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| 1 Ristiriita 2 Ehdotus -välilehdellä (RK-04) | | |
| 2 Syke: tunnettu ristiriita | | |
| 3 Syke: sama tulos (R-03, R-14) | | |
| 4 Ristiriita Muokkaa-välilehdellä (RK-02) | | |
| 5 Syke: ristiriita hyväksytään | | |
| 6 Korjaus koodiston mukaiseksi | | |
| 7 Raportin luku | | |
| 8 Otsikko ilman tekstiä (L-15) | | |
| 9 Kapea telakka | | |

Kerro myös, onko ristiriitailmoitus selkeä ja tiedätkö sen perusteella, mitä pitää tehdä.

## T-01 Kokeilu

### A. Asennus ja käynnistys

| Kohta | Toimiko? (kyllä / ei / osittain) | Huomiot |
|---|---|---|
| Lisäosa latautui ja telakka avautui | | |
| *Tietoja*-ikkuna: tietopohja ja "claude ✓" | | |
| Avainten tallennus (*API-avaimet…*), pääsalasana | | |

### B. Uuden määräyksen muunnos (laadinta)

Ehdotus kokeiltavaksi (tai oma teksti):

> Otsikko: *Pientalovaltainen asuntoalue*
> Teksti: *Alueelle saa rakentaa enintään 6 000 k-m² pientaloja.* (tyhjä rivi)
> *Pihoille suositellaan hulevesien viivyttämistä.*

| Kohta | Toimiko? | Huomiot |
|---|---|---|
| Rakenne-ehdotus (koodit, pääkäyttötarkoitus, Katja-otsikko, kirjaintunnus) järkevä | | |
| Numeroarvo suureena (sallittu kerrosala 6000 k-m²) | | |
| K13: kappale kaavasuositukseksi *Tallenna ratkaisu* + *Aja uudelleen* | | |
| Sanallisen määräyksen lajit osuvat | | |
| Perustelut ja lainaukset ymmärrettäviä | | |
| Kielimallin kustannusarvio näkyi ennen lähetystä ja vastasi toteumaa | | |

### C. Voimassa olevan määräyksen muunnos (VOOKA)

| Kohta | Toimiko? | Huomiot |
|---|---|---|
| Yksi merkintä tai liitetty selite muuntui | | |
| Teksti siirtyi muuttumattomana | | |
| Tulkintakysymys (esim. K1 c-1-merkinnälle) ratkesi, laajuus *samankaltaiset* toimi | | |

### D. Vienti

| Kohta | Toimiko? | Huomiot |
|---|---|---|
| Muunnosprojekti, raportti, Ryhti-JSON (Arho-YAML valinnainen) | | |
| Syken testiympäristön validointi | | |
| Aiemman muunnoksen avaus ja uudelleenajo | | |

### E. Yleisarvio

- Mikä toimi hyvin:
- Mikä oli hankalaa tai epäselvää (näkymät, termit, kysymykset):
- Mitä puuttuu, jotta käyttäisit työkalua oikeassa työssä:
- Kumpi on tärkeämpi nyt: uusien vai voimassa olevien määräysten muunnos? Miksi?
- Tarvitaanko seuraavaksi (järjestä 1 = tärkein): koko koosteen eräkäsittely, rakenteen
  muokkaus koodivalitsimilla, jäsennystaulukko, muotoiluehdotukset uusiin teksteihin,
  kytkentä vektoriaineistoon (vaihe 4), muu:

## T-02 Uusien määräysten muunnostarpeet

Kuvaa 3–5 tyypillistä tilannetta. Esimerkkitekstit korvaavat tai täydentävät synteettisen
testiaineiston (`tests/golden/laadinta_odotetut.yaml`), jolla laadintatilaa nyt arvioidaan.

| # | Tilanne (kuka kirjoittaa, missä vaiheessa) | Kaavataso | Esimerkkiteksti tai kuvaus | Mitä tuloksella tehdään (Ryhti, Arho, raportti, muu) | Saako tekstin julkaista säilössä? |
|---|---|---|---|---|---|
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |
| 5 | | | | | |
