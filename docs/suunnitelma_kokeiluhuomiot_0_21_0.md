# Suunnitelma: kokeiluhuomiot versiosta 0.21.0 (Teemaprojekti)

- Tila: suositukset K-1–K-5 hyväksytty 23.12.2026 (T-71), K-1 tarkennettuna (osa D). Toteutettu: osa A
  0.21.1, osat B–D 0.22.0. Toteutuksen tarkennukset: ADR-0035.
- Lähde: käyttäjän huomiot kokeilusta 23.12.2026.
- Liittyy: ADR-0024 (Ryhti ratkaisee), ADR-0030 ja ADR-0032 (kirjaintunnukset, pääkäyttötarkoitus), ADR-0034
  (kysymykset Ehdotus-välilehdellä). Päätökset: ADR-0035.
- Rajaus: kielimallin kehotteisiin, tallenteisiin ja kielimallille lähtevään pyyntöön ei kosketa.
  Kaavamääräysryhmän näkymän laajempi suunnittelu on yhä oma tehtävänsä (T-63).

## 1 Yhteenveto

| Huomio | Muutos | Osa |
|---|---|---|
| Painikkeen teksti | *Siirry ratkaisemaan kysymyksiä ja muokkaamaan ryhmiä →* | A |
| Kysymysten näkymä yläreunaan, otsikko pysyy näkyvissä | Näkymä palaa alkuun ryhmän vaihtuessa, ja otsikko on vieritettävän osan yläpuolella | A |
| Ryhmän valinta listasta avaa Ehdotus-välilehden | Kyllä, kun käyttäjä itse valitsee rivin | A |
| Otsikot listalle ja tekstialueelle | *Kaavamääräysryhmät* ja *Valittu kaavamääräysryhmä* (K-4, K-5) | A |
| Sääntötarkistus heti Rakenteen jälkeen, Tekninen näkymä viimeiseksi | Uusi järjestys | A |
| *Tallenna muutokset* käyttöön heti lajin valinnasta | Listasta valittu laji lisätään määräykselle saman tien | A |
| Puuttuvan lajin korjaus Ehdotus-välilehdellä | Laji kysytään kysymyskortilla (K-3), ja virheissä on linkki korjauspaikkaan | B |
| Hyväksyykö Ryhti pelkän sanallisen määräyksen | Vastaus luvussa 2. Kortti ja Rakenne kertovat sen kohdetyypin mukaan (K-2) | C |
| Kirjaintunnukset kentästä `lahtoaineisto_teksti` | Kenttä on kirjaintunnuksen oletus, jos sen arvot ovat tunnuksia (K-1) | D |

Kysymysten ja muokkauksen näkymä on yhteinen, joten osien A–C muutokset näkyvät myös *Tekstimuunnoksessa* ja
*Kaavan kokoamisessa*, kuten versiossa 0.21.0.

## 2 Hyväksyykö Ryhti ryhmän, jossa on vain sanallisia määräyksiä?

**Kyllä viivalle ja pisteelle. Alueelle vain, jos kohteella on lisäksi lisätieto pääkäyttötarkoitus tai
osa-alue.** Testattu Syken testiympäristössä 23.12.2026 synteettisellä yleiskaavalla:

| Kohde | Ryhmät | Ryhti |
|---|---|---|
| Viiva | vain sanallinen määräys | hyväksyy |
| Piste | vain sanallinen määräys | hyväksyy |
| Alue | vain sanallinen määräys ilman lisätietoa | **hylkää** |
| Alue | sanallinen määräys, jolla on lisätieto *osa-alue* | hyväksyy |
| Alue | sanallinen määräys, jolla on lisätieto *pääkäyttötarkoitus* | **hylkää**: sanallinen määräys ei voi olla pääkäyttötarkoitus |
| Alue | kaksi ryhmää: Liikennealue pääkäyttötarkoituksena ja vain sanallinen määräys | hyväksyy |
| Alue | kaksi ryhmää: Liikennealue osa-alueena ja vain sanallinen määräys | hyväksyy |

Kaksi viimeistä riviä osoittavat, että Ryhti tarkistaa vaatimuksen **kaavakohteesta**, ei jokaisesta ryhmästä
erikseen.

**Mitä työkalu tekee nyt teemaprojektissa** (ajettu testiaineistolla):

