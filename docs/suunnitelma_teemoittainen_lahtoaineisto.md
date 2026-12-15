# Suunnitelma: teemoittainen lähtöaineisto (Tampereen vaiheyleiskaavan luonnos)

- Tila: **luonnos 15.12.2026**, odottaa käyttäjän päätöksiä K-1–K-13 (luku 12, tehtävä T-49).
  Käyttäjä vastasi aineiston rakennetta koskeviin kysymyksiin P-1–P-4 15.12.2026 (luku 2.2).
  Kun suunnitelma on hyväksytty, päätös kirjataan ADR:ksi (ehdotus ADR-0028), joka täydentää
  ADR-0025:n kohdan K-7 (kaavoitusteemat).
- Tavoite: Tampereen vaiheyleiskaavan luonnosvaiheen aineisto (elinkaaren tila 03 Valmistelu)
  muunnetaan Ryhti-yhteensopivaksi kaavasuunnitelmaksi mahdollisimman käyttäjäystävällisesti.
  Aineisto koostuu usean **teemakartan** tasoista. Nykyisestä toteutuksesta saa luopua, jos se
  helpottaa tätä (käyttäjän linjaus 15.12.2026). Mistä luovutaan, on koottu lukuun 6.
- Painotus: yleiskaavat ja käyttöliittymä (päätös 6.12.2026). Kielimallityötä ei tarvita.
  Ensisijainen käyttäjä on kaavasuunnittelija (ADR-0027). Paikkatietoasiantuntija kokeilee.
- Ei edellytä Arhoa eikä kaavoittajia (ADR-0012). Arhon tuontitesti (T-27) kattaa myöhemmin
  myös teemat, mutta se ei ole tämän työn hyväksymiskriteeri.
- Lähteet: käyttäjän kuvaus aineistosta 15.12.2026; Ryhti-skeema `2026-release-11`
  (`knowledge/ryhti/`); Ryhdin validointisäännöt (`knowledge/ryhti/validation_messages.csv`);
  ADR-0025 ja sen suunnitelmat
  ([kaavasuunnitelma paikkatietoaineistosta](suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md),
  [4C geometria](suunnitelma_kaavasuunnitelma_4c_geometria.md),
  [yleismääräykset](suunnitelma_yleismaaraykset_paikkatietoaineistosta.md)).

## 1 Nykytila ja ero tarpeeseen

Telakan näkymä *Kaava aineistosta* (ADR-0025, versio 0.10.2) olettaa **yhden kaavakartan**:

| Nyt | Tampereen aineisto |
|---|---|
| Yksi aluerajaustaso; sen kentistä kaavan nimi, numero ja yksi yleismääräysryhmä | Jokaisella teemalla oma rajaustaso, ja kunkin teeman yleismääräykset ovat sen tason kentässä *yleismaaraykset* |
| Kohdetasot lisätään yksitellen (*+ Lisää taso*, *Lisää kaikki*), kohdetyyppi ja kentät tasoittain | Esimerkiksi 5 teemaa × 2–5 tasoa = 10–25 tasoa, joiden teema ja rooli näkyvät tason nimessä |
| Jokainen lähdekohde on oma kaavakohteensa (`taso/fid`) | Sama kohde voi olla usean teeman tasolla. Muiden teemojen aluevaraukset ovat kopioita pääteeman aluevarauksista, ja osa täydentävistä aluekohteista, viivoista ja pisteistä on kahdella teemalla |
| Kaavoitusteemoja ei viedä (K-7) | Teemat halutaan Ryhtiin kansallisina kaavoitusteemoina |

Jos nykyisellä näkymällä lisätään kaikki tasot, kopiot viedään erillisinä kaavakohteina.
Silloin aluevaraukset leikkaavat toisiaan (Ryhti
`req-geom-spatialplanobject-spatialplanregulationtype-area-reservation-prohibited-cutting`), ja
Ryhti hylkää kaavan. Kopioiden yhdistäminen on siis välttämätöntä, ei vain siistimpää.

## 2 Aineisto

### 2.1 Rakenne (käyttäjän kuvaus 15.12.2026)

- Kaavassa on useita **teemoja** (esimerkiksi 5), ja jokainen teema on oma karttansa.
  Esimerkki teemasta: *Yhdyskuntarakenne*.
- Jokaisella teemalla on **kaavarajaustaso**. Jos teemalla on yleismääräyksiä, ne kaikki ovat
  tason kentässä *yleismaaraykset* yhtenä arvona.
- Jokaisella teemalla on lisäksi vähintään yksi näistä tasoista: **aluevaraukset**
  (pääkäyttötarkoitukselliset kaavakohteet), **täydentävät aluekohteet**, **viivakohteet**,
  **pistekohteet**.
- Jos aluevaraustaso on usealla teemalla, yhden teeman (esim. Yhdyskuntarakenne) aluevaraustasolla
  ovat **kaikki** aluevaraukset. Muiden teemojen aluevaraukset löytyvät myös siltä.
