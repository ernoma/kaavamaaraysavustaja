# Suunnitelma: teemoittainen lähtöaineisto (Tampereen vaiheyleiskaavan luonnos)

- Tila: **päätökset K-1–K-13 tehty 15.12.2026** (T-49). Käyttäjä hyväksyi suositukset ja
  tarkensi kohtia K-1, K-8 ja K-12 (luku 12.1). Aineiston rakennetta koskevat P-1–P-5 ovat
  luvussa 2.2, ja tasojen nimistä on saatu riittävät tiedot (T-50). **Hajautetun työn
  kysymykset K-14–K-20 päätettiin 15.12.2026** (luku 12.2, T-53). **Suunnitelma on
  hyväksytty**, ja päätös on kirjattu ADR:ksi
  [ADR-0028](adr/0028-teemoittainen-lahtoaineisto-ja-teemaprojektit.md), joka täydentää
  ADR-0025:n kohdan K-7 (kaavoitusteemat). **Osa T1 (ydin ja komentorivi, 0.11.0) on
  toteutettu 15.12.2026**: `kma kaava` vie synteettisen kolmen teeman kaavan, ja Syken
  testiympäristö hyväksyy sen (ADR-0028, *Toteutus T1*). **Osa T2 (telakka, 0.11.1) on
  toteutettu 16.12.2026**: vaihe *1 Tasot* on teemataulukko, telakan vienti on sama kuin
  `kma kaava` -komennon, ja Syke hyväksyy telakasta viedyn kaavan (ADR-0028, *Toteutus T2*).
  Kokeilut T-51 ja T-52 voivat alkaa. **Osa T3 (teemaprojektit ja yhdistäminen, 0.12.0) on
  toteutettu 16.12.2026**: kaksi synteettistä teemaprojektia yhdistyy telakassa ja
  `kma kaava yhdista` -komennolla kaavaksi, jonka avaimet ja Ryhti-JSON ovat samat kuin yhdessä
  projektissa tehdyn, ja Syke hyväksyy sen (ADR-0028, *Toteutus T3*). Suunnitelman osat on
  toteutettu; kokeilu T-54 voi alkaa.
- Tavoite: Tampereen vaiheyleiskaavan luonnosvaiheen aineisto (elinkaaren tila 03 Valmistelu)
  muunnetaan Ryhti-yhteensopivaksi kaavasuunnitelmaksi mahdollisimman käyttäjäystävällisesti.
  Aineisto koostuu usean **teemakartan** tasoista. Kaavasuunnittelijat voivat muuntaa kukin
  oman teemansa, ja paikkatietoasiantuntija yhdistää teemat yhdeksi kaavasuunnitelmaksi (luku
  4.11). Nykyisestä toteutuksesta saa luopua, jos se helpottaa tätä (käyttäjän linjaus
  15.12.2026). Mistä luovutaan, on koottu lukuun 6.
- Painotus: yleiskaavat ja käyttöliittymä (päätös 6.12.2026). Kielimallityötä ei tarvita.
  Ensisijainen käyttäjä on kaavasuunnittelija (ADR-0027). Paikkatietoasiantuntija kokeilee ja
  yhdistää teemat.
- Ei edellytä Arhoa eikä kaavoittajia (ADR-0012). Arhon tuontitesti (T-27) kattaa myöhemmin
  myös teemat, mutta se ei ole tämän työn hyväksymiskriteeri.
- Lähteet: käyttäjän kuvaus aineistosta ja työnjaosta 15.12.2026; Ryhti-skeema `2026-release-11`
  (`knowledge/ryhti/`); Ryhdin validointisäännöt (`knowledge/ryhti/validation_messages.csv`);
  ADR-0025 ja sen suunnitelmat
  ([kaavasuunnitelma paikkatietoaineistosta](suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md),
  [4C geometria](suunnitelma_kaavasuunnitelma_4c_geometria.md),
  [yleismääräykset](suunnitelma_yleismaaraykset_paikkatietoaineistosta.md)).

## 1 Nykytila ja ero tarpeeseen

Telakan näkymä *Kaava aineistosta* (ADR-0025, versio 0.10.2) olettaa **yhden kaavakartan ja
yhden tekijän**:

| Nyt | Tampereen aineisto ja työtapa |
|---|---|
| Yksi aluerajaustaso; sen kentistä kaavan nimi, numero ja yksi yleismääräysryhmä | Jokaisella teemalla oma rajaustaso, ja kunkin teeman yleismääräykset ovat sen tason kentässä *yleismaaraykset* |
| Kohdetasot lisätään yksitellen (*+ Lisää taso*, *Lisää kaikki*), kohdetyyppi ja kentät tasoittain | Esimerkiksi 5 teemaa × 2–5 tasoa = 10–25 tasoa. Kohdetyyppi näkyy tason nimessä |
| Jokainen lähdekohde on oma kaavakohteensa (`taso/fid`) | Sama kohde voi olla usean teeman tasolla. Muiden teemojen aluevaraukset ovat kopioita pääteeman aluevarauksista, ja osa täydentävistä aluekohteista, viivoista ja pisteistä on kahdella teemalla |
| Kaavoitusteemoja ei viedä (K-7) | Teemat halutaan Ryhtiin kansallisina kaavoitusteemoina. Tampereen teema voi koostua useasta kansallisesta teemasta |
| Yksi muunnosprojekti on yksi kaava | Kaavasuunnittelijat voivat muuntaa kukin oman teemansa, ja teemat yhdistetään lopuksi yhdeksi kaavaksi |

Jos nykyiseen näkymään lisätään kaikki tasot, kopiot viedään erillisinä kaavakohteina.
Silloin aluevaraukset leikkaavat toisiaan (Ryhti
`req-geom-spatialplanobject-spatialplanregulationtype-area-reservation-prohibited-cutting`), ja
Ryhti hylkää kaavan. Kopioiden yhdistäminen on siis välttämätöntä, ei vain siistimpää.

## 2 Aineisto ja työtapa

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
- Tampereen teema voi koostua **useasta kansallisesta kaavoitusteemasta**.

### 2.2 Päätetyt (käyttäjän vastaukset 15.12.2026)