| Taso | Mitä ryhmään tulee | Mitä käyttäjä näkee |
|---|---|---|
| Viivat, pisteet | vain sanallinen määräys | suositus *Vain sanallinen määräys*: Ryhti hyväksyy |
| Täydentävät (osa-alue) | avustaja lisää sanalliselle määräykselle lisätiedon *osa-alue*: Ryhti hyväksyy | sama suositus, mutta **lisäystä ei näy Rakenne-kohdassa** |
| Aluevaraukset | avustaja lisää varalta lisätiedon *osa-alue* | kysymys *Valitse pääkäyttötarkoitus*; vaihtoehtoa *Vain sanallinen määräys* ei ole |

Suositus ei siis johda Ryhdin hylkäämään ryhmään, mutta työkalu ei kerro sitä. Jos aluevarauksen kysymys jää
vastaamatta, kohde viedään **osa-alueena eikä aluevarauksena**, eikä sekään käy ilmi kortista.

## 3 Mitä muuta selvisi

1. **Puuttuvaa lajia ei kysytä.** Avustaja päättelee sanallisen määräyksen lajin sanastosta. Kun sanaa ei löydy,
   ryhmä saa virheen, mutta siitä ei tule tulkintakysymystä. Korjaus onnistuu vain *Muokkaa*-välilehdellä.
2. **`lahtoaineisto_teksti` voi päätyä määräyksen tekstiksi.** Tekstikentäksi ehdotetaan ensimmäistä kenttää,
   jonka nimessä on *teksti*. Jos `lahtoaineisto_teksti` on tasolla ennen kenttää `kaavamaarays_teksti` tai
   jälkimmäistä ei ole, avustaja valitsee väärän kentän. Tarkista tämä nyt kohdasta *1 Teemat → Kentät…*.
3. **Kirjaintunnusrivin ohje on vanhentunut:** se neuvoo painamaan *Tallenna*, vaikka rivillä on vain *Muokkaa →*.
4. *Muokkaa*-välilehdellä otsikko *Kaavamääräykset* tarkoittaa jo **yhden ryhmän** määräyksiä (K-4).

## 4 Muutokset

### A Näkymät ja muokkaus (0.21.1)

1. **Painike** *3 Muunnos* -vaiheessa: *Siirry ratkaisemaan kysymyksiä ja muokkaamaan ryhmiä →*. Tarkistetaan, ettei
   pidempi teksti levennä kapeaa paneelia.
2. **Tulkintakysymykset:** kun ryhmä tai kysymys vaihtuu, näkymä palaa yläreunaan. Otsikko *Tulkintakysymykset* ja
   kysymyksen valintalista pysyvät paikallaan, ja vain kortin sisältö vierii.
3. **Ryhmän valinta** hiirellä tai nuolinäppäimillä avaa *Ehdotus*-välilehden, ja ryhmän tiedot näkyvät alusta.
   - Tallentamattomat muutokset säilyvät ryhmäkohtaisesti kuten nyt. Välilehden otsikossa on silloin tähti:
     *Muokkaa \**.
   - Työkalun oma valinta ei vaihda välilehteä. Esimerkiksi kirjaintunnustaulukon rivi vie yhä *Muokkaa*-välilehdelle,
     ja tallennuksen jälkeen näkymä pysyy paikallaan.
4. **Otsikot:** listan ja suodattimen yläpuolelle *Kaavamääräysryhmät* (K-4) ja tekstialueen yläpuolelle
   *Valittu kaavamääräysryhmä* (K-5). Yleismääräyksellä jälkimmäinen on *Valittu yleismääräysryhmä*.
5. **Tekstialueen järjestys:** otsikkotiedot, Rakenne, **Sääntötarkistus**, Ryhdin ja koodiston ristiriidat,
   Perustelut, Lähdeteksti, **Tekninen näkymä**. Sääntötarkistuksessa virheet ovat ensin, sitten varoitukset ja
   huomiot.
6. **Laji Muokkaa-välilehdellä:** kun laji valitaan listasta, se lisätään määräykselle heti ilman painiketta
   *+ Laji*. *Tallenna muutokset* tulee käyttöön, ja virhe poistuu saman tien. Väärän valinnan voi poistaa ✕-painikkeella.
   Lista ei reagoi hiiren rullaan eikä keskeneräiseen hakutekstiin.

**Toteutus:** `plugin/review_panel.py`, `core/workflow.py` (`detail_html`), `plugin/plan_page.py`.

### B Virheet löytyvät ja korjautuvat Ehdotus-välilehdellä (0.22.0)