- Täydentävät aluekohteet, viivat ja pisteet ovat yleensä teemakohtaisia. Poikkeuksia on: esim.
  kaavamääräysten *merkittävä uoma* tai *kaupunkivihreän kehittämisalue* kohteet voivat olla
  kahden teeman tasoilla.

### 2.2 Päätetyt (käyttäjän vastaukset 15.12.2026)

| # | Kysymys | Päätös |
|---|---|---|
| P-1 | Miten saman kohteen kopiot tunnistetaan? | **Sama geometria**: kohde on kopioitu tasolta toiselle, joten geometria on sama (tai ero on alle 1 cm). |
| P-2 | Ovatko otsikko ja teksti kopioissa samat? | **Aina samat**: muiden teemojen aluevaraustasot ovat esitystä varten. |
| P-3 | Mistä tason teema ja rooli tulevat? | **Tason nimestä**, esim. `yhdyskuntarakenne_aluevaraukset`. |
| P-4 | Viedäänkö teemat Ryhtiin? | **Kyllä**: kukin Tampereen teema kytketään yhteen tai useampaan kansalliseen kaavoitusteemaan, ja määräykset saavat niiden teemojen koodit, joiden tasoilla niiden kohteet ovat. |

## 3 Vaatimukset (ADR-0024)

Ryhti-skeema `2026-release-11`:

- **Yksi kaava, yksi aluerajaus.** `Plan.geographicalArea` on yksi. Teemat eivät ole erillisiä
  kaavoja, vaan sama kaava esitetään usealla kartalla. Avustaja vie yhden `Plan`-olion.
- **Kaavoitusteemat** (`planThemes`, koodisto
  `http://uri.suomi.fi/codelist/rytj/kaavoitusteema`) ovat vain **kaavamääräyksellä**
  (`PlanRegulation.planThemes`) ja **kaavasuosituksella** (`PlanRecommendation.planThemes`).
  Kaavalla, kaavakohteella ja kaavamääräysryhmällä ei ole teemaa. Kenttä on valinnainen ja
  taulukko, joten yhdellä määräyksellä voi olla monta teemaa.
- **Kaavamääräysryhmiä** ja **yleismääräysryhmiä** voi olla monta. Kohteen ja ryhmän kytkentä on
  monesta moneen (`planRegulationGroupRelations`).

Ryhdin validointisäännöt, jotka koskevat kopioita:

| Sääntö | Seuraus |
|---|---|
| `…-area-reservation-prohibited-cutting` | Aluevarauksen kopio omana kohteenaan leikkaa alkuperäistä, joten kopiot on yhdistettävä |
| `req-geom-spatialplan-spatialplanobject-prohibited-cutting` | Kohteet ovat kaava-alueen sisällä: jos teemojen rajaukset eroavat, jonkin teeman kohteet voivat olla yhteisen rajauksen ulkopuolella |
| `req-planobject-multiple-principalintendeduse-not-allowed` (Syken koe T-35, pohjasääntö R-31) | Kohteella on enintään yksi pääkäyttötarkoituksen ryhmä. Jos samalla geometrialla on eri määräykset (vastoin P-2:ta) ja ne yhdistetään (K-4), aluevaraus voi saada kaksi |

Teemoja koskevia Ryhdin validointisääntöjä luettelossa ei ole. Se, tarkistaako Syke koodin
kuulumisen koodistoon, selvitetään testiympäristössä osassa T1 (päivä ja tulos kirjataan
ADR-0024:n tapaan). Kaavoitusteemakoodistoa ei vielä ole tietopohjassa: se haetaan
koodistot.suomi.fi:stä kuten kaavaelinkaari (TP-2026.12-2), ja tietopohjan tunnus kasvaa.

## 4 Ratkaisu

### 4.1 Käsitteet

Sanastoon (CLAUDE.md) lisätään toteutuksen alussa:

- **Aineiston teema (source theme)**: lähtöaineiston teemakartta, esim. *Yhdyskuntarakenne*,
  ja sen tasot. Koodissa `ThemeSource`. Ei sama kuin kansallinen kaavoitusteema.
- **Kansallinen kaavoitusteema (planning theme)**: koodiston `kaavoitusteema` koodi, jonka Ryhti
  ottaa kaavamääräykselle ja kaavasuositukselle (`planThemes`).
- **Tason rooli (layer role)**: `kaavarajaus`, `aluevaraukset`, `taydentavat` (kohdetyyppi
  osa-alue), `viivat`, `pisteet`. Rooli määrää kohdetyypin, joten nykyinen tasokohtainen
  kohdetyypin valinta korvautuu roolilla.
- **Pääteema (main theme)**: teema, jonka aluevaraustasolla ovat kaikki aluevaraukset
  (esim. Yhdyskuntarakenne).