| # | Kysymys | Päätös |
|---|---|---|
| P-1 | Miten saman kohteen kopiot tunnistetaan? | **Sama geometria**: kohde on kopioitu tasolta toiselle, joten geometria on sama (tai ero on alle 1 cm). |
| P-2 | Ovatko otsikko ja teksti kopioissa samat? | **Aina samat**: muiden teemojen aluevaraustasot ovat esitystä varten. |
| P-3 | Mistä tason kohdetyyppi tulee? | **Tason nimestä**: nimessä on *aluevaraukset*, *taydentava*, *viiva* tai *piste*. Teemat valitsee käyttäjä (K-1). |
| P-4 | Viedäänkö teemat Ryhtiin? | **Kyllä**: kukin Tampereen teema kytketään yhteen tai useampaan kansalliseen kaavoitusteemaan, ja määräykset saavat niiden teemojen koodit, joiden tasoilla niiden kohteet ovat. |
| P-5 | Työnjako | **Mahdollisesti hajautettu**: kukin kaavasuunnittelija muuntaa avustajalla vastuullaan olevan teemakartan tai teemojen kaavamääräykset (mahdollisesti kohteineen) Ryhti-muotoon. Lopuksi paikkatietoasiantuntija tai vastaava yhdistää muunnetut aineistot yhdeksi Ryhti-kaavasuunnitelmaksi ja tallentaa sen Ryhti-JSONina (luku 4.11). |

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

Teemoja koskevia Ryhdin validointisääntöjä luettelossa ei ole. Syke kuitenkin tarkistaa koodin
kuulumisen koodistoon (testiympäristö 15.12.2026): muu kuin kaavoitusteemakoodiston koodi
`planThemes`-kentässä hylätään (HTTP 422, `quality/req-codelist-property-codevalue-not-allowed`).
Tulos on kirjattu sääntöön R-38. Kaavoitusteemakoodisto on tietopohjassa TP-2026.12-13 alkaen.

## 4 Ratkaisu

### 4.1 Käsitteet

Sanastoon (CLAUDE.md) lisätään toteutuksen alussa:

- **Aineiston teema (source theme)**: lähtöaineiston teemakartta, esim. *Yhdyskuntarakenne*,
  ja sen tasot. Käyttäjä nimeää teeman ja valitsee sen tasot. Koodissa `ThemeSource`. Ei sama
  kuin kansallinen kaavoitusteema.
- **Kansallinen kaavoitusteema (planning theme)**: koodiston `kaavoitusteema` koodi, jonka Ryhti
  ottaa kaavamääräykselle ja kaavasuositukselle (`planThemes`). Aineiston teema voi vastata
  useaa kansallista teemaa, ja sama kansallinen teema voi kuulua useaan aineiston teemaan.
- **Tason rooli (layer role)**: `kaavarajaus`, `aluevaraukset`, `taydentavat` (kohdetyyppi
  osa-alue), `viivat`, `pisteet`. Rooli määrää kohdetyypin, joten nykyinen tasokohtainen
  kohdetyypin valinta korvautuu roolilla.
- **Pääteema (main theme)**: teema, jonka aluevaraustasolla ovat kaikki aluevaraukset
  (esim. Yhdyskuntarakenne).
- **Kopio (copy)**: lähdekohde, jolla on sama kohdetyyppi ja sama geometria kuin toisen tason
  kohteella. Kopiot ovat yksi kaavakohde.
- **Teemaprojekti (theme project)**: muunnosprojekti (`*.kma.json`), jossa on yksi tai useampi
  aineiston teema ja jonka yleensä yksi kaavasuunnittelija tekee.
- **Yhdistetty kaava (merged plan)**: teemaprojekteista yhdistetty muunnosprojekti, josta viedään
  kaavasuunnitelman Ryhti-JSON.

### 4.2 Teemat ja tasojen roolit (K-1, P-3)

- **Käyttäjä valitsee teemat**: hän luo teeman, antaa sille nimen ja valitsee sen tasot
  projektin tasoista (luku 5). Avustaja ei päättele teemaa tason nimestä.
- **Rooli tunnistetaan tason nimestä.** Oletuksena nimessä on *aluevaraukset*, *taydentava*,
  *viiva* tai *piste*. Rajaustason tunnisteeksi oletetaan *rajaus* (esim. *kaavarajaus*), ja sen
  voi valita itse. Hakusanat ovat dataa (`rules_v1.yaml`, osa `kaava`, uusi kohta
  `tasoroolit`), ja vertailu tehdään ilman kirjainkokoa ja ä/ö-merkkejä (`match.fold`), joten
  myös *täydentävät* tunnistuu.
- Rooli tarkistetaan geometriasta: aluevaraukset ja täydentävät ovat alueita, viivat viivoja ja
  pisteet pisteitä. Jos nimi ja geometria eivät täsmää tai nimessä ei ole hakusanaa, roolin
  kohdalla lukee *valitse*, ja käyttäjä valitsee roolin.
- Kentät (otsikko, teksti, kirjaintunnus) päätellään kuten nyt (`guess_fields`), mutta **koko
  aineistolle kerralla**, koska teemojen tasoilla on samat kentät. Poikkeuksen voi antaa
  tasolle (luku 5).
- Rajaustason yleismääräyskenttä päätellään kuten nyt (`guess_general_fields`: nimessä
  *yleismaarays*). Kentän *yleismaaraykset* nimessä ei ole sanaa *otsikko*, joten se tulkitaan
  tekstikentäksi.

### 4.3 Kopioiden yhdistäminen (P-1, P-2)

Ytimessä ilman QGISia, jotta komentorivi ja CI tekevät saman (`core/themes.py`, uusi):

1. **Ehdokkaat:** kohteet ryhmitellään avaimella *(kohdetyyppi, osien määrä, kärkipisteiden
   määrä, rajaavan suorakulmion nurkat metrin tarkkuudella)*. Vain saman avaimen kohteita
   verrataan, joten suurikaan aineisto ei hidastu.
2. **Vertailu:** kaksi kohdetta on samat, jos niiden kärkipisteet ovat pareittain enintään
   toleranssin päässä toisistaan (K-5). Toleranssi on 1 cm, ja se luetaan tiedostosta
   `knowledge/ryhti/geometria.yaml` (sama kuin Syken toleranssi T-26). Ensin verrataan
   sellaisenaan. Jos se ei täsmää, verrataan normalisoituna: renkaan alkupiste pienimpään
   kärkipisteeseen, sama kiertosuunta ja osat järjestykseen. Täsmälleen kopioitu kohde
   täsmää jo ensimmäisessä vertailussa, ja koordinaattimuunnoksen pyöristyserot mahtuvat
   toleranssiin.