1. **Kysymys *Valitse sanallisen määräyksen laji*** (K-3 a), kun laji puuttuu:
   - Kortti näyttää määräyksen tekstin ja koodiston lajit selityksineen. Lajeja voi valita useita.
   - Kysymys on mukana avoimien määrässä (*Ehdotus (1 avoin)*), suodattimessa ja luovutuksen valmiudessa.
   - Vastaus säilyy uudelleenajossa. Laajuus *Kaikki samankaltaiset* koskee vain ryhmiä, joilta laji puuttuu.
   - Jos ryhmässä on useita sanallisia määräyksiä ilman lajia, kustakin on oma kysymys.
   - Käyttäjän version laji korjataan *Muokkaa*-välilehdellä, jonne kortti vie.
2. **Virheissä linkki *Korjaa →***, joka avaa oikean kohdan:

   | Virhe | Minne linkki vie |
   |---|---|
   | sanallisen määräyksen laji puuttuu | uusi kysymyskortti |
   | pääkäyttötarkoitus puuttuu | kysymys *Valitse pääkäyttötarkoitus*, jos se on avoinna; muuten *Muokkaa*, Tyyppi |
   | kirjaintunnus puuttuu | *Muokkaa*, Kirjaintunnus ehdotuksineen |
   | suureen arvo puuttuu tai on virheellinen | *Muokkaa*, kyseinen määräys |
   | muut | *Muokkaa*, kyseinen määräys |

3. Uusi kysymys tehdään vain käyttäjän korttiin. Kielimallille lähtevät kysymykset eivät muutu.

**Toteutus:** `core/workflow.py`, `core/decisions.py`, `core/convert.py`, `plugin/review_panel.py`. Testi varmistaa,
että pyyntö kielimallille pysyy samana.

### C Pelkkä sanallinen määräys selväksi (0.22.0)

1. **Kortti kertoo Ryhdin kannan kohdetyypin mukaan** vaihtoehdossa *Vain sanallinen määräys*:

   | Tyyppi | Teksti |
   |---|---|
   | Viiva, piste | *Ryhti hyväksyy: viivalla ja pisteellä ei tarvita pääkäyttötarkoitusta.* |
   | Osa-alue | *Ryhti hyväksyy: avustaja lisää määräykselle lisätiedon osa-alue.* |
   | Aluevaraus | Vaihtoehtoa ei ole. Kortti kertoo: *Ryhti vaatii alueelta pääkäyttötarkoituksen tai osa-alueen, eikä sanallinen määräys voi olla pääkäyttötarkoitus. Jos et valitse lajia, kohde viedään osa-alueena.* |
   | Ei tiedossa (Tekstimuunnos) | *Viivalle ja pisteelle riittää. Alueelle tarvitaan pääkäyttötarkoitus tai osa-alue: vastaa ensin kysymykseen kohteen tyypistä.* |

2. **Rakenne-kohta näyttää lisätiedot** myös sanalliselle määräykselle, esim. *Sanallinen määräys (Osa-alue): "…"*.
3. **Suositus** säilyy viivalla, pisteellä ja osa-alueella, mutta teksti ohjaa ensin hakuun (K-2 a): *Valitse tämä,
   jos koodiston haku ei löydä sopivaa kaavamääräyslajia.*
4. Luvun 2 testitulokset kirjataan ADR-0024:n taulukkoon ja käyttöohjeeseen.

**Toteutus:** `core/workflow.py` (vain kortin tekstit), `exporters/report.py` (`plain_structure`).

### D Kirjaintunnukset lähtöaineistosta (0.22.0)

**Käyttäjän tarkennus 23.12.2026:** kentän nimi on `karttamerkinta_teksti` (tai esim. `lahtoaineisto_teksti`), eikä
kenttää välttämättä ole. Arvo on useimmiten null tai tyhjä. Muita arvoja kuin tunnuksia ovat esim. *VOIMALINJAN
YHTEYSTARVE*, *110-400 KV SÄHKÖLINJA, 2021-2025* ja *Pyhäjärven lähivaluma-alue - Länsi*. Samassa kentässä voi siis olla
sekä tunnuksia että muuta tekstiä, joten **kohta 2 muuttuu: jokainen arvo arvioidaan erikseen**. Tunnuksen muotoinen
arvo on kohteen kirjaintunnus, muut arvot ohitetaan ja paneeli kertoo niiden määrän. Kenttä valitaan oletukseksi, jos
siinä on vähintään yksi tunnus.

