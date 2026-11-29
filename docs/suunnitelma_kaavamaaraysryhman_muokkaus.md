# Suunnitelma: kaavamääräysryhmän muokkaus Arhon tapaan

- Tila: **ehdotus 29.11.2026**. **Vaihe A tehty 29.11.2026** (versio 0.3.6,
  [ADR-0021](adr/0021-arvotyypit-arhosta-yksikot-ja-valiaikainen-maarays.md)). **Vaihe B tehty
  30.11.2026** (versio 0.4.0, [ADR-0022](adr/0022-kayttajan-versio-ja-muokkaus-telakassa.md)).
  **Vaihe C tehty 30.11.2026** (versio 0.4.1,
  [ADR-0023](adr/0023-muokkauksesta-hyvaksytyiksi-muunnoksiksi-ja-sanastoon.md)); vaihe D
  palautteen mukaan. Käyttäjä päätti luvun 9 kohdat 30.11.2026 (tehtävä T-18): muokkaus telakassa,
  käyttäjän versio, ja kielimallin on voitava käsitellä myös muokattua ryhmää (luku 5).
- Painotus: avustaja on ennen kaikkea **yleiskaavoja** varten (strategiset yleiskaavat,
  vaiheyleiskaavat, osayleiskaavat). Käyttäjätestaus ja esimerkit keskittyvät nyt niihin.
  Asemakaava ja maakuntakaava pysyvät tuettuina, mutta niitä ei nyt erikseen kokeilla.
