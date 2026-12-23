# Suunnitelma: kokeiluhuomiot versiosta 0.22.0 (Teemaprojekti)

- Tila: hyväksytty 23.12.2026, K-1–K-5 suositusten mukaan (T-74). Osat A ja B toteutettu versiossa 0.22.1, osat C ja D versiossa 0.23.0.
  Toteutuksen tarkennukset: ADR-0036.
- Lähde: käyttäjän huomiot kokeilusta 23.12.2026.
- Liittyy: ADR-0024 (Ryhti ratkaisee), ADR-0032 (kehittämisvyöhyke), ADR-0034 ja ADR-0035 (Ehdotus-välilehti).
- Rajaus: kielimallin kehotteisiin, tallenteisiin ja kielimallille lähtevään pyyntöön ei kosketa.

## 1 Yhteenveto

| Huomio | Syy tai muutos | Osa |
|---|---|---|
| Paneelin yläosa vie tilaa | Yläosa suljettavaan laatikkoon, jonka otsikko on nykyinen *Teemaprojekti*-rivi | A |
| *Keskeytä* pois alareunasta | Näkyy vain työn ajan (K-1) | A |
| *tallentamattomia muutoksia* alareunasta | Rivi poistuu, tieto on laatikon otsikossa | A |
| *(2 avointa)* välilehden otsikossa | Poistuu | A |
| Sama virhe monta kertaa | Virhe tehdään jokaisesta kohteesta erikseen. Kootaan yhdeksi riviksi ryhmää kohti | B |
| Tunnukset *u007*, *u010* | Työkalun sisäisiä järjestysnumeroita. Poistuvat käyttäjän teksteistä | B |
| Täydentävälle alueelle ei voi valita lajia itse | Yhdestä kysymyksestä puuttuu vaihtoehto *Valitsen kaavamääräyslajin itse* | C |
| *Tallenna ratkaisu* on hidas | Jokainen tallennus lukee kaikki tasot ja muuntaa koko kaavan uudelleen (luku 3) | D |
| Osa-alueen ja aluevarauksen suhde | Vastaus luvussa 2 | – |

## 2 Pitääkö osa-alueen olla aluevarauksen sisällä?

**Ei. Osa-alue voi olla yhden aluevarauksen sisällä, peittää sen kokonaan tai osittain tai ulottua usean
aluevarauksen päälle.** Ryhti vaatii vain, että osa-alue pysyy kaavan aluerajauksen sisällä.

Kohdistus ei osoita tiettyä aluevarausta kartalla vaan **käyttötarkoituksen**. Koodiston kuvaus lisätiedolle
*käyttötarkoituskohdistus*: määräys kohdistuu vain tiettyyn käyttötarkoitukseen, ja usealle käyttötarkoitukselle
annetaan kullekin oma lisätieto.

Esimerkki: osa-alue ulottuu asumisen ja keskustatoimintojen alueille ja kohdistuu asumiseen. Koodiston kuvauksen
mukaan määräys koskee silloin osa-alueesta vain sitä osaa, joka on asumisen alueella (tulkinta kuvauksesta).
Osa-aluetta ei tarvitse leikata aluevarauksen rajaan.

Testattu Syken testiympäristössä 23.12.2026 synteettisellä kaavalla, jossa on kaksi aluevarausta (asuminen ja
keskustatoiminnot). Tulos oli sama yleiskaavalla (21) ja vaiheyleiskaavalla (22), ellei toisin mainita:

| Osa-alue | Kohdistus | Ryhti |
|---|---|---|
| aluevarauksen sisällä, peittää siitä osan | ei, tai asuminen | hyväksyy |
| täsmälleen aluevarauksen kokoinen | asuminen | hyväksyy |
| kahden aluevarauksen päällä | ei, vain asuminen, tai molemmat | hyväksyy |
| koko kaava-alueen kokoinen | asuminen | hyväksyy |
| kaksi osa-aluetta päällekkäin (vain kaavalaji 21) | asuminen ja ei kohdistusta | hyväksyy |
| asumisen alueella | keskustatoiminnot | hyväksyy |
| asumisen alueella | käyttötarkoitus, jota kaavassa ei ole | hyväksyy |
| 10 m aluerajauksen yli | asuminen | **hylkää** (kohde aluerajauksen ulkopuolella) |

Ryhti ei siis tarkista, osuuko osa-alue kohdistuksen mukaiselle aluevaraukselle. Väärä kohdistus jää suunnittelijan
huomattavaksi.

Useita kohdistuksia voi jo antaa *Muokkaa*-välilehdellä. *Ehdotus*-välilehden kortilla niitä voi antaa yhden.

## 3 Miksi *Tallenna ratkaisu* on hidas?

Tallennus tekee nyt joka kerta koko työn alusta: lukee kaikkien teemojen tasot, muuntaa kaikki ryhmät, tarkistaa
säännöt ja geometriat ja päivittää kaikki näkymät. Mitattu tällä koneella testiaineistolla:

