# Suunnitelma: kokeiluhuomiot versiosta 0.23.0 (Teemaprojekti)

- Tila: hyväksytty 23.12.2026, K-1–K-4 suositusten mukaan (T-77). Osat A–C toteutettu versiossa 0.23.1, D ja E versiossa 0.24.0.
  Toteutuksen tarkennukset: ADR-0037.
- Lähde: käyttäjän huomiot kokeilusta 23.12.2026.
- Liittyy: ADR-0033 (kaavamääräyslajin haku), ADR-0035 (Ehdotus-välilehti), ADR-0036 (virherivit, tallennus).
- Rajaus: kielimallin kehotteisiin, tallenteisiin ja kielimallille lähtevään pyyntöön ei kosketa. Muunnoksen tulos
  ei muutu.

## 1 Yhteenveto

| Huomio | Muutos | Osa |
|---|---|---|
| Virherivin toinen rivi alkamaan *Vinkki:* | Tehdään | A |
| *Tallenna ratkaisu* on riittävän nopea | Ei muutoksia | – |
| Avoimista kysymyksistä ei mainintaa *Tulokset*-välilehdellä | Oma kohta tuloksiin, linkki ryhmän kysymykseen | A |
| Selkeä siirtyminen seuraavaan vaiheeseen | Painike välilehtien alareunaan | B |
| Monta vierityspalkkia hakua käytettäessä | Kaksi suljettavaa laatikkoa, ja hakutulokset saavat vapautuvan tilan | C |
| Hakutulokseen kaavamääräyslajin hierarkia | Polku tulosriville ja linkki, joka avaa saman haaran lajit | D |
| *Tallenna ja luovuta…* jumittaa käyttöliittymän | Näkyvä ilmoitus, ja tallennus taustalla | E |

## 2 Mitä selvisi

1. **Avoimien kysymysten määrä on jo *Tulokset*-välilehdellä, mutta se ei erotu.** Se on ylimmän rivin lopussa:
   *… yksikköä, hyväksyttävissä sellaisenaan …, avoimia kysymyksiä 3*. Tekstilaatikossa niitä ei mainita.
2. **Hierarkia ei näy selailussa.** Haun *Koodiston ryhmät* eivät ole koodiston hierarkia: esimerkiksi ryhmässä
   *Aluevaraukset* on 70 lajia kahdeksasta eri yläkoodista. Pelkkä polku hakutuloksessa ei siis vielä kertoisi,
   mistä naapurilajit löytyvät. Siksi osa D lisää myös linkin.
3. **Tarkempia koodeja näkee, rinnakkaisia ei.** Tulosrivin alla on *Tarkempia koodeja*, mutta yleiskaavan 163
   lajista 130:llä ei ole tarkempia koodeja. Niiden kohdalla lista ei ohjaa eteenpäin.
4. **Luovutuksen oma työ on nopea testiaineistolla.** Mitattu tällä koneella paikalliselle levylle:

   | Aineisto | Tiedosto | Aika |
   |---|---|---|
   | 41 ryhmää, 38 kohdetta | 0,3 Mt | 0,05 s |
   | 410 ryhmää, 380 kohdetta (monistettu) | 2,9 Mt | 0,3–0,4 s |

   Viive sinulla johtuu siis todennäköisesti aineiston tarkoista geometrioista (suurempi tiedosto), verkkolevystä tai
   Windowsin tallennusikkunasta. Mikä niistä, **ei ole mitattu**. Osa E auttaa kahdessa ensimmäisessä.
5. **Tallentamattomat muokkaukset voivat kadota huomaamatta.** *Muokkaa*-välilehden muutokset, joita ei ole tallennettu
   painikkeella *Tallenna muutokset*, eivät tule mukaan luovutukseen, eikä siitä varoiteta. Ne häviävät myös, kun kaava
   muunnetaan uudelleen, esimerkiksi toisen ryhmän *Tallenna ratkaisu* -painikkeella. Löytyi koodia lukemalla. Uudet
   siirtymispainikkeet tekisivät tästä yleisempää, joten korjaus kuuluu osaan B.

## 3 Muutokset

### A Tulokset-välilehti

1. Jokaisen kohdan toinen rivi alkaa tekstillä **Vinkki:**. Muutama nykyinen teksti on toteamus eikä neuvo (esim.
   *Yleismääräys viittaa tiettyihin merkintöihin*). Ne kirjoitetaan neuvoiksi.
2. Virheiden jälkeen tulee kohta **Avoimet tulkintakysymykset**:

   > **Avoimet tulkintakysymykset (3)** – eivät estä vientiä
   > - **ASUMISEN ALUE**: Valitse kaavamääräyslaji. *Ratkaise →*
   > - **MELUALUE** (2 kysymystä): … *Ratkaise →*

   *Ratkaise →* avaa ryhmän kysymyksen. Kysymyksiä ei lasketa virheiksi.
3. Nykyinen painike *Siirry ratkaisemaan kysymyksiä…* kertoo määrän: **Ratkaise 3 avointa kysymystä →**. Kun avoimia
   ei ole, painikkeessa lukee *Siirry kysymyksiin ja muokkaukseen →*.

### B Siirtyminen seuraavaan vaiheeseen

1. Painikkeet, aina samassa paikassa oikealla alhaalla:

   | Välilehti | Painike |
   |---|---|
   | *Ehdotus* | **Siirry Muokkaa-välilehdelle →** |
   | *Muokkaa* | **Siirry vaiheeseen 4 Tarkistus →** |
   | *4 Tarkistus* | **Siirry vaiheeseen 5 Luovutus →** |