- **Kopio (copy)**: lähdekohde, jolla on sama kohdetyyppi ja sama geometria kuin toisen tason
  kohteella. Kopiot ovat yksi kaavakohde.

### 4.2 Tasojen tunnistus nimestä (P-3)

- Roolin hakusanat ovat dataa (`rules_v1.yaml`, osa `kaava`, uusi kohta `tasoroolit`), esim.
  `kaavarajaus`/`rajaus` → kaavarajaus, `aluevaraus` → aluevaraukset,
  `taydentav`/`osa-alue` → täydentävät, `viiva` → viivat, `piste` → pisteet. Vertailu tehdään
  ilman kirjainkokoa ja ä/ö-merkkejä (`match.fold`).
- **Teema** on tason nimi, josta on poistettu roolin hakusana ja erottimet (`_`, `-`, välilyönti):
  `yhdyskuntarakenne_aluevaraukset` → *Yhdyskuntarakenne*. Teeman näyttönimen kirjoitusasun
  voi muuttaa telakassa.
- Rooli tarkistetaan geometriasta: aluevaraukset ja täydentävät ovat alueita, viivat viivoja ja
  pisteet pisteitä. Jos nimi ja geometria eivät täsmää, taso jää tunnistamatta, ja käyttäjä
  liittää sen itse.
- Tasot, joiden nimestä ei löydy roolia, näytetään luettelona *Tunnistamattomat tasot*
  (esim. taustakartat). Niitä ei käytetä, ellei käyttäjä liitä niitä teemaan.
- Kentät (otsikko, teksti, kirjaintunnus) päätellään kuten nyt (`guess_fields`), mutta **koko
  aineistolle kerralla**, koska Tampereen tasoilla on samat kentät. Poikkeuksen voi antaa
  tasolle (luku 5).
- Rajaustason yleismääräyskenttä päätellään kuten nyt (`guess_general_fields`: nimessä
  *yleismaarays*). Kentän *yleismaaraykset* nimessä ei ole sanaa *otsikko*, joten se tulkitaan
  tekstikentäksi.
- Tasojen todelliset nimet tarvitaan ennen toteutusta (tehtävä T-50). Jos Tampereen nimet eivät
  noudata yhtä kaavaa, hakusanat täydennetään niiden mukaan.

### 4.3 Kopioiden yhdistäminen (P-1, P-2)

Ytimessä ilman QGISia, jotta komentorivi ja CI tekevät saman (`core/themes.py`, uusi):

1. **Ehdokkaat:** kohteet ryhmitellään avaimella *(kohdetyyppi, osien määrä, kärkipisteiden
   määrä, rajaavan suorakulmion nurkat metrin tarkkuudella)*. Vain saman avaimen kohteita
   verrataan, joten suurikaan aineisto ei hidastu.
2. **Vertailu:** kaksi kohdetta on samat, jos niiden kärkipisteet ovat pareittain enintään
   toleranssin päässä toisistaan. Toleranssi on 1 cm, ja se luetaan tiedostosta
   `knowledge/ryhti/geometria.yaml` (sama kuin Syken toleranssi T-26). Ensin verrataan
   sellaisenaan. Jos se ei täsmää, verrataan normalisoituna: renkaan alkupiste pienimpään
   kärkipisteeseen, sama kiertosuunta ja osat järjestykseen. Täsmälleen kopioitu kohde
   täsmää jo ensimmäisessä vertailussa, ja koordinaattimuunnoksen pyöristyserot mahtuvat
   toleranssiin.
3. **Yhdistäminen:** samat kohteet ovat yksi kaavakohde (`PlanFeature`), jolla on luettelo
   lähteistä (`copies`: teema, taso, fid). Kaavakohteen geometria tulee **kanonisesta
   lähteestä**: ensin pääteema ja sitten tason nimen aakkosjärjestys. Kanoninen lähde ei siis
   riipu teemojen järjestyksestä telakassa (luku 4.7, avaimet).
4. **Otsikko ja teksti:** kopioissa niiden pitäisi olla samat (P-2). Jos ne eroavat
   normalisoinnin jälkeen, avustaja kertoo siitä aineiston huomiona kohteittain ja toimii
   päätöksen K-4 mukaan.
5. **Pääteeman tarkistus:** jos muun teeman aluevaraukselle ei löydy paria pääteemasta, avustaja
   kertoo siitä (K-3). Jos pääteemaa ei ole valittu, se päätellään (K-2).

Eri kohdetyyppien kohteita ei yhdistetä, vaikka geometria olisi sama (esim. aluevaraus ja
samanmuotoinen täydentävä aluekohde): ne ovat Arhossa ja Ryhdissä eri kohteita (ADR-0025, kohta 2).

### 4.4 Aluerajaus ja kaavan tiedot

