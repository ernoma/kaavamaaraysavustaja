# Suunnitelma: korjaukset kokeilun T-56 palautteen perusteella

- Tila: **hyväksytty 20.12.2026**: käyttäjä hyväksyi suositukset K-1–K-10 (luku 4, tehtävä
  T-57). Päätös on kirjattu ADR:ksi
  [ADR-0030](adr/0030-korjaukset-kokeilun-t56-perusteella.md). Osat S1 (0.13.3), S2 (0.13.4),
  S3 (0.14.0), S4 (0.14.2–0.14.3; 0.14.1 oli kirjaintunnusten kertatäyttö), S5 (0.14.4) ja S6 (0.15.0)
  toteutettu 20.12.2026; kokeilu T-56 jatkuu.
- Lähde: käyttäjän palaute kokeilusta T-56 (roolien paneelit 0.13.2, 20.12.2026).
- Liittyy: [ADR-0029](adr/0029-roolien-paneelit-teemaprojekti-ja-kaavan-kokoaminen.md) (paneelit,
  luovutus ja palaute), ADR-0022 (käyttäjän versio), ADR-0027 (kaavasuunnittelija ensisijainen
  käyttäjä). Päätösten jälkeen muutokset kirjataan uudeksi ADR:ksi (ADR-0030), joka muuttaa
  ADR-0029:n kohtia 3–5 ja 7.
- Rajaus: vain käyttöliittymä ja sen logiikka. Kielimallin kehotteisiin, tallenteisiin tai
  Ryhti-JSONin sisältöön ei kosketa: viennit pysyvät merkki merkiltä samoina (tiedostonimet
  voivat muuttua, luku 3.10).

## 1 Löydökset ja nykytila

