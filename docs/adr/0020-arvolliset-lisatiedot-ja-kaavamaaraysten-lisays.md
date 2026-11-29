# ADR-0020 Luku-, arvoväli- ja aikaväliarvot sekä kaavamääräyksen lisäys käsin

- Tila: hyväksytty 29.11.2026 (versio 0.3.5). Arvot ja kaavamääräysten lisäys säilyvät; telakan
  muutosluettelo korvattu käyttäjän versiolla 30.11.2026
  ([ADR-0022](0022-kayttajan-versio-ja-muokkaus-telakassa.md)).
- Lähde: palautekierros 3 ([`palaute_vaihe3.md`](../palaute_vaihe3.md), P3-01:n jatko);
  ADR-0019 (rakennemuokkausten luettelo)

## Tausta

Versiossa 0.3.4 käyttäjä voi lisätä ja poistaa lisätietoja, mutta vain sellaisia, joilla ei ole
arvoa tai joiden arvo on koodi. Lisäksi kaavamääräyslajin voi valita vain yhden (K5).
Kokeilija piti tarpeellisina:

1. lisätietoja, joiden arvo on luku (esim. *käyttötarkoituksen osuus kerrosalasta* 30 %),
   arvoväli (*kerrokset, joita määräys koskee*) tai aikaväli (*väliaikainen määräys*);
2. useamman kaavamääräyksen, esimerkiksi kaksi käyttötarkoitusta samalle alueelle.

## Päätös

- **Arvot samaan muokkausten luetteloon.** `StructureEdit.amount` on lisätiedon arvo, kun se
  ei ole koodi (`Value`: `number`, `number_max`, `unit`, `begin`, `end`). Arvo ei kuulu
  muokkauksen tunnisteeseen: saman lisätiedon uusi arvo korvaa vanhan.
- **Arvotyypit ovat dataa** (`rules_v1.yaml` v3, `lisatietojen_arvot`: `arvotyyppi`,
  `mittayksikko`):
  - käyttötarkoituksen osuudet: `PositiveNumeric`, yksikkö k-m², k-m³ tai %;
  - kerrokset: `NumericRange`;
  - väliaikainen määräys: `TimePeriodDateOnly` (alku- ja loppupäivä).

  Syken testiympäristö hyväksyi 29.11.2026 prosentti-, k-m²- ja aikaväliarvot. Kerroksille se
  hyväksyi vain tyypin `NumericRange`; `PositiveNumericRange` ja desimaaliarvovälit se
  hylkäsi. Arvo tarkistetaan syötettäessä: kokonaisluku (int32), positiivinen
  `Positive…`-tyypeille, välin loppu vähintään alku ja päivämäärät muodossa vvvv-kk-pp.
- **Uusi tarkistussääntö R-21** (Ryhti `req-codelist-additionalinfotype-allowed-datatypes`):
  lisätiedolla on lajin edellyttämä arvo ja arvotyyppi. Kaavamääräyslaji-arvot tarkistaa
  edelleen R-06.
- **Kaavamääräyksen lisäys ja poisto** ovat muokkauksia `lisaa_maarays` ja `poista_maarays`.
  Kaavamääräyslaji on kentässä `regulation`, ja `info` on tyhjä. Valittavissa ovat samat
  koodit kuin K5:ssä (ei sanallisia eikä suureita). Lisätylle määräykselle annetaan sama
  pääkäyttötarkoitus tai osa-alue kuin päämääräyksellä, jotta R-08 täyttyy. Pääkäyttötarkoitus
  annetaan kuitenkin vain Aluevaraus-hierarkian koodille. Jos päämääräystä ei ole,
  aluevarauskoodi saa pääkäyttötarkoituksen ja geometrian alue. Poisto koskee mitä tahansa
  ei-sanallista ja ei-suureellista määräystä, myös päämääräystä. Määräysmuokkaukset tehdään
  ennen lisätietomuokkauksia, joten lisätiedon voi liittää myös lisättyyn määräykseen.
  Lisätyn määräyksen tunniste on vakaa uudelleenajoissa.
- **Kirjaintunnus ja otsikko** määräytyvät kuten ADR-0019:ssä. Esimerkiksi *Teollisuusalue* +
  *Varastoalue* vastaa liitteen 4 riviä 14 (T).
- **Arho-kirjasto**: luku viedään kuten ennen. Arvoväliä ja aikaväliä ei viedä, koska
  kirjastomuodon kentät on vielä varmistettava (T-14, vaihe 6).
- **Telakka**: yksikkönäkymän välilehti on nimeltään **Muokkaa** (ennen *Lisätiedot*). Siinä on
  osiot *Kaavamääräykset* ja *Lisätiedot*. Luvulle, arvovälille ja aikavälille on omat kentät.
  Projektin muoto on 3.

### Korjaus 29.11.2026

Arvovälin kirjastokentät on jo varmistettu Arhon lähdekoodista (commit `fe456a8`): `AttributeValue`
lukee ja kirjoittaa kentät `value_data_type`, `numeric_range_min`, `numeric_range_max` ja `unit`.
Arvovälin voi siis viedä Arho-kirjastoon, ja vienti korjataan suunnitelman
[`suunnitelma_kaavamaaraysryhman_muokkaus.md`](../suunnitelma_kaavamaaraysryhman_muokkaus.md)
vaiheessa A. Aikavälille Arhossa ei ole kenttää. Syken testiympäristö hyväksyy väliaikaisen määräyksen
myös ilman arvoa, joten R-21 muutetaan aikavälin osalta huomioksi (vaihe A).

Toteutettu versiossa 0.3.6 ([ADR-0021](0021-arvotyypit-arhosta-yksikot-ja-valiaikainen-maarays.md)):
arvovälit viedään Arho-kirjastoon, aikavälistä kerrotaan, arvotyypit ja yksiköt tulevat Arhon
asetuksista ja yksiköt kirjoitetaan kuten Arhossa (`k-m2`, `m3`).

## Seuraukset

- Kielimallin pyyntö ei muuttunut: muokattua ryhmää ei lähetetä, ja muiden ryhmien rakenne on
  ennallaan. R-21 ei tuottanut havaintoja testiaineistossa eikä tallennetuissa vastauksissa.
- Komentorivin asetustiedostossa kentät ovat `lisaa_maarays` ja `poista_maarays`, ja arvo
  annetaan muodossa `arvo: 30`, `arvo: [1, 2]` tai `arvo: {alku: …, loppu: …}`.
- Suureiden lisäys käsin (kaavamääräys, jolla on numeroarvo) puuttuu vielä. Suure tulee
  edelleen tekstin numeroarvosta (laadintatila).