3. **Yhdistäminen:** samat kohteet ovat yksi kaavakohde (`PlanFeature`), jolla on luettelo
   lähteistä (`copies`: teema, taso, fid). Kaavakohteen geometria tulee **kanonisesta
   lähteestä**: ensin pääteema ja sitten tason nimen aakkosjärjestys. Kanoninen lähde ei siis
   riipu teemojen järjestyksestä eikä siitä, missä teemaprojektissa kohde oli (luku 4.7).
4. **Otsikko ja teksti:** kopioissa niiden pitäisi olla samat (P-2). Jos ne eroavat
   normalisoinnin jälkeen, avustaja kytkee yhteen kaavakohteeseen kummankin ryhmän ja kertoo
   siitä aineiston huomiona (K-4). Kaksi pääkäyttötarkoitusta on virhe R-37 (luku 8).
5. **Pääteeman tarkistus:** jos muun teeman aluevaraukselle ei löydy paria pääteemasta, se
   viedään omana aluevarauksenaan, ja aineiston huomio kertoo siitä (K-3). Pääteema päätellään:
   teema, jonka aluevaraustasolta löytyvät muiden teemojen aluevaraukset (tasapelissä suurin
   kohdemäärä). Käyttäjä voi vaihtaa sen (K-2).

Eri kohdetyyppien kohteita ei yhdistetä, vaikka geometria olisi sama (esim. aluevaraus ja
samanmuotoinen täydentävä aluekohde): ne ovat Arhossa ja Ryhdissä eri kohteita (ADR-0025, kohta 2).

### 4.4 Aluerajaus ja kaavan tiedot

- Kaavan aluerajaus, nimi ja numero tulevat **pääteeman rajaustasolta** (K-6).
- Muiden teemojen rajauksia verrataan siihen QGISissa (symmetrinen erotus, toleranssi kuten
  edellä) ja komentorivillä kärkipisteittäin kuten kopioita. Ero kerrotaan aineiston huomiona.
  Kohteet rajauksen ulkopuolella löytyvät joka tapauksessa geometriatarkistuksesta
  (R-34, Ryhdin `…-prohibited-cutting`).
- Kaavan tiedot (kaavalaji, elinkaari 03 Valmistelu, oikeusvaikutteisuus, mittakaava, kuvaus)
  annetaan kuten nyt kohdassa *4 Kaava*.

### 4.5 Yleismääräykset teemoittain (K-7)

- Jokaisen teeman rajaustason kentästä *yleismaaraykset* tulee **yksi yleismääräysryhmä**
  (`plan.general_unit` teemaa kohden). Teksti on koskematon (VOOKA), ja pilkkominen
  kaavamääräyksiksi noudattaa linjausta L-03 kuten nyt.
- Otsikko: jos otsikkokenttää ei ole, otsikko on *Yleismääräykset: <teema>*. Nykyinen
  oletus *Yleismääräykset* jää yhden teeman aineistolle.
- Ryhmän kaavamääräykset ja -suositukset saavat oman teemansa kansalliset kaavoitusteemat
  (luku 4.6).
- Avain `uuid5(kaavan nimiavaruus, "yleismaarays/<teema>")` pysyy, vaikka teemoja lisätään tai
  niiden järjestys muuttuu. Nykyinen avain `yleismaarays/<n>` jää yhden teeman aineistolle,
  jotta sen avaimet eivät muutu.
- Jos kahden teeman yleismääräysteksti on sama, avustaja kertoo siitä. Ryhmiä ei yhdistetä.

### 4.6 Kansalliset kaavoitusteemat (P-4, K-8, K-9)

- Kaavoitusteemakoodisto lisätään tietopohjaan (luku 3). Telakka näyttää koodit nimineen, eikä
  niitä kovakoodata.
- Kukin aineiston teema kytketään **nollaan tai useampaan** kansalliseen teemaan monivalinnalla.
  Koska Tampereen teema koostuu usein useasta kansallisesta teemasta, nimestä ei ehdoteta
  koodia automaattisesti. Kytkennän tekee teeman kaavasuunnittelija, ja se tallentuu
  teemaprojektiin ja sieltä yhdistettyyn kaavaan (luku 4.11).
- **Kaavamääräysryhmän teemat** ovat niiden aineiston teemojen kansallisten koodien yhdiste,
  joiden tasoilla ryhmän kohteet tai niiden kopiot ovat (K-8 a). Esimerkki: ryhmän kohteet ovat
  teemoilla A (koodit 1 ja 2) ja B (koodit 2 ja 3), joten ryhmän määräykset saavat koodit 1, 2
  ja 3. Viejä kirjoittaa koodit ryhmän jokaiselle kaavamääräykselle ja kaavasuositukselle
  (`planThemes`, koodin URI).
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
- **Ryhmän avain** muodostetaan viennissä **sisällöstä**: `uuid5(ns, "ryhma/<kohdetyyppi>/<otsikko>/<tekstin tiiviste>/<kirjaintunnus>")`,
  ja ryhmän kaavamääräysten ja -suositusten avaimet ryhmän avaimesta ja järjestysnumerosta
  (K-20). Nykyinen avain riippuu yksikön järjestysnumerosta (`u001`), joten se olisi eri
  teemaprojektissa ja yhdistetyssä kaavassa.

### 4.8 Geometriatarkistus

- Tarkistus (osa 4C, R-32–R-35) tehdään **yhdistetyille** kaavakohteille. Kopiot eivät siis
  aiheuta päällekkäisyysvirheitä.
- Uutta: muiden teemojen rajausten vertailu pääteeman rajaukseen (luku 4.4).
- Rivin valinta valitsee kohteen kaikki kopiot kaikilta tasoilta (`selection` palauttaa tasot
  ja fid:t kopioineen).
- Teemaprojektissa aluevarausten peittävyyttä ei voi arvioida, jos pääteema puuttuu. Telakka
  kertoo, että peittävyys tarkistetaan yhdistetystä kaavasta (koskee kaavalajeja, joihin Syke
  soveltaa peittävyyssääntöä, `geometria.yaml`; vaiheyleiskaavaan sitä ei sovelleta).

### 4.9 Vienti ja raportti

- `ryhti_plan.plan_json`: yksi kohde kopioita kohden, `planThemes` kaavamääräyksille ja
  -suosituksille, yleismääräysryhmät teemoittain, ryhmien avaimet sisällöstä. `group_json` saa
  valinnaisen parametrin `themes`, ja ilman sitä tulos on sama kuin nyt.
