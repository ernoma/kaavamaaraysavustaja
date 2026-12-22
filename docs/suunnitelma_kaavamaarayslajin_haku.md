# Suunnitelma: kaavamääräyslajin haku

- Tila: **hyväksytty 22.12.2026** suosituksin K-1–K-5 (tehtävä T-66), päätös
  [ADR-0033](adr/0033-kaavamaarayslajin-haku.md). Osa S1 toteutettu 0.19.1, osat S2 ja S3 0.20.0. Luvun 7 sanaluettelo odottaa käyttäjän tarkistusta
  (tehtävä T-67) eikä ole käytössä sitä ennen.
- Lähde: tehtävä T-64 ja mittaukset versiolla 0.19.0 (tietopohja TP-2026.12-23, yleiskaava).
- Liittyy: T-28 H1 (nykyinen haku), T-40 (haun kokeilu, avoin), T-63 (ryhmän näkymä, oma tehtävänsä),
  ADR-0024 (vaatimusten lähteet), ADR-0027 (kaavasuunnittelija ensisijainen käyttäjä).
- Rajaus: ei kielimallia, ei muutoksia muunnoksen sääntöihin. Haku ei ratkaise mitään käyttäjän puolesta.

## 1 Tavoite

Kaavasuunnittelija löytää oikean kaavamääräyslajin omilla sanoillaan, näkee yhdellä silmäyksellä,
sopiiko se kohteeseen, ja ymmärtää valintansa ennen tallennusta. Haku on kahdessa paikassa:

- **Kysymyskortti**: *Valitsen kaavamääräyslajin itse* ja kehittämisvyöhykkeen
  käyttötarkoituskohdistus. Yleiskaavassa 163 koodia.
- **Muokkaa**: *Lisää kaavamääräys*. 180 koodia (myös 14 suuretta ja 3 rajoitusta).

## 2 Mitä nykyisessä haussa löytyi

Haku löytää tavallisesti oikean koodin ensimmäisenä. Ongelmat ovat muualla:

| # | Havainto | Mittaus |
|---|---|---|
| H-1 | **Koodiston omaa lyhytnimeä ei haeta.** Kirjaintunnus löytyy vain, jos se on liitteessä 4. | 162 koodilla on lyhytnimi; 36:tta ei löydy lainkaan (esim. AH, AO, AR, VP, VK, YO, YS, KT, KL, LPA) |
| H-2 | **Lyhyt haku tuottaa kohinaa.** Kirjaintunnus osuu oikein, mutta sen perässä on jokainen koodi, jonka jokin sana alkaa samalla kirjaimella. Tunnus osuu myös sanan keskelle. | *A* 46 riviä, *V* 85, *S* 72, *M* 70; *AP* löytää siirtolapuutarhan ja tulvapenkereen |
| H-3 | **Tavallisia sanoja puuttuu.** | Noin sadasta kokeillusta sanasta 16 ei löydä mitään: vaihtoterminaali, vaihtopysäkki, ratapiha, aluekeskus, pyöräliikenteen pääreitti, kävelykeskusta, lentoasema, liityntäpysäköinti, meluntorjunta, voimalinja, vesitorni, golf, datakeskus, maalämpö, geoterminen, sekoittunut. *Tori* löytää vain moottoriteitä |
| H-4 | **Otsikosta ei aina synny ehdotusta.** | Testikaavan 27 kysymysotsikosta 8 jää ilman ehdotusta (mm. VAIHTOTERMINAALI, ALUEKESKUS, VAK-RATAPIHA) |
| H-5 | **Kaksi käyttötarkoitusta samassa haussa ei toimi**, koska kaikkien sanojen on löydyttävä samasta koodista. | *asuminen ja virkistys* löytää vain keskustatoimintojen alueen |
| H-6 | **YSOn sanoissa on erisnimiä ja etäisiä termejä.** | Ainakin 60 yksittäisen puiston tai luonnonsuojelualueen nimeä (*Riihimäen rautatienpuisto*: haku *rautatie* löytää puiston); *tie* löytää teollisuusalueen (tietoteollisuus) |
| H-7 | **Kohdetyyppi ei vaikuta.** Pisteelle ehdotetaan alueen koodeja samanarvoisina, eikä käyttäjä näe eroa. | Yleiskaavan koodeista pisteelle sopii 69/163 ja viivalle 45/163 (koodiston kuvaus) |
| H-8 | **Kuvaus jää piiloon.** Listassa on sen alku (90 merkkiä), koko teksti on vihjeessä ja listan alla vasta valinnan jälkeen. | Kuvaukset ovat keskimäärin 493 merkkiä, pisin 1 597. Tärkein neuvo on usein lopussa (*tulisi käyttää…*) |
| H-9 | **Rivi on täynnä toistoa.** Koneluettava koodi ja *voi olla pääkäyttötarkoitus* ovat jokaisella rivillä. Alakoodien selite katkeaa, ja näkyvissä on kerrallaan 2–5 vaihtoehtoa. | Savutestin kuva hausta *loma* |