| # | Löydös | Nykytila koodissa |
|---|---|---|
| P-1 | *Tuo asetukset…* -ikkunassa ja muualla kaavasuunnittelijan näkymissä on lyhenteitä, esim. K16 | Ikkunan rivi "Ratkaisut (myös lähes samojen valinnat K16)" (`core/plan.py`). Tulkintakysymysten perusteluissa ja tilariveillä on kysymystyyppien ja suunnitelmien tunnuksia (K1–K16, "suunnitelma 6.10 K5", "(K-4)", "(K-6)"), sääntöjen tunnuksia (R-26) ja vaiheiden tunnuksia (H3) |
| P-2 | Tuodut tasot teemoittaisiin tasoryhmiin | `linking/layers.find_or_add_layer` lisää tason projektin juureen |
| P-3 | *Tarkista* (4 Tarkistus) on turha ja hämmentävä, kun *Tarkista Sykellä* on olemassa | *Tarkista* ajaa avustajan säännöt, paikallisen Ryhti-skeeman ja geometrian. Skeematarkistus tarvitsee `jsonschema`-paketin, jota QGISissa ei ole, joten tulos kertoo puuttuvasta paketista. Säännöt ajetaan jo muunnoksessa |
| P-4 | Valmiusrivi "Teemat ja tasot ovat samat kuin muunnoksessa" on epäselvä | `core/panels.readiness`, kohta `tasot`: kertoo, onko tasoja tai teemoja muutettu muunnoksen jälkeen |
| P-5 | "Sääntöjen virheitä ei ole" on epäselvä; "Validointivirheitä ei ole" olisi selvempi | Kohta `virheet`: avustajan omat tarkistukset (Ryhdin sääntöjen paikallinen tarkistus), ei Syken validointi |
| P-6 | Kansallisten kaavoitusteemojen valintaa on vaikea löytää | *1 Teemat*, sarake *Kansalliset*: solussa on reunaton painike, joka näyttää tavalliselta tekstiltä. Valmiusrivi ohjaa vain vaiheeseen, ei valintaan |
| P-7 | "Teemaote" on epäselvä termi | Teeman vienti tarkistusta varten (`_teemaote`), ei toimiteta Ryhtiin |
| P-8 | Ilmoitus "luovutettu kokoajalle" on huomaamaton; käytä QGISin viestipalkkia | `PanelSession.notify` käyttää jo viestipalkkia varoituksiin ja ilmoituksiin, mutta onnistumiset (luovutus, vienti, tallennus, palaute) kirjoitetaan vain paneelin tilariville tai tulosruutuun |
| P-9 | Kirjaintunnus on kahdella välilehdellä (Ehdotus ja Muokkaa) | Itse asiassa kolmessa paikassa: *3 Muunnos → Tulokset* (puuttuvat tunnukset, *Tallenna kirjaintunnukset ja aja uudelleen*), *Ehdotus* (tunnus otsikolle, kaikille saman otsikon ryhmille, kaavan asetuksiin) ja *Muokkaa* (yhden ryhmän käyttäjän versio, ADR-0022) |
| P-10 | Kaavasuunnittelijan muistiinpano kokoajalle on piilossa (Valmius-sarakkeen vihjeessä); puuttuvankin muistiinpanon pitäisi näkyä | `assembly_row.tip` sisältää muistiinpanon; luettelossa ei ole saraketta eikä näkymää sille |
| P-11 | Käyttäjien kirjoittama palaute ja työkalun tuottamat havainnot erilleen; työkalun tuotos on "havainnot"; kokoajalle helppo tapa kirjoittaa palautetta | Palautetiedostossa on vain työkalun havainnot (`Feedback.items`); kokoaja ei voi kirjoittaa tekstiä |
| P-12 | *Lue palaute uudelleen* on turha; kohta *Palaute kokoajalta* → *Havainnot kokoajan työkalusta* | Tiedosto luetaan avattaessa ja tallennettaessa sekä painikkeella |
| P-13 | Tallenna, Avaa, Luovuta, Tuo asetukset ja Vie asetukset ovat osin päällekkäisiä; yhtenäistettävä kaavasuunnittelijan näkökulmasta (asetukset projektin tallennuksen ja avauksen alatoimintona, luovutus tallennuksen kautta, muistiinpanot avattaessa esikatselussa) | Erilliset painikkeet *Tallenna* (nuolesta *Tallenna nimellä…*), *Avaa projekti…*, *Vie asetukset…*, *Tuo asetukset…* (osat rasteilla), *Uusi* ja vaiheen 5 *Luovuta kokoajalle…* (tallentaa ja kirjaa luovutuksen) |
| P-14 | Tiedostonimien alkuun päivämäärä `vvvvkkpp_` (esim. `20261220_`) | Ehdotettu nimi tulee kaavan nimestä (`plan.suggested_plan_stem`) tai projektin nimestä, ilman päivämäärää |
| P-15 | Kokoajan *5 Vienti*: ilmoitukset jäävät tulosruudun alle piiloon | Tulos ja tilarivi paneelin alaosassa |
| P-16 | *5 Vienti*: vain Ryhti-vienti, ei muunnosprojektia; mikä raportti on; Arho-YAML-tiedostot kuten tekstimuunnoksen *3 Vienti* -vaiheessa | Vienti kirjoittaa aina muunnosprojektin, Ryhti-JSONin ja Markdown-raportin (kaavan tarkistukset, ratkaisut, teemaprojektit, palautteen tiivistelmä). Tekstimuunnoksen vienti valitaan rasteilla: muunnosprojekti, raportti (Markdown, HTML), Ryhti-JSON, Arho-kirjasto, ehdotus hyväksytyiksi muunnoksiksi. Kaavakohdepohjat (Arho) tehdään telakan välilehdellä |

## 2 Periaatteet

1. **Kaavasuunnittelijan kieli.** Näkyvissä teksteissä ei ole sisäisiä tunnuksia (kysymystyypit,
   suunnitelmien kohdat, ADR:t, vaiheiden tunnukset). Tunnukset jäävät vihjeisiin, lokiin ja
   raporttiin, joissa niistä on hyötyä tuelle ja kehittäjälle (K-1).