- Kaavan aluerajaus, nimi ja numero tulevat **pääteeman rajaustasolta**.
- Muiden teemojen rajauksia verrataan siihen QGISissa (symmetrinen erotus, toleranssi kuten
  edellä) ja komentorivillä kärkipisteittäin kuten kopioita. Ero kerrotaan aineiston huomiona
  (K-6). Kohteet rajauksen ulkopuolella löytyvät joka tapauksessa geometriatarkistuksesta
  (R-34, Ryhdin `…-prohibited-cutting`).
- Kaavan tiedot (kaavalaji, elinkaari 03 Valmistelu, oikeusvaikutteisuus, mittakaava, kuvaus)
  annetaan kuten nyt kohdassa *4 Kaava*.

### 4.5 Yleismääräykset teemoittain

- Jokaisen teeman rajaustason kentästä *yleismaaraykset* tulee **yksi yleismääräysryhmä**
  (`plan.general_unit` teemaa kohden). Teksti on koskematon (VOOKA), ja pilkkominen
  kaavamääräyksiksi noudattaa linjausta L-03 kuten nyt.
- Otsikko: jos otsikkokenttää ei ole, otsikko muodostetaan teeman nimestä, esim.
  *Yleismääräykset: Yhdyskuntarakenne* (K-7). Nykyinen oletus *Yleismääräykset* jää yhden
  teeman aineistolle.
- Ryhmän kaavamääräykset ja -suositukset saavat oman teemansa kansalliset kaavoitusteemat
  (luku 4.6).
- Avain `uuid5(kaavan nimiavaruus, "yleismaarays/<teema>")` pysyy, vaikka teemoja lisätään tai
  niiden järjestys muuttuu. Nykyinen avain `yleismaarays/<n>` jää yhden teeman aineistolle,
  jotta sen avaimet eivät muutu.
- Jos kahden teeman yleismääräysteksti on sama, avustaja kertoo siitä. Ryhmiä ei yhdistetä
  (K-7).

### 4.6 Kansalliset kaavoitusteemat (P-4)

- Kaavoitusteemakoodisto lisätään tietopohjaan (luku 3). Telakka näyttää koodit nimineen, eikä
  niitä kovakoodata.
- Kukin aineiston teema kytketään **nollaan tai useampaan** kansalliseen teemaan. Avustaja
  ehdottaa koodia, jos teeman nimi vastaa koodin nimeä (`match.fold`), ja käyttäjä vahvistaa
  ehdotuksen. Kytkentä tallentuu asetuksiin, joten saman kaavan seuraava ajo ja muut Tampereen
  kaavat (*Tuo asetukset…*) saavat sen valmiina.
- **Kaavamääräysryhmän teemat** ovat niiden aineiston teemojen yhdiste, joiden tasoilla ryhmän
  kohteet tai niiden kopiot ovat (K-8). Viejä kirjoittaa kansalliset koodit ryhmän jokaiselle
  kaavamääräykselle ja kaavasuositukselle (`planThemes`, koodin URI).
- Teemat lasketaan viennissä kohteista. Niitä ei tallenneta ehdotukseen (`GroupProposal`), joten
  kaavamääräysryhmän muokkaus, käyttäjän versiot (ADR-0022) ja hyväksytyt muunnokset (ADR-0023)
  pysyvät ennallaan. Määräyskohtainen teemojen muokkaus jää myöhemmäksi (muokkaussuunnitelman
  vaihe D).
- Teema, jolla ei ole kansallista koodia, ei estä vientiä (K-9). Telakka ja raportti kertovat,
  että teeman määräykset viedään ilman sen teemaa.

### 4.7 Ryhmittely, muunnos ja avaimet

- Ryhmittely toimii kuten nyt (`group_features`: kohdetyyppi, otsikko, teksti, kirjaintunnus),
  mutta yhdistetyillä kohteilla. Kohdemäärät ovat kaavakohteiden määriä, ja kopiot näytetään
  erikseen.
- Lähes samojen tekstien kysymys (K16), kirjaintunnukset, linjaukset, muunnos, tarkistukset ja
  muokkaus pysyvät ennallaan.
- **Kohteen avain** on `uuid5(ns, "taso/fid")` kanonisesta lähteestä (luku 4.3). Kopion
  lisääminen tai poistaminen muulta teemalta ei siis muuta avainta. Jos pääteema vaihdetaan,
  aluevarausten avaimet muuttuvat, ja telakka kertoo siitä ennen vaihtoa (Arhon uudelleentuonti
  tekee niistä uudet kohteet).

### 4.8 Geometriatarkistus

- Tarkistus (osa 4C, R-32–R-35) tehdään **yhdistetyille** kaavakohteille. Kopiot eivät siis
  aiheuta päällekkäisyysvirheitä.
- Uutta: muiden teemojen rajausten vertailu pääteeman rajaukseen (luku 4.4).
- Rivin valinta valitsee kohteen kaikki kopiot kaikilta tasoilta (`selection` palauttaa tasot
  ja fid:t kopioineen).