## 3 Tärkein löytö: koodisto kertoo geometrian

Koodien kuvauksissa on vakiomuotoinen lause, esim. *Koodi liittyy lähtökohtaisesti kaavakohteeseen,
joka on geometrialtaan alue. Yleis- ja maakuntakaavoissa koodi voi liittyä myös kaavakohteisiin, joiden
geometria on piste.* Lause löytyy yleiskaavan 163 koodista 158:lta. Kohdetyypin huomioon ottaminen
voidaan siis perustaa kansalliseen koodistoon (ADR-0024) ilman omaa luokittelua.

**Tämä on ohje, ei kielto.** Kuvaus sanoo *lähtökohtaisesti*. Ryhdin säännöistä avustaja tuntee vain sen,
että pääkäyttötarkoitus ja osa-alue vaativat alueen (R-08). Testikaavassa jätevedenpuhdistamo on
oikeasti piste, vaikka kuvaus mainitsee vain alueen, ja kokoojakatu on viiva. Siksi koodeja ei saa piilottaa
geometrian perusteella, eikä siitä tehdä virhettä tai varoitusta.

## 4 Ehdotus

### 4.1 Tuloslista

```
Hae:  [ asema                                        ]
Kohde: piste (UUSI HENKILÖLIIKENTEEN ASEMA)

SOPII PISTEELLE
  Raideliikenteen asema tai seisake   rau
      nimen sana
  Linja-autoasema   lja
      nimen sana
KOODISTON MUKAAN MUULLE GEOMETRIALLE (2)            ▸
------------------------------------------------------
Raideliikenteen asema tai seisake
Kuvaa …(koko kuvaus)…
Geometria: piste · Käyttö: ei pääkäyttötarkoitukseksi
Tarkempia koodeja: –      Koodi: raideliikenteenAsemaTaiSeisake
```

Kuva on periaatteellinen: tulokset ja ryhmittely tarkentuvat toteutuksessa.

1. **Rivillä on nimi, lyhytnimi ja osuman syy.** Koneluettava koodi, geometria ja pääkäyttötarkoitus
   siirtyvät kuvausalueelle. Lista näyttää selvästi useamman vaihtoehdon kerralla (H-9).
2. **Kohteen geometrian mukaan kaksi osaa** (H-7, K-1). Ensin koodit, jotka sopivat kohteelle, sitten muut
   suljettuna otsikkona, jossa on määrä. Koodi, jonka kuvauksessa ei ole geometriaa, on ensimmäisessä osassa.
   Jos tarkka osuma (nimi tai tunnus) on toisessa osassa, osa on auki. Kun kohdetyyppiä ei tiedetä
   (Tekstimuunnos ilman tyyppiä), osia ei ole.
3. **Aluevaraukselle** kortti näyttää jo nyt vain koodit, jotka voivat olla pääkäyttötarkoitus. Tämä säilyy, ja
   siksi *voi olla pääkäyttötarkoitus* on siellä turha.

### 4.2 Kuvausalue listan alla (H-8, K-2)

- Koko kuvaus näkyy heti, kun rivillä liikutaan nuolinäppäimillä tai sitä napsautetaan.
- Alla lyhyet tiedot: geometria, käyttö (*voi olla alueen pääkäyttötarkoitus* tai *ei pääkäyttötarkoitukseksi*),
  yläkoodi ja tarkemmat koodit linkkeinä sekä koneluettava koodi.
- Kun koodi on koodiston mukaan muulle geometrialle, alueella lukee: *Koodiston mukaan tätä käytetään
  lähtökohtaisesti alueelle. Voit silti valita sen.*
- Merkintä *aluevaraus* korvattiin versiossa 0.16.2 tekstillä *voi olla pääkäyttötarkoitus*. Kuvausalueella
  sille on tilaa täydelle lauseelle, joten alkuperäinen väärinkäsitys poistuu kokonaan.