- Raporttiin uusi luku *Teemat ja kopiot*: teemat tasoineen ja kansallisine koodeineen,
  pääteema, yhdistettyjen kopioiden määrä teemoittain sekä aineiston huomiot (kopio, jolla on
  eri määräys, aluevaraus ilman paria pääteemassa ja eroavat rajaukset). Yhdistetyn kaavan
  raportissa myös teemaprojektit (tiedosto, teemat, tallennusaika) ja yhdistämisen ratkaisut.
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
    kansalliset_teemat:       # yksi Tampereen teema voi olla useita kansallisia
      - http://uri.suomi.fi/codelist/rytj/kaavoitusteema/code/…
      - http://uri.suomi.fi/codelist/rytj/kaavoitusteema/code/…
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
  `aluerajaus` on sen rajaus ja `kohdetasot` sen tasot, ja rooli tulee kohdetyypistä
  (K-11). Kirjoitettaessa käytetään aina versiota 2.
- Muunnosprojekti `*.kma.json` saa muotoversion 10: `PlanSource.themes` (nimi, kansalliset
  koodit, tasot rooleineen), `main_theme`, kaavakohteiden `copies` ja yhdistetyn kaavan
  teemaprojektit (`merged_from`: tiedosto, tarkistussumma, teemat, tallennusaika). Vanhat
  projektit latautuvat yhtenä teemana.

### 4.11 Hajautettu työ: teemaprojektit ja yhdistäminen (P-5)

**Työnkulku (päätökset K-14–K-20, 15.12.2026):**

```text
Kaavasuunnittelijat (kukin omat teemansa)            Paikkatietoasiantuntija
─────────────────────────────────────────            ───────────────────────
+ Uusi teema… → omat tasot ja kansalliset koodit →   Yhdistä teemaprojektit…
→ kokoa, muunna, tarkista, muokkaa                    → ratkaise erot (kortit)
→ tallenna teemaprojekti (*.kma.json)                 → 4 Kaava, 5 Geometria
(valinnainen: tarkistus Sykellä)                      → 6 Vienti: Ryhti-JSON
```

Yhteisiä asetuksia ei tarvita (K-15 b). Kaavasuunnittelija aloittaa omista tasoistaan kuten
yhden projektin kaavassa, ja kaikki yhteensovitus tehdään yhdistäessä. Tämä onnistuu, koska
yhdistäminen laskee kaavan, kohteiden ja ryhmien avaimet uudelleen yhdistetyn kaavan
nimiavaruudessa (K-20), eikä teemaprojektien avaimilla ole merkitystä. *Tuo asetukset…* on
edelleen käytettävissä, jos esimerkiksi kansalliset koodit halutaan ottaa toisen projektista,
mutta se ei ole välttämätöntä.

1. **Teemaprojekti.** Kaavasuunnittelija luo vastuullaan olevat teemat (*+ Uusi teema…*), valitsee
   niiden tasot ja kansalliset kaavoitusteemat ja tekee teemaprojektin samassa näkymässä kuin
   koko kaavan: kokoaa, muuntaa, ratkaisee kysymykset, muokkaa ja tallentaa (`*.kma.json`).
   Teemaprojekti on tavallinen muunnosprojekti, jossa on osa teemoista. Kaavan tiedot (*4 Kaava*)
   saa täyttää, mutta yhdistetyn kaavan tiedot annetaan yhdistäessä.
   - **Muun teeman aluevaraustaso (K-17 a).** Jos teemalla on oma aluevaraustasonsa (kopioita
     pääteeman aluevarauksista), se on teemaprojektissa mukana tavallisesti, ja sen ryhmät
     muunnetaan kuten muutkin. Taso tarvitaan, jotta aluevarausten kaavamääräykset saavat myös
     tämän teeman kansalliset kaavoitusteemat. Yhdistäessä samat muunnokset yhdistyvät, ja
     eroista kysytään (K-16 b).
   - **Tarkistus (K-19).** Kaavasuunnittelija voi tarkistaa teemaprojektin säännöillä ja Sykellä.
     Vienti on tällöin merkitty teemaotteeksi raportissa ja tiedostonimessä (`*_teemaote.ryhti.json`).
     Sitä ei ole tarkoitettu toimitettavaksi.
2. **Yhdistäminen (K-14).** Paikkatietoasiantuntija valitsee teemaprojektit (*Yhdistä
   teemaprojektit…* tai `kma kaava yhdista`). Avustaja yhdistää ne yhdeksi muunnosprojektiksi:
   - **Tarkistukset:** sama muotoversio ja sama koordinaatisto (QGISissa muunnetaan,
     komentorivillä eri koordinaatisto on virhe). Jos sama teema (sama nimi) on kahdessa
     projektissa, yhdistäjä valitsee, kumman teema otetaan.
   - **Kaavan tiedot:** yhdistäjä täyttää ne kohdassa *4 Kaava*. Pohjaksi tulevat pääteeman
     projektin tiedot (nimi, numero, kaavalaji ym.), ja jos projektien tiedot eroavat, erot
     näytetään.
   - **Pääteema** päätellään yhdistetystä aineistosta (K-2), ja yhdistäjä voi vaihtaa sen.
   - **Kohteet:** kaikkien projektien kohteet, kopiot yhdistettynä luvun 4.3 mukaan myös eri
     projektien välillä. Avaimet lasketaan uudelleen kanonisesta lähteestä, joten ne ovat samat
     kuin jos koko kaava olisi tehty yhdessä projektissa.
   - **Ryhmät:** ryhmät täsmätään sisältöavaimella (kohdetyyppi, otsikko, teksti,
     kirjaintunnus). Jos sama ryhmä on muunnettu kahdessa projektissa samalla tavalla, siitä
     tulee yksi ryhmä. Jos muunnokset eroavat, avustaja kysyy aina yhdistäjältä (K-16 b), myös
     aluevarausryhmästä. Kortti *Kaksi muunnosta samasta kaavamääräyksestä* näyttää erot ja
     projektit. Valinta kirjataan päätöslokiin perusteluineen.
   - **Yleismääräykset:** teemoittain, joten ristiriitoja ei synny.
   - **Päätökset, käyttäjän versiot ja kirjaintunnukset** siirtyvät ryhmiensä mukana. Ne
     tunnistavat yksikön otsikosta ja kirjaintunnuksesta (`Decision`, `UserVersion`), joten
     yksiköiden uudelleennumerointi ei riko niitä. Alkuperä (teemaprojekti) kirjataan.