1. **Oletus:** kun tasolla on kenttä `lahtoaineisto_teksti` eikä kenttää, jonka nimessä on *kirjaintunnus*,
   *Kentät…*-ikkunan Kirjaintunnus-kentäksi tulee `lahtoaineisto_teksti`. Kentän nimi on tietopohjassa
   (`kaava.kenttien_nimet`), joten nimiä voi lisätä koodia muuttamatta.
2. **Vain, jos arvot ovat tunnuksia** (K-1 a): kaikki tason ei-tyhjät arvot ovat lyhyitä ja tunnuksen muotoisia,
   esim. *A*, *AP*, *c-1*, *A/V* tai *VR-1*. Muuten kenttää ei valita, ja paneeli kertoo syyn, esim. *Kentässä
   lahtoaineisto_teksti on muutakin kuin kirjaintunnuksia*. Tunnuksia ei poimita lauseiden seasta.
3. **`lahtoaineisto_teksti` ei ole enää koskaan määräyksen tekstin oletus** (luvun 3 kohta 2).
4. **Valinta on käyttäjän:** kentän voi vaihtaa tai jättää valitsematta, ja *(ei valittu)* pysyy.
5. **Etusija ennallaan:** käyttäjän antama tunnus, sitten lähteen kenttä, sitten ehdotukset. Perusteluissa lukee,
   että tunnus tuli lähtöaineistosta.
6. **Eri tunnus tekee eri ryhmän**, kuten kirjaintunnuskentällä nytkin: saman otsikon ja tekstin kohteet, joilla on
   eri tunnus, saavat omat ryhmänsä. Paneeli kertoo, jos näin käy.
7. **Aiemmin tallennetut teemaprojektit ja asetustiedostot eivät muutu.** Niihin kentän voi valita itse
   *Kentät…*-ikkunassa.
8. Kirjaintunnusrivin vanhentunut ohje korjataan (luvun 3 kohta 3).

**Toteutus:** `core/plan.py` (`guess_fields`, `OPTIONAL_ATTRIBUTES`), `linking/layers.py` (arvojen luku),
`plugin/plan_page.py`, `knowledge/rules/rules_v1.yaml`. Testiaineistoon lisätään taso, jolla kenttä on.

### Jokaisessa versiossa

Ensin epäonnistuvat testit, sitten muutos. Lisäksi muuttuneiden paneelien QGIS-savutestit, kuvakaappaukset kapeasta
paneelista, käyttöohje, ADR-0035 ja kokeilutehtävä. Osat B ja C tarkistetaan myös Syken testiympäristössä.

**Järjestys:** A ensin, koska se helpottaa kokeilua heti eikä muuta muunnoksen tulosta. B, C ja D sen jälkeen yhteen
versioon.

## 5 Kysymykset (tehtävä T-71)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Milloin `lahtoaineisto_teksti` on kirjaintunnuksen oletus? | a) vain, kun kaikki tason ei-tyhjät arvot näyttävät tunnuksilta; b) aina, kun kenttä on; c) tunnus poimitaan myös pidemmän tekstin alusta, esim. *AP Pientaloalue* | **a**: muu teksti ei päädy tunnukseksi. Jos aineistossasi on c:n kaltaisia arvoja, anna pari esimerkkiä |
| K-2 | Onko *Vain sanallinen määräys* suositus, kun koodi puuttuu? | a) kyllä viivalla, pisteellä ja osa-alueella, ja teksti ohjaa ensin hakuun; b) ei suositusta, käyttäjä valitsee aina itse | **a**: Ryhti hyväksyy sen, eikä jokaista kysymystä tarvitse ratkaista tyhjästä |
| K-3 | Miten puuttuva laji korjataan Ehdotus-välilehdellä? | a) uusi kysymyskortti; b) valintalista tekstialueen yhteydessä, tallentuu käyttäjän versioksi | **a**: näkyy avoimissa kysymyksissä. Vaihtoehto b sulkisi samalla ryhmän muut rakennetta koskevat kysymykset |
| K-4 | Listan otsikko | a) *Kaavamääräykset* (ehdotuksesi); b) *Kaavamääräysryhmät* | **b**: listan rivit ovat ryhmiä, ja *Muokkaa*-välilehdellä *Kaavamääräykset* tarkoittaa yhden ryhmän määräyksiä |
| K-5 | Tekstialueen otsikko | a) *Valittu kaavamääräysryhmä*; b) *Kaavamääräysryhmän näkymä*; c) *Ryhmän tiedot* | **a**: kertoo, että sisältö tulee listan valinnasta |
