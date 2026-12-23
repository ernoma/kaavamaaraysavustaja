# Kaavamääräysavustaja – käyttöohje (kokeiluversio 0.5.0, vaihe 3a; päivitetty 0.24.0)

Ohje on kaavasuunnittelijalle, joka on avustajan ensisijainen käyttäjä
([ADR-0027](adr/0027-ensisijainen-loppukayttaja-kaavasuunnittelija.md)). Asennuksessa ja
API-avaimissa (luvut 1 ja 2) tukena on paikkatietoasiantuntija, joka myös kokeilee
avustajaa kehitysvaiheessa. Lisäosa muuntaa sanallisen kaavamääräyksen
kaavamääräysryhmäksi, jonka Ryhti hyväksyy ja joka noudattaa kansallisia koodistoja, QGISissa
ilman Arhoa. Kokeiluversiossa muunnetaan yksi
määräys kerrallaan (tai lyhyt liitetty teksti). Palaute kirjataan tiedostoon
[`palaute_vaihe3.md`](palaute_vaihe3.md) (tehtävät T-01 ja T-02,
[`kayttajan_tehtavat.md`](kayttajan_tehtavat.md)). Versio 0.3.1 korjasi ensimmäisen
palautekierroksen havainnot P1-01–P1-09, versio 0.3.2 toisen kierroksen havainnot P2-01–P2-03
ja versiot 0.3.3–0.3.5 havainnon P3-01 (kaavamääräyslajin, lisätietojen ja niiden arvojen
sekä useamman kaavamääräyksen valinta koodistosta). Versio 0.3.6 tekee ryhmän muokkauksen
suunnitelman vaiheen A ([`suunnitelma_kaavamaaraysryhman_muokkaus.md`](suunnitelma_kaavamaaraysryhman_muokkaus.md)):
arvovälit Arho-kirjastoon, yksiköt Arhon kirjoitusasulla (`k-m2`, `m3`) ja väliaikaisen
määräyksen aikaväli valinnaiseksi. Versio 0.4.0 tekee vaiheen B: kaavamääräysryhmää muokataan
Muokkaa-välilehdellä Arhon kaavamääräysryhmälomakkeen tapaan, muutokset tallentuvat käyttäjän
versiona ja näkyvät heti, ja kielimalli käsittelee myös muokatun ryhmän (vastaus ehdotuksina).
Versio 0.4.1 tekee vaiheen C: muokatut ryhmät voi ehdottaa hyväksytyiksi muunnoksiksi, jolloin
sama otsikko muuntuu jatkossa suoraan oikein, ja muunnosraportti kertoo, kuinka moni ryhmä
muokattiin ja mitä sanastossa kannattaisi parantaa (luku 8, *Muokkauksesta oppiminen*).
Versio 0.5.0 (ADR-0024): vaatimukset tulevat vain Ryhdistä, kansallisista koodistoista ja
kansallisesta kaavatietomallista. Katja-asetuksen liite 4 (vakiomääräysluettelo) on ehdotusten
lähde, ei vaatimus. Kun Ryhti hyväksyy muodon, jonka koodisto rajaa pois, telakka näyttää
**Ryhdin ja koodiston ristiriidan** (luku 6).

Avustaja on ennen kaikkea **yleiskaavoja** varten: strategiset yleiskaavat, vaiheyleiskaavat ja
osayleiskaavat. Kaavataso on oletuksena *Yleiskaava*, ja kokeilut keskittyvät nyt
yleiskaavoihin. Asemakaava ja maakuntakaava ovat valittavissa, mutta niitä ei nyt erikseen
kokeilla.

Ehdotus on aina ehdotus: avustaja perustelee jokaisen valinnan ja kysyy monitulkintaiset kohdat,
ja sinä päätät. Mitään ei toimiteta Ryhtiin.

## 1 Asennus

Edellytykset: QGIS 3.40–3.44 (testattu 3.44.7, OSGeo4W). Arhoa ei tarvita.

Kohdat 1 ja 3 (lisäosan liitos tai zip-paketti ja kielimallin SDK) tekee paikkatietoasiantuntija.
Kaavasuunnittelija tarvitsee kohdat 2 ja 4.

