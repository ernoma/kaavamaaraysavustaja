# ADR-0021 Arvotyypit ja yksiköt Arhon asetuksista, aikaväli ja väliaikainen määräys

- Tila: hyväksytty 29.11.2026 (versio 0.3.6). Yksiköt ja väliaikaisen määräyksen aikaväli
  noudattavat suunnitelman suosituksia (T-18 kohdat 3 ja 4); käyttäjä vahvisti ne 30.11.2026.
  Rajoitusmerkintöjen havainto korjattiin versiossa 0.4.0
  ([ADR-0022](0022-kayttajan-versio-ja-muokkaus-telakassa.md)).
- Lähde: [`suunnitelma_kaavamaaraysryhman_muokkaus.md`](../suunnitelma_kaavamaaraysryhman_muokkaus.md)
  vaihe A (luvut 2, 3, 6, 8 ja 9, liitteet A–B); palaute P3-02–P3-04
  ([`palaute_vaihe3.md`](../palaute_vaihe3.md)); ADR-0020 ja sen korjaus 29.11.2026; Arho-lisäosan
  lähdekoodi, commit `fe456a8`; Syken testiympäristö 29.11.2026.

## Tausta

Versiossa 0.3.5 lisätietojen arvotyypit ja yksiköt oli kirjoitettu käsin sääntötiedostoon
(`rules_v1.yaml`, `lisatietojen_arvot`). Yksiköt olivat yläindeksein (`k-m²`, `k-m³`).
Arho-kirjastosta jätettiin pois arvovälit ja aikavälit, koska kirjastomuodon kenttiä ei ollut
varmistettu. Lisäksi tarkistussääntö R-21 vaati väliaikaiselle määräykselle aikavälin virheenä,
ja määräaikaiset kaavamääräyslajit olivat koodissa (`TEMPORARY_TYPES`).

Arhon lähdekoodi (commit `fe456a8`) kertoo seuraavaa:

- Kirjastomuoto lukee luvun (`numeric_value`) ja arvovälin (`numeric_range_min`,
  `numeric_range_max`) sekä kentät `value_data_type` ja `unit`
  (`AttributeValue.from_template_dict`). Aikavälille kenttää ei ole.
- Arhon asetuksissa (`resources/configs/additional_information.yaml` ja `kaavamaaraykset.yaml`)
  ovat lisätietojen ja kaavamääräysten arvotyypit ja yksiköt: `k-m2`, `m3`, `%`, `prosentti`,
  `k-m2/m2` … Väliaikaisella määräyksellä ei ole arvokenttää.

Koodistojen kuvaukset käyttävät samaa kirjoitusasua: sallitulle kerrosalalle `k-m2`,
rakennustilavuudelle `m3` ja tehokkuusluvulle `k-m2/m2`.

Syken testiympäristö hyväksyi 29.11.2026 seuraavat tapaukset, joissa kussakin oli yksi ryhmä
synteettisessä yleiskaavassa (`ryhti_json.synthetic_plan`):

- lisätiedot: osuus kerrosalasta 2 000 `k-m2` ja osuus rakennustilavuudesta 5 000 `m3`;
- väliaikainen määräys ilman arvoa;
- suureet: sallittu kerrosala 6 000 `k-m2` ja tehokkuusluku 0,6 `k-m2/m2` tai ilman yksikköä.

Ryhti hyväksyi myös keksityn yksikön `xyz` sekä suureessa että lisätiedossa. Ryhdin julkinen
validointi ei siis tarkista yksikön kirjoitusasua. Aiemmin (liite B) Syke oli hyväksynyt `%`, `k-m²`,
aikavälin ja väliaikaisen määräyksen ilman arvoa. Kerroksille se hyväksyi vain tyypin
`NumericRange`, ja Arhossa on sama tyyppi.

## Päätös

1. **Arvotyyppien ja yksiköiden lähde on Arho.** Arhon asetustiedostot kopioidaan tavu tavulta
   kansioon `lahtoaineistot/arho/` (lähde, commit, lisenssi ja tarkistussummat `LAHDE.md`:ssä).
   Tietopohjan rakentaja tekee niistä tiedoston `knowledge/rules/arvotyypit.yaml`, jossa ovat
   `lisatiedot` ja `kaavamaaraykset`. Avustaja lukee vain tätä tiedostoa: telakan muokkaus
   (`edits.value_spec`), R-06 ja R-21.
   - `rules_v1.yaml`:n `lisatietojen_arvot` sisältää enää avustajan täydennykset: arvon
     kuvaukset, tiedon arvon valinnaisuudesta (`valinnainen`) ja arvotyypit, joita Arhossa ei ole
     (väliaikaisen määräyksen aikaväli).
   - Poikkeama Arhosta tarvitsee perusteen (`peruste`). Rakentaja pysähtyy, jos poikkeamalta
     puuttuu peruste tai täydennys toistaa Arhon arvon. Se pysähtyy myös, jos koodi puuttuu
     koodistosta tai arvotyyppi ei ole Ryhdin `dataType`-arvo.
   - Kaavamääräysten arvotyyppejä ja yksiköitä käytetään nyt sanaston suureiden tarkistukseen:
     rakentaja pysähtyy, jos `sanasto_v1.yaml`:n suureen arvotyyppi tai mittayksikkö poikkeaa
     Arhosta. Myöhemmin samaa dataa käyttää suureen lisäys käsin (vaihe B).
2. **Yksiköt kirjoitetaan kuten Arhossa**: `k-m2`, `m3`, `%` ja tehokkuusluvulle `k-m2/m2`.
   Näin Arhoon viedyt arvot ovat samat kuin Arhossa syötetyt. Tekstistä tunnistetaan edelleen
   sekä `k-m²` että `k-m2` (`yksikko`); vain Ryhtiin ja Arhoon vietävä `mittayksikko` muuttui.
   Tehokkuusluvun yksikkö on uusi: Arho ja koodiston kuvaus käyttävät sitä, ja Syke hyväksyi sen.