### 4.9 Vienti ja raportti

- `ryhti_plan.plan_json`: yksi kohde kopioita kohden, `planThemes` kaavamääräyksille ja
  -suosituksille, yleismääräysryhmät teemoittain. `group_json` saa valinnaisen parametrin
  `themes`, ja ilman sitä tulos on sama kuin nyt.
- Raporttiin uusi luku *Teemat ja kopiot*: teemat tasoineen ja kansallisine koodeineen,
  pääteema, yhdistettyjen kopioiden määrä teemoittain sekä aineiston huomiot (kopio, jolla on
  eri määräys, aluevaraus ilman paria pääteemassa ja eroavat rajaukset).
- Arho: toteutuksen alussa tarkistetaan Arhon deserialisoijasta (`cd05b8c`), tuodaanko
  `planThemes`. Jos ei tuoda, siitä tulee Arho-huomio (ADR-0025, kohta 5). Varsinainen
  tuontitesti kuuluu tehtävään T-27.

### 4.10 Asetukset ja muunnosprojekti

Asetustiedoston versio 2 (`kma kaava`, *Vie asetukset…*, *Tuo asetukset…*):

```yaml
versio: 2
kentat:                       # yhteiset kentät; tasolla voi olla omat
  otsikkokentta: kaavamaarays_otsikko
  tekstikentta: kaavamaarays_teksti
paateema: Yhdyskuntarakenne
teemat:
  - nimi: Yhdyskuntarakenne
    kansalliset_teemat: [http://uri.suomi.fi/codelist/rytj/kaavoitusteema/code/…]
    tasot:
      - { tiedosto: vyk.gpkg, taso: yhdyskuntarakenne_kaavarajaus, rooli: kaavarajaus,
          nimikentta: kaavan_nimi, numerokentta: kunnan_kaava_nro,
          yleismaaraystekstikentta: yleismaaraykset }
      - { tiedosto: vyk.gpkg, taso: yhdyskuntarakenne_aluevaraukset, rooli: aluevaraukset }
      - { tiedosto: vyk.gpkg, taso: yhdyskuntarakenne_viivakohteet, rooli: viivat }
  - nimi: …
kaava: { kaavalaji: vaiheyleiskaava, mittakaava: 8000 }
ratkaisut: […]                # kuten nyt
kirjaintunnukset: {…}         # kuten nyt
```

- Versio 1 (nykyinen `tests/data/kaava_asetukset.yaml`) luetaan edelleen **yhtenä teemana**:
  `aluerajaus` on sen rajaus ja `kohdetasot` sen tasot, ja rooli tulee kohdetyypistä.
  Kirjoitettaessa käytetään aina versiota 2.
- Muunnosprojekti `*.kma.json` saa muotoversion 10: `PlanSource.themes` (nimi, kansalliset
  koodit, tasot rooleineen), `main_theme` ja kaavakohteiden `copies`. Vanhat projektit
  latautuvat yhtenä teemana.

## 5 Telakka (*Kaava aineistosta*)

Vaihe *1 Tasot* tehdään uudelleen **teemataulukoksi**. Muut vaiheet saavat lisäsarakkeita ja
-rivejä.

```text
1 Tasot
 [Tunnista tasot projektista]  [Päivitä]
 Kentät (kaikki tasot): otsikko [kaavamaarays_otsikko ▾]  teksti [kaavamaarays_teksti ▾]
                        kirjaintunnus [(ei valittu) ▾]
 ┌───────────────────┬──────────────┬─────────────┬────────────┬────────┬─────────┬──────────────┐
 │ Teema             │ Rajaus       │ Aluevar.    │ Täydentävät│ Viivat │ Pisteet │ Kansallinen  │
 ├───────────────────┼──────────────┼─────────────┼────────────┼────────┼─────────┼──────────────┤
 │ ★ Yhdyskuntarak.  │ ✓ yleismäär. │ 152         │ 18         │ 9      │ –       │ [valitse… ▾] │
 │ Teema B           │ ✓            │ 41 kopioita │ 22         │ 12     │ 5       │ [valitse… ▾] │
 │ …                 │              │             │            │        │         │              │
 └───────────────────┴──────────────┴─────────────┴────────────┴────────┴─────────┴──────────────┘
 ★ Pääteema: sen aluevaraustasolla ovat kaikki aluevaraukset. [Yhdyskuntarakenne ▾]
 Tunnistamattomat tasot: taustakartta, … [Liitä teemaan…]
 [Kokoa kaavamääräykset →]
```

- **Tunnista tasot projektista** lukee projektin tasot, tunnistaa teemat ja roolit nimestä
  (luku 4.2) ja täyttää taulukon. Kaavasuunnittelijan ei tarvitse lisätä tasoja yksitellen.