| Vaihe | Aika |
|---|---|
| Koko tallennus, 41 ryhmää ja 38 kohdetta (GeoPackage) | noin 0,5 s |
| – muunnos | 0,2 s |
| – näkymien päivitys | 0,2 s |
| – tasojen luku ja geometriatarkistus | alle 0,02 s |
| Pelkkä muunnos, 153 ryhmää | 0,7 s |
| Pelkkä muunnos, 305 ryhmää | 1,5 s |

- Muunnoksen aika kasvaa samassa suhteessa kuin ryhmien määrä.
- Virheissäsi näkyvä tason nimi (`yk051_vk2021_2025.…_view`) viittaa **tietokantanäkymään**. Silloin jokainen
  tallennus hakee kaikki kohteet uudelleen tietokannasta verkon yli. Tämä on todennäköisin syy hitauteen, mutta sitä
  **ei ole mitattu**, koska tietokantaa ei voi käyttää täältä.
- Osa ajasta menee siihen, että samat tietopohjan tiedostot luetaan levyltä uudelleen joka tallennuksella.
- Jos *Kansallinen kaava* on kartalla, myös sen tasot tehdään uudelleen.

## 4 Mitä muuta selvisi

1. **Kortti suosittelee vaihtoehtoa, joka ei korjaa virhettä.** JÄTEASEMA-ryhmällä ei ole määräystekstiä eikä lajia.
   Kortti suosittelee silti vaihtoehtoa *Vain sanallinen määräys* ja kertoo Ryhdin hyväksyvän sen. Valinnan jälkeen
   ryhmä on yhä tyhjä ja virhe pysyy.
2. **Täydentävälle alueelle tarjotaan aluevarausta.** Taso on jo merkitty täydentäviksi alueiksi, joten vaihtoehto
   *Aluevaraus* johtaa vain uuteen huomautukseen.
3. Lajin voi jo nyt valita itse *Muokkaa*-välilehdellä. Puute koskee *Ehdotus*-välilehden korttia, kun
   kirjaintunnus on pienaakkosin (esim. *km*). Ilman tunnusta sama merkintä saa kortin, jossa oma valinta on.

## 5 Muutokset

### A Lisää tilaa paneelin keskelle

1. **Yläosa laatikkoon** (`QgsCollapsibleGroupBox`): esittelyteksti, *Uusi*, *Avaa…* ja *Tallenna* ohjeineen sekä
   Valmius-rivi.
   - Otsikko kertoo tilan myös suljettuna: *Teemaprojekti · tiedosto.kma.json ● tallentamaton · ei luovutettu*.
     Pitkä tiedostonimi lyhennetään, ja koko teksti on vihjeessä.
   - Laatikko sulkeutuu, kun toiminto on **valmis**: uusi projekti, avaus, tallennus, Valmius-rivin linkki tai
     *+ Uusi teema…*. Peruttu ikkuna ei sulje laatikkoa.
   - Laatikko on auki, kun paneeli avataan. Käyttäjä voi avata ja sulkea sen aina itse.
2. **Alareuna:** *tallentamattomia muutoksia* -rivi poistuu. *Keskeytä* ja edistymispalkki näkyvät vain työn aikana
   (K-1). Viimeisin tilaviesti jää, mutta tyhjänä se ei vie tilaa.
3. Välilehden otsikko on aina *Ehdotus*. Avoimet kysymykset löytyvät yhä suodattimella *Avoimet kysymykset* ja
   Valmius-riviltä.

### B Virheet ymmärrettäviksi

1. **Yksi rivi ryhmää kohti.** Esimerkkisi olisi:

   > **JÄTEASEMA** (2 pistettä): ryhmä on tyhjä, joten kohteita ei viedä. Valitse kaavamääräyslaji tai anna
   > määräysteksti. *Korjaa →*

   - Vihjeessä on tason nimi ja kohteiden numerot.
   - Jos ryhmä on hylätty, teksti kertoo sen. Nyt sama virke kattaa molemmat syyt.
   - Virheiden määrä otsikossa lasketaan samoin riveittäin.
   - Myös muut säännöt, jotka toistuvat samasta syystä saman ryhmän kohteille, kootaan. Kohdekohtaiset virheet, kuten
     geometria, pysyvät erikseen.
2. **Ryhmän nimi tunnuksen tilalle** kaikkialla, missä käyttäjä näkee *u007*-tyyppisen tunnuksen: tulokset, huomautukset
   ja kokoajan havainnot. Kirjaintunnus näytetään, jos se on. Kahdesta samannimisestä ryhmästä kerrotaan
   kohdetyyppi. Tunnus säilyy tiedostoissa, koska ratkaisut kytkeytyvät siihen.