3. **Jatko yhdistetyssä kaavassa.** Yhdistetty kaava on tavallinen kaavaprojekti: *4 Kaava*,
   *5 Geometria* ja *6 Vienti* toimivat sellaisinaan, ja tuloksena on kaavasuunnitelman
   Ryhti-JSON. Yhdistäminen käyttää teemaprojekteihin tallennettuja kohteita, eikä lähdetasoja
   tarvita (K-18). Jos tasot ovat saatavilla, *Kokoa uudelleen* lukee ne kuten yhden projektin
   kaavassa.
4. **Päivitys.** Kun kaavasuunnittelija päivittää teemaprojektinsa, yhdistäjä painaa *Päivitä
   yhdistelmä*. Avustaja lukee muuttuneet projektit uudelleen (tarkistussumma) ja säilyttää
   aiemmat yhdistämisen ratkaisut, jos ryhmien muunnokset eivät ole muuttuneet.

**Hylätyt vaihtoehdot.** *Teemojen Ryhti-JSONien yhdistäminen*: tiedostosta puuttuvat
aineiston teemat, kopioiden lähteet, käyttäjän versiot ja päätökset, joten erojen ratkaiseminen
ja uudelleenyhdistäminen olisivat epävarmoja (K-14 b). *Yksi yhteinen projekti vuorotellen*:
samanaikainen työ ei onnistu, ja tallennukset korvaisivat toisensa. *Yhteiset asetukset ennen
teemaprojekteja* (K-15 a): toisi kaavasuunnittelijoille lisävaiheen ja riippuvuuden
paikkatietoasiantuntijasta, vaikka erot voidaan ratkaista yhdistäessä.

## 5 Telakka (*Kaava aineistosta*)

Vaihe *1 Tasot* tehdään uudelleen **teemataulukoksi**. Muut vaiheet saavat lisäsarakkeita ja
-rivejä.

```text
1 Tasot
 [+ Uusi teema…]  [Tuo asetukset…]  [Yhdistä teemaprojektit…]
 Kentät (kaikki tasot): otsikko [kaavamaarays_otsikko ▾]  teksti [kaavamaarays_teksti ▾]
                        kirjaintunnus [(ei valittu) ▾]
 ┌───────────────────┬──────────────┬─────────────┬────────────┬────────┬─────────┬──────────────┐
 │ Teema             │ Rajaus       │ Aluevar.    │ Täydentävät│ Viivat │ Pisteet │ Kansalliset  │
 ├───────────────────┼──────────────┼─────────────┼────────────┼────────┼─────────┼──────────────┤
 │ ★ Yhdyskuntarak.  │ ✓ yleismäär. │ 152         │ 18         │ 9      │ –       │ 2 teemaa ▾   │
 │ Teema B           │ ✓            │ 41 kopioita │ 22         │ 12     │ 5       │ 3 teemaa ▾   │
 │ …                 │              │             │            │        │         │              │
 └───────────────────┴──────────────┴─────────────┴────────────┴────────┴─────────┴──────────────┘
 ★ Pääteema: sen aluevaraustasolla ovat kaikki aluevaraukset. [Yhdyskuntarakenne ▾]
 [Kokoa kaavamääräykset →]
```

- **+ Uusi teema…** kysyy teeman nimen ja näyttää projektin vektoritasot valintaruutuineen.
  Valituille tasoille avustaja tunnistaa roolin nimestä (luku 4.2), ja tunnistamattoman tason
  rooli valitaan luettelosta. Teeman tasoja voi muuttaa rivin valikosta (*Tasot…*), ja teeman voi
  poistaa.
- Solu näyttää kohdemäärän, ja sen valintalistasta voi vaihtaa tason tai valita *(ei tasoa)*.
  Tason kenttäpoikkeukset (oma otsikko-, teksti-, nimi- tai kuvauskenttä) annetaan solun
  valikosta *Kentät…*.
- Rajaussolu kertoo, onko teemalla yleismääräyksiä. Vihjeessä näkyvät kentät ja tekstin alku.
- **Kansalliset**: monivalinta koodiston teemoista nimineen. Solussa näkyy valittujen määrä ja
  vihjeessä nimet.
- Sarakkeen *Aluevar.* muiden teemojen solut kertovat kopioiden määrän, kun kohteet on koottu.
- **Tuo asetukset…** toimii kuten nyt, ja sillä voi ottaa esimerkiksi kansalliset koodit toisen
  projektin asetuksista. Sitä ei tarvita teemaprojektin tekemiseen (K-15 b).
- **Yhdistä teemaprojektit…** avaa luettelon teemaprojekteista (tiedosto, teemat, ryhmiä,
  kohteita, tallennettu) ja tarkistusten tuloksen. Yhdistämisen jälkeen taulukossa näkyvät kaikki
  teemat ja sarake *Projekti*, ja painike *Päivitä yhdistelmä* tulee näkyviin.
- Taulukko mahtuu kapeaan telakkaan, kun sarakkeet kapenevat. Teeman nimi näkyy kokonaan
  vihjeessä. Kaavasuunnittelijalle näkyvät tekstit ovat selkokielisiä (ADR-0027).

*2 Määräykset*:

- Taulukkoon sarake **Teemat**. Yhteenvetoon rivi esimerkiksi *Kopiot: 41 aluevarausta ja 6
  muuta kohdetta on useammalla teemalla, ja ne yhdistettiin. Kaavakohteita on 230
  (lähdekohteita 277).*
- Yleismääräysrivejä on yksi teemaa kohden (*Yleismääräys · koko kaava-alue · teema*).
- Teemaprojektissa muun teeman aluevaraustason ryhmät näkyvät kuten muutkin (K-17 a).
- Uusi kohta **Aineiston huomiot** (päätökset K-3, K-4 ja K-6). Rivin valinta valitsee kohteet
  ja kopiot kartalla.

*3 Muunnos*: yhdistetyssä kaavassa kortit *Kaksi muunnosta samasta kaavamääräyksestä* (K-16).
*5 Geometria* ei muutu (paitsi kopioiden valinta kartalla). *4 Kaava* kertoo pääteeman,
yleismääräysryhmien määrän teemoittain ja yhdistetyssä kaavassa teemaprojektit. *6 Vienti*
kertoo, jos jollakin teemalla ei ole kansallista koodia, ja nimeää teemaprojektin viennin
teemaotteeksi.