2. **Palaute on ihmisen, havainnot ovat työkalun.** *Palaute* ja *muistiinpano* ovat käyttäjän
   kirjoittamaa tekstiä. Työkalun tuottamat rivit ovat *havaintoja*. Termit erotetaan
   käyttöliittymässä, ohjeessa, tiedostossa ja sanastossa.
3. **Ilmoitukset QGISin viestipalkkiin.** Toiminnon tulos (onnistui, varoitus, virhe) näytetään
   viestipalkissa. Paneelin tilarivi ja tulosruutu jäävät yksityiskohtia varten.
4. **Yksi paikka yhdelle asialle.** Sama arvo muokataan yhdessä paikassa; muualla se näytetään
   ja linkitetään sinne.
5. **Ei mitään asennettavaa.** Toiminto, joka tarvitsee Python-paketin, jota QGISissa ei ole,
   ei näy käyttäjälle.

## 3 Korjaukset

### 3.1 Lyhenteet pois näkyvistä teksteistä (P-1)

- Käydään läpi paneelien Teemaprojekti ja Kaavan kokoaminen sekä yhteisen kysymys- ja
  muokkausosan näkyvät tekstit: otsikot, rivit, tilarivit, ikkunat ja tulosruudut.
- Kysymystyypin tunnus korvataan sen nimellä (esim. *Koodistosta puuttuu sopiva koodi*), joka
  luetaan tietopohjasta. Perusteluista poistetaan suunnitelmaviittaukset ("suunnitelma 6.10 K5").
  Ydin tuottaa perustelun ilman viittausta, tai näyttökerros poistaa viittauksen (`core`-funktio,
  testataan CI:ssä). Kehotteisiin ei kosketa.
- Sääntöjen tunnukset (R-26) jäävät vihjeeseen ja raporttiin (K-1).
- *Tuo asetukset…* -ikkunan rivi: "Ratkaisut (myös lähes samojen tekstien yhdistäminen)".
- Yksikkötesti (CI) estää tunnukset paneelien näkyvissä teksteissä: tarkistus käy läpi
  tekstit, jotka tuottavat `core/panels.py`, `readiness`, `feedback` ja tarkistusrivit.

### 3.2 Tasot teemojen tasoryhmiin (P-2)

- *Tuo asetukset…* (ja jatkossa *Avaa vain asetukset*, luku 3.9) lisää puuttuvat tasot
  tasoryhmään, jonka nimi on teeman nimi (esim. *Kaupunkirakenne*). Ryhmä tehdään tarvittaessa
  tasopuun alkuun.
- Tasoa, joka on jo QGIS-projektissa, ei siirretä: käyttäjän oma järjestys säilyy (K-2).
- Toteutus `linking/layers.py`:ssä (`find_or_add_layer(…, group=…)`), savutesti tarkistaa ryhmät.

### 3.3 Tarkista pois; tarkistukset ajantasaisina (P-3)

- Painike *Tarkista* poistuu molemmista paneeleista. Paikallinen skeematarkistus ja sen
  ilmoitus puuttuvasta `jsonschema`-paketista poistuvat paneeleista (komentorivillä ja
  kehityksessä tarkistus säilyy).
- Avustajan tarkistukset (säännöt) näkyvät vaiheessa *4 Tarkistus* aina ajan tasalla: ne
  päivittyvät muunnoksen, ratkaisun ja muokkauksen jälkeen, kuten jo nyt *3 Muunnos* -vaiheessa.
- Geometrian tarkistus ajetaan automaattisesti muunnoksen jälkeen taustatehtävänä. Painike
  *Tarkista geometriat* jää välilehdelle *Geometria* uudelleentarkistusta varten (K-3).