1. **Linkitä lisäosa** QGIS-profiiliin (kerran; tällä työasemalla linkki on jo olemassa).
   PowerShell säilön juuresta:

   ```powershell
   New-Item -ItemType Junction -Path "$env:APPDATA\QGIS\QGIS3\profiles\default\python\plugins\kaavamaaraysavustaja" -Target (Resolve-Path .\kaavamaaraysavustaja)
   ```

   Linkki osoittaa suoraan säilön työhakemistoon, joten QGIS käyttää aina sitä koodia, joka
   kansiossa on: muutokset näkyvät QGISissa ilman erillistä asennusta tai `git pull`ia
   (`git pull` tarvitaan vain, jos koodia on muutettu toisessa kloonissa tai koneella).
   Jos QGIS oli auki muutosten aikana, käynnistä se uudelleen (tai käytä Plugin Reloader
   -lisäosaa), jotta uusi koodi latautuu.
   **Toiselle koneelle** (ilman säilöä) lisäosa asennetaan zip-paketista, jossa tietopohja on
   mukana. Pelkkä `kaavamaaraysavustaja`-kansion kopio ei riitä, koska tietopohja
   (`knowledge/`) on säilön juuressa. Tee paketti säilön juuresta:

   ```powershell
   .\.venv\Scripts\python tools\package_plugin.py
   ```

   Paketti syntyy kansioon `work\` (esim. `kaavamaaraysavustaja-0.7.0.zip`). Asenna se toisella
   koneella: *Lisäosat → Hallitse ja asenna lisäosia → Asenna ZIP-tiedostosta*. Poista ensin
   aiempi kopio profiilin `python\plugins\kaavamaaraysavustaja`-kansiosta. Kokeiluihin tarvittava
   testiaineisto on säilön `tests\data`-kansiossa; kopioi se erikseen.
2. **Ota käyttöön**: *Lisäosat → Hallitse ja asenna lisäosia → Asennetut* → rasti
   *Kaavamääräysavustaja* (kokeelliset lisäosat on sallittava *Asetukset*-välilehdellä).
3. **Kielimallin SDK** (valinnainen; ilman sitä muunnos on sääntöpohjainen). Asennettu tälle
   työasemalle 22.11.2026. Muualla OSGeo4W Shellissä:

   ```bat
   python -m pip install --only-binary=:all: --target "%APPDATA%\QGIS\QGIS3\profiles\default\python\kma_deps" "anthropic>=2.12" "mistralai>=1.0"
   ```

   Lisäosa lisää `kma_deps`-kansion Pythonin hakupolun loppuun. Tarkista *Lisäosat →
   Kaavamääräysavustaja → Tietoja*: rivillä "Kielimallien SDK:t" pitäisi lukea "claude ✓".
4. Avaa paneeli **Tekstimuunnos** (ennen 0.15.5 *Kaavamääräysavustaja*; tässä ohjeessa myös
   *telakka*): *Lisäosat → Kaavamääräysavustaja → Tekstimuunnos* tai lisäosan oman
   työkalupalkin *Tekstimuunnos*-painike. Työkalupalkissa ovat valikon seitsemän toimintoa:
   *Tekstimuunnos* (määräystekstin muunnos ja kaavakohdepohjat), paneelit *Teemaprojekti* ja *Kaavan kokoaminen*,
   *Resetoi lomake*, *Asetukset…* (luku 7), *API-avaimet…* ja *Tietoja*. *Resetoi lomake* palauttaa telakan
   alkutilaan: syöte, ratkaisut, muokkaukset ja tulos tyhjennetään, ja syötteen tyyppi,
   linjausvalinnat palaavat *Asetukset…*-ikkunan oletuksiin, vientivalinnat oletuksiin ja kielimalli valintaan *Ei kielimallia*. Määräyksen lähde,
   kaavataso, budjettiraja ja vientikansio pysyvät viimeksi käytetyissä, kuten telakkaa avattaessa. Jos telakassa on
   tekstiä tai muunnos, avustaja kysyy ensin; vie muunnos ensin, jos haluat säilyttää sen.
   Erona *1 Syöte* -välilehden *Uusi*-painikkeeseen se tyhjentää syötteen ja tuloksen mutta jättää valinnat
   ennalleen. Palkin saa piiloon ja takaisin valikosta
   *Lisäosat → Kaavamääräysavustaja → Näytä työkalupalkki* (tai *Näytä → Työkalupalkit*), ja
   QGIS muistaa valinnan. Palkin voi vetää muiden työkalupalkkien joukkoon. Telakan yläreunassa näkyy määräyksen lähde ja se, minkä ajankohdan koodistoja ja
   sääntöjä avustaja käyttää (esim. *Koodistot ja säännöt: marraskuu 2026*). Kun viet hiiren
   rivin päälle, näet tarkemmat tunnisteet: tietopohja (esim. TP-2026.11-6) on avustajan
   käyttämä kokonaisuus: kansalliset koodistot, Ryhdin säännöt ja tunnetut Ryhdin ja koodiston
   ristiriidat, tarkistussäännöt, vakiomääräysluettelo (liite 4) ehdotusten lähteenä, linjaukset ja
   kielimallin ohjeet. Sen tunnus kirjataan muunnokseen, jotta tuloksen voi toistaa.

## 2 API-avaimet

Avaimia tarvitaan vain kielimalliin (Claude tai Mistral) ja Syken validointiin.

- *Lisäosat → Kaavamääräysavustaja → API-avaimet…* (tai työkalupalkin lukkopainike tai ikkunan
  *Asetukset…* välilehti *Kielimalli*). Kirjoita avain
  ja paina *Tallenna*. QGIS kysyy pääsalasanan kerran istunnossa.
- Avain tallentuu QGISin salattuun tunnistetietovarastoon. Sitä ei kirjoiteta projektiin,
  muunnokseen, raporttiin eikä lokiin, eikä dialogi näytä sitä.
- Jos varastossa ei ole avainta, käytetään ympäristömuuttujaa (`ANTHROPIC_API_KEY`,
  `MISTRAL_API_KEY`, `RYHTI_API_KEY`); dialogi kertoo, kumpaa käytetään.
- **Syken ympäristö ja avaimet** (versiosta 0.15.4): Sykellä on kaksi ympäristöä, joilla kummallakin
  on oma kehittäjäportaali ja omat avaimet: **testiympäristö**
  ([api-test-developer.ymparisto.fi](https://api-test-developer.ymparisto.fi/)) ja
  **tuotantoympäristö** ([api-developer.ymparisto.fi](https://api-developer.ymparisto.fi/)). Toisen
  ympäristön avain ei käy. Ikkunassa on kummallekin oma rivi, ja kohdassa **Syken validoinnissa
  käytetään** valitset, kumpaa kaikki Syke-tarkistukset (*Tarkista Sykellä*, *Validoi myös Sykellä*,
  pohjien ja määräysryhmien Syke-validointi) käyttävät. Oletus on testiympäristö; valinta säilyy
  QGISin asetuksissa. Tila *käytössä* näyttää valitun ympäristön rivin, ja Syken tulos kertoo
  ympäristön. Validointi ei tallenna kaavaa Ryhtiin kummassakaan ympäristössä.
- **Testaa** (versiosta 0.15.3) rivin lopussa kysyy sen rivin ympäristöltä, hyväksyykö se avaimen
  (kaavaa ei lähetetä), ja kertoo, mistä avain luettiin. Avaimen on oltava kehittäjäportaalin
  voimassa olevan tilauksen avain (*Primary key* tai *Secondary key*, tavallisesti 32 merkkiä 0–9 ja
  a–f). Välilyönnit ja näkymättömät merkit (esim. verkkosivulta kopioitaessa) poistetaan
  tallennettaessa. Jos Syke vastaa HTTP 401, virheilmoitus kertoo, puuttuiko avain vai eikö Syke
  hyväksynyt sitä, ja kumpaa ympäristöä käytettiin. Kehityksessä tuotantoympäristön avain luetaan
  ympäristömuuttujasta `RYHTI_PROD_API_KEY` (komentorivillä `--ymparisto prod`).

## 3 Uuden määräyksen muunnos (laadinta)

1. *1 Syöte*: **Määräyksen lähde** *Uusi kaava*, **Kaavataso** *Yleiskaava*, **Syöte** *Yksi
   määräys: otsikko ja teksti erikseen*, **Määräystyyppi** *Kaavamääräys* (kootaan
   kaavamääräysryhmäksi, joka liitetään kaavakohteisiin) tai *Yleismääräys* (koko kaava-alue).
   Valinnan alla oleva *Vaikutus*-rivi kertoo, mitä määräyksen lähde muuttaa (luettelo alla).
2. Kirjoita **Otsikko** (esim. "Kerrostalovaltainen asuntoalue"), halutessasi
   **Kirjaintunnus**, ja **Määräysteksti**. Tyhjä rivi erottaa kappaleet. Tekstin voi myös avata
   tiedostosta (*Avaa tekstitiedosto…*): .txt tai .md, merkistö UTF-8. Word- ja PDF-tiedostoista
   teksti kopioidaan. Koosteen muoto on painikkeen vihjeessä. Jos otsikko ja tunnus ovat valmiiksi tekstissä, voit
   käyttää myös syötettä *Liitetty teksti* (luku 4).
3. **Kielimalli** on valinnainen, eikä sitä tarvita kokeiluun. Se valitaan ikkunan *Asetukset…* välilehdellä
   *Kielimalli* (luku 5). Kun malli on valittu, *Muunna*-painikkeen yllä lukee esim. *Kielimalli: Claude,
   budjettiraja 2,00 $*.
4. Paina **Muunna**. Muunnos ajetaan taustalla (QGIS pysyy käytettävänä), ja tulos avautuu
   *2 Ehdotus* -välilehdelle.

Mitä avustaja tekee laadintatilassa:

- ehdottaa vakiomääräysluettelon (liite 4) mukaisen rakenteen, otsikon ja kirjaintunnuksen, jos
  ne vastaavat tekstiä (muuten lähimmän koodin ja kysymyksen *Koodistosta puuttuu sopiva koodi*).
  Luettelo on ehdotusten lähde; vaatimukset tulevat Ryhdistä ja koodistoista.
- antaa **yhden numeroarvon suureena** (esim. "6 000 k-m²" → sallittu kerrosala 6000 k-m²,
  "e=0,6" → tehokkuusluku). Teksti säilyy ennallaan. Useita arvoja ei muuteta suureiksi
  (Ryhti: ryhmässä voi olla vain yksi suure).
- kysyy **Määräys vai suositus?**, kun kappaleessa on "suositellaan" tai vastaava ilmaus.
  Valinta *Kaavasuositus* siirtää kappaleen kaavasuositukseksi.
- **ei muuta tekstiä**. Muotoiluehdotukset eivät kuulu tähän versioon.

## 4 Voimassa olevan määräyksen muunnos (VOOKA)

1. **Määräyksen lähde** *Voimassa oleva kaava* (voimassa olevan kaavan muunnos, VOOKA). Teksti
   siirtyy merkki merkiltä; avustaja ei ehdota suureita eikä kaavasuosituksia, ja vanhentuneet
   lakiviittaukset jäävät ennalleen kysymättä.
2. Joko **Yksi määräys** (otsikko, tunnus ja teksti omiin kenttiinsä) tai **Liitetty teksti:
   otsikko ja kirjaintunnus tekstissä (yksi tai useampi merkintä)**. Liitetty teksti sopii myös
   yhdelle merkinnälle: otsikko ja tunnus luetaan tekstistä, joten niille ei ole omia kenttiä.
   Kummallakin syötteellä on oma tekstinsä: kun vaihdat syötettä, toisen syötteen teksti
   säilyy tallessa ja palaa, kun vaihdat takaisin. Telakan katkoviivalaatikko on malli, ei
   syötettä. Muoto: merkinnän otsikko omalla rivillään ISOIN KIRJAIMIN, kirjaintunnus otsikon
   alussa ja määräysteksti seuraavilla riveillä. Yksi merkintä:

   ```text
   c-1 TÄYDENTYVÄ KESKUSTA
   Aluetta kehitetään täydennettävänä keskustatoimintojen alueena.
   ```

   Useita merkintöjä ja kartta:

   ```text
   @kartta Kartta 1 - Yhdyskuntarakenne
   KESKUSTATOIMINTOJEN ALUE
   Alue varataan julkisille ja yksityisille palveluille.
   c-1 TÄYDENTYVÄ KESKUSTA
   Aluetta kehitetään täydennettävänä keskustatoimintojen alueena.
   ```

   Yleismääräykset kirjoitetaan otsikon YLEISMÄÄRÄYKSET alle. `@`-alkuiset ohjerivit
   (esim. `@kartta`, `@osio`) toimivat kuten komentorivillä. Jos jokin rivi jää tunnistamatta
   (esim. otsikko ei ole isoin kirjaimin tai teksti on ennen ensimmäistä otsikkoa), telakka
   kertoo ohitetut rivit.
3. **Kartta**: jos tekstissä on useita karttoja (rivit `@kartta Kartta 1 - Nimi` tai otsikot
   `KARTTA 1 - NIMI`), telakka näyttää karttavalinnan. Valitse muunnettava kartta tai *Kaikki
   kartat*. Kartan nimi kirjataan muunnosraporttiin ja Arho-kirjaston kuvaukseen, ja merkinnät
   ryhmitellään kirjastossa kartan mukaan. Kun tekstissä on yksi kartta, sen nimi kirjataan
   ilman valintaa. Yksi määräys ei kuulu karttaan, joten sille valintaa ei näytetä.
4. **Muunna**. VOOKA-tilassa sanallinen teksti siirtyy merkki merkiltä lähteen mukaisena
   (tarkistussääntö R-19 varmistaa sen), ja linjaukset (esim. *Kirjaintunnukset*) ratkaisevat
   osan kysymyksistä (luku 7).

**HTML-merkinnät.** Jos otsikossa tai tekstissä on HTML-merkintöjä (`<p>`, `<b>`, `&nbsp;`), ne
poistetaan, koska Ryhti-JSONissa on vain tekstiä. Sanat eivät muutu. `<p>`, `<div>`, `<li>` ja kaksi
peräkkäistä `<br>`-merkintää ovat kappalerajoja, ja esim. `m<sup>2</sup>` muuttuu muotoon m². Vain
tunnetut HTML-elementit poistetaan, joten "< 50 m" säilyy. Alkuperäinen teksti jää projektiin, ja
ryhmän näkymä näyttää sen muotoiltuna (kappaleet, lihavointi, luettelot). Sama koskee kaavan
tasoilta luettuja tekstejä ja yleismääräyksiä. Jos olit muokannut HTML-tekstistä ryhmää ennen
versiota 0.17.0, paneeli ilmoittaa lähdetekstin muuttuneen: ota versiosi käyttöön
Muokkaa-välilehden painikkeella *Käytä silti*.

## 5 Kielimalli, kustannusarvio ja budjetti

- Kielimalli koskee vain Tekstimuunnosta. Avaa **Asetukset…** (*Lisäosat → Kaavamääräysavustaja → Asetukset…*,
  työkalupalkki tai *1 Syöte* -välilehden painike) ja sen välilehti **Kielimalli** (versiosta 0.21.0). Valitse malli,
  esim. *Claude*, ja **Budjettiraja ajoa kohden** (oletus 2 $). Claude tarkentaa epävarmat kohdat: sanallisen
  määräyksen lajit, lähimmän koodin ja kysymykset.
- Mallin valintaa ei muisteta: QGISin käynnistyksen ja *Resetoi lomake* -toiminnon jälkeen on aina *Ei
  kielimallia*, joten maksullinen malli valitaan joka kerta erikseen. Budjettiraja säilyy. Mallin vaihto ei aja
  avointa muunnosta uudelleen.
- Sääntöpohjainen muunnos tehdään aina ensin. Kielimallille lähetetään vain yksiköt, joita se
  ei ratkaissut varmasti. Myös muokkaamasi ryhmä (käyttäjän versio) lähetetään, jos siinä on
  virheitä, varoituksia tai avoimia kysymyksiä; vastaus näytetään silloin ehdotuksina
  Muokkaa-välilehdellä, eikä se muuta versiotasi (luku 7). Yksittäisen ryhmän voi lähettää
  painikkeella *Pyydä kielimallin ehdotus*.
- **Ennen jokaista kielimallikutsua** avautuu kustannusarvio: kutsujen määrä, arvio dollareina
  ja budjettiraja. *Näytä lähetettävä sisältö* näyttää kaiken, mitä lähetetään (järjestelmäohje,
  tietopohjan konteksti, määräysteksti). PDF:iä, kuvia tai avaimia ei lähetetä. Valinnan
  *Näytä lähetettävä sisältö ennen lähetystä* voi asettaa pysyväksi.
- *Lähetä kielimallille* aloittaa ajon; *Peruuta* jättää tuloksen sääntöpohjaiseksi.
- Kun budjettiraja tulee vastaan, loput yksiköt jäävät sääntöpohjaisiksi. *Keskeytä* lopettaa
  ajon: käsittelyssä oleva kutsu valmistuu, loput jäävät sääntöpohjaisiksi.
- Yksi kutsu maksaa noin 0,05–0,08 $ (ensimmäinen noin 0,30 $, koska kontekstin välimuisti
  kirjoitetaan) ja kestää 15–30 s.
- Ilman SDK:ta tai avainta telakka ilmoittaa syyn ja tekee sääntöpohjaisen muunnoksen.

## 6 Ehdotuksen tarkastelu

*2 Ehdotus*:

- **Kaavamääräysryhmät**-lista: yksiköt tilakuvakkeineen: ✔ valmis, ? avoin tulkintakysymys, ⚠ sääntövaroitus,
  ✖ sääntövirhe, – ei kaavamääräys. *Suodata* rajaa listan.
  Kun valitset ryhmän, *Ehdotus*-välilehti avautuu (versiosta 0.21.1). Tallentamattomat muutokset säilyvät
  ryhmittäin, ja välilehden otsikossa on silloin tähti: *Muokkaa \**. Ne säilyvät myös, kun muunnos ajetaan
  uudelleen (versiosta 0.23.1), mutta tulevat mukaan vasta painikkeella *Tallenna muutokset*.
- **Lisää tilaa kysymykselle** (versiosta 0.23.1): *Kaavamääräysryhmät* ja *Valittu kaavamääräysryhmä* ovat
  laatikoita, jotka suljet ja avaat napsauttamalla otsikkoa. Vapautuva tila siirtyy kysymykselle ja
  kaavamääräyslajin haun tuloksille. Avustaja ei sulje laatikoita itse.
- **Siirry Muokkaa-välilehdelle →** on *Ehdotus*-välilehden alareunassa.
- **Ehdotus**-välilehti valitusta yksiköstä. **Tulkintakysymykset** (luku 7) ovat vain tällä välilehdellä, ryhmän
  tietojen alla (versiosta 0.21.0, kaikissa paneeleissa). Osien korkeutta voi säätää vetämällä niiden välistä.
  - kaavan näkymässä tulkintakysymysten alla rivi **Kirjaintunnus** (tunnus vain luettavana, ehdotus
    perusteineen ja **Muokkaa →**), korostettuna, kun Ryhdin vaatima tunnus puuttuu (luku 7,
    *Kirjaintunnukset kaavan näkymässä*)
  - otsikko, kirjaintunnus, geometria, **varmuus** ja sen peruste
  - **Rakenne** kaavoittajan kielellä (esim. "Asuinpientaloalue (Pääkäyttötarkoitus)",
    "Sallittu kerrosala: 6000 k-m²", sanallinen määräys lajeineen, kaavasuositukset)
  - **Sääntötarkistus**, virheet ensin: tarkistussäännön nimi ja viesti (tunnus, esim. R-08, on vihjeessä).
    Virheen linkki **Korjaa →** avaa kohdan, jossa virhe korjataan (versiosta 0.22.0): kysymyskortin tai
    *Muokkaa*-välilehden oikean kentän. Sama linkki on kaavan *Tulokset*-välilehden virheissä: se avaa ensin
    ryhmän (versiosta 0.22.1)
  - **⇄ Ryhdin ja koodiston ristiriidat**, jos niitä on (alla)
  - **Perustelut**: menetelmä (esim. vakiomääräysluettelo (liite 4, ehdotusten lähde),
    sanasto, linjaus), varmuus, lähde ja lainaus lähdetekstistä
  - lähdeteksti
  - **Tekninen näkymä**: koodit ja URIt
- **Muokkaa**-välilehdellä muokkaat valitun yksikön kaavamääräysryhmää Arhon lomakkeen tapaan:
  ryhmän tiedot, kaavamääräykset, lisätiedot arvoineen ja sanallisen määräyksen lajit (luku 7,
  *Kaavamääräysryhmän muokkaus*). Tallennettu muutos näkyy heti.
- **Onko tulos Ryhti-kelpoinen?** Vain sääntö*virhe* estää Ryhdin hyväksynnän. *Varoitus*
  kannattaa tarkistaa, ja *huomio* on tiedoksi: sitä ei tarvitse eikä yleensä voi korjata
  telakassa (esim. huomio siitä, että geometria puuttuu). *Ryhdin ja koodiston ristiriita* ei
  ole virhe eikä estä vientiä (alla). Kun virheitä ei ole, välilehti *Tekniset tiedot* sanoo
  *Avustajan tarkistussäännöt: ei virheitä*. Ryhdin oman tarkistuksen saat kohdassa *3 Vienti →
  Validoi Sykellä* (luku 8).
- Säännöt perustuvat Ryhdin validointisääntöihin, kansallisiin koodistoihin ja kansalliseen
  kaavatietomalliin (ADR-0024). Katja-asetus, liite 4, opas ja muistio eivät ole sääntöjen
  perusteita, eikä niiden keskinäisiä ristiriitoja näytetä.
- Tekstien tunnisteet näytetään selitettyinä: linjaus nimellään (esim. *linjaus
  Kirjaintunnukset (L-06)*), tulkintakysymys tyypillään (esim. *Kirjaintunnus (tulkintakysymys
  K14)*) ja sääntö sanalla *tarkistussääntö*.
- Kielimallin hylkäämät vaihtoehdot näkyvät perusteluissa ("Hylätty vaihtoehto: …").

### Ryhdin ja koodiston ristiriitailmoitus (⇄)

Ryhdin validointipalvelu hyväksyy joitakin muotoja, jotka kansallinen koodisto rajaa pois. Esim.
koodin kuvauksen mukaan kehittämisvyöhykkeeseen liitetään sanallinen määräys, mutta Ryhti hyväksyy
kehittämisvyöhykkeen ilman sitä. Avustaja noudattaa Ryhtiä (ADR-0024) ja kertoo ristiriidasta
selvästi:

- *2 Ehdotus*: kohta **⇄ Ryhdin ja koodiston ristiriidat** ennen sääntötarkistusta. Jokaisesta
  ristiriidasta näkyvät tunnus (RK-01 …), mitä ryhmässä on, selkokielinen selitys, mitä Ryhti
  hyväksyy (Syken testipäivät), mitä koodisto sanoo (koodin URI) ja mitä avustaja tekee.
- *Muokkaa*: kortin tai ryhmän rivi *⇄ Ryhdin ja koodiston ristiriita (RK-nn)* ja tarkistuksen
  yhteenveto. Välilehti *Tekniset tiedot* ja tilarivi kertovat ristiriitojen määrän.
- Muunnosraportissa on luku *Ryhdin ja koodiston ristiriidat*, ja CSV:ssä sarake `ristiriidat`.

Mitä ristiriita tarkoittaa:

- Se **ei ole virhe, varoitus eikä huomio**, eikä se estä vientiä tai hyväksyntää sellaisenaan.
  Ryhti-JSON on Ryhdin mukainen. Varmuus on enintään *keskitaso*, jotta ryhmä tarkistetaan.
- Tunnetut ristiriidat ovat tietopohjassa (`knowledge/ryhti/ristiriidat.yaml`): RK-01 koodi
  kaavalajin määrityshierarkian ulkopuolelta, RK-02 väliaikainen määräys ilman aikaväliä, RK-03
  lisätiedolta puuttuu arvo, RK-04 kehittämisvyöhyke ilman sanallista määräystä ja RK-05
  kehittämisvyöhyke viiva- tai pistemäisenä.

Mitä sinun pitää tehdä:

1. Lue selitys ja tarkista ryhmä: onko koodiston mukainen muoto parempi (esim. kaavalajin oma
   koodi, aikaväli väliaikaiselle määräykselle, arvo osuudelle tai sanallinen määräys
   kehittämisvyöhykkeelle)?
2. Jos on, korjaa ryhmä Muokkaa-välilehdellä ja tallenna. Ilmoitus poistuu.
3. Jos lähde ei anna tietoa (esim. voimassa olevassa kaavassa ei ole aikaväliä), jätä ryhmä
   ennalleen. Ryhti hyväksyy sen.
4. Jos Syken validointi on eri mieltä kuin ilmoitus (luku 8), kirjaa se palautteeseen.

### Tekniset tiedot: Ryhti-JSON

Tekstimuunnoksen viimeinen välilehti **Tekniset tiedot** (versiosta 0.21.0; ennen *2 Ehdotus* → *Ryhti-JSON*)
näyttää Ryhti-JSONin. Se on tekninen tiedostomuoto: et tarvitse sitä muunnoksessa, mutta siitä voi olla apua
esimerkiksi keskustelussa kokoajan (pääkäyttäjän) kanssa.

- *Näytä* valitsee *2 Ehdotus* -listalta valitun yksikön (otsikko näkyy välilehdellä) tai koko muunnoksen.
  Sisältö on täsmälleen sellainen kuin vienti kirjoittaa sen, ja *Kopioi* vie sen leikepöydälle.
- Yläpuolella kerrotaan, onko tulkintakysymyksiä avoinna (JSON perustuu silloin avustajan suosituksiin), onko
  sääntövirheitä, onko tallennettuja ratkaisuja, jotka näkyvät vasta uudelleenajon jälkeen, ja onko ryhmä
  käyttäjän versio. Jos yksikköä ei viedä (esim. ei kaavamääräys), syy kerrotaan.
- Kaavan Ryhti-JSON on paneelin *Kaavan kokoaminen* vaiheessa *4 Tarkistus*.

## 7 Tulkintakysymysten ratkaiseminen

1. Valitse yksikkö ja kysymys (avoimet ensin). Listarivi kertoo kysymyksen ja tilan (avoin,
   ratkaisit itse, ratkaistu linjauksella …); kysymystyyppi tunnuksineen näkyy työkaluvihjeessä.
2. Kortti näyttää kysymyksen ja perusteen, **kuka kysymyksen ratkaisi** ja **miten ratkaisua
   voi muuttaa**:

   | Ratkaisija | Miten muutetaan |
   |---|---|
   | Avoin kysymys | Avustajan suositus on valittuna. Valitse vaihtoehto ja laajuus ja paina *Tallenna ratkaisu*. |
   | Sinä | Omat ratkaisut ovat aina muutettavissa: valitse toinen vaihtoehto ja tallenna, tai *Poista oma ratkaisu* (kysymys palaa avoimeksi). Jos ratkaisit kysymyksen samankaltaiselle merkinnälle laajuudella *kaikki samankaltaiset*, kortti kertoo merkinnän; voit tallentaa tälle merkinnälle oman ratkaisun. |
   | Kielimalli | Voit korvata ratkaisun omallasi. |
   | Linjaus | Linjaus koskee koko muunnosta. Valitse kortissa toinen vaihtoehto ja *Vaihda linjaus ja aja uudelleen*. Valinta kirjataan tämän muunnoksen linjausvalinnaksi; kaikkien paneelien oletukset valitaan ikkunassa *Asetukset…* (luku 7). |
   | Lukittu linjaus 🔒 | Ei muutettavissa: Tampere on päättänyt linjauksesta, ja kortti kertoo, kuka päätti ja milloin. |
   | Muunnostila | Voimassa olevan määräyksen tekstiä ei muuteta (esim. vanhentunut lakiviittaus jää ennalleen). Jos teksti laaditaan uudelleen, valitse määräyksen lähteeksi *Uusi kaava*. |

   **Tekstin jako** (versiosta 0.16.1): kun ryhmän sanallisessa tekstissä on vähintään kaksi
   kappaletta (tyhjä rivi erottaa kappaleet), ryhmällä on kortti *Tekstin jako*. Se on ratkaistu
   linjauksen *Sanallisen tekstin pilkkominen* oletuksella (ikkuna *Asetukset…*), joten se ei
   jää avoimeksi. Voit valita tälle ryhmälle toisen vaihtoehdon (*Koko teksti yhtenä
   määräyksenä* tai *Kappaleittain*) ja painaa *Tallenna ratkaisu*; laajuus *kaikki
   samankaltaiset* koskee myös samankaltaisia ryhmiä. Teksti säilyy merkki merkiltä kummassakin
   jaossa, ja muiden ryhmien jako noudattaa oletusta. Yhden kappaleen tekstille, jossa on useita
   aiheita, kortti kertoo vain linjauksen (aiheittainen jako vaatisi kielimallin).

   **Millaisella kohteella merkintä esitetään?** (versio 0.20.3): jos teksti ei kerro kohteen tyyppiä,
   valitse *Aluevaraus*, *Osa-alue*, *Viiva* tai *Piste*. Vain aluevaraus saa pääkäyttötarkoituksen. Esimerkiksi
   *Liikennealue* voi olla koodiston mukaan alue, viiva tai piste: viivana esitettävä kokoojakatu ei saa
   pääkäyttötarkoitusta. Kysymys on ennen kaavamääräyslajia, jotta haku näyttää tyypille sopivat koodit ensin,
   mutta voit vastata kummassa järjestyksessä tahansa ja vaihtaa vastausta myöhemmin. Teemaprojektissa tyyppi tulee
   tasosta, joten sitä ei kysytä.

   **Koodistosta puuttuu sopiva koodi**: jos avustaja ei löydä merkinnälle koodia, ryhmään tulee
   vain sanallinen määräys. Kortti kertoo, hyväksyykö Ryhti sen (versiosta 0.22.0):
   - *viiva ja piste*: hyväksyy sellaisenaan
   - *osa-alue*: hyväksyy, koska avustaja lisää määräykselle lisätiedon osa-alue
   - *aluevaraus*: ei hyväksy. Alueelle tarvitaan pääkäyttötarkoitus tai osa-alue (R-08), eikä sanallinen
     määräys voi olla pääkäyttötarkoitus. Jos et valitse kaavamääräyslajia, kohde viedään osa-alueena.

   Etsi ensin sopiva koodi: valitse kortin viimeinen vaihtoehto
   **Valitsen kaavamääräyslajin itse**, jolloin kansallisen koodiston haku tulee näkyviin (muuten
   se on piilossa). Listan ylimpänä ovat enintään viisi ehdotusta ryhmän otsikon perusteella ja
   niiden alla koodiston ryhmät suljettuina (esim. *▸ Aluevaraukset (70)*). Ryhmä avautuu
   napsauttamalla. Hakukenttä löytää koodin kirjaintunnuksesta (esim. "RA" tai "VP"), nimestä,
   nimen sanoista ja taivutusmuodoista, synonyymeistä (oma hakusanasto, Rakennetun ympäristön
   pääsanasto ja YSO, kun niiden kytkennät on tarkistettu), liitteen 4 otsikoista,
   ruotsinkielisestä nimestä ja kuvauksesta, esim. "työpaikka", "keskuspuisto" tai "loma". Yksi
   tai kaksi kirjainta hakee vain kirjaintunnuksia: "A" löytää tunnukset A, AK, AP jne. Kaksi
   käyttötarkoitusta voi hakea kerralla, esim. "asuminen ja virkistys": tulokset ovat omissa
   osissaan. Rivillä on koodin nimi ja kirjaintunnus. Sen alla on koodin paikka koodiston hierarkiassa
   (versiosta 0.24.0) ja osuman syy, esim. *Viheralue → Virkistysalue · nimi* tai *synonyymi:
   loma-asunto (Rakennetun ympäristön pääsanasto)*.

   **Koodiston hierarkia** (versiosta 0.24.0): valitun lajin kuvauksessa jokainen yläkoodi on linkki. Linkki
   listaa kaikki sen alla olevat lajit sisennettyinä, eikä valintasi muutu. *← Takaisin hakutuloksiin* on
   listan ylimpänä. *(yläkoodi, ei valittavissa)* tarkoittaa koodia, joka vain ryhmittelee muita tai ei kuulu
   kaavatasoon.

   **Kohteen geometria**: ensin ovat koodit, jotka koodiston kuvauksen mukaan sopivat kohteelle
   (alue, viiva tai piste). Muut ovat osassa *▸ Koodiston mukaan muulle geometrialle (n)*. Koodiston
   kuvaus on ohje, ei kielto: voit valita myös niistä, esim. jätevedenpuhdistamon pisteelle koodin
   *Yhdyskuntateknisen huollon alue*. Osa on valmiiksi auki, jos hakusana on juuri sen koodin nimi,
   tunnus tai synonyymi. Tekstimuunnoksessa ilman kohdetyyppiä osia ei ole.

   **Tarkemmat koodit** (kansallisen koodiston hierarkia) avautuvat osuman alta riviltä *▸ Tarkempia
   koodeja (n)*, esim. "keskuspuisto": *Virkistysalue* ja sen alla *Lähivirkistysalue*, *Puisto* jne.

   **Kuvaus** näkyy listan alla, kun valitset rivin: koodiston koko kuvaus, geometria, voiko koodi olla
   pääkäyttötarkoitus, ja linkit yleisempään ja tarkempiin koodeihin. Linkki valitsee kyseisen koodin.
   Näppäimistöllä: nuoli alas siirtyy hakukentästä tuloksiin, ja Enter avaa otsikon. Enter ei tallenna
   ratkaisua.

   Valitse rivi ja paina **Tallenna ratkaisu**. Ryhmän rakenne tehdään valitusta koodista ja kohteen tyypistä: aluevaraus saa pääkäyttötarkoituksen ja kirjaintunnuksen
   vakiomääräysluettelosta (liite 4), jos sillä on siellä rivi (esim. *Työpaikkojen alue* → TP). Sanallinen teksti
   säilyy ennallaan. Lista sisältää kaavatason kaavamääräyslajit ilman otsikkotason koodeja,
   sanallisia määräyksiä ja suureita. Ryhmää, jonka koodin valitsit itse, ei lähetetä
   kielimallille. Lisätiedot (esim. *ympäristö asettaa toiminnan laadulle erityisiä
   vaatimuksia*) ja muut kaavamääräykset lisätään sen jälkeen Muokkaa-välilehdellä (alla). Voit
   myös lisätä kaavamääräyksen suoraan Muokkaa-välilehdellä ilman uudelleenajoa.

   Kortin ensimmäinen vaihtoehto kertoo, mitä siitä syntyy: lähimmän koodin nimen tai *Vain
   sanallinen määräys*. **Kehittämisvyöhyke** tarjotaan vain osa-alueille, koska koodiston mukaan se
   on alue.

   **Valitse osa-alueen kaavamääräyslaji** (kaavan muunnos, versiosta 0.23.0): kun osa-alueen tunnus on
   pienaakkosin (esim. *km*), kortti tarjoaa tunnusta vastaavan kaavamääräyslajin osa-alueena (suositus),
   kehittämisvyöhykkeen ja vaihtoehdon *Valitsen kaavamääräyslajin itse*.

   **Kohdistus käyttötarkoituksiin (valinnainen)**: osa-alueelle voi rastittaa yhden tai useita
   käyttötarkoituksia, joita määräys koskee. Laatikko on kortilla kehittämisvyöhykkeen ja itse valitun lajin
   alla. Osa-alueen ei tarvitse olla aluevarauksen sisällä: se voi olla myös usean aluevarauksen päällä.

   **Valitse pääkäyttötarkoitus**: aluevaraus tarvitsee kaavamääräyksen, joka voi olla alueen
   pääkäyttötarkoitus. Haku näyttää vain sellaiset koodit. Kysymys on avoinna, kunnes koodi on
   valittu, vaikka olisit tallentanut ryhmän Muokkaa-välilehdellä.
   **Valitse sanallisen määräyksen laji** (versiosta 0.22.0): Ryhti vaatii sanalliselta määräykseltä lajin.
   Jos avustaja ei päätellyt sitä, rastita kortin luettelosta yksi tai useampi laji ja paina **Tallenna
   ratkaisu**. Laji on luokittelua, eikä määräyksen teksti muutu. Jos olet tallentanut ryhmän
   *Muokkaa*-välilehdellä, laji valitaan siellä.
3. **Laajuus**: oletuksena *Kaikki samankaltaiset tässä muunnoksessa* (sama
   tunnuksen perusosa, esim. c-1…c-4, sama otsikko ilman määreitä tai sama teksti), tai *Vain tämä
   merkintä*. Valinnan alla lukee, montaako ryhmää ratkaisu koskee; vihje luettelee ne. Ryhmän oma
   ratkaisu säilyy, ja koodistosta valittu kaavamääräyslaji koskee vain ryhmiä, joilla on sama
   kysymys. Aiemmin tallennetun ratkaisun laajuus ei muutu (versio 0.17.2). Kirjoita
   halutessasi perustelu ja paina **Tallenna ratkaisu** (kortissa on vain tämä yksi
   tallennuspainike). Ratkaisu menee päätöslokiin.
4. **Uudelleenajo**: sääntöpohjaisessa muunnoksessa ja paneeleissa *Teemaprojekti* ja *Kaavan kokoaminen*
   *Tallenna ratkaisu* ajaa muunnoksen heti uudelleen. Tilarivi kertoo selkokielisesti, mitä
   tallennettiin, esim. "Ratkaisu tallennettu (0,3 s): LOMA-ASUNTOALUE → Vapaa-ajan asumisen alue.
   Muunnos ajettu, avoimia kysymyksiä 3.", ja kortti siirtyy seuraavaan avoimeen kysymykseen.
   Kaavan tasoja ei silloin lueta uudelleen (versiosta 0.23.0). Jos olet muokannut kohteita tasolla,
   paina *Aja muunnos uudelleen* (vaihe 3 Muunnos, *Tulokset*), jotta muutokset tulevat mukaan.
   Jos ikkunassa *Asetukset…* on valittu kielimalli (maksullinen rajapinta), Tekstimuunnosta ei ajeta
   automaattisesti: tilarivillä lukee "Paina Aja uudelleen ratkaisuin, kun olet valmis
   (kielimalli on maksullinen)", painike **Aja uudelleen ratkaisuin** on korostettu ja kortti
   näyttää ⏳-merkin. Tallenna haluamasi ratkaisut ja paina sitten painiketta. Ratkaisu vaikuttaa
   rakenteeseen (esim. *Määräys vai suositus* → kaavasuositus, *Aluevaraus vai osa-alue* →
   osa-alue, kohteen tyyppi → geometria ja pääkäyttötarkoitus) ja säilyy jokaisessa uudelleenajossa. Aiemmat
   kielimallivastaukset käytetään uudelleen ilman kustannusta, kun kielimalli on edelleen
   valittuna.

### Aineiston teemat (paneeli Teemaprojekti, vaihe 1 Teemat, versio 0.11.1)

Kaavan aineisto on usein koottu teemoittain: jokainen teemakartta (esim. Kaupunkirakenne,
Viherverkko, Liikennejärjestelmä) on oma GeoPackage, jossa on rajaus yleismääräyksineen ja
kohdetasot. Vaihe *1 Teemat* on **teemataulukko**: yksi rivi teemaa kohden. Yhden kartan aineisto
on yksi teema. Kokeile synteettisellä aineistolla `tests/data/teemat/` (kolme teemaa, ei
todellisen kaavan sisältöä): lisää QGISiin tiedostojen `kaupunkirakenne.gpkg`, `viherverkko.gpkg`
ja `liikennejarjestelma.gpkg` kaikki tasot.

Tasot voivat olla myös **tietokannassa** (PostGIS, versiosta 0.15.2). Taso näkyy silloin muodossa
*skeema.taulu* (esim. *yleiskaava.aluevaraukset*). Projektiin ja asetustiedostoon tallentuvat
palvelin, tietokanta, skeema, taulu ja geometriasarake, mutta ei käyttäjätunnusta eikä salasanaa.
Kun avaat projektin, lisää tietokantatasot QGISiin ensin (esim. selaimesta), sillä avustaja
lisää kartalle vain tiedostotasot. Komentorivi (`kma kaava`) lukee vain GeoPackage-tiedostoja.

```text
Teema              Rajaus     Aluevar.   Täydentävät  Viivat  Pisteet  Kansalliset
★ Kaupunkirakenne  ✓ yleism.  15         6            1       –        2 teemaa
Viherverkko        ✓ yleism.  3 kopiota  2 (1 kopiota) 1 kopiota –      2 teemaa
Liikennejärjestelmä ✓ yleism. 2 kopiota  2            5       8        1 teema
```

- **+ Uusi teema…**: anna teemalle nimi (esim. *Viherverkko*) ja rastita sen tasot. Avustaja
  tunnistaa tason roolin nimestä: *kaavarajaus*, *aluevaraukset*, *täydentävät* (täydentävät
  aluekohteet, osa-alueet), *viivat* ja *pisteet*. Jos rooli ei tunnistu, valitse se
  luettelosta (*valitse*). Teemalla voi olla yksi rajaustaso, ja taso voi olla vain yhdellä
  teemalla (toisen teeman taso näkyy harmaana). Puuttuva nimi tai rooli kerrotaan dialogissa.
- **Rivin valikko** (teeman nimi): *Tasot…* muuttaa teeman tasoja ja rooleja, *Nimeä…* vaihtaa
  nimen ja *Poista* poistaa teeman taulukosta (tasot jäävät QGIS-projektiin).
- **Solu** kertoo tason kohdemäärän. Solun valikosta voit vaihtaa tason, valita *(ei tasoa)*
  tai antaa tasolle omat kentät (*Kentät…*). Rajaussolu kertoo, onko teemalla yleismääräyksiä
  (*✓ yleism.*); vihjeessä ovat kentät ja tekstin alku. Kapeassa telakassa teksti voi lyhentyä:
  koko teksti on vihjeessä.
- **Kentät (kaikki tasot)**: kentät valitaan kerran kaikille tasoille. Jos jollakin tasolla ei ole
  valittua kenttää, se pitää oman kenttänsä, ja tilarivi kertoo sen. Tason oma kenttä annetaan
  solun valikosta *Kentät…*. Kentät tunnistetaan nimestä:
  - *Otsikko*, *Teksti* ja *Kirjaintunnus*: kaavamääräyksen kentät.
    Kirjaintunnukseksi valitaan uudella tasolla kenttä, jonka nimessä on *kirjaintunnus*, tai
    `karttamerkinta_teksti` tai `lahtoaineisto_teksti` (versiosta 0.22.0, luku 7, *Kirjaintunnukset
    aineistosta*).
  - *Kohteen nimi*: `paikan_nimi_julkinen`. Viedään kaavakohteen nimeksi.
  - *Kuvaus (ei viedä)*: `kuvaus_teksti`. Ei ole oikeudellisesti sitova: teksti näkyy vaiheessa
    *3 Muunnos* ryhmän lähdetekstin alla muunnoksen taustatietona. Sitä ei viedä Ryhtiin eikä
    lähetetä kielimallille. Jos ryhmän kohteilla on eri kuvauksia, ne luetellaan kohteittain.

  Valitse *(ei valittu)*, jos et halua käyttää kohteen nimeä tai kuvausta. Kaavakohteelle Ryhtiin
  vietävä kuvaus on erikseen solun valikossa *Kentät…* (*Kohteen kuvaus (viedään)*).
- **Kansalliset**: valitse koodiston kaavoitusteemat, joihin teeman kaavamääräykset kuuluvat
  (esim. Kaupunkirakenne: 01 ja 02). Valinnat viedään teeman kaavamääräyksille ja -suosituksille.
  Teeman voi jättää ilman kansallista teemaa, jos sitä ei tiedetä; valmiusrivi kertoo silloin
  siitä. Uuden tai uudelleen nimetyn teeman valinta tehdään nimestä, kun nimessä on sama sana kuin
  koodiston teemassa (*Liikenne* → 12, *Yhdyskuntarakenne* → 01). Silloin solussa lukee *päätelty
  nimestä*. Omaa valintaasi tai tyhjennystäsi ei korvata.
- **★ Pääteema** on teema, jonka aluevaraustasolla ovat kaikki aluevaraukset (myös muiden
  teemojen). Siitä tulevat kaavan aluerajaus, nimi ja numero. Avustaja päättelee pääteeman
  aineistosta, kun kohteet kootaan, ja merkitsee sen tähdellä; voit myös valita sen. Jos vaihdat
  pääteeman muunnetussa kaavassa, avustaja kysyy ensin, koska aluevarausten avaimet tulevat
  pääteemasta.
- **Kaavan nimi** tulee rajaustason nimikentästä (kenttä, jonka nimessä on *nimi*, arvataan;
  muuten valitse se rajaussolun valikosta *Kentät…*). Jos nimikenttää ei ole tai se on tyhjä,
  nimenä on teemojen nimet (esim. *Kaupunkirakenne, Viherverkko*). Teemaprojektissa se riittää,
  koska kokoaja antaa kaavan nimen. Kokoamisen vaiheessa *3 Kaava* nimikenttä näyttää silloin
  teemoista tulevan nimen harmaana ja vihjeen; kirjoita kaavan oikea nimi ja tallenna.
- **Kopiot**: saman kohteen eri teemojen tasoilla olevat kopiot (sama kohdetyyppi, kärkipisteet
  1 cm:n päässä) yhdistetään yhdeksi kaavakohteeksi. Kun kohteet on koottu, solu kertoo kopioiden
  määrän (esim. *3 kopiota*).
- **Avaa vain kaavan asetukset…** (painikkeen *Avaa…* nuolesta) toimii myös teemoittain: samanniminen teema pitää tasosi ja saa tiedoston
  kansalliset teemat, jos sillä ei vielä ole niitä (ristiriita luetellaan), ja uusi teema lisätään
  tasoineen. Näin voit ottaa esim. kansalliset koodit toisen projektin asetuksista. *Tallenna
  vain kaavan asetukset…* kirjoittaa teemat (asetustiedoston versio 2).

Vaiheessa *2 Määräykset* taulukossa on sarake **Teemat**, yhteenvedossa rivi kopioista (esim.
"Kopiot: 5 aluevarausta ja 2 muuta kohdetta on useammalla teemalla, ja ne yhdistettiin.
Kaavakohteita 38 (lähdekohteita 45).") ja yleismääräysrivi jokaiselle teemalle. Kun valitset
ryhmän rivin, sen kohteet ja niiden kopiot valitaan kartalla kaikilla tasoilla; yleismääräysrivi
valitsee teeman rajauksen. **Aineiston huomiot** kertovat aineiston eroista, jotka eivät ole
sääntövirheitä: kopio eri tekstillä tai otsikolla, aluevaraus muulla kuin pääteemalla ja teeman
rajaus, joka eroaa pääteeman rajauksesta (ero lasketaan QGISissa). Valitse huomion rivi, niin
kohteet ja kopiot valitaan kartalla. Rajausten ero näkyy myös kokoamisen vaiheen *4 Tarkistus*
välilehdellä *Geometria* huomiona. Kokoamisen vaihe *3 Kaava* kertoo pääteeman ja
yleismääräysryhmät teemoittain.

Kokeile rikkinäisellä aineistolla `tests/data/teemat/rikottu/` (*Avaa vain kaavan asetukset…* tiedostosta
`teemat_rikottu_asetukset.yaml` lisää tasot kartalle): Aineiston huomioissa on kopio eri
tekstillä ja Liikennejärjestelmän rajaus, joka on 5 cm sivussa.

### Kaavasuunnittelija: paneeli Teemaprojekti (versio 0.13.0)

Teemaprojektilla on oma paneeli. Avaa se työkalupalkin painikkeella **Teemaprojekti** (tai
valikosta *Lisäosat → Kaavamääräysavustaja → Teemaprojekti*). Paneeli avautuu välilehdeksi
avustajan viereen; voit siirtää sen muualle, ja QGIS muistaa paikan. Paneelin projekti on aina
teemaprojekti, joten erillistä rastia ei ole. Paneelissa on vain teemaprojektin vaiheet:

1. **Teemat**: *+ Uusi teema…*, teemojen tasot ja kansalliset kaavoitusteemat (alla, *Aineiston
   teemat*). Pääteemaa voit ehdottaa; kokoaja vahvistaa sen.
2. **Määräykset**: ryhmät ja *Muunna ja tarkista →*.
3. **Muunnos**: välilehdellä *Tulokset* sääntöjen tulokset (sama virhe kerran ryhmää kohti, kohteet
   ovat rivin vihjeessä, ja toinen rivi on **Vinkki**), **avoimet tulkintakysymykset** (*Ratkaise →* avaa
   ryhmän kysymyksen; ne eivät estä vientiä) ja puuttuvat kirjaintunnukset,
   välilehdellä *Kysymykset ja muokkaus* tulkintakysymykset ja ryhmän muokkaus samassa
   paneelissa. **Näytä kansallinen kaava kartalla** piirtää muunnetun kaavan Arhon tyyleillä
   (alla, *Kansallinen kaava kartalla*).
4. **Tarkistus**: yksi näkymä (versio 0.18.0): kaavalaji, kunta ja elinkaaren tila, avustajan
   tarkistus aina ajan tasalla ja **Tarkista Sykellä**, joka ei kirjoita tiedostoja. Syken
   vastauksesta näet kaavamääräyksiä koskevat havainnot. Muista (geometria, kaavan tiedot) näkyy
   vain määrä: *Muita havaintoja 3 (geometria, kaavan tiedot): kokoaja käsittelee ne.* Jos vain
   niitä on, vastaus on *Kaavamääräyksistä ei havaintoja*. *Syke hyväksyi* näkyy vain, kun Sykellä
   ei ole mitään huomautettavaa. Avustajan geometriatarkistuksesta näkyy yksi rivi, eikä se
   vaikuta valmiuteen. Geometria ja teeman Ryhti-JSON ovat kokoajan paneelissa.
5. **Luovutus**: **Palaute kokoajalta** ja **Havainnot kokoajan työkalusta** (kun kokoaja on
   lähettänyt ne), valmiuslista, luovutuksen tila muistiinpanoineen ja **Tallenna ja luovuta…**.

Paneelin yläosa on laatikko, jonka otsikossa ovat tiedosto, ● tallentamaton ja luovutuksen tila
(versiosta 0.22.1). Laatikossa ovat *Uusi*, *Avaa…*, *Tallenna* ja valmiusrivi. Se on auki, kun paneeli
avautuu, ja sulkeutuu, kun olet käyttänyt siinä olevaa toimintoa tai lisännyt teeman painikkeella
*+ Uusi teema…*, jotta vaiheille jää enemmän tilaa. Peruttu toiminto ei sulje sitä. Avaa tai sulje
laatikko napsauttamalla otsikkoa; koko tiedostopolku on otsikon vihjeessä. *Keskeytä* ja edistyminen
näkyvät paneelin alareunassa vain työn aikana.

**Seuraavaan vaiheeseen** (versiosta 0.23.1): *Muokkaa*-välilehden alareunassa on **Siirry vaiheeseen 4
Tarkistus →** ja vaiheessa 4 **Siirry vaiheeseen 5 Luovutus →**. *Muokkaa*-välilehden painikkeen vieressä on
avoimien kysymysten määrä; linkki näyttää niiden ryhmät. Jos *Muokkaa*-välilehdellä on tallentamattomia
muutoksia, siirtyminen vaiheeseen 4 ja luovutus kysyvät, tallennetaanko vai hylätäänkö ne.

**Valmiusrivi**: ✔ kunnossa, ⚠ tarkista, ✖ korjattava, – ei tehty (valinnainen). Napsauta
kohtaa, niin pääset vaiheeseen, jossa asian voi korjata; kansallisten kaavoitusteemojen kohta
avaa suoraan valinnan teemalle, jolta ne puuttuvat. *Validointivirheitä ei ole (avustajan
tarkistus)* tarkoittaa avustajan omaa tarkistusta Ryhdin säännöillä; *Ryhdin validointi (Syke)*
on Syken tarkistus (**Tarkista Sykellä**; ympäristö luvussa 2). Valmius on neuvoa-antava: voit
luovuttaa projektin, vaikka siinä on ⚠ tai ✖.

**Kansallinen kaava kartalla** (versio 0.19.0). Painike **Näytä kansallinen kaava kartalla** on
Teemaprojektin vaiheessa *3 Muunnos* ja Kaavan kokoamisen vaiheessa *3 Kaava*. Se tekee karttatasojen
alkuun ryhmän *Kansallinen kaava*, jossa on neljä väliaikaista tasoa: pisteet, viivat, osa-alueet ja
aluevaraukset. Kohteet ovat samat kuin Ryhti-JSONissa, ja ne piirretään kaavamääräysten koodien
mukaan Arhon tyyleillä, joten näet kartalta, miltä koneluettava kaava näyttää.

- **Harmaa kohde** on ilman tyyliä. Paneeli kertoo määrän syyn mukaan: *vain sanallinen määräys tai
  kysymys avoinna* (ratkaise kysymys tai valitse kaavamääräyslaji) tai *Arhossa ei ole tyyliä
  koodiyhdistelmälle* (ei virhe). Ryhmät luetellaan vihjeessä. Monelle yhdistelmälle ei ole
  tyyliä, esim. sekoittuneille alueille; asemakaavan tyylejä on vain muutama.
- **Päivitys**: tasot päivittyvät jokaisen muunnoksen jälkeen, ja niiden paikka ja näkyvyys säilyvät.
  Jos poistat ryhmän, se tulee takaisin vain painikkeella.
- **Yksi ryhmä**: tasot näyttävät sen paneelin kaavan, jonka painiketta painoit viimeksi.
- Tasot ovat väliaikaisia: tiedostoja ei synny, eikä QGIS kysy niiden tallentamisesta suljettaessa.
  Kun avaat QGIS-projektin uudelleen, tasot ovat tyhjiä: paina painiketta uudelleen.
- Arhoa ei tarvita. Tyylit ovat Arho-lisäosasta (Gispo Oy, GPL v2;
  `kaavamaaraysavustaja/plugin/arho_tyylit/LAHDE.md`).

Kansalliset kaavoitusteemat valitset vaiheessa *1 Teemat* sarakkeen **Kansalliset** painikkeesta
(*Valitse…* tai valittujen määrä ja ✎) tai teeman nimen valikosta *Kansalliset
kaavoitusteemat…*. Tallennus, luovutus, vienti ja Syken tarkistus kertovat onnistumisesta QGISin
viestipalkissa kartan yläreunassa (versio 0.13.3).

**Tallennus taustalla** (versiosta 0.24.0): *Tallenna ja luovuta…* näyttää painikkeen paikalla
*Tallennetaan luovutusta…*, kunnes tiedosto on kirjoitettu, ja kertoo sitten samassa kohdassa tiedoston, ajan ja
keston tai virheen. Jos tallennus epäonnistuu, projektia ei merkitä luovutetuksi. Myös *Tallenna* kirjoittaa
tiedoston taustalla. Tallennuksen aikana tekemäsi muutos jää tallentamattomaksi (●), ja QGISia suljettaessa
odotetaan, että tallennus on valmis.

**Tallenna ja luovuta…** (versio 0.17.1) tallentaa saman tiedoston kuin *Tallenna* ja merkitsee sen
valmiiksi kokoajalle. Luovutus tehdään vain tässä vaiheessa. Jos tulkintakysymyksiä on
ratkaisematta, avustaja kysyy ensin, luovutetaanko silti: *Näytä kysymykset* vie avoimiin
kysymyksiin. Sen jälkeen avautuu järjestelmän tallennusikkuna, jossa on valmiina viimeksi käytetty
luovutuskansio (esim. jaettu kansio). **Muistiinpano kokoajalle** kirjoitetaan ennen luovutusta
painikkeen yläpuolelle kohtaan **Lisävalinnat**. Se tallentuu projektin mukana, ja edellisen
luovutuksen muistiinpano on siinä valmiina. Voit avata luovutetun projektin myöhemmin (*Avaa…*),
jatkaa sitä ja luovuttaa uudelleen. Luovutus kirjaa projektiin ajan,
muistiinpanon, valmiuslistan sekä lisäosan ja tietopohjan version. Nimeäsi ei tallenneta. Jos
muutat projektia luovutuksen jälkeen ja tallennat sen tavallisesti, kokoaja näkee projektin
muutettuna; luovuta se uudelleen, kun se on valmis. **Uusi** aloittaa uuden teemaprojektin, ja
**Avaa…** avaa teemaprojektin (yhdistetty kaava avataan kaavan kokoamisessa). Paneeli tallentaa
projektin QGIS-projektin mukana (`<qgis-projekti>.kma.json`) ja tarjoaa palautustiedoston, jos
QGIS suljettiin kesken.

**Palaute ja havainnot kokoajalta** (vaihe *5 Luovutus*, versio 0.14.2). *Palaute* on kokoajan
itse kirjoittama teksti sinulle, *havainnot* ovat kokoajan työkalun tuottamia rivejä. Kun kokoaja
lähettää ne, teemaprojektisi viereen tulee tiedosto `<teemaprojekti>.kokoajalta.json` (esim.
`projekti_a.kma.json` → `projekti_a.kokoajalta.json`; versioiden 0.13.2–0.14.1 tiedosto
`projekti_a.palaute.json` luetaan edelleen). Paneeli lukee sen, kun avaat tai tallennat projektin
ja kun paneeli tulee näkyviin. Kun avaat projektin ja kokoaja on lähettänyt jotain luovutuksesi
jälkeen, QGISin viestipalkki kertoo sen (esim. *Kokoajalta on palaute ja havainnot: 1 virhe,
1 varoitus*), ja painike **Näytä** vie vaiheeseen 5.

Vaiheen *5 Luovutus* alussa on **Palaute kokoajalta** (kokoajan teksti, jos hän kirjoitti sen) ja
sen alla **Havainnot kokoajan työkalusta**. Havaintojen yläpuolella näet, milloin ne annettiin ja
koskevatko ne nykyistä luovutustasi vai aiempaa (esim. *ne annettiin 2 tuntia luovutuksen
jälkeen*). Valmiuslistassa on kohta *palaute*: ⚠, jos havainnoissa on virheitä nykyisestä
luovutuksestasi. Havainnot koskevat vain sinun teemojesi kohteita ja ryhmiä:

- ✖ virheet ja ⚠ varoitukset säännöistä ja geometriasta (esim. kahden teemaprojektin
  aluevaraukset päällekkäin: sama rivi on myös toisen projektin palautteessa)
- puuttuvat kirjaintunnukset ja kansalliset kaavoitusteemat
- kortit, joissa kokoaja valitsi toisen projektin muunnoksen: tarkista, muutatko omasi samaksi
- kokoajan omat korjaukset (*Korjaa kokoajana*, kokoajan antamat kirjaintunnukset): tee sama
  korjaus teemaprojektiisi, niin seuraava kokoaminen ei tarvitse sitä

Kun valitset rivin, sen kohteet valitaan lähdetasoillasi kartalla. Jos tason nimi tai kohteen
fid on muuttunut, rivi kertoo sen (*Ei löydy tasoilta: …*). Palaute ja havainnot ovat
tilannekuva: seuraavat korvaavat edelliset. Korjaa projekti ja luovuta se uudelleen.

Kokoaja yhdistää luovutetut teemaprojektit paneelissa *Kaavan kokoaminen* (alla).

### Paikkatietoasiantuntija: paneeli Kaavan kokoaminen (versio 0.13.1)

Kun kaavan teemat tekevät eri kaavasuunnittelijat, kukin tekee **teemaprojektin** paneelissa
*Teemaprojekti* ja luovuttaa sen. Kokoaja eli pääkäyttäjä (yleensä paikkatietoasiantuntija) yhdistää
teemaprojektit yhdeksi kaavaksi ja vie sen Ryhti-JSONina. Avaa paneeli työkalupalkin
painikkeella **Kaavan kokoaminen** (tai valikosta *Lisäosat → Kaavamääräysavustaja → Kaavan
kokoaminen*). Paneeli avautuu välilehdeksi avustajan viereen, ja se voi olla auki samaan aikaan
kuin *Teemaprojekti*: kummallakin on oma projektinsa. Kokoaja ei tarvitse teemojen tasoja:
kaava tehdään teemaprojekteihin tallennetuista kohteista, eikä paneeli lisää tasoja kartalle.
Kokoaminen ei kirjoita teemaprojekteihin; palaute ja havainnot ovat erillinen tiedosto niiden
vieressä (vaihe *4 Tarkistus*).

1. **Teemaprojektit**: luettelo teemaprojekteista. **Lisää teemaprojekteja…** lisää tiedostot ja
   **Lisää kansiosta…** kansion kaikki teemaprojektit (esim. jaettu luovutuskansio; kootut kaavat,
   tekstimuunnokset ja palautustiedostot jäävät pois). Työkalurivin **Avaa…** on kootulle kaavalle,
   ei teemaprojekteille. **Poista** poistaa valitut luettelosta, ja
   **Päivitä luettelo** lukee tiedostot uudelleen (luettelo päivittyy myös, kun paneeli tulee
   näkyviin). Jokaisella rivillä on tiedosto, teemat (★ pääteema), valmius ja luovutusaika
   luovutuksesta ja **tila**:
   - *uusi*: ei vielä yhdistetty
   - *ajan tasalla*: sama kuin yhdistetty
   - *muuttunut*: teemaprojekti on tallennettu yhdistämisen jälkeen
   - *keskeneräinen*: kaavasuunnittelija on tallentanut sen luovutuksen jälkeen
   - *ei luovutettu*: projektia ei ole luovutettu (sen voi silti yhdistää)
   - *puuttuu* tai *ei luettavissa*: tiedostoa ei löydy tai se ei ole teemaprojekti; vihje kertoo
     syyn

   Sarake **Muistiinpano** näyttää kaavasuunnittelijan muistiinpanon alun, *ei muistiinpanoa* tai
   *ei luovutettu* (versio 0.14.2). Kun valitset rivin, koko muistiinpano näkyy luettelon alla, ja
   kenttään **Palaute kaavasuunnittelijalle** voit kirjoittaa tekstin tämän teemaprojektin
   kaavasuunnittelijalle (kenttä on käytössä yhdistetyille teemaprojekteille). Teksti tallentuu
   kootun kaavan mukana, myös keskeneräisenä luonnoksena (versio 0.14.3), ja lähtee havaintojen
   kanssa (*4 Tarkistus*).

   Vihjeessä ovat myös luovutuksen tiedot sekä lisäosan ja tietopohjan versio. Luettelon
   alla ovat projektien erot (esim. *Kaavan tiedot eroavat: kaavanumero TEEMAT-1
   (projekti_a.kma.json), 999 (projekti_b.kma.json)*), sama teema kahdessa projektissa tai
   vanhemmalla versiolla tallennettu projekti. Erot eivät estä yhdistämistä. Paina **Yhdistä**.
   Sen jälkeen taulukossa ovat kaikkien teemaprojektien teemat ja sarake, josta näet, mistä
   teemaprojektista teema tuli, sekä **pääteeman** valinta: kokoaja vahvistaa pääteeman, ja sen
   vaihto yhdistää kaavan uudelleen.

   **Vie teeman Ryhti-JSON…** (versio 0.18.0; ennen Teemaprojekti-paneelissa) vie luettelosta
   valitun teemaprojektin Ryhti-JSONin ja raportin valitsemaasi kansioon tarkistusta varten
   (tiedostonimen loppu `_teema`). Sitä ei toimiteta Ryhtiin, eikä vienti muuta teemaprojektia.
2. **Erot**: kortit, jos teemaprojekteissa on tehty samasta asiasta eri ratkaisut:
   - **Kaksi muunnosta samasta kaavamääräyksestä**: sama ryhmä (kohdetyyppi, otsikko, teksti ja
     kirjaintunnus) on muunnettu projekteissa eri tavoin, esim. toisessa on käyttäjän versio.
     Kortti näyttää kummankin muunnoksen (kirjaintunnus, kaavamääräykset, lisätiedot).
   - **Sama teema kahdessa teemaprojektissa**: valitse, kumman projektin teema otetaan.

   Kunnes valitset, käytetään oletusta: pääteeman projekti tai viimeksi tallennettu. Valitse
   vaihtoehto ja paina **Tallenna valinta**: valinta kirjataan päätöslokiin, ja kaava yhdistetään
   heti uudelleen. Vaiheessa ovat myös aineiston huomiot (esim. kopio eri tekstillä).
3. **Kaava**: kootun kaavan tiedot (nimi, numero, kaavalaji, kunta …) ja **Näytä kansallinen kaava
   kartalla** (versio 0.19.0, yllä). Oletuksena ne tulevat
   pääteeman projektista. Vaihe kertoo teemaprojektit, yleismääräysryhmät teemoittain ja puuttuvat
   kirjaintunnukset. Välilehdellä **Korjaa kokoajana** voit poikkeuksena ratkaista kysymyksiä ja
   muokata kaavamääräysryhmiä; korjaukset säilyvät päivityksessä, mutta pyydä mieluummin
   kaavasuunnittelijaa korjaamaan teemaprojektinsa.
4. **Tarkistus**: *Säännöt ja Syke* (avustajan tarkistus ajan tasalla ja **Tarkista Sykellä**;
   Syken havainnot aiheittain: kaavamääräykset, geometria, kaavan tiedot),
   *Geometria* (tarkistetaan automaattisesti yhdistämisen jälkeen), jossa
   tarkistetaan myös aluevarausten peittävyys koko kaavasta, ja *Ryhti-JSON* (versio 0.18.0): koko
   kaavan tai valitun ryhmän Ryhti-JSON sellaisena kuin se viedään, ja **Kopioi**. Syke tarkistaa
   aluevarausten peittävyyden, päällekkäisyydet ja rajan ylitykset vasta, kun muita havaintoja ei
   ole (GH-04), joten korjausten jälkeen voi tulla uusia havaintoja. Jokainen havainto kertoo
   **Teemaprojekti**-tiedon: geometriassa se on oma sarakkeensa, säännöissä rivin lopussa.
   Kopioiden ja päällekkäisyyksien vuoksi projekteja voi olla useampi. **Lähetä havainnot ja
   palaute…** (versio 0.14.2; ennen *Palaute teemaprojekteille…*) kirjoittaa jokaisen
   teemaprojektin viereen tiedoston `<teemaprojekti>.kokoajalta.json`. Siinä ovat palautteesi
   kaavasuunnittelijalle (*1 Teemaprojektit*) ja työkalun havainnot: projektin kohteiden ja
   ryhmien virheet ja varoitukset, puuttuvat kirjaintunnukset ja kansalliset kaavoitusteemat,
   kortit, joissa valitsit toisen projektin muunnoksen, ja omat korjauksesi. Kohteet yksilöidään
   kaavasuunnittelijan lähteen mukaan (teema, taso ja fid). Tarkista geometria ennen lähetystä,
   niin geometrian havainnot ovat mukana. Ennen kirjoitusta ikkuna näyttää projekteittain
   havaintojen määrän, palautteesi ja sen, korvataanko aiempi; *Ei* peruu. Viestipalkki kertoo,
   mitä lähetettiin, ja tiivistelmä on raportissa (*Havainnot ja palaute teemaprojekteille*). Tämä
   tiedosto on ainoa, jonka kokoaminen kirjoittaa teemaprojektien viereen; itse
   teemaprojekteihin se ei kirjoita.
5. **Vienti**: koordinaattijärjestelmä, kansio, tiedostonimi, Syken validointi, vietävät
   tiedostot ja **Vie**. Ennen vientiä vaihe kertoo muuttuneet ja keskeneräiset teemaprojektit
   ja kortit, joihin et ole vielä valinnut vaihtoehtoa. Rasteilla valitset (versio 0.14.4):
   - **Ryhti-JSON** (`.ryhti.json`): toimitettava kaava, aina mukana.
   - **Raportti** (`_raportti.md` ja `.html`), oletuksena mukana. Kootun kaavan koonti:
     teemaprojektit ja niiden versiot, tarkistukset, Syken tulos (kun validoit viennin
     yhteydessä), havainnot ja palaute teemaprojekteille, korttien valinnat ja korjaukset.
     Raportti on valinnainen asiakirja kaavan aineistoksi.
   - **Arho-kirjasto** (`.arho.yaml`): kootun kaavan kaavamääräysryhmät samassa muodossa kuin
     tekstimuunnoksen viennissä. Ryhmät, joissa on sääntövirheitä, jätetään pois.
   - **Kaavakohdepohjat** (`_pohjat.yaml`): Arhon kaavakohdepohjien kirjasto.

   Vienti ei kirjoita muunnosprojektia: tallenna kokoaminen painikkeella **Tallenna**.

**Päivitä yhdistelmä.** Kun kaavasuunnittelija luovuttaa teemaprojektinsa uudelleen, sen tila
on *muuttunut*. **Päivitä yhdistelmä** (vaiheessa *1 Teemaprojektit*) yhdistää luettelon
projektit uudelleen ja säilyttää valintasi (kortit, kaavan tiedot, kirjaintunnukset ja
korjauksesi). Jos ryhmän muunnos on muuttunut niin, että aiempi valinta ei enää koske sitä,
kortti kysytään uudelleen ja raportti kertoo sen.

**Yhden tekijän kaava.** Kun teet koko kaavan itse, tee se teemaprojektina kaikista teemoista
paneelissa *Teemaprojekti*, tallenna se ja paina kokoamisen paneelissa **Kokoa avoimesta
teemaprojektista**. Kaava kootaan yhdestä projektista, ja sen Ryhti-JSON on sama kuin
komennon `kma kaava`.

**Tallennus.** *Tallenna* tallentaa kootun kaavan omaksi projektikseen (`*.kma.json`).
Teemaprojektien polut tallennetaan myös suhteessa kootun kaavan tiedostoon, joten jaetun kansion
voi siirtää toiseen paikkaan tai koneelle. QGIS-projektin mukana kokoaminen tallentuu nimellä
`<qgis-projekti>.kokoaminen.kma.json` (teemaprojekti nimellä `<qgis-projekti>.kma.json`), ja sen
palautustiedostot ovat kansiossa `…/palautus/kokoaminen`. Jos avaat kootun kaavan
teemaprojekti-paneelissa (tai teemaprojektin kokoamisessa), avustaja tarjoaa sen avattavaksi
oikeassa paneelissa. *Avaa vain kaavan asetukset…* ottaa asetustiedostosta kaavan tiedot, ratkaisut,
linjaukset ja kirjaintunnukset kuten komennon `--asetukset` (tasoja ei).

**Avaimet.** Koottu kaava saa samat kaavan, kohteiden ja ryhmien avaimet kuin sama kaava
yhdessä projektissa: avaimet lasketaan kootun kaavan nimiavaruudessa, ja ryhmän avain
muodostetaan sen sisällöstä (kohdetyyppi, otsikko, teksti ja kirjaintunnus, K-20). Huomaa, että
versiosta 0.11.0 alkaen ryhmien avaimet muodostetaan sisällöstä: aiemmin Arhoon viedyn kaavan
ryhmät tulevat uudelleentuonnissa uusina ryhminä.

Raportissa on kohta *Teemaprojektit ja yhdistäminen*: tiedostot tarkistussummineen ja
teemoineen, yhdistämisen ratkaisut ja huomiot.

Kokeile synteettisellä aineistolla: tee kaksi teemaprojektia asetuksista
`tests/data/teemat/projektit/projekti_a_asetukset.yaml` (Kaupunkirakenne ja Viherverkko) ja
`projekti_b_asetukset.yaml` (Liikennejärjestelmä, kaavanumero 999) ja yhdistä ne. Yhdistetty kaava
on sama kuin kolmen teeman kaava yhdessä projektissa. `projekti_c_asetukset.yaml` (Viherverkko ja
Liikennejärjestelmä) näyttää kortin *Sama teema kahdessa teemaprojektissa*. Komentorivillä
teemaprojekti viedään teeman Ryhti-JSONina tarkistukseen (tiedostonimen loppu `_teema`, ennen
versiota 0.13.3 `_teemaote`), ja sen projektitiedosto yhdistetään:

```powershell
.\.venv\Scripts\kma kaava tests\data\teemat\projektit\projekti_a_asetukset.yaml --ulos work\teemaprojektit --tiedostonimi projekti_a
```

```powershell
.\.venv\Scripts\kma kaava tests\data\teemat\projektit\projekti_b_asetukset.yaml --ulos work\teemaprojektit --tiedostonimi projekti_b
```

```powershell
.\.venv\Scripts\kma kaava yhdista work\teemaprojektit\projekti_a_teema.kma.json work\teemaprojektit\projekti_b_teema.kma.json --ulos work\yhdistetty --asetukset tests\data\teemat\teemat_asetukset.yaml --syke
```

Asetustiedostossa yhdistäjä antaa kaavan tiedot (`kaava`) ja korttien valinnat (`ratkaisut`,
esim. `{tyyppi: KY, otsikko: KESKUSTATOIMINTOJEN ALUE, valinta: projekti_b.kma.json}` tai
`{tyyppi: KT, otsikko: Viherverkko, valinta: projekti_a.kma.json}`).

### Kirjaintunnukset paneeleissa Teemaprojekti ja Kaavan kokoaminen

Ryhti vaatii kirjaintunnuksen ryhmältä, jossa on pääkäyttötarkoitus (tarkistussääntö R-11).
Muille ryhmille (esim. osa-alueet, viivat ja pisteet) tunnus on valinnainen. Kaavan näkymässä
tunnusta **muokataan vain Muokkaa-välilehdellä** (versio 0.14.0). Kentän *Kirjaintunnus* alla on
valinta **Kirjaintunnus koskee**:

- **kaikille ryhmille, joilla on sama otsikko** (oletus): tunnus tallentuu kaavan
  kirjaintunnuksiin otsikolle, ja muunnos antaa sen jokaiselle saman otsikon ryhmälle.
  *Tallenna muutokset* ajaa muunnoksen heti uudelleen, ja tilarivi kertoo tuloksen, esim.
  "Kirjaintunnus tallennettu: LOMA-ASUNTOALUE → RA. Muunnos ajettu, kirjaintunnus puuttuu vielä
  4 ryhmältä."
- **vain tälle ryhmälle**: tunnus tallentuu tämän ryhmän versioon, ja otsikon tunnus jää muille
  ryhmille.

Valinta säilyy tallennetussa projektissa (`.kma.json`, muotoversio 14).

- **Tulkintakysymysten alla** on rivi **Kirjaintunnus** (versio 0.17.2), jossa tunnus näkyy vain luettavana.
  Kun Ryhdin vaatima tunnus puuttuu, rivi on korostettu ja siinä lukee "Kirjaintunnus puuttuu
  (Ryhti vaatii sen)". Ehdotus ja sen peruste näkyvät rivillä (esim. "liite 4, rivi 25
  (Vapaa-ajan asumisen alue)"). **Muokkaa →** avaa Muokkaa-välilehden; puuttuvan tunnuksen
  kohdalla kenttään tulee ehdotus, joka tallentuu vasta, kun painat *Tallenna muutokset*.
- **Kirjaintunnukset aineistosta** (versiosta 0.22.0): kentässä `karttamerkinta_teksti` tai
  `lahtoaineisto_teksti` voi olla tunnuksia, muuta tekstiä ja tyhjiä arvoja. Avustaja arvioi jokaisen arvon
  erikseen: *AP*, *A/V* ja *c-1* ovat tunnuksia, *VOIMALINJAN YHTEYSTARVE* ei ole. Aineiston huomiot kertovat,
  monelleko kohteelle tunnus luettiin ja montako arvoa ohitettiin. Jos arvo on tyhjä, kohde saa tunnuksen
  toiselta kohteelta, jolla on sama määräys. Saman määräyksen eri tunnukset tekevät omat ryhmänsä. Itse
  antamasi tunnus on aina etusijalla. Aiemmin tallennettuun teemaprojektiin kenttä valitaan itse (*1 Teemat*
  → *Kentät*), ja jo annetut vastaukset säilyvät.
- **Ehdotuksen lähteet** järjestyksessä: (1) tässä projektissa samalle otsikolle aiemmin
  annettu tunnus, (2) tuodut asetukset (*Avaa vain kaavan asetukset…*, peruste esim. "tuodut asetukset
  (kaava_asetukset.yaml)"; alla), (3) hyväksytyt muunnokset ja
  (4) vakiomääräysluettelon (liite 4) rivi, jolla on sama kaavamääräyslaji ja kaavataso (esim.
  vapaa-ajan asumisen alue → RA). Sekoittuneen alueen ehdotus on sen pääkäyttötarkoitusten
  liitteen 4 tunnukset järjestyksessä kauttaviivalla yhdistettyinä (esim. *Asumisen ja
  virkistyksen sekoittunut alue* → A/V, *Keskustatoimintojen ja virkistyksen sekoittunut alue* →
  C/V). Liite 4 on vain ehdotusten lähde; tunnus puuttuu siksi, että Ryhti vaatii sen.
- **3 Muunnos**: yhteenvedon alla on painike **Anna puuttuvat kirjaintunnukset (N) →**, joka vie
  taulukon ensimmäiseen puuttuvaan tunnukseen. Taulukko on vain luettava: Ryhdin vaatimat
  tunnukset on korostettu, ja sarakkeessa *Ehdotus* on ehdotus perusteineen. Napsauta riviä, niin
  otsikon ensimmäinen ryhmä avautuu Muokkaa-välilehdelle ehdotuksen kanssa.
  **Käytä kaikkia ehdotuksia…** antaa kaikki ehdotukset kerralla (versio 0.14.1): se näyttää
  ensin tunnuksettomat otsikot ehdotuksineen ja perusteineen, ja kun vastaat *Kyllä*, tunnukset
  tallentuvat kaikille saman otsikon ryhmille (kuten Muokkaa-välilehden oletus) ja muunnos
  ajetaan uudelleen. Painike ei koske otsikoita, joilla on jo tunnus.

Yleismääräysryhmät ovat taulukon *Kirjaintunnukset* lopussa viivalla (–): Ryhdissä niillä ei ole
kirjaintunnusta, eikä riviä muokata.

Tekstimuunnoksessa (*1 Syöte*) kirjaintunnusriviä ei ole, ja tunnus annetaan
syötteessä tai Muokkaa-välilehdellä kuten ennenkin.

### Asetukset tiedostosta (Tallenna vain kaavan asetukset… ja Avaa vain kaavan asetukset…)

Paneeleissa *Teemaprojekti* ja *Kaavan kokoaminen* toiminnot ovat painikkeiden *Tallenna* ja
*Avaa…* nuolivalikoissa (versio 0.17.1; ennen valinta tallennus- ja avausikkunassa). Asetukset ovat uudelleen käytettävä
”resepti” ilman muunnoksen tulosta ja Muokkaa-välilehden muutoksia; ero projektiin on
taulukossa luvussa 9 (*Kaavan tallennus, palautustiedosto ja QGIS-projekti*). Asetustiedosto on
sama YAML, jota komento `kma kaava` lukee (esim. `tests/data/kaava_asetukset.yaml`).

- **Tallenna vain kaavan asetukset…** kirjoittaa nykyiset valinnat tiedostoon (`.yaml`):
  tasot ja kentät, kaavan tiedot, linjausvalinnat, ratkaisut (myös lähes samojen valinnat) ja
  kirjaintunnukset alkuperäisillä otsikoilla. Tasojen polut ovat suhteessa tiedostoon. Jos
  tiedosto on jo olemassa, tallennusikkuna kysyy ennen kuin korvaa sen. Tallennettu projekti pysyy
  ennallaan. Tilarivi kertoo, mitä tallennettiin, esim. "Asetukset tallennettu:
  kaava_asetukset.yaml (7 kirjaintunnusta, 10 ratkaisua, kaavan tiedot, 4 tasoa)". Viennin
  koordinaattijärjestelmää ja vientikansiota ei viedä: `kma kaava` käyttää lähdetasojen
  järjestelmää, ja QGISissa järjestelmä valitaan kokoamisen vaiheessa *5 Vienti*. Tiedostossa ei ole
  API-avaimia.
- **Avaa vain kaavan asetukset…** lukee asetustiedoston (`.yaml`, avautuu aina asetuksina) tai
  tallennetun projektin asetukset (`.kma.json`) ja näyttää yhteenvedon, jossa on rasti
  jokaiselle osalle (tasot, kaavan tiedot, linjaukset, ratkaisut, kirjaintunnukset). Tiedostossa
  voi olla myös vain osa, esim. pelkät kirjaintunnukset toisesta kaavasta. Poista rasti osista,
  joita et halua, ja paina **Ota käyttöön**.
  - Tuonti **ei korvaa omia valintojasi**. Jos olet jo antanut samalle otsikolle toisen
    kirjaintunnuksen tai ratkaisun, omasi jää. Ristiriidat luetellaan, ja tiedoston tunnus näkyy
    Ehdotus-välilehdellä ("Tuoduissa asetuksissa (tiedosto) tunnus on …").
  - Kirjaintunnukset otsikoille, joita kaavassa ei ole, luetellaan tiedoksi. Niitä ei tallenneta,
    mutta ne ovat ehdotuksia, jos otsikko tulee myöhemmin.
  - Tasot otetaan vain, jos ne löytyvät (tiedosto tai projektin taso). Puuttuva taso lisätään
    kartalle tiedostostaan tasoryhmään, jonka nimi on teeman nimi (esim. *Kaupunkirakenne*;
    ryhmä tehdään tasopuun alkuun, versio 0.13.4). Taso, joka on jo QGIS-projektissa, jää
    paikalleen.
  - Lähes samojen valinnat koskevat ryhmien tunnisteita, joten ne sopivat vain samaan
    aineistoon.
  - Jos kaava on jo muunnettu, muunnos ajetaan heti uudelleen, ja tilarivi kertoo tuloksen, esim.
    "Asetukset tuotu: 7 kirjaintunnusta, 10 ratkaisua. Muunnos ajettu, kirjaintunnus puuttuu
    vielä 0 ryhmältä." Muuten valinnat odottavat muunnosta (*2 Määräykset → Muunna ja
    tarkista*).

Viety tiedosto toimii myös komentorivillä: `kma kaava <tiedosto> --ulos <kansio>`.

### Yleismääräykset aluerajaustasolta

Kaavan yleismääräykset luetaan aluerajaustason kentistä: yksi otsikkokenttä ja yksi
tekstikenttä, joista tulee yksi yleismääräysryhmä koko kaava-alueelle. Ryhmää ei liitetä
kaavakohteisiin. Teksti muunnetaan kuten tekstimuunnoksen *YLEISMÄÄRÄYKSET*-lohko: linjaus L-03
päättää, pilkotaanko teksti kappaleittain, ja osaa alueista koskevasta lauseesta kysytään (L-05).

- Kentät päätellään nimestä, jos niitä ei ole valittu: nimessä *yleismääräys* ja *otsikko* tai
  *teksti* (esim. `yleismaaraykset_otsikko`, `yleismaaraykset_teksti`). Raportin luku
  *Yleismääräykset* kertoo käytetyt kentät, ja komentorivi kertoo, mitkä kentät se päätteli.
- Asetustiedostossa kentät ovat `aluerajaus`-kohdassa:

  ```yaml
  aluerajaus:
    tiedosto: kaavarajaus.gpkg
    nimikentta: kaavan_nimi
    numerokentta: kunnan_kaava_nro
    yleismaaraysotsikkokentta: yleismaaraykset_otsikko
    yleismaaraystekstikentta: yleismaaraykset_teksti   # '' = ei yleismääräyksiä
  ```

- Ilman otsikkoa ryhmän otsikoksi tulee *Yleismääräykset*. Tyhjä tai hylätty ryhmä jätetään
  viennistä pois, ja siitä tulee varoitus R-36.
- Kaavakohdepohjiin yleismääräykset eivät tule, koska Arhon kirjastoissa ei ole yleismääräyksiä.
- **Paneelissa** *Teemaprojekti*:
  - *1 Teemat*: rajaussolun valikossa *Kentät…* ovat *Yleismääräysten otsikko* ja
    *Yleismääräysten teksti*. Ne päätellään nimestä, kun teema tehdään. Valitse *(ei valittu)*
    tekstikenttään, jos teemalla ei ole yleismääräyksiä. Valinta tallentuu projektiin ja
    asetuksiin. Monen teeman aineistossa jokaisen teeman yleismääräyksistä tulee oma ryhmä.
  - *2 Määräykset*: taulukon viimeiset rivit ovat yleismääräysryhmät (kohdetyyppi
    *Yleismääräys*, kohteita *koko kaava-alue*, teemaa kohden yksi). Kun valitset rivin, teeman
    rajaus valitaan kartalla ja ryhmä vaiheessa *3 Muunnos*. Yhteenveto kertoo, mistä
    kentistä yleismääräykset tulevat.
  - *3 Muunnos*: ryhmää muokataan välilehdellä *Kysymykset ja muokkaus* → *Muokkaa* kuten
    muitakin ryhmiä.
  - Kokoamisen vaihe *3 Kaava*: lomakkeen alla kerrotaan yleismääräysryhmät ja niiden
    lähdekentät.

### Kaavamääräysryhmän muokkaus (Muokkaa)

*2 Ehdotus* → valitse yksikkö → välilehti **Muokkaa**. Välilehti on Arhon
kaavamääräysryhmälomakkeen kaltainen. Osat ovat allekkain, koska telakka on kapea. Lähtökohta
on avustajan ehdotus (tai aiemmin tallentamasi käyttäjän versio). Rakenne voi tulla mistä
tahansa: liitteestä 4, koodin nimestä, sanastosta tai omasta kaavamääräyslajin valinnasta.
Jokainen muutos tarkistetaan heti. Muutokset tulevat voimaan, kun painat **Tallenna
muutokset**. Uudelleenajoa ei tarvita.

1. **Ryhmän tiedot**: *Otsikko*, *Kirjaintunnus* ja *Tyyppi* (aluevaraus, osa-alue, viiva tai
   piste). Tyyppi johdetaan geometriasta sekä pääkäyttötarkoituksesta tai osa-alueesta. Kun
   vaihdat tyypin, myös geometria ja lisätieto vaihtuvat: aluevarauksella on pääkäyttötarkoitus,
   osa-alueella osa-alue, viivalla ja pisteellä ei kumpaakaan. Kaavassa tyyppi tulee tason
   kohdetyypistä. Jos aluevaraukselta puuttuu pääkäyttötarkoitus, haku näyttää vain siihen sopivat
   koodit. Voit tallentaa ryhmän ilman sitä, mutta ryhmä jää avoimeksi. *Lähde* näyttää lähteen otsikon ja tunnuksen
   vertailuna. Paneeleissa *Teemaprojekti* ja *Kaavan kokoaminen* muutettu kirjaintunnus tallentuu samaan
   paikkaan kuin vaiheen *3 Muunnos* taulukossa: se koskee kaikkia saman otsikon ryhmiä, ja
   tallennus ajaa muunnoksen uudelleen (alla, *Kirjaintunnukset kaavan näkymässä*).
   Tekstimuunnoksessa tunnus koskee vain tätä ryhmää, kuten ennenkin.
2. **Kaavamääräykset** kortteina. Kortin otsikossa on kaavamääräyksen nimi ja koodi, ja
   ensimmäisessä muussa kuin sanallisessa määräyksessä merkintä *(päämääräys)*. **✕** poistaa
   kaavamääräyksen, ja **sen lisätiedot poistuvat mukana**.
3. **Lisätiedot kortin sisällä**: kortin rivit (•) ovat sen kaavamääräyksen lisätietoja, ja ✕
   poistaa lisätiedon. **+ Lisätieto** avaa lisäyksen juuri sille kaavamääräykselle. Kirjoita
   hakusana (esim. "osuus"), valitse listasta (kuvaus näkyy alla) ja anna arvo:
   - **koodi** (*käyttötarkoituskohdistus*, *poisluettava käyttötarkoitus*): kaavamääräyslaji
     listasta;
   - **luku** (*käyttötarkoituksen osuus kerrosalasta* % tai k-m2, *osuus rakennustilavuudesta*
     % tai m3, *osuus maapinta-alasta* %): positiivinen kokonaisluku, yksikkö kentän vieressä;
   - **aikaväli** (*väliaikainen määräys*), **valinnainen**: rastita **Anna aikaväli**, jos
     haluat antaa alkamis- ja päättymispäivän.

   Paina **Lisää**. Saman lisätiedon uusi arvo korvaa vanhan. **Sulje** sulkee lisäyksen.
   Suureelle tarjotaan koodiston Suure-määrityshierarkian lisätiedot (esim.
   *käyttötarkoituskohdistus*); Ryhti hyväksyy muutkin. Määräaikaiselle kaavamääräykselle
   tarjotaan ensimmäisenä *väliaikainen määräys*. Lisätieto, jolle koodisto antaa arvon, kannattaa
   antaa arvon kanssa: ilman arvoa Ryhti hyväksyy sen, mutta telakka näyttää ristiriidan RK-03.
4. **Suure** (esim. *Sallittu kerrosala*): kortissa on arvokenttä yksikköineen. Arvotyyppi ja
   yksikkö ovat samat kuin Arhossa (esim. `k-m2`). Korjaa tekstin numeroarvosta tehty arvo tai
   anna arvo käsin lisätylle suureelle ja paina **Aseta**.
5. **Sanallinen määräys**: teksti näkyy lähteen mukaisena eikä ole muokattavissa, eikä
   sanallista määräystä voi poistaa. **Laji** (sanallisen määräyksen lajit, esim.
   *Kehittämisperiaate*): hae ja valitse listasta, jolloin laji lisätään heti (versiosta 0.21.1), ja poista
   ✕:llä. Puuttuva
   laji on sääntövirhe, ja sen voi korjata tässä. **Kaavamääräyslaji** (esim. *Sanallinen
   määräys* tai *Suunnittelumääräys*) valitaan sanallisten lajien joukosta.
6. **Suositukset** näkyvät lähteen mukaisina ja lukittuina. Määräys/suositus-jako ratkaistaan
   tulkintakysymyksellä *Määräys vai suositus?*.
7. **Lisää kaavamääräys**: kirjoita hakusana (esim. "asumisen"), valitse listasta ja paina
   **Lisää kaavamääräys**. Haku on sama kuin kysymyskortissa: koodiston ryhmät, kohteen geometrialle
   sopivat koodit ensin, tarkemmat koodit avattavina ja kuvaus listan alla. Mukana ovat kaavatason
   koodit, myös suureet ja rajoitukset.
   Muun kuin aluevarauksen voi lisätä aluevaraukseen: Ryhti vaatii vain, että aluemaisella
   kohteella on vähintään yksi pääkäyttötarkoitus tai osa-alue (R-08).
8. **Tarkistus**: *✔ ei virheitä* tai virheiden, varoitusten ja huomioiden määrä sekä
   *⇄ Ryhdin ja koodiston ristiriitoja n (eivät estä vientiä)*. Viestit näkyvät sen kortin
   kohdalla, jota ne koskevat, ja koko ryhmää koskevat viestit tarkistuksen alla. Ristiriidan
   rivi alkaa ⇄-merkillä ja tunnuksella (esim. *RK-02*).
9. **Ero ehdotukseen** luettelee, mitä muutit avustajan ehdotukseen nähden (esim. *+ kaavamääräys
   ”Asumisen alue”*, *”Sanallinen määräys”: + laji ”Kehittämisperiaate”*).
10. **Perustelu** (valinnainen) tallentuu versioon ja näkyy perusteluissa ja raportissa.
11. **Tallenna muutokset** (tähti * kertoo tallentamattomista muutoksista) tallentaa
    **käyttäjän version**. Tulos näkyy heti välilehdillä *Ehdotus* ja *Tekniset tiedot* ja yksikkölistan
    tilakuvakkeessa. **Peru** hylkää tallentamattomat muutokset. **Palauta ehdotus** poistaa
    käyttäjän version, ja avustajan ehdotus on taas tulos (kysytään ensin).

**Käyttäjän versio**:

- Versio on koko muokattu ryhmä, samaan tapaan kuin Arho tallentaa ryhmän. Siihen kuuluvat
  otsikko, tunnus, tyyppi sekä kaavamääräykset arvoineen ja lisätietoineen. Sanallisesta
  tekstistä tallentuu vain kohta lähdetekstissä, joten teksti tulee aina lähteestä.
- Versio tallentuu muunnosprojektiin ja säilyy uudelleenajoissa: avustaja muuntaa ja kysyy kuten
  ennen, mutta tulos on versiosi. Avustajan ehdotus säilyy vertailuna. Jos ehdotus muuttuu
  myöhemmin (esim. vaihdat linjausta), Muokkaa-välilehti kertoo sen, ja *Ero ehdotukseen*
  näyttää eron.
- Jos **lähdeteksti muuttuu** (esim. korjaat syötettä), versiota ei käytetä automaattisesti.
  Valitse **Käytä silti**, jolloin rakenne otetaan versiosta ja sanallinen teksti uudesta
  lähteestä, ja tallenna. Voit myös jatkaa avustajan ehdotuksesta.
- Versio ratkaisee ryhmän rakennetta koskevat tulkintakysymykset (esim. *Koodistosta puuttuu
  sopiva koodi*, *Millaisella kohteella merkintä esitetään?*). Muihin kysymyksiin vastataan kuten ennen.
- Muokkaus koskee vain tätä merkintää. Numeroidut alakohdat eivät peri yläkohdan versiota, vaan
  niitä muokataan erikseen.

**Väliaikainen määräys ja rajoitukset**: väliaikainen määräys kuuluu aina yhdelle
kaavamääräykselle, sen kortille. Koodiston mukaan se kertoo, että juuri se kaavamääräys on
väliaikainen. Määräaikaisille kaavamääräyksille (*määräaikainen rakentamisrajoitus*,
*määräaikainen kielto rakennuksen rakentamiseksi*) Ryhti vaatii sen (virhe R-14). Muulla
kaavamääräyksellä se saa huomion R-22: tarkista, että kaavamääräys on voimassa vain määräajan.
Puuttuva aikaväli on Ryhdin ja koodiston ristiriita RK-02: Ryhti hyväksyy sen, mutta koodisto
ohjaa antamaan alkamis- ja loppumispäivän.

Rajoitusmerkinnät (*rr*, *mrr*, *tr*) ovat Ryhdissä sanallisia kaavamääräyksiä. Siksi
rajoituksen kortissa on lähdeteksti, *Laji* ja *+ Lisätieto*, esimerkiksi *Määräaikainen
rakentamisrajoitus (päämääräys)* + *Osa-alue* + *Väliaikainen määräys* + laji
*Rakentamismääräys*. Syke hyväksyi tämän rakenteen 30.11.2026.

**Kielimallin ehdotukset** (Tekstimuunnoksessa, kun kielimalli on valittu ikkunassa *Asetukset…*):

- **Pyydä kielimallin ehdotus** lähettää valitun ryhmän kielimallille tallennettuna käyttäjän
  versiona. Kustannusarvio näytetään ensin (luku 5). Tallenna tai peru muutokset ennen
  pyyntöä.
- Vastaus ei korvaa versiotasi. Erot näkyvät kohdassa *Kielimallin ehdotukset*: puuttuva
  lisätieto, sanallisen määräyksen laji, kaavamääräys tai tulkintakysymys. **Ota käyttöön**
  lisää ehdotuksen muokattavaan ryhmään, ja **Hylkää** jättää sen pois. Tallenna lopuksi.
  *Huomautus* (esim. kielimalli ei ehdottanut lisäämääsi kaavamääräystä) on tiedoksi.
- Saman version uusi pyyntö käyttää aiemman vastauksen ilman kustannusta.
- Arvot (luvut, aikavälit) ovat aina sinun: kielimalli ei ehdota niitä.

Arho-kirjastoon viedään luvut ja arvovälit. Aikaväli ei siirry Arho-kirjastoon, koska
kirjastomuodossa ei ole aikavälikenttää; Ryhti-JSONissa se on mukana (luku 8).

### Linjaukset (ikkuna Asetukset…, ennen 0.21.0 Linjaukset…)

Linjaukset ovat tulkintaperiaatteita, joita avustaja noudattaa muunnoksessa, esimerkiksi
säilytetäänkö lähteen kirjaintunnus. Ne valitaan ikkunan **Asetukset…** välilehdellä *Linjaukset* (*Lisäosat →
Kaavamääräysavustaja → Asetukset…*, työkalupalkki tai Tekstimuunnoksen *1 Syöte* -välilehden
painike *Asetukset…*). Valinnat ovat **oletuksia kaikille paneeleille** (Tekstimuunnos,
Teemaprojekti, Kaavan kokoaminen), ja ne säilyvät QGISin asetuksissa. Jokaisesta linjauksesta
näet selitteen, valinnan ja sen **vaikutuksen**.

- Ikkunassa näkyvät *Sanallisen tekstin pilkkominen*, *Kirjaintunnukset* ja *Ryhmän otsikko*.
  Harvemmin tarvittavat (*Muunnoksen yksikkö*, *Sanallisen määräyksen tyyppi*, *Tiettyjä
  alueita koskevat yleismääräykset*) ovat kohdan **Lisää** takana. Linjauksia, joissa on vain
  yksi käytettävissä oleva vaihtoehto (*Rakenteistamisen laajuus*, *Paikkasidonnaiset
  numeroarvot*), ei näytetä; niissä on aina suositus.
- Oletuksena on suositeltu vaihtoehto (*suositus*); **Palauta suositukset** palauttaa kaikki.
  Vain suosituksesta poikkeavat valinnat kirjataan muunnokseen ja raporttiin käyttäjän
  valintoina; ne näkyvät myös kysymyskorteissa.
- Avatun projektin omat valinnat säilyvät. Jos muutat oletusta, kun paneelissa on avoin
  muunnos, jonka valinta poikkeaa uudesta oletuksesta, ikkuna kysyy, käytetäänkö muutosta myös
  siinä. *Kyllä* ajaa muunnoksen uudelleen (ratkaisut ja muokkaukset säilyvät); *Ei* jättää
  avoimen muunnoksen ennalleen, ja oletus koskee seuraavaa uutta muunnosta (*Uusi*).
- Yksittäisen muunnoksen linjauksen voi vaihtaa kysymyskortista (*Vaihda linjaus ja aja
  uudelleen*); oletukset eivät silloin muutu. Tekstimuunnoksen *1 Syöte* -välilehdellä
  yhteenvetorivi kertoo, ovatko tämän muunnoksen linjaukset suosituksessa vai mitä on muutettu.
- **Lukittu** 🔒 linjaus on Tampereen päätös: valintaa ei voi muuttaa, ja ikkuna kertoo, kuka
  päätti ja milloin. Tällä hetkellä yksikään linjaus ei ole lukittu.
- Linjauksen kysymys näkyy työkaluvihjeessä, kun viet hiiren linjauksen nimen päälle.
- Kaavakohteita ei tehdä tekstistä: Tekstimuunnos tekee kaavamääräysryhmät, ja kaavamerkinnät
  muunnetaan paikkatietoaineistosta paneelissa *Teemaprojekti* (painike *Siirry Teemaprojektiin*).
- *Ryhmän otsikko* (L-15) koskee versiosta 0.5.0 alkaen kaikkia ryhmiä: oletuksena lähteen
  otsikko säilyy myös ryhmässä, jossa ei ole sanallista määräystä (esim. *Hautausmaa*), ja
  vakiomääräysluettelon otsikko (*Hautausmaa-alue*) näkyy perusteluissa. Valinta *liitteen 4
  otsikko* ottaa luettelon otsikon. Ryhti ei rajoita otsikkoa.

## 8 Vienti ja validointi

*3 Vienti*: valitse kansio ja tiedostonimen alku, rastita muodot ja paina **Vie**.

- **Tiedostonimen alku** ehdotetaan ehdotuksen ensimmäisen kaavamääräysryhmän otsikosta (tai
  kirjaintunnuksesta) tämän päivän päivämäärän jälkeen, esim.
  `20261220_Pientalovaltainen_asuntoalue`. Ehdotus päivittyy jokaisen muunnoksen jälkeen, ellet ole
  kirjoittanut nimeä itse.
- **Päivämäärä tiedostonimen alussa** (`vvvvkkpp_`, versio 0.13.4): kaikki ehdotetut nimet
  vienneissä (Ryhti-JSON, teeman Ryhti-JSON, raportti, Arho-YAML), *Tallenna nimellä…*, asetusten
  vienti ja kaavakohdepohjakirjaston tallennus alkavat päivämäärällä. Jos nimi alkaa jo
  päivämäärällä, se vaihdetaan tämän päivän päivämääräksi, myös kun tallennat aiemmin tallennetun
  projektin uudella nimellä (korjattu 0.20.2). Teemaprojektin tavallinen tallennus ja
  luovutus samaan tiedostoon pitävät nimen, jotta kokoajan luettelossa sama teemaprojekti ei
  ole kahdesti.
- Vienti **ei korvaa** olemassa olevia tiedostoja: jos kansiossa on jo samannimisiä, nimeen
  lisätään juokseva numero (`…_2`, `…_3`), ja tulos kertoo sen. Valinta *Korvaa samannimiset
  tiedostot (kysytään ensin)* korvaa ne, kun vahvistat; *Ei* peruu viennin.

| Tiedosto | Sisältö |
|---|---|
| `<nimi>.kma.json` | muunnosprojekti: syöte, ehdotukset, perustelut, ratkaisut ja kielimallin vastaukset; avaa myöhemmin *1 Syöte → Avaa…* -painikkeella |
| `<nimi>_raportti.md` / `.html` | muunnosraportti kaavoittajan kielellä |
| `<nimi>.ryhti.json` | Ryhti-JSON: kaavamääräysryhmät ja yleismääräysryhmät (sama kuin välilehdellä *Tekniset tiedot*) |
| `<nimi>.arho.yaml` | valinnainen Arhon kaavamääräysryhmäkirjasto (ryhmät, joissa on sääntövirheitä, jätetään pois, ellei toisin valita); luvut ja arvovälit yksiköineen, ei aikavälejä |
| `<nimi>_hyvaksyttavat.yaml` | valinnainen ehdotus hyväksytyiksi muunnoksiksi: käyttäjän versiot linjauksista vastaavan hyväksyttäviksi (alla) |

**Arho-kirjasto ja aikaväli**: Arhon kirjastomuodossa on kentät luvulle ja arvovälille
(`numeric_value`, `numeric_range_min`, `numeric_range_max`, `unit`), mutta ei aikavälille.
Väliaikaisen määräyksen aikaväli jätetään siksi pois kirjastosta (lisätieto itse on mukana).
Vienti kertoo sen tuloksessa (*Huomautus: Väliaikainen määräys: aikaväli … ei siirry
Arho-kirjastoon …; Ryhti-JSONissa se on mukana*), ja sama tieto on raportin kohdassa
*Arho-kirjasto* ja kirjaston kuvauksessa. Ryhti-JSONissa aikaväli on mukana.

Yksiköt kirjoitetaan kuten Arhossa ja koodistojen kuvauksissa: `k-m2`, `m3`, `%` ja
tehokkuusluvulle `k-m2/m2`. Tekstistä tunnistetaan edelleen sekä `k-m²` että `k-m2`. Syken
testiympäristö hyväksyi nämä yksiköt 29.11.2026; Ryhti ei tarkista yksikön kirjoitusasua.

Paikallinen Ryhti-skeematarkistus jää QGISissa tekemättä, koska `jsonschema`-paketti
puuttuu; tämä ei ole virhe (ks. T-15, jos haluat sen). **Validoi Sykellä**
lähettää ryhmät (enintään valittu määrä) Syken julkiseen validointirajapintaan synteettisenä
testikaavana; kaavatason havainnot suodatetaan pois. Hyväksytty ryhmä näkyy muodossa *✔ …:
Ryhti hyväksyi ryhmän, ei havaintoja*. Havainto näytetään selkokielisenä, ja Ryhdin
sääntötunniste on sulkeissa. Tarvitset Syken avaimen (luku 2).

Jokaisen ryhmän alla on kohta **Syke ja paikallinen tarkistus** (ADR-0024):

- *Sama tulos*: Syke ja avustajan säännöt ovat samaa mieltä (esim. molemmat hylkäävät
  puuttuvan kirjaintunnuksen).
- *Tunnettu ristiriita RK-nn*: Syke hyväksyy, kuten ristiriitaluettelossa kerrotaan, vaikka
  koodisto rajaa muodon pois. Ei toimenpiteitä.
- *Tuntematon ero*: Syke hylkää jotain, mitä avustaja ei huomannut, tai avustaja antaa virheen,
  jota Syke ei palauttanut. Kohta on otsikolla *… ovat eri mieltä*, ja sen alla on **ehdotus
  ristiriitaluetteloon** kehittäjälle. Kirjaa tapaus palautteeseen (`palaute_vaihe3.md`):
  kopioi ehdotus ja kerro ryhmä. Ryhdin tulos ratkaisee.
- *Ristiriita on muuttunut*: Syke hylkää muodon, jonka luettelon mukaan Ryhti hyväksyy (Ryhti on
  päivittynyt). Kirjaa tämäkin palautteeseen.

Komentorivillä `kma validate <projekti>.kma.json --syke` tulostaa saman vertailun, ja
`kma validate` ilman Sykeä luettelee ristiriidat erikseen sääntövirheistä.

### Kaavan geometria (kokoamisen vaihe 4 Tarkistus, välilehti Geometria, versio 0.9.1)

Ryhti hylkää kaavan, jos sen geometriassa on virheitä. Paneelin *Kaavan kokoaminen* vaiheen
*4 Tarkistus* välilehti **Geometria** tarkistaa vietävät geometriat ennen kuin lähetät kaavan
Ryhtiin (ADR-0025, osa 4C; Teemaprojekti-paneelissa ei ole välilehteä versiosta 0.18.0):

| Sääntö | Tarkistus |
|---|---|
| R-32 | aluevaraukset peittävät kaava-alueen (ei aukkoja). Ei vaiheyleiskaavassa: Ryhti ei sovella sääntöä siihen, ja välilehti kertoo sen |
| R-33 | aluevaraukset eivät ole päällekkäin |
| R-34 | kohteet ovat aluerajauksen sisällä |
| R-35 | geometria on kelvollinen (esim. ei itseleikkausta) |

Raja on sama kuin Syken testiympäristössä: alle 1 cm:n rako, päällekkäisyys tai ylitys
hyväksytään. Tarkistus tehdään itsestään **muunnoksen jälkeen** ja **ennen vientiä**, ja
**Tarkista geometriat** tekee sen heti.

- **Luettelo**: kohde (`taso/fid`, aukolle *(aluerajaus)*), kuvaus ja lähde (*avustaja* tai
  *Syke*). Virherivit ovat punaisia. Kun valitset rivin, kohde valitaan lähdetasolla, kartta
  siirtyy virheeseen ja rivin koko kuvaus ja sääntö näkyvät luettelon alla.
- **Kartta**: *Näytä virheet kartalla* lisää projektin alkuun ryhmän **Ryhti-tarkistus**, jossa
  ovat väliaikaiset tasot *alueet* (aukot, päällekkäisyydet, ylittävät osat), *viivat* ja
  *pisteet* (esim. itseleikkauksen kohta). Uusi tarkistus korvaa tasot. Tasoja ei tallenneta
  projektiin, ja ne poistuvat, kun tyhjennät ruudun.
- **Moniosainen aluevaraus**: Ryhti hylkää sen peittävyystarkistuksessa (GH-01), joten vienti
  jakaa sen osiin. Välilehti kertoo, mitkä kohteet jaettiin. Lähdetasoa ei muuteta.
- **Korjaa viennissä…** (kelvottomat geometriat, R-35): näet muutokset kohteittain (pinta-ala ja
  osien määrä ennen ja jälkeen), ja korjatut geometriat näkyvät kartalla tasolla
  *korjausehdotukset*. Suositellut korjaukset on valmiiksi valittu; jos pinta-ala muuttuu enemmän kuin
  1 cm:n kaistale reunalla tai osia katoaa, tarkista korjaus ennen kuin hyväksyt sen. Hyväksytty korjaus
  tallentuu projektiin ja käytetään jokaisessa viennissä. **Lähdetasoa ei muuteta.** Kun kohteen
  geometria muuttuu lähdetasolla, hyväksyntä raukeaa ja korjaus kysytään uudelleen.
- **Korjaus käsin QGISissa**: Processing-työkalu *Tarkista kelvollisuus* (`qgis:checkvalidity`)
  näyttää virheet, *Korjaa geometriat* (`native:fixgeometries`) tekee korjatun tason, ja
  *Geometrian tarkistin* (Vektori → Geometrian tarkistin) korjaa lähdetason kohde kohteelta.
  Kun olet muuttanut lähdetasoa, **kokoa ja muunna kaava uudelleen** (*2 Määräykset*). Tarkistus
  käyttää muunnoksessa luettuja geometrioita.
- **Syke**: kun tarkistat tai viet kaavan Syken validoinnilla (*Tarkista Sykellä* tai kokoamisen
  *5 Vienti*), Syken geometriahavainnot tulevat
  samaan luetteloon lähteenä *Syke* ja kohdistuvat samoihin kohteisiin. Jos Syke löytää
  kelvottoman geometrian, se ei tarkista topologiaa lainkaan (GH-03): korjaa ensin R-35.

Vientivaiheen yhteenvedossa on rivi *Geometria: virheitä N (ks. Geometria)*. Rivi on
linkki välilehdelle, ja sama osa on raportissa (*Geometria ja topologia*).

### Muokkauksesta oppiminen

Kun korjaat ryhmän Muokkaa-välilehdellä, korjaus koskee vain tätä muunnosta. Jotta samaa ei
tarvitse korjata uudelleen, avustaja kokoaa korjauksista ehdotuksia tietopohjaan:

- **Ehdotus hyväksytyiksi muunnoksiksi** (vientivalinta, `<nimi>_hyvaksyttavat.yaml`): kaikki
  käyttäjän versiot, joissa ei ole sääntövirheitä. Tiedostossa on jokaisen ryhmän rakenne ilman
  sanallista tekstiä sekä tarkistusta varten kommentteina lähdeteksti, rakenne selkokielellä ja
  tekemäsi muutokset. Vienti kertoo, jos ryhmää ei ehdoteta (esim. sääntövirhe tai sama otsikko
  eri rakenteella).
- **Hyväksyntä**: linjauksista vastaava tarkistaa tiedoston ja hyväksyy valitut ryhmät
  (`python tools\approve_conversions.py <tiedosto> --hyvaksyja yleiskaavoitus`). Ne lisätään
  tiedostoon `knowledge/org/tampere/hyvaksytyt.yaml`, ja tietopohja rakennetaan uudelleen.
  Hyväksyjäksi kirjataan yksikkö tai rooli, ei henkilön nimeä.
- **Seuraavalla kerralla** sama otsikko ja kirjaintunnus muuntuvat samalla kaavatasolla suoraan
  hyväksytyn mukaisesti korkealla varmuudella (perustelu *Tampereen hyväksymä muunnos*). Jos
  lähdeteksti on eri, rakenne tulee hyväksytystä, mutta sanallisen määräyksen lajit tulevat
  sanastosta ja varmuus on keskitaso. Tarkista silloin arvot ja lajit.
- Jos olet jo tallentanut ryhmästä käyttäjän version, Muokkaa-välilehti kertoo, kun avustajan
  ehdotus vastaa sitä. Silloin voit palauttaa ehdotuksen (*Palauta ehdotus*).

**Muunnosraportin luku *Muokkaukset ja oppiminen***:

- *Mittari*: kuinka moni ryhmä muunnettiin sellaisenaan ja kuinka moni muokattiin. Taulukot
  näyttävät rakenteen lähteen (vakiomääräysluettelo (liite 4), hyväksytty muunnos, koodien nimet, sanasto,
  käyttäjän ratkaisu, kielimalli) ja muutosten lajit, esim. *lisätieto lisätty* tai
  *sanallisen määräyksen laji lisätty*. Suuri muokattujen osuus jossakin lähteessä kertoo,
  mitä tietopohjassa kannattaa parantaa.
- *Ehdotukset sanastoon*: toistuvat korjaukset (vähintään kahdessa ryhmässä), esim. otsikon alun
  sana, jonka lisäsit aina lisätiedoksi, tai sanallisen määräyksen laji, jonka lisäsit tai
  poistit. Kehittäjä päättää sanaston muutoksista.
- *Ehdotukset hyväksytyiksi muunnoksiksi*: ryhmät, jotka viennin ehdotustiedostoon tulisi.

CSV-raportissa on sarakkeet `rakenteen_lahde`, `muokattu`, `muutokset` ja `ristiriidat`. Komentorivillä
`kma learn <projekti>.kma.json [toinen.kma.json …] [--sanasto ehdotukset.yaml]` kokoaa saman
usealta muunnokselta ja kirjoittaa ehdotuksen hyväksytyiksi muunnoksiksi.

### Kaavakohdepohjat Arhoon

Arhon **kaavakohdepohja** on kaavakohde ilman geometriaa: kohdetaso (Aluevaraus, Osa-alue,
Viivat, Pisteet), maanalaisuus, nimi, kuvaus ja yksi tai useampi kaavamääräysryhmä. Avustaja
tekee, tarkistaa ja tallentaa pohjat Arhon kirjastomuodossa (ADR-0026) Tekstimuunnoksen välilehdellä
*Arhon kaavakohdepohjat* (versio 0.8.6; ennen 0.21.0 *Kaavakohdepohjat*) tai komentorivillä (versio 0.8.0). Kirjastotiedosto on
pohjien ainoa tallennusmuoto; muunnosprojekti ei muutu.

#### Välilehti *Arhon kaavakohdepohjat*

- **Avaa kirjasto…** avaa Arhon kaavakohdepohjakirjaston (muodot 1 ja 2). Jos tiedosto on
  kaavamääräysryhmäkirjasto (esim. *3 Vienti* → *Arho-kirjasto*), avustaja kertoo sen eikä avaa
  sitä kirjastona: sen ryhmät tulevat *Lisää ryhmä…* -luetteloon. Tuntematon koodi ei estä
  avaamista: pohja näytetään merkillä ⛔ ja koodi nimetään.
- **Uusi kirjasto** kysyy nimen, jolla kirjasto näkyy Arhossa. Nimen voi muuttaa kentässä
  *Kirjaston nimi*.
- **Pohjat** on ryhmitelty kohdetyypeittäin kuten Arhon *Uusi kaavakohde* -telakassa. Merkki
  kertoo tarkistuksen tuloksen: ✔ läpäisee, ✖ Ryhdin sääntövirhe, ⚠ varoitus, ⇄ Ryhdin ja
  koodiston ristiriita, Ⓐ Arho-huomio, ⛔ estää tallennuksen. **Uusi pohja**, **Kopioi** ja
  **Poista** muokkaavat luetteloa.
- **Tee pohjat muunnoksesta…** tekee nykyisestä muunnoksesta (tekstimuunnos tai *Kaava
  aineistosta*) pohjan kutakin kohdetyyppiä ja ryhmää kohden, ja valitset rasteilla, mitkä
  lisätään. Nimi on kirjaintunnus ja otsikko. Luettelossa ovat kaikki ryhmät (versiosta 0.8.7).
  Keskeneräiset eivät ole valmiiksi valittuina: ryhmät, joissa on sääntövirheitä, ja ryhmät,
  joilla ei vielä ole kaavamääräyksiä (kaavamääräyslaji ratkaisematta). Kirjastossa jo olevat
  pohjat eivät myöskään ole valittuina. Syy näkyy rivillä suluissa. Kun ratkaiset kysymyksiä
  *2 Ehdotus* -välilehdellä ja teet pohjat uudelleen, valmiiksi valittuina ovat vain uudet
  valmiit pohjat. Ilman avointa kirjastoa syntyy uusi.
- **Pohja**: nimi, kuvaus, kohdetyyppi ja maanalaisuus (oletus *02 Maanpäällinen*). Kohdetyypin
  vaihto tarkistaa pohjan heti uudelleen, ja pohjan alla kerrotaan, mitä pitää muuttaa (esim.
  pisteellä ei saa olla pääkäyttötarkoitusta). Avustaja ei poista lisätietoja itse. Jos
  kirjastossa on tuntematon kohdetaso tai maanalaisuuskoodi (⛔), kenttä on tyhjä ja arvo säilyy
  nimeä muokattaessa. Kun valitset oikean arvon, tallennuksen esto poistuu.
- **Ryhmät**: **Lisää ryhmä…** näyttää ryhmät lähteineen: nykyinen muunnos, avattu kirjasto ja
  luetut ryhmä- tai pohjakirjastot (dialogin *Avaa kirjasto…*). Ryhmä kopioidaan pohjaan
  kokonaisena, kuten Arho tekee. Ryhmää ei muokata pohjassa: muuta sitä lähteessään (esim.
  *Muokkaa*-välilehdellä) ja lisää uudelleen, tai poista ryhmä (**Poista ryhmä**) ja lisää toinen.
  ↑ ja ↓ vaihtavat järjestystä.
- **Sama ryhmä monessa pohjassa** (versio 0.8.8): Arho kopioi ryhmän jokaiseen pohjaan, joten
  muutos yhteen pohjaan ei näy muissa. Kun lisäät ryhmän, jolla on sama kirjaintunnus ja otsikko
  kuin kirjaston jonkin pohjan ryhmällä mutta eri sisältö (esim. muutettu *Muokkaa*-välilehdellä),
  avustaja kertoo pohjat ja kysyy: **Kyllä** korvaa vanhan ryhmän kaikissa näissä pohjissa samalle
  paikalle ja lisää ryhmän tähän pohjaan, **Ei** lisää sen vain tähän pohjaan, **Peruuta** ei lisää.
- **Vain yksi pääkäyttötarkoitus** (versio 0.8.8): pohjassa saa olla vain yksi ryhmä, jolla on
  pääkäyttötarkoitus. Ryhti hylkää kohteen, jolla on kaksi (Syken testiympäristö 14.12.2026,
  sääntö R-31). Yhdistelmäpohjaan (esim. aluevaraus ja suojelumääräys) lisätään siksi yksi
  aluevarausryhmä ja muita ryhmiä ilman pääkäyttötarkoitusta. Pohjan alla kerrotaan, mitkä ryhmät
  ovat ristiriidassa.
- **Tarkistus**-rivi kertoo pohjan tilan; **Näytä** näyttää tuloksen selkokielellä.
- **Tallenna** kirjoittaa kirjaston tiedostoonsa; ensimmäisellä kerralla kysytään nimi, ja
  nuolesta on **Tallenna nimellä…**. Olemassa olevaa tiedostoa ei korvata kysymättä. Tuntematon
  koodi tai kohdetaso estää pohjan tallennuksen aina. Pohja, jossa on Ryhdin sääntövirheitä, jää
  pois tiedostosta, ellei rastia **Myös keskeneräiset**; pois jätetty pohja jää telakkaan.
- **Tarkista Sykellä** lähettää pohjat yhtenä synteettisenä kaavana Syken validointiin (avain ja
  ympäristö: *API-avaimet…*, luku 2). Versiota 0.8.8 vanhemmissa Syke hylkäsi kirjastosta luettujen
  pohjien kaavan JSON-virheenä (määräysten tunnisteet eivät olleet UUID-muotoisia), ja yli 35
  pohjan kaavassa osa kohteista meni kaava-alueen ulkopuolelle; molemmat on korjattu.
- Keskeneräinen kirjasto säilyy kuten kaavan muunnos (luku 9): muutokset tallentuvat
  palautustiedostoon `kaavakohdepohjat.pohjapalautus.json` profiilin kansioon
  `kaavamaaraysavustaja\palautus\`, QGISin sulkeminen kysyy *Tallenna… / Älä tallenna /
  Peruuta*, ja telakka tarjoaa kesken jäänyttä kirjastoa avattaessa.
- Avustaja ei kirjoita Arhon asetuksiin. Lisää kirjasto Arhossa: *Hallitse kirjastoja* →
  *Kaavakohdepohjat* → lisää tiedosto.

#### Komentorivi (versio 0.8.0)

```powershell
.\.venv\Scripts\kma pohjat tee work\kaava\<kaava>.kma.json --ulos work\pohjat.yaml
.\.venv\Scripts\kma pohjat tarkista work\pohjat.yaml [--syke]
```

- `tee` tekee muunnoksesta (tekstimuunnos, teemaprojekti, koottu kaava tai `kma kaava`) pohjan kutakin
  kohdetyyppiä ja ryhmää kohden. Nimi on kirjaintunnus ja otsikko (esim. *TP Työpaikkojen
  alue*), maanalaisuus *maanpäällinen*. Ryhmät, joissa on sääntövirheitä tai joilla ei vielä ole
  kaavamääräyksiä, jäävät pois, ellei anneta `--myos-keskeneraiset`. Tuloste kertoo kunkin pois
  jääneen ryhmän syyn. Olemassa olevaa tiedostoa ei korvata ilman `--korvaa`.
- `tarkista` lukee Arhon tai avustajan kirjaston ja tarkistaa jokaisen pohjan: ryhmien säännöt
  sekä pohjaa koskevat säännöt (pohjassa on ryhmä, R-23; aluemaisella pohjalla pääkäyttötarkoitus
  tai osa-alue, viivalla ja pisteellä ei, R-24; aluevarauksella pääkäyttötarkoitus, R-26;
  enintään yksi pääkäyttötarkoituksen ryhmä, R-31) ja
  Arho-huomiot (R-29, sama pohja kahdesti R-30). `--syke` validoi pohjat Syken testiympäristössä
  synteettisenä kaavana, jossa on yksi kohde pohjaa kohden.
- **Tuntematon koodi estää tallennuksen aina**, koska Arho ei lataa kirjastoa lainkaan, jos
  yksikin koodi puuttuu.
- Luettaessa ja tallennettaessa tietoa ei katoa: kentät, joita avustaja ei tunne, säilyvät, ja
  muuttamaton pohja kirjoitetaan takaisin sellaisenaan. Kirjaston omaa polkua ei kirjoiteta
  tiedostoon. Kun muuttunut kirjasto tallennetaan, sen versio kasvaa yhdellä.
- Arhossa: *Hallitse kirjastoja* → *Kaavakohdepohjat* → lisää tiedosto. Pohjat näkyvät *Uusi
  kaavakohde* -telakassa kohdetason mukaan.

## 9 Aiemman muunnoksen jatkaminen

*1 Syöte → Avaa…* (versio 0.15.0; ennen *Avaa aiempi muunnos*): projekti avautuu ratkaisuineen, käyttäjän
versioineen ja linjausvalintoineen. Yhden määräyksen syöte palautuu kenttiin; liitetty teksti
liitetään uudelleen. *Muunna* tai *Aja uudelleen ratkaisuin* säilyttää ratkaisut ja käyttäjän
versiot ja käyttää aiemmat kielimallivastaukset. *Uusi* tyhjentää syötteen, ratkaisut,
versiot ja tuloksen. *Tallenna* (nuolesta *Tallenna nimellä…*) tallentaa muunnoksen
(`.kma.json`) kuten viennin rasti *Muunnosprojekti*; ensimmäisellä kerralla kysytään nimi.
Muokkaa-välilehden tallentamattomat muutokset hylätään uudelleenajossa (telakka kertoo sen),
joten tallenna ennen kuin ajat uudelleen.

### Kaavan tallennus, palautustiedosto ja QGIS-projekti (paneelit, versio 0.7.7)

Paneelien työkalurivillä vaiheiden yläpuolella on kolme painiketta (versio 0.15.0, ADR-0030):
**Uusi**, **Avaa…** (nuolesta *Avaa vain kaavan asetukset…*) ja **Tallenna** (nuolesta *Tallenna
nimellä…* ja *Tallenna vain kaavan asetukset…*). Tallennus- ja avausikkunat ovat järjestelmän omat
(versio 0.17.1). Kukin paneeli, myös *Tekstimuunnos*, ehdottaa kansiota, jota käytit siinä viimeksi
tallennus- tai avausikkunassa. Luovutuskansio ja kokoajan teemaprojektien kansio muistetaan
erikseen, joten luovutus ei vaihda omaa työkansiotasi.

Projekti on koko työ saman kaavan jatkamiseen. Asetukset ovat uudelleen käytettävä ”resepti”
toisen kaavan pohjaksi. Painikerivin alla oleva selitys ja painikkeiden vihjeet kertovat saman.

| | Projekti (`.kma.json`) | Asetukset (`.yaml`) |
|---|---|---|
| Käyttö | saman kaavan jatkaminen | toisen kaavan pohja, uudelleen käytettävä ”resepti” |
| Tasot ja kentät, kaavan tiedot, linjaukset, ratkaisut, kirjaintunnukset | kyllä | kyllä |
| Muunnoksen tulos (ryhmät, kaavakohteet geometrioineen) | kyllä | ei: muunnos ajetaan uudelleen |
| Muokkaa-välilehden muutokset (käyttäjän versiot), kielimallin vastaukset | kyllä | **ei** |
| Tasojen polut | absoluuttiset | suhteessa tiedostoon, siirrettävä aineiston mukana |
| Luettaessa | *Avaa…* korvaa näkymän sisällön | *Avaa vain kaavan asetukset…* yhdistää rasteilla valitut osat eikä korvaa omia valintoja |
| Tiedosto | koneluettava JSON | luettava ja muokattava teksti |

Asetustiedosto toimii myös komentorivillä (`kma kaava`, luku 7).

- **Tallenna** kirjoittaa kaavan muunnosprojektin (`.kma.json`): tasot ja kentät, ratkaisut,
  kirjaintunnukset, linjaukset, kaavan tiedot ja muunnoksen tuloksen. Ensimmäisellä kerralla
  kysytään nimi, sen jälkeen tallennetaan samaan tiedostoon kysymättä. Painikkeen nuolesta
  *Tallenna nimellä…* kysyy uuden nimen. Tallentaa voi myös ennen muunnosta: silloin
  projektissa ovat tasot ja valinnat, ja avaus palauttaa ne vaiheeseen 1 Teemat. Kootun kaavan
  voi tallentaa vasta yhdistämisen jälkeen.
- **Avaa…** avaa `.kma.json`-projektin tai palautustiedoston (`.palautus.json`).
  Jos kaavassa on tallentamattomia muutoksia, ensin kysytään, tallennetaanko ne.
- **Tallentamattomat muutokset** näkyvät paneelin otsikossa merkintänä
  *• tallentamattomia muutoksia* (Teemaprojektissa myös yläosan otsikossa: ● tallentamaton). Muutos merkitsee myös QGIS-projektin muuttuneeksi, joten QGIS
  kysyy suljettaessa omaa tallennuskysymystään.
- **Palautustiedosto.** Jokainen muutos (tasot ja kentät, lähes samojen valinta, ratkaisut,
  kirjaintunnukset, käyttäjän versiot, linjaukset, kaavan tiedot ja muunnos) tallentuu noin
  kahden sekunnin kuluttua hiljaa palautustiedostoon QGIS-profiilin kansioon:
  `%APPDATA%\QGIS\QGIS3\profiles\default\kaavamaaraysavustaja\palautus\teemaprojekti\<kaavan nimi>.palautus.json`
  (kootulla kaavalla kansio `palautus\kokoaminen`).
  Tiedosto säilyy, vaikka QGIS kaatuisi tai se suljettaisiin väkisin. Kun avaat paneelin ja
  palautus on tallennettua projektia uudempi, paneeli kysyy: *Edellinen kaava jäi kesken (12.12.
  klo 14.05, 12 ratkaisua). Jatketaanko?* Vaihtoehdot ovat **Jatka** (kaava palautuu
  tallentamattomana: tallenna se), **Aloita alusta** (palautustiedosto poistetaan) ja **Näytä
  tiedosto** (kansio avautuu, tiedosto säilyy). Tallennus ja *Älä tallenna* poistavat
  palautustiedoston.
- **QGIS-projekti.** Kun tallennat QGIS-projektin (esim. `hervanta.qgz`), kaavan muunnosprojekti
  tallentuu sen viereen (teemaprojekti `hervanta.kma.json`, koottu kaava
  `hervanta.kokoaminen.kma.json`), ja QGIS-projektiin kirjataan vain tämän tiedoston
  polku: ei API-avaimia eikä muuta salaista. Jos olet tallentanut muunnosprojektin muualle,
  myös se päivittyy. Kun avaat QGIS-projektin uudelleen, paneeli kysyy, avataanko viereen
  tallennettu muunnosprojekti.
- **Sulkemiskysymys.** Kun suljet QGISin ja paneelissa on tallentamattomia muutoksia, lisäosa
  kysyy kustakin paneelista erikseen, esim. *Teemaprojektissa on tallentamattomia muutoksia (12 ratkaisua, 5 kirjaintunnusta).
  Tallennetaanko?* **Tallenna…** tallentaa (ensimmäisellä kerralla nimen kysyen), **Älä
  tallenna** hylkää muutokset ja **Peruuta** jättää QGISin auki. Lisäosan kysymys tulee ennen
  QGISin omaa kysymystä. Sama kysymys tulee *Resetoi lomake* -toiminnosta ja toista
  muunnosprojektia avattaessa. Toisen QGIS-projektin avaamista tai uuden aloittamista ei voi
  perua: jos et tallentanut QGIS-projektia QGISin omassa kysymyksessä, kaavan muutokset
  tallennetaan palautustiedostoon, ja viestipalkki kertoo tiedoston nimen ja kansion.

Tekstimuunnoksen (1 Syöte) tallennus on ennallaan: *Vie* kirjoittaa projektin, eikä sillä ole
palautustiedostoa eikä sulkemiskysymystä.

Versio 0.5.0 tallentaa projektin muodossa 5 (sääntötulokseen tulevat alatapaus ja ristiriidan
tunnus), ja versio 0.4.0 muodossa 4; vanhemmat versiot eivät avaa uudempaa muotoa. Vanhemmat
projektit avautuvat: **versioiden 0.3.4–0.3.6 muutosluettelot muuttuvat avattaessa käyttäjän
versioiksi** (tallennettu ehdotus, jossa muutokset ovat mukana). Aiemmin tallennetussa tuloksessa
yksikkö voi olla `k-m²`; uudelleenajo päivittää sen muotoon `k-m2`.

Komentorivillä `kma convert … --projekti aiempi.kma.json` käyttää aiemman projektin ratkaisut ja
käyttäjän versiot. Asetustiedoston kenttä `muokkaukset` on komentorivin erätyökalu: muutokset
tehdään ryhmän käyttäjän versioon (tai avustajan ehdotukseen), ja tulos tallentuu käyttäjän
versiona. Yleiskaavaesimerkki:

```yaml
muokkaukset:
  - otsikko: "TYÖPAIKKOJEN JA ELINKEINOJEN ALUE, JOLLA YMPÄRISTÖ ASETTAA TOIMINNAN LAADULLE ERITYISIÄ VAATIMUKSIA"
    lisaa: ymparistoAsettaaToiminnanLaadulleErityisiaVaatimuksia
    perustelu: vrt. liitteen 4 rivi TY
  - otsikko: "TYÖPAIKKOJEN ALUE"
    lisaa_maarays: asumisenAlue  # toinen käyttötarkoitus
  - otsikko: "TYÖPAIKKOJEN ALUE"
    lisaa: kayttotarkoituksenOsuusKerrosalastaPros
    arvo: 30                     # luku; aikaväli {alku: 2027-01-01, loppu: 2030-12-31}
    maarays: asumisenAlue        # oletus: päämääräys
  - otsikko: "ALUE, JOTA KOSKEE MÄÄRÄAIKAINEN RAKENTAMISRAJOITUS"
    lisaa: valiaikainenMaarays   # aikaväli valinnainen