3. **Arho-kirjasto**: luku viedään kentillä `value_data_type`, `numeric_value` ja `unit`, ja
   arvoväli kentillä `value_data_type`, `numeric_range_min`, `numeric_range_max` ja `unit`. Tämä
   koskee sekä lisätietoja että kaavamääräysten arvoja.
   - Aikaväli jätetään pois, koska kenttiä ei keksitä. Lisätieto itse (esim.
     `type: valiaikainenMaarays`) on mukana.
   - Pois jäänyt aikaväli kerrotaan kolmessa paikassa: viennin tuloksessa
     (`workflow.export` → `ExportResult.notes`, jonka telakka ja `kma convert` näyttävät),
     raportin kohdassa *Arho-kirjasto* ja kirjaston kuvauksessa. Esimerkki: *Väliaikainen
     määräys: aikaväli 1.1.2027–31.12.2030 ei siirry Arho-kirjastoon, koska kirjastomuodossa ei
     ole aikavälikenttää; Ryhti-JSONissa se on mukana (ryhmä …).*
4. **Väliaikainen määräys**:
   - Aikaväli on valinnainen (`valinnainen: true`). R-21:n uusi alatapaus
     `valinnainen_arvo_puuttuu` on **huomio**, ja R-21:n muut tapaukset ovat ennallaan.
   - Uusi sääntö **R-22** (huomio): väliaikainen määräys on muulla kuin määräaikaisella
     kaavamääräyksellä. Silloin kyseinen kaavamääräys on itse väliaikainen. Ryhti sallii tämän
     (P3-04). Erillinen sääntö on selvempi kuin R-14:n alatapaus, koska lähde ja vakavuus
     eroavat: R-14 on Ryhdin vaatimus, R-22 koodiston tarkoituksen tulkinta.
   - **R-14** pysyy virheenä. Määräaikaiset kaavamääräyslajit ja lisätieto ovat dataa
     (`rules_v1.yaml`, `maaraaikaiset`), ja rakentaja tarkistaa, että koodit ovat koodistossa.
   - Telakassa on valintaruutu **Anna aikaväli**, joka ottaa päivämääräkentät käyttöön.
     `workflow.add_info` ja asetustiedoston `muokkaukset` hyväksyvät väliaikaisen määräyksen
     ilman arvoa. Myöhempi lisäys ilman aikaväliä korvaa annetun aikavälin, ja aikavälin voi
     antaa myöhemmin.
5. **Tietopohjan tunnus nousee: TP-2026.11-4.** Muunnostulos muuttuu: yksiköt, R-21:n
   vakavuus, uusi R-22 ja autopaikkojen sijoittumisen arvo. Sääntötiedoston versio on 4 ja
   sanaston versio 2. Voimassaolopäivä (22.11.2026) on ennallaan, koska koodistot eivät muuttuneet.

## Seuraukset

- **Kielimallin pyyntö ei muuttunut.** Testiaineiston 114 pyyntöä (VOOKA ja laadinta: järjestelmäohje,
  staattinen konteksti ja tehtävät) tarkistettiin samoiksi ennen muutosta ja sen jälkeen.
  Tallennettuja vastauksia ei äänitetty uudelleen. Laadintatilan suureen yksikkö tulee aina
  sääntöpohjaisesta vaiheesta, ei kielimallilta. R-14, R-21 ja R-22 eivät anna havaintoja
  testiaineistossa, ei sääntöpohjaisesti eikä tallennettujen vastausten toistossa.
- Laadinta-aineiston kolmen suureen yksiköt ovat nyt `k-m2` (1) ja `k-m2/m2` (2).
  Projektin muoto pysyy 3. Vanhan projektin tallennetussa tuloksessa voi olla `k-m²`, ja
  uudelleenajo päivittää sen.
- *Autopaikkojen sijoittuminen sallittu* (asemakaava) saa Arhon ja koodiston mukaisen arvon:
  positiivinen kokonaisluku, korttelin numero. Ilman arvoa se on R-21:n virhe. Lajia ei käytetä
  liitteessä 4 eikä testiaineistossa.
- Havainto Arhosta: `AttributeValue.__post_init__` muuttaa nolla-arvot tyhjiksi, joten arvovälin
  alku 0 katoaa, kun kirjasto ladataan Arhoon (`LAHDE.md`).
- **Havainto, jota ei korjattu**: määräaikaiset rajoitukset (*määräaikainen
  rakentamisrajoitus*, *määräaikainen kielto rakennuksen rakentamiseksi*), kuten myös
  rakentamis- ja toimenpiderajoitus, ovat koodistossa sanallisen määräyksen alakoodeja.
  - Muunnos tekee liitteen 4 rajoitusmerkinnöistä (esim. `mrr`) rakenteen, jossa rajoitus on
    oma kaavamääräys ilman tekstiä ja teksti erillinen sanallinen määräys.
  - Tarkistussäännöt pitävät rajoitusta sanallisena, joten tulokseen tulee virheet R-03, R-09 ja
    R-19 (VOOKA). Lisäksi *Muokkaa*-välilehti ei tarjoa rajoitusta lisätiedon kohteeksi.
  - Väliaikaista määräystä ei siksi voi vielä lisätä määräaikaiselle rakentamisrajoitukselle
    telakassa. Korjaus kuuluu muunnokseen ja vaiheen B muokkausikkunaan, ja se kirjataan erikseen.
- Vaiheen B muokkausikkunan ja käyttäjän version päätös on ADR-0022 (suunnitelmassa aiemmin
  ADR-0021).