- Ainoa tarkistuspainike on **Tarkista Sykellä** (Ryhdin validointi Syken testiympäristössä).
  Jos avain puuttuu, painike kertoo, miten avaimen saa (*Avaimet…*).

### 3.4 Valmiuslistan tekstit (P-4, P-5)

| Kohta | Nyt | Ehdotus |
|---|---|---|
| `tasot`, kunnossa | Teemat ja tasot ovat samat kuin muunnoksessa. | Muunnos on tehty nykyisistä tasoista. |
| `tasot`, varoitus | Teemat tai tasot ovat muuttuneet muunnoksen jälkeen: kokoa ja muunna uudelleen. | Tasoja tai teemoja on muutettu muunnoksen jälkeen: muunna uudelleen (2 Määräykset). |
| `virheet`, kunnossa | Sääntöjen virheitä ei ole. | Validointivirheitä ei ole (avustajan tarkistus). |
| `virheet`, virhe | N virhettä | N validointivirhettä (avustajan tarkistus) |
| `syke` | Syken testiympäristö hyväksyi teemaotteen pp.kk. | Ryhdin validointi (Syke) hyväksyi teeman pp.kk. |

Avustajan tarkistus ja Syken validointi erotetaan sanoilla, koska avustaja tarkistaa
Ryhdin sääntöjä vain osittain (K-4).

### 3.5 Kansallisten kaavoitusteemojen valinta näkyviin (P-6)

- Sarakkeen *Kansalliset* solu näyttää painikkeelta: teksti ja kynäkuvake (esim.
  "01, 02 ✎" tai "Valitse…"), reunat näkyvissä.
- Valmiusrivin ja vaiheen 5 kohta *kansalliset teemat* avaa valintaikkunan suoraan sen teeman
  kohdalle, jolta teema puuttuu.
- Valikon *Teema* (rivin valikko) uusi kohta *Kansalliset kaavoitusteemat…*.

### 3.6 Teemaote uudella nimellä (P-7)

Käyttöliittymässä ja ohjeessa termi korvataan, esim. **Teeman Ryhti-JSON (tarkistukseen)**:
vienti, jolla kaavasuunnittelija voi tarkistaa teemansa, mutta jota ei toimiteta Ryhtiin.
Tiedostonimen loppu ja sanaston termi ratkaistaan päätöksessä K-5.

### 3.7 Ilmoitukset viestipalkkiin (P-8, P-15)

- `PanelSession` saa toiminnon `done(text)`, joka näyttää onnistumisen viestipalkissa (taso
  *Success*) ja kirjoittaa saman tilariville. Sitä käyttävät luovutus, tallennus, vienti,
  Syken tarkistus, havaintojen kirjoitus ja yhdistäminen.
- Viennin viesti kertoo kansion ja tiedostot, ja siinä on painike *Avaa kansio*.
- Tulosruutu jää yksityiskohtia varten, mutta sen alkuun tulee yhden rivin yhteenveto.

### 3.8 Kirjaintunnus yhteen paikkaan (P-9)

- Kirjaintunnusta muokataan vain välilehdellä **Muokkaa**. Sen kentän alla on valinta:
  **kaikille ryhmille, joilla on sama otsikko** (oletus; nykyinen *Ehdotus*-välilehden
  toiminta) tai **vain tälle ryhmälle** (käyttäjän versio).
- Välilehti *Ehdotus* näyttää tunnuksen ja sen perusteen vain luettavana sekä linkin *Muokkaa*.
- Vaiheen *3 Muunnos* luettelo puuttuvista tunnuksista jää, mutta rivi vie ryhmän
  Muokkaa-välilehdelle. Taulukon muokattavat solut ja painike *Tallenna kirjaintunnukset ja aja
  uudelleen* poistuvat (K-6).
- Logiikka säilyy ennallaan: otsikon tunnus kaavan asetuksiin (`letter_codes`), ryhmän tunnus
  käyttäjän versioon.