- Solu näyttää kohdemäärän, ja sen valintalistasta voi vaihtaa tason tai valita *(ei tasoa)*.
  Tason kenttäpoikkeukset (oma otsikko-, teksti-, nimi- tai kuvauskenttä) annetaan solun
  valikosta *Kentät…*.
- Rajaussolu kertoo, onko teemalla yleismääräyksiä. Vihjeessä näkyvät kentät ja tekstin alku.
- Kansallisen teeman valinta on monivalinta, jossa avustajan ehdotus on valmiina. Vahvistamaton
  ehdotus näytetään kursiivilla.
- Sarakkeen *Aluevar.* muiden teemojen solut kertovat kopioiden määrän, kun kohteet on koottu.
- Taulukko mahtuu kapeaan telakkaan, kun sarakkeet kapenevat. Teeman nimi näkyy kokonaan
  vihjeessä. Kaavasuunnittelijalle näkyvät tekstit ovat selkokielisiä (ADR-0027).

*2 Määräykset*:

- Taulukkoon sarake **Teemat**. Yhteenvetoon rivi esimerkiksi *Kopiot: 41 aluevarausta ja 6
  muuta kohdetta on useammalla teemalla, ja ne yhdistettiin. Kaavakohteita on 230
  (lähdekohteita 277).*
- Yleismääräysrivejä on yksi teemaa kohden (*Yleismääräys · koko kaava-alue · teema*).
- Uusi kohta **Aineiston huomiot** (päätökset K-3, K-4 ja K-6). Rivin valinta valitsee kohteet
  ja kopiot kartalla.

*3 Muunnos* ja *5 Geometria* eivät muutu (paitsi kopioiden valinta kartalla). *4 Kaava*
kertoo pääteeman ja yleismääräysryhmien määrän teemoittain. *6 Vienti* kertoo, jos jollakin
teemalla ei ole kansallista koodia.

## 6 Mistä luovutaan tai mikä muuttuu

| Nykyinen toiminto | Muutos | Peruste |
|---|---|---|
| Aluerajauksen oma lomake ja kohdetasojen rivit (*+ Lisää taso*, *Lisää kaikki*, tasokohtaiset kenttävalinnat) | **Poistuu.** Tilalle tulee teemataulukko. Yhden kartan aineisto on yksi teema, jonka nimen voi jättää tyhjäksi. | 10–25 tason lisääminen ja kenttien valinta tasoittain on työlästä ja virhealtista |
| Kohdetyypin valinta tasoittain | Korvautuu roolilla (sama tieto, valitaan taulukon sarakkeena) | rooli tulee nimestä |
| Kentät tasoittain | Yhteiset kentät, poikkeus tasolle valikosta | Tampereen tasoilla on samat kentät |
| Asetustiedosto versio 1 | Luetaan, mutta kirjoitetaan versiona 2 | testiaineisto ja aiemmat asetukset toimivat |
| Yleismääräysten oletusotsikko *Yleismääräykset* | Monen teeman aineistossa otsikko tulee teemasta | ryhmät erottuvat |
| Kohteen avain aina `taso/fid` | Kopioilla kanonisen lähteen `taso/fid` | yksi kohde kopioita kohden |

Tekstimuunnos, kaavakohdepohjat (ADR-0026), geometriatarkistus ja korjaukset (4C), lähes
samojen kysymys K16 ja Syke-validointi säilyvät.

## 7 Arkkitehtuuri ja muutokset koodiin

Ydin pysyy ilman QGISia (arkkitehtuurisääntö 1). Uusia riippuvuuksia ei tule.

| Osa | Muutos |
|---|---|
| `core/model.py` | `ThemeSource` (nimi, kansalliset koodit, tasot), `LayerSource.role`, `PlanSource.themes` ja `main_theme`, `PlanFeature.copies`; muotoversio 10; vanhat projektit yhtenä teemana |
| `core/themes.py` (uusi) | tasojen tunnistus nimestä, pääteeman päättely, kopioiden haku ja yhdistäminen, rajausten vertailu kärkipisteittäin, teemojen yhdiste ryhmälle ja kansallisen koodin ehdotus |
| `core/plan.py` | asetukset v2 (luku ja kirjoitus, v1 → yksi teema), `read_sources` teemoittain, `general_unit` teemaa kohden, `build` yhdistää kopiot ennen ryhmittelyä, telakan rivit (teemataulukko, sarake Teemat, aineiston huomiot) |
| `core/geometry.py` | kopioiden valinta (`selection`, `map_rows`), rajausten vertailun tulokset luetteloon |
| `exporters/ryhti_json.py` | `group_json(…, themes=None)` → `planThemes` kaavamääräyksille ja -suosituksille |
| `exporters/ryhti_plan.py` | kopiot yhtenä kohteena, teemat ryhmille, yleismääräysryhmät teemoittain, raportin luku *Teemat ja kopiot* |
| `linking/layers.py` | projektin tasot teemoiksi (nimet, geometriat, kohdemäärät), luku `SourceData`-muotoon teemoittain |
| `linking/geometry.py` | rajausten symmetrinen erotus QGISissa |
| `plugin/plan_page.py` | vaihe 1 teemataulukoksi; vaiheiden 2, 4 ja 6 lisäykset |
| `knowledge` | kaavoitusteemakoodisto (`lahtoaineistot/koodistot/`, rakentaja), `rules_v1.yaml`: `kaava.tasoroolit` ja kaavan sääntö R-37 (jos K-4 a); tietopohjan uusi tunnus |
| `cli.py` | `kma kaava` lukee asetukset v2 ja vie teemat |