2. Painike on vieritettävän osan alapuolella, joten se näkyy aina (K-1). Se vie yhden rivin korkeutta.
3. Painikkeet eivät estä mitään. Jos kysymyksiä on auki, *Muokkaa*-välilehden painikkeen vieressä on *3 avointa
   kysymystä* -linkki. Näin yhden ryhmän jälkeen ei siirrytä vahingossa eteenpäin.
4. **Tallentamattomat muokkaukset** (luvun 2 kohta 5):
   - Siirtyminen vaiheeseen 4 ja *Tallenna ja luovuta…* kysyvät: *Tallenna*, *Hylkää* tai *Peruuta*. Kysymys nimeää
     ryhmät.
   - Toisen ryhmän tallennus tai uusi muunnos ei enää hävitä niitä. Jos ryhmän sisältö on muuttunut muunnoksessa,
     siitä kerrotaan.

### C Vähemmän vierityspalkkeja

1. **Kaavamääräysryhmät** (suodatin ja luettelo) ja **Valittu kaavamääräysryhmä** (rakenne ja lähdeteksti) ovat
   `QgsCollapsibleGroupBox`-laatikoita.
2. Suljettunakin otsikko kertoo olennaisen: *Kaavamääräysryhmät (41)* ja *Valittu kaavamääräysryhmä: ASUMISEN ALUE*.
   Pitkä nimi lyhennetään.
3. Suljetun laatikon tila siirtyy kysymykselle ja haulle. Hakutulosten lista kasvaa tilan mukaan, joten sitä ja koko
   korttia ei tarvitse vierittää yhtä paljon.
4. Laatikot pysyvät sellaisina kuin jätit ne, kun vaihdat ryhmää tai tallennat ratkaisun (K-3).

### D Kaavamääräyslajin hierarkia hakutuloksessa

Esimerkki haulla *puisto* (polut ovat koodistosta):

> **Puisto** VP
> Viheralue → Virkistysalue · *nimi*
>
> **Leikkipuisto** VK
> Viheralue → Virkistysalue · *sanan osa*
>
> **Hautausmaa** EH
> Erityisalue · *kuvaus*

1. Polku on nimen alla omalla rivillään, ei suluissa nimen perässä (K-2). Pisin yleiskaavan polku on 106 merkkiä
   (*Työpaikkojen alue → … → Myymälärakennusten alue*), ja kapeassa paneelissa se sotkisi nimen luettavuuden.
2. Valitun lajin kuvauksessa on rivi *Koodiston hierarkia*, jossa **jokainen taso on linkki**. Linkki näyttää listassa
   kaikki sen haaran lajit sisennettyinä, esimerkiksi *Virkistysalue*: lähivirkistysalue, puisto, leikkipuisto ja
   muut. Paluu hakutuloksiin on listan ylimpänä.
3. Yläkoodia, jota ei voi käyttää määräyksessä (otsikkotason koodi tai väärä kaavataso), ei voi valita, mutta sen haaran
   voi avata.
4. Sama haku on *Muokkaa*-välilehdellä ja *Tekstimuunnoksessa*, joten muutos näkyy niissäkin.

### E Luovutuksen tallennus

1. *Tallenna ja luovuta* -ikkunan sulkeuduttua painikkeen paikalle tulee heti **Tallennetaan luovutusta…** ja
   edistymispalkki. Painikkeet eivät ole käytössä sen aikana.
2. Tiedoston muodostus ja kirjoitus siirtyvät taustatyöksi, joten QGIS ei jumitu verkkolevyn takia.
3. Lopuksi samassa kohdassa lukee **✔ Luovutettu** *tiedosto*, aika ja kesto. Virheestä kerrotaan samassa kohdassa, eikä
   projekti silloin merkitse itseään luovutetuksi.
4. Jos muokkaat projektia tallennuksen aikana, muutos jää tallentamattomaksi eikä katoa.
5. Myös tavallinen *Tallenna* toimii samoin. QGISia suljettaessa odotetaan, että tallennus on valmis.

### Järjestys

- **0.23.1: A, B ja C.**
- **0.24.0: D ja E.**

Jokaisessa versiossa: ensin epäonnistuvat testit, sitten muutos. Lisäksi QGIS-savutestit, kuvakaappaukset kapeasta
paneelista, käyttöohje, ADR ja kokeilutehtävä.

## 4 Kysymykset (tehtävä T-77)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Missä siirtymispainike on? | a) aina näkyvissä välilehden alareunassa; b) sisällön lopussa, jolloin se näkyy vasta vierittämällä | **a**: painikkeen tarkoitus on kertoa seuraava vaihe, joten sen pitää näkyä. Vie yhden rivin korkeutta |
| K-2 | Miten hierarkia näkyy hakutuloksessa? | a) omalla rivillä nimen alla, ja kuvauksessa linkit haaroihin; b) suluissa nimen perässä (ehdotuksesi); c) koko tulos puuna | **a**: nimi pysyy luettavana myös kapeassa paneelissa, ja linkistä löytyvät saman haaran muut lajit. Puu hajottaisi parhausjärjestyksen |
| K-3 | Sulkeutuvatko osan C laatikot itsestään, kun haku avautuu? | a) eivät, vain sinä suljet ja avaat ne; b) *Kaavamääräysryhmät* sulkeutuu haun avautuessa | **a**: ryhmäluettelo ei katoa yllättäen. Muutetaan, jos sulkeminen käsin tuntuu turhalta työltä |
| K-4 | Missä paneeleissa osat B ja C tulevat käyttöön? | a) laatikot ja *Siirry Muokkaa-välilehdelle* kaikissa, vaiheisiin 4 ja 5 siirtyminen vain *Teemaprojektissa*; b) kaikki vain *Teemaprojektissa* | **a**: *Kysymykset ja muokkaus* on kaikissa paneeleissa sama näkymä, mutta vaiheet ovat eri paneeleissa erilaiset |