- Lähteet:
  - kokeilun havainnot P3-02–P3-04 ([`palaute_vaihe3.md`](palaute_vaihe3.md));
  - Arho-lisäosan lähdekoodi, [GispoCoding/arho-qgis-plugin](https://github.com/GispoCoding/arho-qgis-plugin),
    commit `fe456a8` (19.11.2026, GPL-2.0), luettu 29.11.2026 (liite A);
  - Syken julkisen validointirajapinnan testiympäristö 29.11.2026 (liite B);
  - Ryhdin skeema `2026-release-11` (`knowledge/ryhti/`) ja ADR-0019 ja ADR-0020.

## 1 Lähtökohta: mitä varten työkalu on

Kaavamääräysavustajan tehtävä on **muuntaa perinteisessä muodossa olevat kaavamääräykset**
kansallisen kaavatietomallin, kansallisten koodistojen ja Ryhdin mukaiseen muotoon.
Perinteinen muoto tarkoittaa kaavamääräyksen otsikkoa, kirjaintunnusta ja usein määräystekstiä,
yksittäin tai liitettynä selitteenä. Tuloksena on kaavamääräysryhmiä (Ryhti-JSON) ja
valinnaisesti Arhon kaavamääräysryhmäkirjasto.

Työnkulku on ja pysyy tällaisena:

1. **Syöte**: käyttäjä antaa otsikon ja tekstin (tai liitetyn selitteen).
2. **Muunnos**: avustaja tekee ehdotuksen liitteen 4, koodistojen, sanaston ja hyväksyttyjen
   muunnosten perusteella. Kielimalli auttaa epävarmoissa kohdissa.
3. **Tulkintakysymykset ja linjaukset**: käyttäjä ratkaisee monitulkintaiset kohdat.
4. **Tarkistus ja korjaus**: käyttäjä tarkistaa tuloksen ja korjaa, mitä avustaja ei osannut.
   *Tämä suunnitelma koskee tätä vaihetta.*
5. **Vienti ja validointi**: tallennus Ryhti-JSONiksi ja Arho-kirjastoon sekä Syken validointi.

Muokkauksen periaatteet:

- **Lähdeteksti on lähtökohta.** Voimassa olevan määräyksen sanallinen teksti siirtyy merkki
  merkiltä. Muokkaus koskee rakennetta ja luokittelua (koodit, arvot, lisätiedot, lajit), ei
  tekstiä. Laadintatilassakaan tekstiä ei muuteta muokkausikkunassa (ADR-0017).
- **Avustaja ehdottaa ensin, ihminen tarkistaa.** Muokkausta tarvitaan vain siihen, mihin
  muunnos ei yltänyt. Tavoite on, että muokattavaa on vähän ja yhä vähemmän (luku 7).
- **Sama tietomalli ja samat säännöt.** Muokattu ryhmä on samaa mallia kuin muunnoksen tulos,
  ja sama sääntömoottori ja Syken validointi tarkistavat sen.
- **Ei kaavan laatimista.** Kaavakohteet, geometriat, elinkaari, voimassaolo ja kaava-asia
  kuuluvat Arholle (vaihe 6, ADR-0012). Avustaja ei vaadi Arhoa.

## 2 Kokeilun havainnot ja vastaukset (29.11.2026, versio 0.3.5)

### P3-02 Mihin osuus liittyi?

Kokeiluohjeen järjestyksessä *käyttötarkoituksen osuus kerrosalasta 30 %* liittyi
**Työpaikkojen alueeseen** (päämääräykseen), ei Asumisen alueeseen. Lisätty *Asumisen alue* ei
ollut valittavissa lisätiedon kohteeksi ennen uudelleenajoa, ja ainoa kohde oli
päämääräys. Kokeiluohje ohjasi siis väärin, eikä käyttöliittymä näyttänyt kohdetta selvästi.

Koodiston kuvauksen mukaan osuus kertoo, kuinka suuri osa kaavakohteen rakennusoikeudesta
kohdistetaan **sen kaavamääräyksen käyttötarkoitukseen, jonka lisätieto se on**. Esimerkissä
"30 % asumista" kuuluisi siis *Asumisen alue* -kaavamääräykselle.

### P3-03 Eikö osuuden olisi pitänyt poistua Asumisen alueen mukana?

Kokeilussa ei, koska osuus oli Työpaikkojen alueella. Jos osuus olisi ollut Asumisen alueella,
sen olisi **pitänyt** poistua Asumisen alueen mukana. Arhossa lisätieto on kaavamääräyksen
sisällä, joten näin tapahtuu luonnostaan. Nykyinen toteutus (0.3.5) jättää tällöin
lisätiedon muutoksen "orvoksi". Muutos jää muutosluetteloon, ja perusteluun tulee matalan
varmuuden huomautus "ei voitu käsitellä". Tämä on tarkistettu toistamalla tilanne.

### P3-04 Mihin väliaikainen määräys liittyy?

Ryhdin tietomallissa **lisätieto kuuluu aina yhteen kaavamääräykseen**. Ryhmätason
lisätietoja ei ole (`PlanRegulation.additionalInformations`). *Väliaikainen määräys* kertoo,
että kyseinen kaavamääräys on väliaikainen. Se on tarkoitettu määräaikaisille
kaavamääräyksille (*määräaikainen rakentamisrajoitus*, *määräaikainen kielto rakennuksen
rakentamiseksi*), ja niille Ryhti vaatii sen. Kokeilussa se liittyi Työpaikkojen alueeseen.
Se tarkoittaisi, että aluevaraus itse on väliaikainen, mikä tuskin oli tarkoitus.

Syken testiympäristön tulokset (liite B):

| Tapaus | Ryhti |
|---|---|
| määräaikainen rakentamisrajoitus ilman väliaikainen-lisätietoa | hylkää |
| … väliaikainen-lisätieto ilman arvoa | hyväksyy |
| … väliaikainen-lisätieto, arvona aikaväli (alku- ja loppupäivä) | hyväksyy |
| … kaavamääräyksen oma voimassaoloaika tulevilla päivämäärillä | hylkää (tulevaa päivää ei sallita) |
| aluevaraus + väliaikainen-lisätieto | hyväksyy |

Johtopäätökset:

- Aikaväli on **valinnainen**. Avustajan tarkistussääntö R-21 vaatii sen nyt virheenä, mikä on
  tiukempi kuin Ryhti.
- Kaavamääräyksen voimassaoloaika (`periodOfValidity`) on elinkaaritietoa (milloin määräys on
  voimassa päätöksen jälkeen), ei väliaikaisuuden kestoa.
- Arho ei tarjoa väliaikaiselle määräykselle arvokenttää (liite A).

## 3 Miten Arho tekee

Arhossa kaavamääräysryhmää muokataan dialogissa *Luo kaavamääräysryhmä*. Kaavakohteen
lomakkeessa ryhmä näkyy kortteina, ja *Muokkaa kaavamääräysryhmää* avaa saman lomakkeen.

| Asia | Arho | Avustaja nyt (0.3.5) |
|---|---|---|
| Muokkauspaikka | Oma ikkuna. Vasemmalla kaavamääräysten **hakupuu** ja *Valitun kaavamääräyksen kuvaus*, oikealla ryhmän kaavamääräykset kortteina ja alla suositukset. *OK* tallentaa ryhmän; erillistä uudelleenajoa ei ole. | Telakan *Muokkaa*-välilehti. Muutos näkyy vasta uudelleenajossa (⏳). |
| Ryhmän tiedot | *Otsikko* (suomi ja ruotsi), *Kirjaintunnus*, *Ryhmänumero*, *Värikoodi*, *Tyyppi* (pakollinen: aluevaraus, osa-alue, viiva, piste) | Avustaja päättää otsikon ja tunnuksen; ei muokattavissa |
| Kaavamääräyksen lisäys | Hakupuu koko kaavamääräyslajikoodistosta. Otsikkotason koodit ryhmittelevät, eikä niitä voi lisätä. Kaksoisnapsautus lisää. | Haettava lista. Kaavatason mukaan suodatettu, ei suureita eikä sanallisia määräyksiä. |
| Kaavamääräyksen kortti | Nimi, *Poista kaavamääräys*, *Laajenna*, *Muu tieto* (+), josta *Aihetunniste*, *Kaavoitusteema* ja *Lisätieto* (alavalikot otsikkotason koodeittain). Elinkaari ja voimassaolo valikosta. | Luettelorivi ja poistopainike |
| Kaavamääräyksen arvo | *Arvo* kaavamääräyslajin asetuksen mukaan: luku, desimaali tai arvoväli yksikköineen (esim. sallittu kerrosala), sanallisella määräyksellä teksti | Suure vain tekstin numeroarvosta; arvoa ei voi korjata |
| Sanallinen määräys | Teksti ja *Laji* (sanallisen määräyksen lajit, lisättävissä ja poistettavissa) | Teksti lähteestä. **Lajia ei voi valita**, joten tarkistussäännön R-03 virhettä (laji puuttuu) ei voi korjata. |
| Lisätieto | **Kaavamääräyksen kortin sisällä**, oma arvokenttä ja *Poista lisätieto* | Erillinen osio. Kohde valitaan *Määräys*-valikosta, ja lisätty kaavamääräys on valittavissa vasta uudelleenajon jälkeen. |
| Kaavamääräyksen poisto | Lisätiedot poistuvat mukana | Lisätiedon muutos jää "orvoksi" (P3-03) |
| Arvotyypit | Desimaali, kokonaisluku, arvoväli, teksti ja koodi. **Aikaväliä ei ole.** | Lisäksi aikaväli. 0.3.6: arvotyypit Arhon asetuksista |
| Yksiköt | `k-m2`, `m3`, `%`, `prosentti`, `m` … | `k-m²`, `k-m³`, `%`; 0.3.6: `k-m2`, `m3`, `%` kuten Arhossa |
| Väliaikainen määräys | Ei arvokenttää | Aikaväli pakollinen (R-21); 0.3.6: valinnainen, huomiot R-21 ja R-22 |
| Suositus | *Kaavasuositus*: sisältö, suositusnumero ja teema | Lähdetekstin kappale K13:n mukaan |
| Kirjastomuoto | `format_version` 2. Arvokentät `value_data_type`, `numeric_value`, `numeric_range_min`, `numeric_range_max`, `unit`, `text_value`, `code_list`, `code_value` ja `code_title`. | Arvovälit ja aikavälit jätetään pois; 0.3.6: arvovälit mukana, aikavälistä huomautus |
| Tarkistus | Ryhdin validointi tallennettaessa ja lähetettäessä | Avustajan tarkistussäännöt uudelleenajossa ja Syken validointi viennissä |

Korjaus ADR-0020:een: ADR-0020 sanoo, että kirjastomuodon arvovälikentät on vielä varmistettava.
Ne on kuitenkin varmistettu Arhon lähdekoodista (`AttributeValue.from_template_dict` ja
tietokantakentät `numeric_range_min` ja `numeric_range_max`), joten **arvovälin voi viedä
Arho-kirjastoon**. Aikavälille Arhossa ei ole kenttää. Korjaus tehtiin versioon 0.3.6 (vaihe A).

## 4 Tavoite: muokkaus telakassa Arhon lomakkeen tapaan

Päätös 30.11.2026 (T-18, kohta 1): muokkaus tehdään **telakassa** kuten nyt, ei omassa
ikkunassa. *2 Ehdotus* → valittu yksikkö → välilehti **Muokkaa** muuttuu Arhon
kaavamääräysryhmälomakkeen kaltaiseksi. Se lähtee avustajan ehdotuksesta ja pitää lähdetekstin
koskemattomana. Koska telakka on kapea, Arhon rinnakkaiset osat (hakupuu ja kortit) ovat
allekkain: ylimpänä ryhmän tiedot, sitten kaavamääräyskortit lisätietoineen ja alimpana
kaavamääräyksen haku ja lisäys. Muutos tallennetaan painikkeella **Tallenna muutokset**, ja se
näkyy heti ilman uudelleenajoa.

```
┌ 2 Ehdotus → Muokkaa ──────────────────┐
│ Otsikko [Työpaikkojen ja elinkei…]    │
│ Kirjaintunnus [TP] Tyyppi [Aluev… ▾]  │
│ Lähde: TYÖPAIKKOJEN JA …              │
│ ── Kaavamääräykset ──                 │
│ ▣ Työpaikkojen alue (päämääräys) [✕]  │
│   • Pääkäyttötarkoitus           [✕]  │
│   [+ Lisätieto]                       │
│ ▣ Asumisen alue                  [✕]  │
│   • Pääkäyttötarkoitus           [✕]  │
│   • Osuus kerrosalasta [30] %    [✕]  │
│   [+ Lisätieto]                       │
│ ▣ Sanallinen määräys (lukittu)        │
│   ”Alue varataan toimisto- ja …”      │
│   Laji [Ympäristöhäiriöt ▾] [+]       │
│ [hae kaavamääräys…        ▾] [Lisää]  │
│ Tarkistus: ✔ ei virheitä · 1 huomio   │
│ Ero ehdotukseen: + Asumisen alue, …   │
│ [Palauta ehdotus] [Tallenna muutokset]│
└───────────────────────────────────────┘
```

Toiminnot:

- **Ryhmän tiedot**: otsikko (myöhemmin myös ruotsi), kirjaintunnus ja tyyppi. Tyyppi
  johdetaan geometriasta sekä pääkäyttötarkoituksesta tai osa-alueesta, ja sen voi vaihtaa.
  Lähteen otsikko ja tunnus näkyvät vertailuna.
- **Kaavamääräykset**: hakupuu kaavatason koodeista. Otsikkotason koodit ryhmittelevät, ja
  kuvaus näkyy valittaessa. Lisäys tapahtuu kaksoisnapsautuksella tai painikkeella, poisto
  kortin ✕-painikkeella, jolloin lisätiedot poistuvat mukana. Aluevaraukselle annetaan
  päämääräyksen pääkäyttötarkoitus kuten nyt (ADR-0020). Mukana ovat myös **suureet**
  arvokenttineen (esim. sallittu kerrosala), jolloin tekstin numeroarvosta tehdyn suureen voi
  korjata tai lisätä käsin.
- **Lisätiedot kortin sisällä** (*Muu tieto → Lisätieto*, alavalikot otsikkotason koodeittain)
  ja jokaisella oma arvokenttä: koodi, luku yksikköineen, arvoväli tai aikaväli.
  *Väliaikainen määräys* tarjotaan ensisijaisesti määräaikaisille kaavamääräyksille.
- **Sanallinen määräys**: teksti näkyy lähteen mukaisena eikä ole muokattavissa. *Laji*
  (sanallisen määräyksen lajit) on valittavissa ja poistettavissa kuten Arhossa, joten R-03
  voidaan korjata. Sanallisen määräyksen kaavamääräyslaji (esim. suunnittelumääräys) on
  valittavissa sanallisten lajien joukosta.
- **Suositukset**: lähdetekstin suosituskappaleet ovat näkyvissä mutta lukittuja.
  Määräys/suositus-jako ratkaistaan edelleen tulkintakysymyksellä (K13).
- **Elävä tarkistus**: sääntömoottori ajetaan jokaisen muutoksen jälkeen ikkunassa. Virheet
  näkyvät selkokielisinä ja kohdistettuina korttiin. ⏳-tilaa ja uudelleenajoa ei tarvita.
- **Palauta avustajan ehdotus** poistaa käyttäjän version. **Ero avustajan ehdotukseen**
  näyttää, mitä käyttäjä muutti.
- *Tallenna muutokset* tallentaa käyttäjän version, ja tulos näkyy heti Ehdotus- ja
  Ryhti-JSON-välilehdillä. *Peru* hylkää tallentamattomat muutokset.

Telakan nykyinen *Muokkaa*-välilehti (erilliset osiot *Kaavamääräykset* ja *Lisätiedot* sekä
⏳-tila) korvautuu tällä. Kapean telakan ulkoasu tarkistetaan kuvakaappauksin kuten ennenkin.

*Tehty vaiheessa B 30.11.2026 (versio 0.4.0, ADR-0022). Toteutus poikkesi luonnoksesta
seuraavasti:*

- *Hakupuun tilalla on haettava lista, jossa otsikkotason koodit (tai koodin laji, esim.
  Aluevaraukset) ovat valitsemattomina ryhmäotsikkoina. Lisäys tehdään painikkeella.*
- *Lisätiedon lisäys avautuu kortin sisään (+ Lisätieto). Alavalikoita otsikkotason koodeittain
  ei ole, vaan haku kattaa kortille sopivat lisätiedot. Suureelle tarjotaan vain sallitut, ja
  määräaikaiselle kaavamääräykselle väliaikainen määräys ensin.*
- *Sanallista määräystä (lähdetekstiä) ei voi poistaa. Rajoituksen poisto jättää sen tekstin
  sanalliseksi määräykseksi.*
- *Tyypin vaihto muuttaa geometrian (aluevaraus ja osa-alue → alue). Lomake huomauttaa, jos tyyppi
  ja pääkäyttötarkoitus ovat ristiriidassa.*
- *Numeroidut alakohdat eivät enää peri yläkohdan muokkauksia.*

## 5 Tietomalli ja tallennus: käyttäjän versio

**Ehdotus**: muutosluettelon (ADR-0019 ja ADR-0020) tilalle tulee ryhmäkohtainen **käyttäjän
versio**. Se on koko muokattu ryhmä, samaan tapaan kuin Arho tallentaa ryhmän:

- otsikko, kirjaintunnus, tyyppi ja geometria;
- kaavamääräykset järjestyksessä: laji (URI ja koodistoversio), arvo, lisätiedot arvoineen ja
  sanallisen määräyksen lajit;
- sanallisista määräyksistä ja suosituksista vain **viittaus lähdetekstin kohtaan**
  (`text_span`), ei tekstiä. Teksti luetaan aina lähteestä, joten R-19 pysyy voimassa;
- tunnistus kuten ratkaisuissa (otsikko ja kirjaintunnus) sekä lähdetekstin tiiviste;
- tekijä, aika, perustelu ja avustajan ehdotuksen tiiviste muokkaushetkellä.

Uudelleenajossa avustaja muuntaa ja kysyy kuten ennen. Jos ryhmällä on käyttäjän versio, se on
lopputulos, ja sääntömoottori tarkistaa sen. Avustajan uusi ehdotus säilyy vertailua varten.
Jos se on muuttunut muokkaushetkestä (esim. uusi linjaus tai tietopohja), kortti kertoo sen:
*Avustajan ehdotus on muuttunut – näytä ero*. Jos **lähdeteksti** on muuttunut (tiiviste ei
täsmää), versiota ei käytetä automaattisesti, vaan käyttäjä päättää.

### Kielimalli ja muokattu ryhmä

Päätös 30.11.2026 (T-18, kohta 2): kaavamääräyksiä ja kaavamääräysryhmiä on voitava käsitellä
kielimallilla myös silloin, kun niissä on lisätietoja tai käyttäjä on muokannut niitä.

*Toteutettu vaiheessa B (0.4.0, ADR-0022, kehote v4). Muokattu ryhmä lähetetään automaattisesti
kuten muut ryhmät, jos se ei ole varma (virheitä, varoituksia tai avoimia kysymyksiä). Painike
lähettää valitun ryhmän aina.*

Toteutus 0.3.4–0.3.6 ei lähettänyt käyttäjän muokkaamaa ryhmää kielimallille. Syy oli se,
että kielimallin vastaus korvaa koko ryhmän rakenteen, jolloin käyttäjän muutokset katoaisivat.
Muokkaamattomat ryhmät lisätietoineen käsitellään kielimallilla jo nyt: malli ehdottaa myös
lisätietoja, esim. pääkäyttötarkoituksen ja käyttötarkoituskohdistuksen.

Uusi toimintatapa vaiheessa B:

- Myös muokattu ryhmä lähetetään kielimallille, kun kielimalli on valittu. Pyynnössä on
  lähdeteksti, avustajan sääntöpohjainen tulos ja **käyttäjän versio vahvistettuna rakenteena**:
  kaavamääräykset, lisätiedot arvoineen ja sanallisen määräyksen lajit.
- Kielimallin vastaus ei korvaa käyttäjän versiota. Se näkyy Muokkaa-välilehdellä
  **ehdotuksina**, jotka käyttäjä voi ottaa käyttöön yksitellen. Ehdotus voi olla esimerkiksi
  puuttuva lisätieto, sanallisen määräyksen laji, uusi tulkintakysymys tai huomautus
  ristiriidasta. Hyväksytty ehdotus tallentuu käyttäjän versioon.
- Kustannusarvio näytetään ennen lähetystä kuten nyt. Muokkauksen jälkeen ryhmän voi lähettää
  uudelleen painikkeella *Pyydä kielimallin ehdotus*.
- Muokkaamattomien ryhmien pyyntö ei muutu. Muokatun ryhmän pyyntöön tulee uusi osa (käyttäjän
  versio) ja ohje sen käsittelystä. Tämä on kehotteen muutos (kehote v4, CLAUDE.md sääntö 4), ja
  laadintatilan tallenteet äänitetään tarvittaessa uudelleen kustannusarvion jälkeen. VOOKA-pyyntö
  muokkaamattomille ryhmille pysyy merkki merkiltä samana.
- Kielimallin vastausmuoto tuntee nyt vain koodiarvoiset lisätiedot. Jos mallin halutaan
  ehdottavan myös lukuja, arvovälejä tai aikavälejä (esim. osuus kerrosalasta), vastausmuotoa
  laajennetaan. Tämä muuttaa myös VOOKA-pyyntöä, joten se tehdään vasta, kun tallenteiden
  uusinnan kustannus on arvioitu ja hyväksytty.

| | A: käyttäjän versio (päätetty) | B: muutosluettelo, kohdistus kaavamääräykseen |
|---|---|---|
| Vastaa Arhoa | kyllä: mitä näet, se tallentuu | osittain |
| Poisto vie lisätiedot mukanaan | luonnostaan | vaatii ketjutussäännöt |
| Otsikko, tunnus, suure, sanallisen laji | sama malli | jokaiselle uusi toiminto |
| ⏳-tila ja uudelleenajo | ei tarvita | tarvitaan |
| Avustajan parannukset (uusi linjaus, tietopohja) | eivät päivity muokattuun ryhmään, ero näytetään | päivittyvät pohjaan, muutokset päälle |
| Toteutus | uusi ydinmoduuli ja ikkuna | pienempi, mutta monimutkaistuu jokaisen toiminnon myötä |

**Siirtymä**: 0.3.4–0.3.5-projektien muutosluettelot muunnetaan avattaessa käyttäjän
versioiksi, eli ne sovelletaan kerran avustajan ehdotukseen. Asetustiedoston `muokkaukset`
säilyy komentorivin erätyökaluna, ja sen tulos tallennetaan käyttäjän versiona. Projektin
muoto kasvaa (4), ja vanhat projektit avautuvat.

## 6 Arvot ja Arho-kirjasto

*Tehty vaiheessa A 29.11.2026 (versio 0.3.6, ADR-0021). Toteutus poikkesi suunnitelmasta
seuraavasti:*

- *Myös tehokkuusluku saa Arhon ja koodiston kuvauksen yksikön `k-m2/m2` (ennen ilman yksikköä).*
- *Syke hyväksyi myös keksityn yksikön, eli Ryhti ei tarkista yksikön kirjoitusasua (liite B).*
- *Pois jäävä aikaväli kerrotaan myös kirjaston kuvauksessa.*
- *Väliaikaiselle määräykselle tuli erillinen huomio R-22 (ei R-14:n alatapaus).*
- *Rajoitusmerkinnät (`rr`, `mrr`, `tr`, `mrk`) muuntuvat puutteellisesti. Niiden
  kaavamääräyslaji on sanallisen määräyksen alakoodi, joten tulokseen tulee virheet R-03, R-09 ja
  R-19, eikä Muokkaa-välilehti tarjoa niitä lisätiedon kohteeksi. Väliaikaista määräystä ei
  siksi voi vielä lisätä määräaikaiselle rakentamisrajoitukselle. Asia korjataan ennen vaihetta B
  tai sen yhteydessä (luku 4: väliaikainen määräys ensisijaisesti määräaikaisille).*
  *Korjattu vaiheessa B (0.4.0): rajoitus on sanallinen kaavamääräys, joka kantaa lähdetekstin
  ja ottaa osa-alueen, väliaikaisen määräyksen ja lajin. Syke hyväksyi rakenteen (liite B).*

- **Arvotyypit ja yksiköt dataksi Arhon asetusten mukaan.** Arhon `additional_information.yaml`
  (lisätiedot) ja `kaavamaaraykset.yaml` (kaavamääräysten arvot) kopioidaan lähdeaineistoksi
  `lahtoaineistot/arho/` (commit ja lisenssi `LAHDE.md`:hen). Tietopohjan rakentaja tekee
  niistä datan, jota avustaja käyttää. Avustaja täydentää omaa, esim. väliaikaisen määräyksen
  aikavälin.
- **Yksiköt Arhon kirjoitusasulla** (`k-m2`, `m3`, `%`) avustajan `k-m²`- ja `k-m³`-muotojen
  tilalle, jotta Arhoon viedyt arvot ovat samat kuin Arhossa syötetyt. Ennen muutosta
  tarkistetaan Syken testiympäristössä, että Ryhti hyväksyy molemmat (nyt hyväksytty `k-m²`
  ja `%`).
- **Arvoväli Arho-kirjastoon**: `value_data_type`, `numeric_range_min`, `numeric_range_max` ja
  `unit` (varmistettu, luku 3). Vienti korjataan heti (vaihe A).
- **Aikaväli**: Arhossa ei kenttää, joten sitä ei viedä kirjastoon. Vienti ja raportti kertovat
  tästä ("väliaikaisen määräyksen aikaväli ei siirry Arho-kirjastoon"). Ryhti-JSONiin se
  viedään.
- **Väliaikainen määräys**: arvo on valinnainen (Ryhti ja Arho). R-21 muuttuu huomioksi, kun
  aikaväli puuttuu. Uusi huomio tulee, jos väliaikainen määräys liitetään muuhun kuin
  määräaikaiseen kaavamääräykseen (Ryhti sallii). R-14 (määräaikaiselle pakollinen) ennallaan.
- **Kaavamääräyksen voimassaoloaika** (`periodOfValidity`) ei kuulu muunnokseen (luku 2).
- *Autopaikkojen sijoittuminen sallittu* saa Arhon mukaisen arvon (luku, asemakaava).
- Arhon oma maakuntakaavakirjasto käyttää käyttötarkoituskohdistuksen arvolle avainta `value`,
  jota Arhon lataaja ei lue. Avustaja käyttää avainta `code_value`, kuten Arhon yleis- ja
  asemakaavakirjastot. Asia kannattaa kertoa Arhon kehittäjille.
- Käytännön varmistus on tehtävän T-14 lataustesti Arhossa (vaihe 6).

## 7 Muokkauksesta takaisin muunnokseen

Muokkaus palvelee muunnosta. Kun käyttäjä korjaa saman asian toistuvasti, avustajan pitää
oppia se:

- **Tallenna hyväksytyksi muunnokseksi**: käyttäjän versiosta tehdään ehdotus
  hyväksyttyjen muunnosten tiedostoon (`org/tampere/hyvaksytyt.yaml`). Sen hyväksyy
  linjauksista vastaava, ja tietopohja rakennetaan uudelleen. Seuraavalla kerralla sama otsikko
  muuntuu suoraan oikein, varmuus on korkea, eikä muokkausta tarvita.
- **Sanastoehdotukset**: toistuvat korjaukset (esim. otsikon sana → lisätieto) kootaan
  raporttiin ehdotuksiksi sanastoon.
- **Raportin mittari**: kuinka moni ryhmä muunnettiin sellaisenaan ja kuinka moni muokattiin
  (ja miten). Mittari kertoo, mitä tietopohjassa kannattaa parantaa.
- Myöhemmin käyttäjän versioita voi käyttää kielimallin esimerkkeinä. Tämä vaatii kehotteen
  version noston ja tallenteiden uusinnan (CLAUDE.md, sääntö 4).

*Tehty vaiheessa C 30.11.2026 (versio 0.4.1, ADR-0023). Toteutus poikkesi luonnoksesta
seuraavasti:*

- *Ehdotus hyväksytyiksi muunnoksiksi tehdään viennissä (Vienti → Ehdotus hyväksytyiksi
  muunnoksiksi) tai komennolla `kma learn`, ei omalla painikkeella Muokkaa-välilehdellä. Mukana
  ovat kaikki käytössä olevat käyttäjän versiot, joissa ei ole sääntövirheitä. Muokkaa-välilehti
  kertoo mahdollisuudesta.*
- *Hyväksyjä käyttää työkalua `tools/approve_conversions.py`. Työkalu tarkistaa koodit ja lisää
  merkinnät tiedostoon `hyvaksytyt.yaml`, minkä jälkeen tietopohja rakennetaan uudelleen.*
- *Hyväksytyn muunnoksen muotoon tulivat arvot (luku, arvoväli, aikaväli), muiden koodistojen
  koodit, tyyppi, kaavataso, lähdetekstin tiiviste ja sanalliset määräykset lajeineen. Jos
  lähdeteksti on muuttunut, rakenne on hyväksytyn mukainen, mutta sanallisen määräyksen lajit
  tulevat sanastosta ja varmuus on keskitaso.*
- *Sanastoehdotuksiin tulivat myös K5-ratkaisut (otsikon sana → kaavamääräyslaji), poistetut
  lajit ja niiden tuonut vartalo, sanallisen määräyksen kaavamääräyslaji (L-04) ja numeroarvon
  tuntematon yksikkö.*
- *Mittari näyttää myös rakenteen lähteen (Katja-liite 4, hyväksytty muunnos, koodien nimet,
  sanasto, käyttäjän ratkaisu, kielimalli), ja CSV-raportissa ovat sarakkeet `muokattu` ja
  `muutokset`.*
- *Käyttäjän versioita ei vielä käytetä kielimallin esimerkkeinä (vaihe D). Hyväksytyt
  muunnokset ovat esimerkkejä kuten ennenkin, esimerkkien muodossa.*

## 8 Vaiheistus

| Vaihe | Sisältö | Laajuus |
|---|---|---|
| **A** (0.3.6) ✔ tehty 29.11.2026 | Arho-kirjastoon arvovälit (`numeric_range_min/max`), aikavälistä ilmoitus. R-21: väliaikaisen aikaväli huomioksi, uusi huomio väliaikaisesta muussa kuin määräaikaisessa (R-22). Yksiköt Arhon kirjoitusasulla (Syke-tarkistus). Arvotyypit Arhon asetuksista dataksi. ADR-0020:n korjaus. ADR-0021. | pieni; ainoa käyttöliittymämuutos valintaruutu *Anna aikaväli* |
| **B** (0.4.0) ✔ tehty 30.11.2026 | Muokkaus telakassa Arhon lomakkeen tapaan ja käyttäjän versio (ADR-0022), kielimallin ehdotukset muokatulle ryhmälle (luku 5): ryhmän tiedot, kaavamääräyskortit (lisäys hakupuusta, poisto, suureen arvo), lisätiedot kortin sisällä arvoineen, sanallisen määräyksen laji, elävä tarkistus, palautus ja ero, siirtymä vanhoista muutosluetteloista; rajoitusmerkinnät (luku 6). Logiikka ytimeen (pytest), ikkuna `plugin/`-kansioon, savutesti ja kuvakaappaukset. | suuri |
| **C** (0.4.1) ✔ tehty 30.11.2026 | Muokkauksesta takaisin muunnokseen (luku 7): hyväksytyn muunnoksen ehdotus, sanastoehdotukset, raportin mittari (ADR-0023). | keskikokoinen |
| **D** (tarpeen mukaan) | Kaavoitusteema, aihetunniste, ryhmänumero, ruotsinkielinen otsikko, yleismääräysryhmien muokkaus, laajuus *kaikki samankaltaiset*, kielimallin esimerkit. | palautteen mukaan |

Vaihe A tehtiin 29.11.2026 (0.3.6), vaihe B 30.11.2026 (0.4.0, ADR-0022) ja vaihe C 30.11.2026
(0.4.1, ADR-0023). Vaiheen B kokeilu on tehtävä T-20 ja vaiheen C kokeilu T-21
([`kayttajan_tehtavat.md`](kayttajan_tehtavat.md)). Hyväksyttyjen muunnosten hyväksyntä on
tehtävä T-22.

## 9 Päätettävät asiat (T-18)

**Käyttäjän päätökset 30.11.2026**:

1. Telakassa, kuten nyt (luku 4).
2. Käyttäjän versio, kuten suositeltiin. Lisäksi kielimallin on voitava käsitellä myös
   lisätietoja sisältäviä ja muokattuja ryhmiä (luku 5, *Kielimalli ja muokattu ryhmä*).
3. Yksiköt suosituksen mukaan (Arhon kirjoitusasu, toteutettu 0.3.6).
4. Aikaväli suosituksen mukaan (valinnainen, toteutettu 0.3.6).
5. Ruotsinkielinen otsikko ja kaavoitusteemat vaiheessa D.

Alkuperäiset kysymykset:

1. **Muokkaus omassa ikkunassa** kuten Arhossa vai telakan välilehdellä? *Suositus*: oma
   ikkuna (leveys, Arhon käytäntö).
2. **Käyttäjän versio (A) vai muutosluettelo (B)**, luku 5? *Suositus*: käyttäjän versio.
3. **Yksiköt** Arhon kirjoitusasulla (`k-m2`, `m3`) vai yläindeksein (`k-m²`, `k-m³`)?
   *Suositus*: Arhon mukaan, jos Syke hyväksyy. *Vaiheessa A (0.3.6) toteutettu suosituksen
   mukaan, koska Syke hyväksyi (liite B); vahvistus odottaa.*
4. **Väliaikaisen määräyksen aikaväli** valinnainen vai pakollinen? *Suositus*: valinnainen
   (Ryhti ja Arho), huomio jos puuttuu. *Vaiheessa A (0.3.6) toteutettu suosituksen mukaan;
   vahvistus odottaa.*
5. Tarvitaanko **ruotsinkielinen otsikko** (Arho tukee) ja **kaavoitusteemat** jo vaiheessa B?

## 10 Testaus ja hyväksyminen

- **Ydin (pytest, CI)**:
  - käyttäjän version tallennus ja palautus;
  - uudelleenajo, kun avustajan ehdotus muuttuu;
  - vanhentuminen, kun lähdeteksti muuttuu;
  - kaavamääräyksen poisto ja sen lisätiedot;
  - arvojen tarkistus;
  - R-19 sanalliselle tekstille;
  - VOOKA-kielimallipyyntö ennallaan muille ryhmille;
  - siirtymä 0.3.4–0.3.5-projekteista;
  - Arho-kirjaston kentät (arvoväli; aikaväli puuttuu).
- **Kielimalli**: muokatun ryhmän pyyntö (käyttäjän versio mukana), ehdotusten käyttöönotto,
  muokkaamattomien ryhmien pyyntö ennallaan; tallennetut vastaukset (ei verkkoa CI:ssä).
- **Esimerkit yleiskaavoista** (strateginen yleiskaava, vaiheyleiskaava, osayleiskaava).
- **QGIS-savutesti**: Muokkaa-välilehti ja käyttäjän versio esimerkkiryhmälle (Työpaikkojen alue +
  Asumisen alue + osuus 30 % Asumisen alueelle + poisto). Kuvakaappaukset ikkunasta ilman
  näkyvää näyttöä.
- **Syke**: uudet arvot ja yksiköt testiympäristössä.
- **Käyttäjän kokeilu** (uusi T-tehtävä) ja **Arho-lataus** (T-14, vaihe 6).

## Liite A: Arhon lähdekoodista luetut kohdat (commit `fe456a8`, 19.11.2026)

| Tiedosto | Havainto |
|---|---|
| `core/models.py` | `RegulationGroup` (heading, letter_code, color_code, group_number, regulations, propositions, category); `Regulation` (regulation_type_id, value, additional_information, regulation_number, theme_ids, subject_identifiers, verbal_regulation_type_ids, elinkaari ja voimassaolo); `AdditionalInformation` (type, value); `AttributeValue` (value_data_type, numeric_value, numeric_range_min, numeric_range_max, unit, text_value, text_syntax, code_list, code_value, code_title, height_reference_point): ei aikavälikenttiä. Kirjastomuunnokset `from_template_dict` ja `into_template_dict`. |
| `core/template_manager.py` | Kirjastomuoto 2, tyhjät arvot jätetään pois, uudempi muoto hylätään |
| `gui/dialogs/plan_regulation_group_form.py` ja `.ui` | Ikkuna *Luo kaavamääräysryhmä*: Otsikko, Kirjaintunnus, Ryhmänumero, Värikoodi, Tyyppi; kaavamääräysten hakupuu (`TreeWithSearchWidget`) ja kuvaus; *Lisää suositus*; *OK* |
| `gui/components/plan_regulation_widget.py` | Kaavamääräyksen kortti: *Arvo*, *Laji* (sanallinen), *Muu tieto* → Aihetunniste, Kaavoitusteema, Lisätieto (alavalikot otsikkotason koodeittain); lisätiedot kortin sisällä; *Poista kaavamääräys* |
| `gui/components/additional_information_widget.py` | Lisätiedon rivi: nimi, arvokenttä asetuksen mukaan, *Poista lisätieto* |
| `gui/components/value_input_widgets.py` | Arvokentät: desimaali, kokonaisluku, kokonaislukuväli, kielistetty teksti, koodi; muille "ei vielä toteutettu" |
| `resources/configs/additional_information.yaml` | Lisätietojen arvotyypit: kerrokset `NumericRange`; osuudet `PositiveNumeric` (`k-m2`, `%`, `m3`); kohdistus ja poisluettava `Code` (kaavamääräyslaji); rakennusluvan peruste `Code` (oikeusvaik_YK); autopaikkojen sijoittuminen `PositiveNumeric`; väliaikaiselle ei arvoa |
| `resources/configs/kaavamaaraykset.yaml` | Kaavamääräysten arvotyypit ja yksiköt (esim. sallittu kerrosala `PositiveNumeric` `k-m2`, kerrosluku `PositiveNumericRange`); sanalliset (myös määräaikaiset) `LocalizedText` |
| `project/layers/code_layers.py` | Sanallisiin kaavamääräyslajeihin kuuluvat myös määräaikainen rakentamisrajoitus ja määräaikainen kielto rakennuksen rakentamiseksi |
| `resources/libraries/regulation_groups/katja_*.yaml` | Arhon Katja-kirjastot: koodiarvoinen lisätieto `code_value` (yleis- ja asemakaava) tai `value` (maakuntakaava) |

## Liite B: Syken testiympäristön tarkistukset 29.11.2026

Synteettinen testikaava (`ryhti_json.synthetic_plan`), yksi ryhmä kerrallaan:

- Arvot (työpaikkojen alue + sanallinen määräys):
  - osuus kerrosalasta 30 % (`PositiveNumeric`, `%`): hyväksytty;
  - osuus 2 000 k-m² (`PositiveNumeric`, `k-m²`): hyväksytty;
  - väliaikainen määräys, aikaväli (`TimePeriodDateOnly`): hyväksytty;
  - kerrokset 1–2: hyväksytty vain tyyppinä `NumericRange` (Ryhdin viesti: sallittu
    tietotyyppi on vain `NumericRange`). `PositiveNumericRange`, `DecimalRange` ja
    `PositiveDecimalRange` hylättiin;
  - toinen käyttötarkoitus (asumisen alue + pääkäyttötarkoitus): hyväksytty.
- Väliaikaisuus: luvun 2 taulukko.

Vaihe A, 29.11.2026: ryhmät tehtiin muuntimella, ja vain yksikkö vaihdettiin ennen lähetystä.
Suureryhmien sanalliselle määräykselle annettiin sanallisen määräyksen laji (ilman sitä Ryhti
hylkää ryhmän säännöllä `verbal-regulation-codevalue`, yksiköstä riippumatta).

| Tapaus | Ryhti |
|---|---|
| työpaikkojen alue + osuus kerrosalasta 2 000 `k-m2` (`PositiveNumeric`) | hyväksyy |
| työpaikkojen alue + osuus rakennustilavuudesta 5 000 `m3` | hyväksyy |
| työpaikkojen alue + väliaikainen määräys ilman arvoa (avustajan oma vienti) | hyväksyy |
| sallittu kerrosala 6 000 `k-m2` (suure) | hyväksyy |
| sallittu kerrosala 6 000 `k-m²` (vertailu) | hyväksyy |
| tehokkuusluku 0,6 `k-m2/m2` (`PositiveDecimal`) | hyväksyy |
| tehokkuusluku 0,6 ilman yksikköä (vertailu) | hyväksyy |
| keksitty yksikkö `xyz` suureessa ja lisätiedossa | hyväksyy: yksikön kirjoitusasua ei tarkisteta |

Vaihe B, 30.11.2026: rajoitusmerkinnät ja muokatut esimerkkiryhmät.

| Tapaus | Ryhti |
|---|---|
| määräaikainen rakentamisrajoitus (osa-alue, väliaikainen) ilman tekstiä ja lajia + erillinen sanallinen määräys | hylkää (`verbal-regulation-codevalue`: rajoitukselta puuttuu sanallisen määräyksen laji) |
| määräaikainen rakentamisrajoitus tekstein ja lajein (osa-alue, väliaikainen) | hyväksyy |
| määräaikainen rakentamisrajoitus tekstein ilman lajia | hylkää |
| rakentamisrajoitus (osa-alue), laji ilman tekstiä | hyväksyy |
| pelkkä sanallinen määräys aluemaisessa ryhmässä | hylkää (pääkäyttötarkoitus tai osa-alue puuttuu) |
| avustajan viemät muokatut ryhmät: Työpaikkojen alue + Asumisen alue + osuus 30 %; mrr + väliaikainen (aikavälin kanssa ja ilman) + laji; Työpaikkojen alue + sallittu kerrosala 6 000 `k-m2` käsin | hyväksyy kaikki |