### 4.3 Mitä haku löytää

1. **Lyhytnimi** haetaan koodistosta (H-1). Sama tunnus voi olla kahdella koodilla (esim. *lt*, *st*):
   molemmat näytetään, ensin täsmälleen sama kirjainkoko.
2. **Kirjaintunnus erikseen sanoista** (H-2). 1–2 merkin haku etsii vain tunnuksista: ensin sama tunnus, sitten
   sillä alkavat (*A* → A, AK, AP, AO…). Kolmesta merkistä alkaen haetaan myös sanoista. Sanan keskeltä
   haetaan vasta neljästä merkistä, ja tällainen osuma on aina viimeisenä.
3. **Usea käyttötarkoitus** (H-5). Kun yksikään koodi ei vastaa koko hakua, sanat haetaan erikseen ja
   tulokset ryhmitellään sanoittain: *asuminen* ja *virkistys*.
4. **Tarkemmat koodit** (alakoodit) eivät täytä listaa. Osuman alla on yksi rivi *Tarkempia koodeja (17)*,
   joka avataan (K-3). Alakoodi, joka itse osuu hakuun, näkyy omana rivinään.
5. **Sanasto** (H-3, H-4, H-6, K-4): oma hakusanasto täydentyy puuttuvilla sanoilla, ja YSOn erisnimet jätetään
   pois rakentajassa. Lähdetiedostoja ei muokata.
6. **Ei osumia** kertoo, mitä voi tehdä: selaa ryhmittäin tai valitse *Vain sanallinen määräys*, jos koodistossa
   ei ole asialle koodia. Esimerkiksi golfkentälle tai datakeskukselle ei ole omaa koodia.

### 4.4 Selaaminen ilman hakua

Nyt kortin lista jatkuu ehdotusten jälkeen kaikilla 163 koodilla aakkosissa. Ehdotus: koodiston omat
yläkoodit suljettuina ryhminä (kuten *Lisää kaavamääräys* jo ryhmittelee), molemmissa paikoissa
samalla tavalla. Ehdotukset otsikosta pysyvät ylimpänä (K-5).

### 4.5 Näppäimistö

Hakukentästä nuoli alas siirtyy tuloksiin. Enter valitsee rivin mutta ei tallenna ratkaisua, jotta kaava ei
muunnu vahingossa.

## 5 Toteutus osittain

| Osa | Sisältö | Näkyy käyttäjälle |
|---|---|---|
| **S1** | Haun osumat: lyhytnimi, tunnushaku, sanan keskeltä haku, usea käyttötarkoitus, YSOn erisnimet, sanastolisäykset (4.3) | Vähemmän rivejä, enemmän löytyviä sanoja |
| **S2** | Geometria koodiston kuvauksesta tietopohjaan ja tuloslistan kaksi osaa (3, 4.1) | Kohteelle sopivat koodit ensin |
| **S3** | Uusi rivi, kuvausalue, avattavat tarkemmat koodit, selaaminen ja näppäimistö (4.1, 4.2, 4.4, 4.5) | Uusi näkymä |

Jokainen osa on oma versionsa testeineen ja käyttöohjeineen. Päätökset kirjataan ADR:ksi hyväksynnän
jälkeen.

**Tekniset linjat.** Logiikka on ytimessä (`core/search.py`) ja sama molemmissa paikoissa; `_CodeSearch` vain
näyttää sen. Geometrian poimii rakentaja (`tools/build_knowledge.py`) koodiston kuvauksesta olemassa olevaan
`knowledge/codelists/index.json`-tiedostoon kaavatasoittain. Rakentaja luettelee koodit, joiden kuvauksesta
geometriaa ei löydy, jotta koodiston päivitys ei riko poimintaa huomaamatta. Uusia tiedostoja tai muutoksia
muunnosprojektin muotoon ei tarvita.

**Hyväksymiskriteerit** (testataan CI:ssä):

- Jokaisen yleiskaavan koodin lyhytnimi löytää koodinsa, ja yksikäsitteinen tunnus on ensimmäisenä.
- 1–2 merkin haku ei tuota osumia, joiden tunnus ei ala haulla.
- Luvun 2 H-3 sanat löytävät koodin tai kertovat, ettei omaa koodia ole.
- Nykyiset hyvät tulokset säilyvät: ensimmäinen osuma on sama sanoille *loma-asunto*, *työpaikka*, *RA*,
  *keskuspuisto*, *kerrostalo*, *pohjavesi* ja *melu*.