## 8 Säännöt

Kopioiden, pääteeman ja rajausten havainnot koskevat aineiston johdonmukaisuutta, eivät Ryhdin
vaatimuksia. Siksi ne ovat **aineiston huomioita** kuten nykyiset kokoamisen huomautukset
(`Grouping.problems`), eivät sääntötuloksia (ADR-0024). Niiden seuraukset Ryhdille näkyvät
nykyisissä säännöissä: päällekkäisyys (R-33) ja kohde rajauksen ulkopuolella (R-34).

| Sääntö | Peruste | Vakavuus | Milloin |
|---|---|---|---|
| R-37 Kaavakohteella enintään yksi pääkäyttötarkoituksen ryhmä | Ryhti `req-planobject-multiple-principalintendeduse-not-allowed`, Syken koe T-35 (sama kuin pohjasääntö R-31) | virhe | Nyt kohteella on aina yksi ryhmä. Sääntö tarvitaan, jos K-4 a valitaan, koska silloin kohteella voi olla kaksi ryhmää |
| (R-38) Kaavoitusteeman koodi | Syken kokeen tulos | tuloksen mukaan | Vain jos Syke tarkistaa `planThemes`-koodit. Mahdollinen ristiriita kirjataan tiedostoon `ristiriidat.yaml` |

## 9 Testiaineisto ja testit

- **Synteettinen monen teeman aineisto** nykyisestä testiaineistosta
  (`tools/make_theme_test_data.py`, `tests/data/teemat/`). Siinä on kolme teemaa: pääteema, jolla
  on kaikki aluevaraukset, ja kaksi muuta teemaa, joilla on osa aluevarauksista kopioina,
  yhteinen täydentävä aluekohde ja viiva sekä omat viivat ja pisteet. Jokaisella teemalla on
  rajaus ja synteettinen yleismääräysteksti. Aineisto merkitään synteettiseksi (kenttä
  `testiaineiston_lahde`, kuten Y1). Teemojen nimet ovat keksittyjä, eivät Tampereen.
- Rikotut tapaukset: kopio, jolla on eri teksti; aluevaraus ilman paria pääteemassa; rajaus,
  joka eroaa 5 cm; kopio, jonka koordinaatit eroavat 3 mm (yhdistyy) ja 2 cm (ei yhdisty).
- Yksikkötestit (`tests/unit/test_themes.py`): tunnistus nimestä, kopioiden vertailu ja
  normalisointi, kanoninen lähde ja avaimen pysyvyys, teemojen yhdiste, asetukset v1 → v2 ja
  muotoversio 10.
- QGIS-savutesti `tests/qgis/qgis_themes_smoke.py`: tunnistus projektista, taulukko, kokoaminen,
  kopioiden valinta kartalla, vienti, tallennus ja avaus.
- Tampereen todellinen luonnosaineisto käsitellään vain paikallisesti (`work/`). Se ei mene
  säilöön ilman julkaisulupaa (K-12).

## 10 Osat ja hyväksymiskriteerit

| Osa | Sisältö | Hyväksymiskriteeri | Arvio |
|---|---|---|---|
| **T1 Ydin ja komentorivi** (0.11.0) | malli, `core/themes.py`, asetukset v2, kopiot, yleismääräykset teemoittain, kaavoitusteemakoodisto ja `planThemes`, raportti, synteettinen aineisto, testit | `kma kaava` vie synteettisen monen teeman kaavan. Skeema, paikalliset säännöt ja Syken testiympäristö hyväksyvät sen; tekoäly ajaa Syken kehitysavaimella ja kirjaa päivän ja tuloksen. Kopiot ovat yksi kohde, eikä päällekkäisyysvirheitä tule | 2–3 pv |
| **T2 Telakka** (0.11.1) | teemataulukko, tunnistus projektista, vaiheiden 2, 4 ja 6 lisäykset, kopioiden valinta kartalla, rajausten vertailu QGISissa, käyttöohje, QGIS-savutesti | paikkatietoasiantuntija tekee synteettisestä aineistosta kaavan QGISissa ilman kehittäjää (T-51), ja sen jälkeen Tampereen luonnosaineistosta paikallisesti (T-52) | 2–3 pv |
| **T3 Jatko palautteen mukaan** | esim. teemat Arhon kirjaston kategorioiksi, määräyskohtainen teemojen muokkaus, todellisen aineiston erityistapaukset | palaute T-51 ja T-52 | – |