## 6 Mistä luovutaan tai mikä muuttuu

| Nykyinen toiminto | Muutos | Peruste |
|---|---|---|
| Aluerajauksen oma lomake ja kohdetasojen rivit (*+ Lisää taso*, *Lisää kaikki*, tasokohtaiset kenttävalinnat) | **Poistuu.** Tilalle tulee teemataulukko. Yhden kartan aineisto on yksi teema (K-10). | 10–25 tason lisääminen ja kenttien valinta tasoittain on työlästä ja virhealtista |
| Kohdetyypin valinta tasoittain | Korvautuu roolilla, joka tunnistetaan nimestä ja jonka voi vaihtaa | rooli tulee nimestä (P-3) |
| Kentät tasoittain | Yhteiset kentät, poikkeus tasolle valikosta | teemojen tasoilla on samat kentät |
| Asetustiedosto versio 1 | Luetaan, mutta kirjoitetaan versiona 2 (K-11) | testiaineisto ja aiemmat asetukset toimivat |
| Yleismääräysten oletusotsikko *Yleismääräykset* | Monen teeman aineistossa otsikko tulee teemasta | ryhmät erottuvat |
| Kohteen avain aina `taso/fid` | Kopioilla kanonisen lähteen `taso/fid` | yksi kohde kopioita kohden |
| Ryhmän ja sen määräysten avaimet yksikön järjestysnumerosta | **Sisällöstä** viennissä (K-20). Aiemmin viedyt kaavat saavat uudet ryhmäavaimet, ja Arhon uudelleentuonti tekee niistä uudet ryhmät | sama avain teemaprojektissa ja yhdistetyssä kaavassa |

Tekstimuunnos, kaavakohdepohjat (ADR-0026, K-13), geometriatarkistus ja korjaukset (4C),
lähes samojen kysymys K16 ja Syke-validointi säilyvät.

## 7 Arkkitehtuuri ja muutokset koodiin

Ydin pysyy ilman QGISia (arkkitehtuurisääntö 1). Uusia riippuvuuksia ei tule.

| Osa | Muutos |
|---|---|
| `core/model.py` | `ThemeSource` (nimi, kansalliset koodit, tasot), `LayerSource.role`, `PlanSource.themes`, `main_theme` ja `merged_from`, `PlanFeature.copies`; muotoversio 10; vanhat projektit yhtenä teemana |
| `core/themes.py` (uusi) | roolin tunnistus nimestä, pääteeman päättely, kopioiden haku ja yhdistäminen, rajausten vertailu kärkipisteittäin, ryhmän kansallisten teemojen yhdiste |
| `core/merge.py` (uusi) | teemaprojektien yhdistäminen: tarkistukset, kohteet ja kopiot, ryhmien täsmäys sisältöavaimella, erojen kysymykset, päätösten ja versioiden siirto, päivitys |
| `core/plan.py` | asetukset v2 (luku ja kirjoitus, v1 → yksi teema), `read_sources` teemoittain, `general_unit` teemaa kohden, `build` yhdistää kopiot ennen ryhmittelyä, telakan rivit (teemataulukko, sarakkeet Teemat ja Projekti, aineiston huomiot) |
| `core/geometry.py` | kopioiden valinta (`selection`, `map_rows`), rajausten vertailun tulokset luetteloon |
| `exporters/ryhti_json.py` | `group_json(…, themes=None)` → `planThemes` kaavamääräyksille ja -suosituksille |
| `exporters/ryhti_plan.py` | kopiot yhtenä kohteena, teemat ryhmille, yleismääräysryhmät teemoittain, ryhmien avaimet sisällöstä, teemaote, raportin luku *Teemat ja kopiot* |
| `linking/layers.py` | teeman tasojen luku `SourceData`-muotoon, roolit ja kohdemäärät; yhdistettävien projektien geometrioiden muunnos viennin koordinaatistoon |
| `linking/geometry.py` | rajausten symmetrinen erotus QGISissa |
| `plugin/plan_page.py` | vaihe 1 teemataulukoksi, *+ Uusi teema…*, *Yhdistä teemaprojektit…*, *Päivitä yhdistelmä*; vaiheiden 2–4 ja 6 lisäykset |
| `knowledge` | kaavoitusteemakoodisto (`lahtoaineistot/koodistot/`, rakentaja), `rules_v1.yaml`: `kaava.tasoroolit` ja kaavan sääntö R-37; tietopohjan uusi tunnus |
| `cli.py` | `kma kaava` lukee asetukset v2 ja vie teemat; `kma kaava yhdista <a.kma.json> <b.kma.json> … --ulos <kansio> [--asetukset kaava.yaml] [--syke]` (asetuksista kaavan tiedot ja erojen ratkaisut) |

## 8 Säännöt

Kopioiden, pääteeman ja rajausten havainnot koskevat aineiston johdonmukaisuutta, eivät Ryhdin
vaatimuksia. Siksi ne ovat **aineiston huomioita** kuten nykyiset kokoamisen huomautukset
(`Grouping.problems`), eivät sääntötuloksia (ADR-0024). Samoin yhdistämisen havainnot (eri
muunnokset samasta ryhmästä, kaavan tietojen erot) ovat huomioita. Seuraukset Ryhdille
näkyvät nykyisissä säännöissä: päällekkäisyys (R-33) ja kohde rajauksen ulkopuolella (R-34).

| Sääntö | Peruste | Vakavuus | Milloin |
|---|---|---|---|
| R-37 Kaavakohteella enintään yksi pääkäyttötarkoituksen ryhmä | Ryhti `req-planobject-multiple-principalintendeduse-not-allowed`, Syken koe T-35 (sama kuin pohjasääntö R-31) | virhe | K-4 a: kohteella voi olla kaksi ryhmää |
| (R-38) Kaavoitusteeman koodi | Syken kokeen tulos | tuloksen mukaan | Vain jos Syke tarkistaa `planThemes`-koodit. Mahdollinen ristiriita kirjataan tiedostoon `ristiriidat.yaml` |

## 9 Testiaineisto ja testit (K-12)