### 3.9 Palaute ja havainnot erilleen (P-10, P-11, P-12)

**Termit**

| Kuka | Mitä | Nimi käyttöliittymässä |
|---|---|---|
| Kaavasuunnittelija | Teksti kokoajalle luovutuksessa | **Muistiinpano kokoajalle** (nykyinen) |
| Kokoaja | Teksti kaavasuunnittelijalle | **Palaute kaavasuunnittelijalle** (uusi) |
| Työkalu | Kootun kaavan havainnot teemaprojektin kohteista ja ryhmistä | **Havainnot** |

**Kokoaja (paneeli Kaavan kokoaminen)**

- *1 Teemaprojektit*: luetteloon sarake **Muistiinpano**. Siinä on muistiinpanon alku tai teksti
  *ei muistiinpanoa*. Rivin valinta näyttää koko muistiinpanon luettelon alla. Luovuttamaton
  projekti näyttää *ei luovutettu*.
- Valitun teemaprojektin alla on kenttä **Palaute kaavasuunnittelijalle** (vapaa teksti).
- *4 Tarkistus*: painike *Palaute teemaprojekteille…* → **Lähetä havainnot ja palaute…**. Se
  kirjoittaa kunkin teemaprojektin viereen tiedoston, jossa ovat kokoajan palaute ja työkalun
  havainnot. Ennen kirjoitusta ikkuna näyttää projekteittain havaintojen määrän ja palautteen
  ja kysyy, korvataanko aiempi (K-7).

**Kaavasuunnittelija (paneeli Teemaprojekti)**

- Kun projekti avataan ja sen vieressä on tiedosto, joka on uudempi kuin luovutus, viestipalkki
  kertoo sen (*Kokoajalta on palaute: 1 virhe, 2 varoitusta*) ja painike vie vaiheeseen 5.
- Vaiheen *5 Luovutus* alkuun tulee kohta **Palaute kokoajalta** (kokoajan teksti näkyvästi).
  Sen alla on **Havainnot kokoajan työkalusta** (nykyinen luettelo; rivin valinta valitsee
  kohteet kartalla).
- Painike *Lue palaute uudelleen* poistuu. Tiedosto luetaan, kun projekti avataan tai
  tallennetaan ja kun paneeli tulee näkyviin.
- Valmiusriville kohta *palaute*: ⚠, jos havainnoissa on virheitä, jotka annettiin nykyisestä
  luovutuksesta.

**Tiedosto**

- `Feedback` saa kentän `message` (kokoajan palaute). Muotoversio 2; versio 1 luetaan.
- Tiedoston nimi ratkaistaan päätöksessä K-7.

### 3.10 Päivämäärä tiedostonimien alkuun (P-14)

- Uusi ydinfunktio `dated_stem(stem, today)` antaa `20261220_<nimi>`. Jos nimi alkaa jo
  päivämäärällä, se vaihdetaan tämän päivän päivämääräksi eikä lisätä toista.
- Käytetään kaikissa nimiehdotuksissa: viennit (Ryhti-JSON, teeman Ryhti-JSON, raportti,
  Arho-YAML, kaavakohdepohjat), *Tallenna nimellä…*, asetusten tallennus ja tekstimuunnoksen
  vienti.
- Ei käytetä teemaprojektin tavallisessa tallennuksessa eikä uudelleenluovutuksessa samaan
  tiedostoon (K-8): päivätty nimi tekisi jokaisesta luovutuksesta uuden tiedoston, ja kokoajan
  luettelossa sama teema olisi kahdesti.

### 3.11 Kokoajan vienti (P-15, P-16)