## 11 Riskit

| Riski | Hallinta |
|---|---|
| Tasojen nimet eivät noudata yhtä kaavaa | hakusanat ovat dataa; tunnistamattomat tasot liitetään käsin; todelliset nimet ennen T1:tä (T-50) |
| Kopio on muokattu jälkikäteen, eikä se enää täsmää | aineiston huomio *aluevaraus ilman paria* ja geometriatarkistuksen päällekkäisyys näyttävät sen; korjaus lähdetasoon |
| Kopiolla on eri määräys (vastoin P-2:ta) | aineiston huomio kohteittain; K-4 |
| Kansallinen kaavoitusteemakoodisto ei vastaa Tampereen teemoja | monivalinta, nolla koodia sallitaan (K-9); kytkentä tallentuu asetuksiin |
| Syke tarkistaa `planThemes`-koodit odottamattomasti | koe T1:ssä; tulos tietopohjaan (ADR-0024) |
| Arho ei tuo `planThemes`-tietoa | Arho-huomio; ei hyväksymiskriteeri (T-27) |
| Pääteeman vaihto muuttaa avaimia | telakka varoittaa ennen vaihtoa |
| Suuri aineisto hidastaa kokoamista | ehdokkaiden avain (luku 4.3); kokoaminen taustatyönä kuten nyt |

## 12 Kysymykset käyttäjälle (T-49)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Teeman ja roolin tunnistus tason nimestä | a) roolin hakusanat datana (`rules_v1.yaml`), teema on nimen loppuosa, ja käyttäjä korjaa taulukossa; b) käyttäjä valitsee aina teeman ja roolin itse | **a** |
| K-2 | Pääteeman valinta | a) päätellään: teema, jonka aluevaraustasolta löytyvät muiden teemojen aluevaraukset (tasapelissä suurin kohdemäärä); käyttäjä voi vaihtaa; b) käyttäjä valitsee aina | **a** |
| K-3 | Muun teeman aluevaraus, jolle ei löydy paria pääteemasta | a) viedään omana aluevarauksenaan, ja aineiston huomio kertoo siitä; geometriatarkistus näyttää päällekkäisyyden; b) jätetään pois ja kerrotaan | **a** (tietoa ei katoa) |
| K-4 | Kopiolla on eri otsikko tai teksti (vastoin P-2:ta) | a) yksi kaavakohde, johon kytketään kummankin ryhmä, ja aineiston huomio; kaksi pääkäyttötarkoitusta on virhe R-37 (luku 8); b) erilliset kohteet | **a** |
| K-5 | Kopioiden toleranssi | a) kärkipisteet pareittain enintään 1 cm (Syken toleranssi, `geometria.yaml`); b) vain täsmälleen samat millimetreihin pyöristettynä | **a** |
| K-6 | Teemojen rajaukset eroavat | a) kaavan rajaus pääteemasta, ja ero on aineiston huomio; b) rajaus on kaikkien rajausten yhdiste | **a** |
| K-7 | Yleismääräykset | a) yksi yleismääräysryhmä teemaa kohden, otsikko *Yleismääräykset: <teema>*, samoista teksteistä kerrotaan; b) yksi yhteinen yleismääräysryhmä, jossa kaavamääräyksillä on teemansa ja samat tekstit yhdistetään | **a** (lähteen rakenne säilyy, teksti koskematon) |
| K-8 | Kaavamääräysryhmän kansalliset teemat | a) kaikkien teemojen yhdiste, joiden tasoilla ryhmän kohteita tai kopioita on; b) aluevaraukselle vain pääteema, muille yhdiste | **a** |
| K-9 | Teema ilman kansallista koodia | a) sallitaan, ja vienti kertoo siitä; b) vienti estetään | **a** |
| K-10 | Vaihe *1 Tasot* | a) vain teemataulukko, ja yhden kartan aineisto on yksi teema (luku 6); b) säilytetään myös nykyinen tasoluettelo | **a** |
| K-11 | Asetustiedosto | a) versio 2 (`teemat`), ja versio 1 luetaan yhtenä teemana; b) vain versio 2 | **a** |
| K-12 | Testiaineisto | a) synteettinen monen teeman aineisto säilöön; b) ote Tampereen luonnosaineistosta säilöön (julkaisulupa); c) a säilöön ja todellinen aineisto vain paikallisesti `work/`-kansiossa | **c** |
| K-13 | Kaavakohdepohjat ja Arho-kirjasto | a) ei muutosta nyt; b) teema Arhon kirjaston kategoriaksi | **a** (T3, palautteen mukaan) |

Lisäksi tarvitaan Tampereen aineiston tasojen todelliset nimet ja kentät (T-50).