- Mikään kaavatason koodi ei katoa geometrian vuoksi: kaikki ovat löydettävissä jokaisella kohdetyypillä.
- Valinnan tulos (Ryhti-JSON) on sama kuin ennen samalla koodilla.

**Riski.** Ehdotukset otsikosta ovat osa kysymyskorttia, mutta myös muunnos lukee samaa hakusanastoa joiltakin osin
(`sanasto_v1.yaml`). S1 muuttaa vain haun omia sanoja (`hakusanat`), joita muunnos ei käytä, ja golden-testit
varmistavat, ettei muunnos muutu.

## 6 Avoimet kysymykset (tehtävä T-66)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Koodit, jotka koodiston mukaan kuuluvat muulle geometrialle | a) omana suljettuna osanaan listan lopussa; b) samassa listassa merkinnällä; c) piilotetaan | **a**: sopivat näkyvät ensin, mutta mitään ei kielletä. Koodiston kuvaus on ohje, ja testikaavassakin on perusteltuja poikkeuksia |
| K-2 | Kuvauksen paikka | a) kuvausalue listan alla; b) avautuu rivin alle listassa | **a**: lista pysyy paikallaan, kun rivejä selataan. Kortti pitenee, joten lista ja kuvaus vierittyvät erikseen |
| K-3 | Tarkemmat koodit osuman alla | a) yksi avattava rivi; b) kaikki näkyvissä kuten nyt (toiveesi 13.12.2026) | **a**: *keskuspuisto* näyttää virkistysalueen ja sen alta löytyvät koodit yhdellä napsautuksella, eikä *työpaikat* täytä listaa 17 alakoodilla |
| K-4 | Puuttuvien sanojen lisäys | a) tekoäly ehdottaa sanat ja koodit, sinä tarkistat luettelon ennen käyttöönottoa; b) lisätään vain sitä mukaa, kun kokeilussa puuttuu jotakin | **a**: luettelo on lyhyt (noin 20–40 sanaa), ja osa on tulkintaa (esim. aluekeskus → keskustatoimintojen alakeskus) |
| K-5 | Kortin lista ilman hakua | a) ehdotukset ja koodiston ryhmät suljettuina; b) ehdotukset ja kaikki koodit aakkosissa kuten nyt | **a**: 163 rivin aakkosluetteloa ei selata, ryhmistä näkee mitä koodistossa on |

**Mitä kaavasuunnittelijalta kannattaa kysyä kokeilussa:** millä sanoilla hän hakisi viittä oman kaavansa
kohdetta. Vastaukset ovat paras lisä sanastoon (K-4).

## 7 Ehdotus hakusanoiksi (K-4, tehtävä T-67)

**Ei vielä käytössä.** 42 sanaa, joita haku ei nyt löydä tai löytää väärin. Sana vaikuttaa vain hakuun ja
otsikon ehdotuksiin: se ei ratkaise mitään muunnoksessa. Kun sanalla on kaksi koodia, molemmat näytetään.
Tarkista erityisesti rivit, joiden huomautuksessa on *tulkinta* tai *lähin*. Vastaukseksi riittää, mitkä rivit
poistetaan tai muutetaan.