- *5 Vienti* valitsee rasteilla, kuten tekstimuunnoksen *3 Vienti*:
  - **Ryhti-JSON** (aina, toimitettava kaava)
  - **Arho-kirjasto (YAML)**: kootun kaavan kaavamääräysryhmät
  - **Kaavakohdepohjat (Arho YAML)** (nyt telakan välilehdellä *Kaavakohdepohjat*)
  - **Raportti** (Markdown ja HTML): kootun kaavan koonti (teemaprojektit ja niiden versiot,
    korttien valinnat, kokoajan korjaukset, tarkistukset, Syken tulos ja havainnot). Valinnainen
    asiakirja kaavan aineistoksi (K-9)
- Muunnosprojektia ei viedä: kokoaminen tallennetaan painikkeella *Tallenna*.
- Sama muutos teemaprojektin vientiin (teeman Ryhti-JSON): muunnosprojektia ei viedä.
- Arho-kirjaston vienti käyttää tekstimuunnoksen vientiä (`exporters`). Toteutuksessa
  tarkistetaan, että yhdistetyn kaavan ryhmät ja avaimet ovat samat kuin Ryhti-JSONissa.

### 3.12 Tallenna, Avaa, Luovuta ja asetukset (P-13)

Nykyiset toiminnot ja ehdotus:

| Nyt | Ehdotus |
|---|---|
| *Tallenna* / *Tallenna nimellä…* | **Tallenna** / **Tallenna nimellä…** ennallaan |
| *Vie asetukset…* | **Tallenna nimellä… → Tallenna vain asetukset** (sama ikkuna, valinta *Tallennettava: projekti / vain asetukset*) |
| *Avaa projekti…* | **Avaa…**: tiedostoikkuna ja **esikatselu** (luku alla) |
| *Tuo asetukset…* | **Avaa… → Avaa vain asetukset** (valitut osat, kuten nyt; omia valintoja ei korvata) |
| *Luovuta kokoajalle…* (vaihe 5) | Ks. K-10: a) **Tallenna ja luovuta…** tallennusikkunassa (rasti *Valmis kokoajalle* ja muistiinpano) tai b) nykyinen painike vaiheessa 5, joka käyttää samaa tallennusikkunaa |
| *Uusi* | ennallaan |

**Esikatselu avattaessa.** Kun tiedosto valitaan, ikkunan sivussa näkyy: projektin laji
(teemaprojekti, koottu kaava, tekstimuunnos), teemat, tallennus- ja luovutusaika, kaavasuunnittelijan
muistiinpano, valmiuden yhteenveto sekä kokoajan palaute ja havaintojen määrä. Logiikka
ytimessä (`core/panels.py`, `preview(path)`), ikkuna `plugin/`-kansiossa. Esikatselu toimii myös
kokoajan *Lisää teemaprojekteja…* -ikkunassa.

Muutos koskee kaikkia paneeleja (myös telakan tekstimuunnosta), jotta painikkeet ovat samat.
Painikerivillä on vain *Uusi*, *Avaa…* ja *Tallenna* (nuolesta *Tallenna nimellä…*).