- **Pääkehityskoneella ja säilössä käytetään synteettistä aineistoa.** Monen teeman aineisto
  tehdään nykyisestä testiaineistosta (`tools/make_theme_test_data.py`, `tests/data/teemat/`).
  Siinä on kolme teemaa: pääteema, jolla on kaikki aluevaraukset, ja kaksi muuta teemaa, joilla
  on osa aluevarauksista kopioina, yhteinen täydentävä aluekohde ja viiva sekä omat viivat ja
  pisteet. Jokaisella teemalla on rajaus ja synteettinen yleismääräysteksti. Aineisto merkitään
  synteettiseksi (kenttä `testiaineiston_lahde`, kuten Y1). Teemojen nimet ovat keksittyjä, eivät
  Tampereen.
- **Teemaprojektit yhdistämisen testeihin**: samasta aineistosta kaksi teemaprojektia, joissa
  yhteinen ryhmä on muunnettu kerran samoin ja kerran eri tavoin (käyttäjän versio).
- Rikotut tapaukset: kopio, jolla on eri teksti; aluevaraus ilman paria pääteemassa; rajaus,
  joka eroaa 5 cm; kopio, jonka koordinaatit eroavat 3 mm (yhdistyy) ja 2 cm (ei yhdisty);
  sama teema kahdessa teemaprojektissa; eri kaavanumero.
- Yksikkötestit (`tests/unit/test_themes.py`, `tests/unit/test_merge.py`): roolin tunnistus,
  kopioiden vertailu ja normalisointi, kanoninen lähde ja avainten pysyvyys (yksi projekti ja
  yhdistetty antavat samat avaimet), teemojen yhdiste, asetukset v1 → v2, muotoversio 10,
  yhdistäminen ja päivitys.
- QGIS-savutesti `tests/qgis/qgis_themes_smoke.py`: uusi teema, taulukko, kokoaminen, kopioiden
  valinta kartalla, teemaprojektien tallennus, yhdistäminen, vienti, tallennus ja avaus.
- **Todellinen aineisto toisella koneella.** Lisäosa kopioidaan sopivassa kohdassa (osan T2
  jälkeen) zip-pakettina (`tools\package_plugin.py`) koneelle, jossa Tampereen
  kaava-aineisto on käytettävissä (T-52, T-54). Aineisto ei tule kehityskoneelle eikä säilöön.
  Havainnot kirjataan ilman aineistoa (tasojen nimet, määrät, huomiot, Syken tulos).

## 10 Osat ja hyväksymiskriteerit

| Osa | Sisältö | Hyväksymiskriteeri | Arvio |
|---|---|---|---|
| **T1 Ydin ja komentorivi** (0.11.0) | malli, `core/themes.py`, asetukset v2, kopiot, yleismääräykset teemoittain, kaavoitusteemakoodisto ja `planThemes`, ryhmien avaimet sisällöstä, R-37, raportti, synteettinen aineisto, testit | `kma kaava` vie synteettisen monen teeman kaavan. Skeema, paikalliset säännöt ja Syken testiympäristö hyväksyvät sen; tekoäly ajaa Syken kehitysavaimella ja kirjaa päivän ja tuloksen. Kopiot ovat yksi kohde, eikä päällekkäisyysvirheitä tule | 2–3 pv |
| **T2 Telakka** (0.11.1) | teemataulukko, *+ Uusi teema…*, vaiheiden 2, 4 ja 6 lisäykset, kopioiden valinta kartalla, rajausten vertailu QGISissa, käyttöohje, QGIS-savutesti | paikkatietoasiantuntija tekee synteettisestä aineistosta kaavan QGISissa ilman kehittäjää (T-51) ja sen jälkeen toisella koneella Tampereen luonnosaineistosta (T-52) | 2–3 pv |
| **T3 Teemaprojektit ja yhdistäminen** (0.12.0) | `core/merge.py`, `kma kaava yhdista`, kaavan tiedot ja pääteema yhdistäessä, teemaote, *Yhdistä teemaprojektit…* ja *Päivitä yhdistelmä*, erojen kortit, raportti, testit | kaksi synteettistä teemaprojektia yhdistyy kaavaksi, jonka Syke hyväksyy ja jonka avaimet ovat samat kuin yhdessä projektissa tehdyn; paikkatietoasiantuntija kokeilee työnkulkua toisella koneella todellisella aineistolla roolit vaihdellen (T-54) | 2–3 pv |
| **T4 Jatko palautteen mukaan** | esim. teemat Arhon kirjaston kategorioiksi, määräyskohtainen teemojen muokkaus, todellisen aineiston erityistapaukset | palaute T-51, T-52 ja T-54 | – |

## 11 Riskit

| Riski | Hallinta |
|---|---|
| Tason nimessä ei ole roolin hakusanaa | rooli valitaan luettelosta; hakusanat ovat dataa ja täydennetään T-52:n havaintojen mukaan |
| Kopio on muokattu jälkikäteen, eikä se enää täsmää | aineiston huomio *aluevaraus ilman paria* ja geometriatarkistuksen päällekkäisyys näyttävät sen; korjaus lähdetasoon |
| Kopiolla on eri määräys (vastoin P-2:ta) | aineiston huomio kohteittain; K-4; R-37 |
| Kansallinen kaavoitusteemakoodisto ei vastaa Tampereen teemoja | monivalinta, nolla tai useampi koodi (K-9); kytkentä tallentuu teemaprojektiin ja yhdistettyyn kaavaan |
| Syke tarkistaa `planThemes`-koodit odottamattomasti | koe T1:ssä; tulos tietopohjaan (ADR-0024) |
| Arho ei tuo `planThemes`-tietoa | Arho-huomio; ei hyväksymiskriteeri (T-27) |
| Pääteeman vaihto muuttaa avaimia | telakka varoittaa ennen vaihtoa |
| Ryhmäavainten muutos (K-20) tekee aiemmin Arhoon tuoduista ryhmistä uusia | luonnosvaiheessa hyväksyttävää; kerrotaan muutoslokissa ja käyttöohjeessa |
| Kaavasuunnittelijat muuntavat saman ryhmän eri tavoin | yhdistäjältä kysytään aina, ja valinta kirjataan (K-16 b); erot näkyvät kortilla projekteittain |
| Teemaprojektit on tehty eri asetuksilla (eri kaavanumero, kaavan tiedot, kentät) | avaimet lasketaan yhdistäessä uudelleen (K-20); yhdistäjä antaa kaavan tiedot, ja erot näytetään (K-15 b) |
| Teemaprojekti on tehty eri versiolla tai eri tietopohjalla | yhdistäminen kertoo lisäosan ja tietopohjan version projekteittain; vanhempi muotoversio päivitetään latauksessa |
| Suuri aineisto hidastaa kokoamista | ehdokkaiden avain (luku 4.3); kokoaminen taustatyönä kuten nyt |