| Sana | Kaavamääräyslaji | Huomautus |
|---|---|---|
| vaihtoterminaali | Henkilöliikenteen terminaalialue (`henkiloliikenteenTerminaalialue`) |  |
| matkakeskus | Henkilöliikenteen terminaalialue (`henkiloliikenteenTerminaalialue`) | kuvaus mainitsee |
| vaihtopysäkki | Pysäkki (`pysakki`) |  |
| ratapiha | Raideliikenteen alue (`raideliikenteenAlue`) |  |
| lähijuna | Raideliikenteen asema tai seisake (`raideliikenteenAsemaTaiSeisake`), Kaupunkirata (`kaupunkirata`) | kaksi tulkintaa: asema tai rata |
| aluekeskus | Keskustatoimintojen alakeskus (`keskustatoimintojenAlakeskus`) | tulkinta |
| paikalliskeskus | Keskustatoimintojen alakeskus (`keskustatoimintojenAlakeskus`) | tulkinta |
| lähikeskus | Keskustatoimintojen alakeskus (`keskustatoimintojenAlakeskus`) | tulkinta; kuvaus varoittaa aivan pienistä keskuksista |
| kävelykeskusta | Keskustatoimintojen alue (`keskustatoimintojenAlue`), Jalankulkualue (`jalankulkualue`) | tulkinta: alue vai kulkutapa |
| pyöräliikenne | Pyöräilyalue (`pyorailyalue`) |  |
| pyöräreitti | Pyöräilyalue (`pyorailyalue`) | koodi kattaa pyöräilyreitin |
| baana | Pyöräilyalue (`pyorailyalue`) |  |
| kevyen liikenteen reitti | Jalankulkualue (`jalankulkualue`), Pyöräilyalue (`pyorailyalue`) |  |
| latu | Ulkoilu- tai virkistysreitti (`ulkoiluTaiVirkistysReitti`) |  |
| kiertoliittymä | Liittymä (`liittyma`) |  |
| kehätie | Valtatie (`valtatie`), Kantatie (`kantatie`), Seututie (`seututie`) | väylän luokka ratkaisee, kuten sanassa pääväylä |
| satamaraide | Raideliikenteen alue (`raideliikenteenAlue`) |  |
| lentoasema | Lentoliikenteen alue (`lentoliikenteenAlue`) |  |
| liityntäpysäköinti | Pysäköinnin alue (`pysakoinninAlue`) |  |
| meluntorjunta | Melueste (`melueste`) |  |
| meluvalli | Melueste (`melueste`) |  |
| voimalinja | Sähkölinja (`sahkolinja`) |  |
| muuntoasema | Energiahuollon alue (`energiahuollonAlue`) | kuvaus mainitsee muuntamot |
| lämpölaitos | Energiahuollon alue (`energiahuollonAlue`) |  |
| kaukolämpö | Energiahuollon alue (`energiahuollonAlue`), Johto, putki tai linja (`JohtoPutkiTaiLinja`) | laitos tai putki |
| maalämpö | Energiahuollon alue (`energiahuollonAlue`) | tulkinta |
| geoterminen | Energiahuollon alue (`energiahuollonAlue`) | tulkinta |
| vesitorni | Yhdyskuntateknisen huollon alue (`yhdyskuntateknisenHuollonAlue`) |  |
| räjähdysvaara | Vaara-alue (`vaaraAlue`), Konsultointivyöhyke (`konsultointivyohyke`) | kaksi tulkintaa |
| golf | Urheilu- ja virkistyspalvelujen alue (`urheiluJaVirkistyspalvelujenAlue`) | ei omaa koodia; lähin |
| venelaituri | Venevalkama (`venevalkama`) | lähin |
| hotelli | Matkailupalvelujen alue (`matkailupalvelujenAlue`) | lähin |
| messukeskus | Palvelujen alue (`palvelujenAlue`) | tulkinta |
| kampus | Opetusrakennusten alue (`opetusrakennustenAlue`) | lähin |
| tori | Keskustatoimintojen alue (`keskustatoimintojenAlue`) | tulkinta: yleiskaavassa torilla ei ole omaa koodia |
| viherkäytävä | Viheryhteys (`viheryhteys`) |  |
| niitty | Maisemanhoitoalue (`maisemanhoitoalue`), Virkistysalue (`virkistysalue`) | tulkinta |
| perinnemaisema | Maisemallisesti arvokas alue (`maisemallisestiArvokasAlue`), Maisemanhoitoalue (`maisemanhoitoalue`) |  |
| luontotyyppi | Luonnon monimuotoisuuden kannalta erityisen tärkeä alue (`luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue`) |  |
| biotooppi | Luonnon monimuotoisuuden kannalta erityisen tärkeä alue (`luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue`) |  |
| liito-orava | Luonnon monimuotoisuuden kannalta erityisen tärkeä alue (`luonnonMonimuotoisuudenKannaltaErityisenTarkeaAlue`) | tulkinta |
| laajentumisalue | Yhdyskuntarakenteen laajenemissuunta (`yhdyskuntarakenteenLaajenemissuunta`) | lähin |

Jätetty pois, koska sopivaa koodia ei löytynyt: datakeskus (työpaikka-, teollisuus- vai energiahuollon alue),
sekoittunut (asuminen ja työpaikat haetaan erikseen), täydennysrakentaminen (kehittämisperiaate, ei
käyttötarkoitus), silta ja tulvareitti.