```

(`poista: <laji>` poistaa lisätiedon ja `poista_maarays: <laji>` kaavamääräyksen; `tunnus`
tunnistaa merkinnän otsikon lisäksi. Väliaikaisen määräyksen (`lisaa: valiaikainenMaarays`)
aikaväli on valinnainen, joten `arvo` voi puuttua.)

## 10 Tunnetut rajoitukset

- Yksi määräys tai lyhyt liitetty teksti kerrallaan; koko koosteen eräkäsittely ja
  jäsennystaulukko tulevat palautteen mukaan.
- Muokkaus koskee vain yhtä merkintää (ei laajuutta *kaikki samankaltaiset*). Ruotsinkielinen
  otsikko, kaavoitusteemat, aihetunnisteet, ryhmänumero ja yleismääräysryhmien muokkaus tulevat
  myöhemmin (suunnitelman vaihe D). Sanallista tekstiä ei muokata telakassa.
- Avustajan parannukset (uusi linjaus tai tietopohja) eivät päivity käyttäjän versioon; ero
  näytetään, ja *Palauta ehdotus* ottaa uuden ehdotuksen.
- Hyväksyttyjä muunnoksia ei vielä ole: ne hyväksyy linjauksista vastaava (tehtävä T-22).
  Sanastoehdotukset ovat suuntaa antavia, eikä sanasto muutu itsestään.
- Kielimalli ehdottaa vain koodiarvoja; luvut, arvovälit ja aikavälit annetaan itse.
- Rajoitusmerkintä saa avustajalta sääntövirheet, kunnes annat sille sanallisen määräyksen lajin
  ja määräaikaiselle väliaikaisen määräyksen (Muokkaa-välilehdellä).
- Väliaikaisen määräyksen aikaväli ei siirry Arho-kirjastoon (kirjastomuodossa ei ole kenttää).
- Laadintatilan muotoiluehdotuksia ei ole.
- Välityspalvelinta ei ole testattu (tällä työasemalla sitä ei tarvita).
- Käyttöliittymä on vain suomeksi.

## 11 Ongelmatilanteet

- *Tietopohjaa ei voitu ladata*: aja säilössä `python tools\build_knowledge.py --check`.
- *Kielimallin SDK puuttuu*: asenna luvun 1 kohta 3.
- *API-avain puuttuu*: luku 2. Pääsalasanadialogi voi jäädä QGIS-ikkunan taakse.
- *Tekstistä ei löytynyt merkintää* tai *ohitettiin rivejä*: liitetyssä tekstissä otsikon on
  oltava omalla rivillään ISOIN KIRJAIMIN (luku 4). Voit käyttää myös syötettä *Yksi määräys*.
- Virheen tarkemmat tiedot: *Näkymä → Paneelit → Lokiviestit*, välilehti *Kaavamääräysavustaja*.
- *Kesken jäänyt kaava katosi* (esim. valitsit vahingossa *Aloita alusta* tai avasit toisen
  kaavan): katso palautustiedostot käsin. Kansio on QGISissa *Asetukset → Käyttäjäprofiilit →
  Avaa aktiivinen profiilikansio* ja siellä `kaavamaaraysavustaja\palautus\`, tavallisesti
  `%APPDATA%\QGIS\QGIS3\profiles\default\kaavamaaraysavustaja\palautus\` (liitä osoite
  Resurssienhallinnan osoiteriville). Tiedoston nimi on kaavan nimi, esim.
  `Eteläinen_vaiheyleiskaava_2025-2029.palautus.json`. Avaa se kaavan näkymän työkalurivin
  kohdasta *Avaa…* (tiedostotyyppi *Palautustiedosto*) ja tallenna. Jos QGIS-projekti
  on tallennettu, muunnosprojekti on myös QGIS-projektin vieressä (`<projekti>.kma.json`).