## 12 Kysymykset käyttäjälle

### 12.1 Päätetyt 15.12.2026 (T-49)

Suositukset hyväksyttiin seuraavin tarkennuksin.

| # | Kysymys | Päätös |
|---|---|---|
| K-1 | Teeman ja roolin tunnistus | **Käyttäjä valitsee teemat.** Kohdetyyppi (rooli) tunnistetaan tason nimestä; oletuksena nimessä on *aluevaraukset*, *taydentava*, *viiva* tai *piste*. Tampereen teema voi koostua useasta kansallisesta kaavoitusteemasta. |
| K-2 | Pääteeman valinta | a) päätellään, käyttäjä voi vaihtaa |
| K-3 | Muun teeman aluevaraus ilman paria pääteemassa | a) viedään omana aluevarauksenaan, ja aineiston huomio kertoo siitä |
| K-4 | Kopiolla on eri otsikko tai teksti | a) yksi kaavakohde, johon kytketään kummankin ryhmä, ja aineiston huomio; kaksi pääkäyttötarkoitusta on virhe R-37 |
| K-5 | Kopioiden toleranssi | a) kärkipisteet pareittain enintään 1 cm |
| K-6 | Teemojen rajaukset eroavat | a) rajaus pääteemasta, ja ero on aineiston huomio |
| K-7 | Yleismääräykset | a) yksi yleismääräysryhmä teemaa kohden, otsikko *Yleismääräykset: <teema>* |
| K-8 | Kaavamääräysryhmän kansalliset teemat | **a)** kaikkien teemojen kansallisten koodien yhdiste, joiden tasoilla ryhmän kohteita tai kopioita on. Tampereen teema voi koostua useasta kansallisesta teemasta. |
| K-9 | Teema ilman kansallista koodia | a) sallitaan, ja vienti kertoo siitä |
| K-10 | Vaihe *1 Tasot* | a) vain teemataulukko, ja yhden kartan aineisto on yksi teema |
| K-11 | Asetustiedosto | a) versio 2, ja versio 1 luetaan yhtenä teemana |
| K-12 | Testiaineisto | **Pääkehityskoneella synteettinen aineisto.** Lisäosa kopioidaan sopivassa kohdassa koneelle, jossa todellinen kaava-aineisto on käytettävissä testausta varten (luku 9). |
| K-13 | Kaavakohdepohjat ja Arho-kirjasto | a) ei muutosta nyt |

### 12.2 Hajautettu työ (T-53)

Päätetyt 15.12.2026:

| # | Kysymys | Päätös |
|---|---|---|
| K-14 | Mitä yhdistetään? | a) teemaprojektit (`*.kma.json`): kohteet, ryhmät, päätökset ja käyttäjän versiot |
| K-15 | Yhteiset asetukset | **b)** ei yhteisiä asetuksia: kukin kaavasuunnittelija tekee teemaprojektinsa omista tasoistaan, ja erot ratkaistaan yhdistäessä |
| K-16 | Sama kaavamääräys on muunnettu kahdessa teemaprojektissa eri tavoin | **b)** yhdistäjältä kysytään aina, myös aluevarausryhmästä, ja valinta kirjataan |
| K-18 | Tarvitaanko lähdetasoja yhdistäessä? | a) ei: yhdistäminen käyttää teemaprojekteihin tallennettuja kohteita, ja *Kokoa uudelleen* toimii, jos tasot ovat saatavilla |
| K-19 | Teemaprojektin tarkistus | a) kaavasuunnittelija voi tarkistaa teemansa säännöillä ja Sykellä, ja vienti merkitään teemaotteeksi |
| K-20 | Ryhmien avaimet | a) sisällöstä viennissä; yhdistäminen laskee kaikki avaimet uudelleen yhdistetyn kaavan nimiavaruudessa |

**K-17: päätös a 15.12.2026** (kysymys muotoiltiin uudelleen samana päivänä). Esimerkki: teema B:llä (esim. viherrakenne) on
oma aluevaraustasonsa, jossa ovat sen kannalta olennaiset aluevaraukset, kuten virkistysalueet.
Ne ovat kopioita pääteeman aluevarauksista (P-1, P-2), ja pääteeman kaavasuunnittelija muuntaa
samat aluevaraukset omassa teemaprojektissaan. Kysymys on, mitä teema B:n kaavasuunnittelija
tekee oman aluevaraustasonsa kohteilla.

Taso tarvitaan yhdistetyssä kaavassa joka tapauksessa: siitä tiedetään, että virkistysalueen
kaavamääräykset saavat myös teema B:n kansalliset kaavoitusteemat (K-8). Yhdistettyyn kaavaan
virkistysalue tulee silti vain kerran, koska kopiot yhdistetään (luku 4.3).

| Vaihtoehto | Teema B:n kaavasuunnittelija | Seuraus |
|---|---|---|
| **a) Mukana tavallisesti** | ottaa aluevaraustason teemaansa ja muuntaa sen ryhmät kuten muutkin; tarkistaminen on hänen harkinnassaan | yksinkertaisin, ei uusia käsitteitä. Jos kumpikaan ei muuta muunnosta, samat muunnokset yhdistyvät huomaamatta. Jos jompikumpi muokkaa ryhmää, yhdistäjältä kysytään (K-16 b) |
| b) Mukana, merkittynä | ottaa tason mukaan, mutta merkitsee, ettei hänen teemansa ole pääteema; telakka näyttää ryhmät merkinnällä *pääteeman vastuulla*, eikä niitä tarvitse tarkistaa | vähemmän tarkistettavaa teema B:ssä, mutta yksi valinta ja merkintä lisää; yhdistäessä käytetään pääteeman muunnosta |
| c) Ei mukana | jättää aluevaraustason pois teemaprojektistaan | yhdistäjän on lisättävä taso teemaan B yhdistetyssä kaavassa, muuten virkistysalue ei saa teema B:n kansallisia teemoja |

Päätös: **a**. Se on käyttäjille yksinkertaisin ja sopii päätöksiin K-15 b ja K-16 b:
yhteensovitus tehdään yhdistäessä, ja erot näytetään yhdistäjälle.