## 4 Päätettävät kysymykset

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Sääntöjen tunnukset (R-26) näkyvissä teksteissä | a) vain vihjeessä ja raportissa; b) näkyvissä kuten nyt | **a** |
| K-2 | Jo QGIS-projektissa olevat tasot tuonnissa | a) jätetään paikalleen; b) siirretään teeman ryhmään | **a** |
| K-3 | Geometrian tarkistus | a) automaattisesti muunnoksen jälkeen, painike uudelleentarkistukseen; b) vain painikkeella | **a** |
| K-4 | Avustajan tarkistuksen nimi | a) "Validointivirheitä ei ole (avustajan tarkistus)" ja Syke "Ryhdin validointi (Syke)"; b) pelkkä "Validointivirheitä ei ole" | **a** (erottaa Syken validoinnista) |
| K-5 | Teemaotteen uusi nimi | a) *Teeman Ryhti-JSON (tarkistukseen)*, tiedostonimen loppu `_teema`; b) *Teeman koevienti*, loppu `_koevienti`; c) nimi vaihtuu vain käyttöliittymässä, loppu `_teemaote` säilyy | **a** |
| K-6 | Kirjaintunnus | a) vain Muokkaa-välilehdellä, valinta *kaikille saman otsikon ryhmille* / *vain tälle ryhmälle*; b) Muokkaa ja *3 Muunnos* -taulukko | **a** |
| K-7 | Palautetiedosto | a) yksi tiedosto `<teemaprojekti>.kokoajalta.json` (palaute ja havainnot); b) nykyinen nimi `.palaute.json`; c) kaksi tiedostoa | **a** (vanha `.palaute.json` luetaan) |
| K-8 | Päivämäärä tiedostonimissä | a) viennit ja *Tallenna nimellä…*, ei tavallinen tallennus eikä uudelleenluovutus samaan tiedostoon; b) kaikki tiedostot, myös luovutus (kokoajan luettelo tunnistaa saman projektin uudemman version) | **a** |
| K-9 | Raportti kokoajan viennissä | a) valinnainen rasti, oletuksena päällä; b) oletuksena pois; c) ei raporttia | **a** |
| K-10 | Luovutus | a) tallennusikkunan rasti *Valmis kokoajalle* ja muistiinpano, vaihe 5 näyttää tilan ja palautteen; b) painike vaiheessa 5 kuten nyt, mutta sama tallennusikkuna | **a** |

## 5 Vaiheistus

| Osa | Sisältö | Versio | Arvio |
|---|---|---|---|
| **S1 Tekstit ja ilmoitukset** | 3.1, 3.4, 3.5, 3.6 (K-5), 3.7; *Lue palaute uudelleen* pois | 0.13.3 | 1 pv |
| **S2 Tasot ja päivämäärä** | 3.2, 3.10 | 0.13.4 | 0,5 pv |
| **S3 Tarkistus ja kirjaintunnus** | 3.3, 3.8 | 0.14.0 | 1–2 pv |
| **S4 Palaute ja havainnot** | 3.9 (palautetiedoston muoto 2) | 0.14.2 | 1–2 pv |
| **S5 Kokoajan vienti** | 3.11 | 0.14.4 | 1 pv |
| **S6 Tallenna ja Avaa** | 3.12, esikatselu; ADR-0030 | 0.15.0 | 2–3 pv |

Jokaisessa osassa: yksikkötestit ytimelle (CI), savutestien päivitys (painikkeiden ja tekstien
nimet; jokainen odotuksen muutos kirjataan), kaikkien seitsemän savutestin ajo, Ryhti-JSONien
vertailu edelliseen ajoon (sisältö tavu tavulta sama; tiedostonimet voivat muuttua osassa S2),
Syken tarkistus kehitysavaimella, käyttöohje, CLAUDE.md:n sanasto (palaute, havainnot,
teemaotteen nimi) ja versio. Kokeilu T-56 jatkuu osien S1–S6 jälkeen.

## 6 Riskit

| Riski | Hallinta |
|---|---|
| *Tarkista*-painikkeen poisto piilottaa vanhentuneet tulokset | tarkistukset päivittyvät automaattisesti; valmiusrivi kertoo vanhentuneen geometrian ja Syken |
| Automaattinen geometrian tarkistus hidastaa suurta aineistoa | taustatehtävä, jonka voi perua; muunnoksen tulos näkyy heti |
| Uusi palautetiedoston nimi ja muoto | vanha `.palaute.json` (muoto 1) luetaan; kirjoitetaan vain uusi |
| Tallenna/Avaa-muutos muuttaa kaikkien paneelien painikkeet | osa S6 viimeisenä, savutestit kaikille paneeleille; vanhat projektit ja asetustiedostot avautuvat |
| Päivämäärä nimessä tekee uusia tiedostoja kansioon | ei tavallisessa tallennuksessa eikä luovutuksessa (K-8 a) |