3. *Korjaa →* vie *Tulokset*-välilehdeltä suoraan ryhmän kysymykseen.
4. **Kun määräystekstiä ei ole**, kortti ei tarjoa vaihtoehtoa *Vain sanallinen määräys* (luvun 4 kohta 1).

### C Täydentävän alueen laji itse

1. Kysymykseen *Aluevaraus vai osa-alue?* tulee vaihtoehto **Valitsen kaavamääräyslajin itse** samalla haulla kuin
   muissa korteissa. Valittu laji saa lisätiedon *osa-alue*.
2. Täydentävien alueiden tasolla vaihtoehtoa *Aluevaraus* ei tarjota, ja kysymys on *Valitse osa-alueen
   kaavamääräyslaji*. Muualla kysymys säilyy.
3. Esimerkkimerkinnälle ensimmäisenä ehdotuksena on laji *vähittäiskaupan suuryksikkö* osa-alueena. Mikä vaihtoehto on
   suositus, päätetään kohdassa K-3.
4. **Kohdistus** on valinnainen sekä omalle lajille että kehittämisvyöhykkeelle, ja käyttötarkoituksia voi valita
   useita (K-4). Kortti kertoo luvun 2 vastauksen lyhyesti: *Osa-alueen ei tarvitse olla aluevarauksen sisällä.*

### D Nopeampi tallennus

1. **Tasoja ei lueta uudelleen** ratkaisun tallennuksessa, vaan käytetään jo luettuja kohteita (K-2). Tasot luetaan
   uudelleen, kun painat *Muunna kaava* tai *Kokoa* tai kun teemat tai kentät ovat muuttuneet.
2. Tietopohjan tiedostot pidetään muistissa.
3. Geometriatarkistusta ei toisteta, jos geometriat ja kohteiden tyypit eivät ole muuttuneet.
4. Mittaus ennen ja jälkeen kirjataan. Tilariville tulee kesto, esim. *Ratkaisu tallennettu (0,3 s)*, jotta näet
   vaikutuksen omalla aineistollasi.

Ryhmiä ei muunneta yksitellen, koska yksi vastaus voi koskea useita ryhmiä ja koko kaavan säännöt riippuvat kaikista.
Tähän palataan vain, jos 1–3 eivät riitä.

### Järjestys

- **0.22.1: A ja B.** Ei muuta muunnoksen tulosta, paitsi että tyhjän ryhmän harhaanjohtava vaihtoehto poistuu.
- **0.23.0: C ja D.**

Jokaisessa versiossa: ensin epäonnistuvat testit, sitten muutos. Lisäksi QGIS-savutestit, kuvakaappaukset kapeasta
paneelista, käyttöohje, ADR ja kokeilutehtävä. Osa C tarkistetaan Syken testiympäristössä, ja luvun 2 tulokset
kirjataan käyttöohjeeseen ja ADR-0024:n taulukkoon.

## 6 Kysymykset (tehtävä T-74)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Missä *Keskeytä* on? | a) alareunassa edistymispalkin vieressä, mutta vain työn aikana; b) ylälaatikossa (ehdotuksesi) | **a**: laatikko on yleensä kiinni juuri silloin, kun painiketta tarvitaan. Muulloin painike ei vie tilaa |
| K-2 | Mitä tapahtuu, jos muokkaat lähdetasoa kesken kysymysten? | a) ratkaisun tallennus käyttää viimeksi luettuja kohteita, ja muutos tulee mukaan painikkeella *Muunna kaava*; b) tasot luetaan aina, kuten nyt | **a**: poistaa tietokantahaun jokaisesta tallennuksesta |
| K-3 | Mikä on suositus, kun pienaakkostunnus vastaa aluevarausta (esim. *km*)? | a) vastaava laji osa-alueena, esim. *vähittäiskaupan suuryksikkö*; b) kehittämisvyöhyke, joka kohdistuu siihen, kuten nyt; c) ei suositusta | **a**: esimerkin teksti sallii kaupan sijoittamisen eikä kuvaa kehittämistä. Kehittämisvyöhyke jää vaihtoehdoksi |
| K-4 | Montako kohdistusta kortilla voi antaa? | a) useita; b) yhden, ja loput *Muokkaa*-välilehdellä, kuten nyt | **a**: koodisto sallii useita |
| K-5 | Tehdäänkö osan A muutokset myös *Kaavan kokoamisen* paneeliin? | a) vain *Teemaprojekti* ensin, kokoaminen kokeilun jälkeen; b) molemmat heti | **a**: ratkaisu kokeillaan ensin siinä paneelissa, jota huomiosi koskivat |

Osan B kohdat 1–3, välilehden otsikko ja osan D nopeutus näkyvät myös *Kaavan kokoamisessa*, koska näkymät ovat yhteisiä.
Otsikko muuttuu lisäksi *Tekstimuunnoksessa*.
