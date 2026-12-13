# Suunnitelma: kokeilun T-28 palaute (kaava testiaineistosta QGISissa)

Tila: **päätökset tehty; H5 toteutettu (12.12.2026, versio 0.7.1), H2 toteutettu (13.12.2026, versio 0.7.2), H3 toteutettu (13.12.2026, versio 0.7.4), H4 toteutettu (13.12.2026, versio 0.7.6), H6 toteutettu (13.12.2026, versio 0.7.7), H1 toteutettu (13.12.2026, versio 0.8.1; synonyymit
käyttöön, kun kytkennät on tarkistettu, T-38 ja T-39)** (päätökset luvun lopussa). Palautteen antoi paikkatietoasiantuntija
kokeilussa T-28 (versio 0.7.0). Suunnitelma noudattaa CLAUDE.md:tä:
- logiikka on ytimessä ja testataan ilman QGISia;
- muuttuva tieto on tietopohjassa;
- uusia riippuvuuksia ei tule eikä kielimallityötä tehdä.

| # | Havainto | Ehdotettu ratkaisu lyhyesti | Koko |
|---|---|---|---|
| H1 | Kaavamääräyslajin haku koodistosta on hankalaa ("loma" ei löydä vapaa-ajan asumisen aluetta) | Ytimeen haku, joka käyttää nimiä, kuvauksia, hakusanastoa sekä YSOn ja Rakennetun ympäristön pääsanaston synonyymejä ja näyttää osuman syyn; otsikon perusteella valmiit ehdotukset | suuri |
| H2 | Ero painikkeiden *Tallenna koodi ratkaisuksi* ja *Tallenna ratkaisu* välillä on epäselvä | Yksi *Tallenna ratkaisu* -painike: oma koodi on yksi vaihtoehdoista. Tallennus ajaa muunnoksen uudelleen. | pieni |
| H3 | Ei ole selvää, missä puuttuva kirjaintunnus annetaan | Kirjaintunnuksen kenttä suoraan Ehdotus-välilehdelle, ehdotus liitteestä 4. Yksi tallennuspaikka. | keski |
| H4 | Valmiita kirjaintunnuksia (esim. `kaava_asetukset.yaml`) ei voi käyttää eikä tallentaa | Kaavan asetusten tuonti ja vienti YAML-tiedostona (sama muoto kuin `kma kaava`) | keski |
| H5 | Elinkaaren tilalla on nimi vain koodille 03 | Koodistot kaavaelinkaari ja oikeusvaik_YK tietopohjaan; nimet koodistosta | pieni |
| H6 | Keskeneräinen työ voi kadota, jos projektia ei muista tallentaa | Automaattinen palautustiedosto, kytkentä QGIS-projektiin ja lisäosan oma tallennuskysymys | keski |

Ehdotettu järjestys: **H5 → H2 → H3 → H4 → H6 → H1**. Pienet ja varmat ensin. H1 on suurin,
ja siihen tarvitaan päätöksiä (luku 7).

---

## H1 Kaavamääräyslajin haku

**Tila: toteutettu 13.12.2026 (versio 0.8.1, tietopohja TP-2026.12-4).** Ytimessä
`core/search.py`:
- `search_codes`: haku osuman syineen.
- `suggest_codes`: enintään viisi ehdotusta otsikosta (liitteen 4 otsikko, koodin nimi,
  synonyymi otsikossa, nimen sanat otsikossa, otsikon avainsana ja lopuksi haku).
- `result_rows`: telakan listan rivit.
- `term_key` ja `near_terms`: vertailu, jota myös kytkentätyökalu käyttää.

Telakka vain kokoaa widgetin `_CodeSearch` (hakukenttä ja tuloslista) K5-korttiin ja
Muokkaa-välilehden *Lisää kaavamääräys* -kohtaan. Testit: `tests/unit/test_search.py` sekä
savutestien osat H1 ja `k5_haku.png`.

Poikkeamat suunnitelmasta:
- **Yksi työkalu kahden sijaan:** `tools/link_terms.py rakymp <vienti.jsonld>` ja
  `tools/link_terms.py yso`.
- **Erillistä poimintaa `rakymp_termit.yaml` ei tehty.** Kytkentätiedosto
  `koodit_rakymp.yaml` sisältää jo vain hakuun tarvittavat termit, joten säilöön menee
  vähemmän kuin suunniteltiin.
- **Liitteen 4 otsikoita ja tunnuksia ei kopioida `hakusanat.yaml`:iin.** Haku lukee ne
  liitteestä sellaisinaan.
- **Tarkistamaton kytkentä ei ole käytössä** (`kaytossa: false`), joten "loma" löytää koodin
  vasta T-38:n jälkeen. Hyväksymiskriteerit testataan yksikkötesteissä tarkistetun kytkennän
  kaltaisella aineistolla.
- **YSO-työkalun ajoi käyttäjä:** tekoälyn verkkohaku Fintoon estettiin. Käyttäjä ajoi työkalun
  onnistuneesti 13.12.2026 (96 koodia, 273 käsitettä) ja tarkisti lisenssin (CC BY 4.0).
  Käyttäjä tarkisti kytkennän samana päivänä (T-39), ja se on käytössä versiosta 0.8.3
  (TP-2026.12-6).
- **Tunnettu puute YSO-ehdotuksissa:** `link_terms.py yso` ottaa käsitteen alakäsitteet
  synonyymeiksi. Kun osuma tulee alakäsitteestä (esim. *hautausmaat*), koodiin kytkeytyy koko
  yläkäsite (*erityisalueet*) sisaruksineen, joten haku "kaatopaikka" löytää myös hautausmaan ja
  maisemanhoitoalueen. Työkalu korjattiin 13.12.2026: vain käsitteen omat termit kytkevät sen
  koodiin, ja alakäsitteet ovat omassa kentässään `alakasitteet`. Rakentaja ottaa ne edelleen
  hakusanoiksi. Käyttäjä ajoi työkalun uudelleen ja tarkisti tiedoston (T-41); käytössä versiosta 0.8.4 (TP-2026.12-7). Haku "kaatopaikka" löytää nyt erityisalueen ja jätteenkäsittelyalueen. Mittari 10/10.

Mittari (testikaavan kymmenen K5-otsikkoa):
- pääsanaston ja YSOn kanssa 10/10 viiden ensimmäisen ehdotuksen joukossa;
- ilman niitä 8/10;
- tarkistetulla pääsanastolla (TP-2026.12-5, versio 0.8.2, ilman YSOa) 10/10.

**Jatko 13.12.2026 (versio 0.8.2):** pääsanaston kytkentä tarkistettu (T-38) ja käytössä.
Otsikkoa täsmälleen vastaava synonyymi menee läheisen edelle (*loma-asunto* ennen
*loma-asutus*). Käyttäjän palautteesta tuloslista tulee näkyviin, kun hakukenttään
kirjoitetaan: sivu vierittyy niin, että kenttä ja sen alla oleva lista näkyvät.

**Jatko 13.12.2026 (versio 0.8.5):** käyttäjän palautteen mukaan hakutuloksissa näkyvät osuman
alakoodit koodiston hierarkiasta (`parent`) sisennettyinä osuman alla, kaikilla tasoilla
(`search.narrower_codes`, `search.with_narrower`). Kuvauksesta tai ruotsinkielisestä nimestä
löytyneen osuman alakoodeja ei näytetä. Otsikon perusteella tehtyihin ehdotuksiin alakoodeja ei
lisätä, koska esim. erityisalueella on noin 20 alakoodia ja viisi ehdotusta hukkuisivat niiden
alle. Kysymys liittyvistä kaavamääräyslajeista (esim. *elinkeinojen alue* → *palvelujen alue*)
on kaavoittajille (T-42).

### Nykytila (ennen toteutusta)

- Ehdotus-välilehden kysymyskortin (K5) haku on Qt:n yhdistelmäruutu.
  - Se vertaa kirjoitettua tekstiä vain koodin suomenkieliseen nimeen ("sisältää"-haku,
    `plugin/dock.py` `_search_combo`).
  - Kuvausta, ruotsinkielistä nimeä, synonyymejä ja taivutusmuotoja se ei katso.
- Sääntöpohjainen täsmäys (`core/match.py` `find_codes_by_name`) osaa vartalot. Haku ei
  käytä sitä.
- Esimerkki: "loma" ei löydä koodia `vapaaAjanAsumisenAlue`.
  - Koodin nimi on "Vapaa-ajan asumisen alue", eikä sen kuvauksessa ole sanaa "loma".
  - Ihminen tietää, että loma-asunto on vapaa-ajan asunto.

### Mistä synonyymit saadaan

Tarkistettu 12.12.2026:

1. **YSO – Yleinen suomalainen ontologia** (Finto, `api.finto.fi`). Avoin rajapinta, joka sopii
   tähän parhaiten.
   - Käsite *vapaa-ajan asunnot* (`http://www.yso.fi/onto/yso/p21784`):
     - vaihtoehtoiset nimet: *loma-asunnot*, *kesäasunnot*, *vapaa-ajanasunnot*;
     - piilonimet: *loma-asunto*, *kesäasunto*;
     - kapeammat käsitteet: *kesämökit*, *kesähuvilat*;
     - liittyvä käsite: *vapaa-ajan asuminen* (p39872).
   - Haku "loma*" löytää myös käsitteen *loma-alueet* (p6210).
   - YSOssa ovat myös ruotsin- ja englanninkieliset nimet.
   - Finto tarjoaa myös muita ontologioita, esim. PTO (paikkatieto), LIIKO (liikenne) ja AFO
     (luonnonvarat ja ympäristö).
   - Lisenssi on tarkistettava ennen käyttöä. Finton aineistot julkaistaan yleensä CC BY 4.0
     -lisenssillä, mutta rajapinnan vastaus ei kertonut sitä. Lisenssi ja lähde kirjataan
     `LAHDE.md`:hen, kuten Arhon aineistoista.
2. **Rakennetun ympäristön pääsanasto** (sanastot.suomi.fi, `https://iri.suomi.fi/terminology/rakymp/`).
   - Käyttäjä vei sanaston JSON-LD-muodossa 12.12.2026, ja tekoäly tarkisti tiedoston. Sanaston
     sisältö:
     - 826 käsitettä, joista 219:llä on suomenkielinen synonyymi;
     - 3 723 termiä suomeksi, ruotsiksi ja englanniksi;
     - SKOS-XL-rakenne, muokattu 15.12.2025;
     - yhteyshenkilö ympäristöministeriössä.
   - Aihealueisiin kuuluu alueidenkäytön suunnittelu. Sanastossa ovat esim. *aluevaraus*,
     *kaavamääräys*, *virkistysalue*, *keskusta-alue* ja 42 kaava-alkuista käsitettä.
   - Käsitteellä *vapaa-ajan asunto* (`rakymp:c799`) on ei-suositeltava synonyymi
     *loma-asunto*. Juuri tätä yhteyttä haussa tarvitaan.
   - Sanasto on YSOa suppeampi, mutta kaavoituksen ja rakentamisen termit ovat siinä
     virallisessa muodossa.
   - Haussa käytetään sekä suositeltuja että ei-suositeltuja synonyymejä (`altLabel`,
     `notRecommendedSynonym`, `hiddenLabel`), koska käyttäjä kirjoittaa usein juuri
     ei-suositeltavan sanan.
   - **Käyttöehto (T-29, 12.12.2026):** Yhteentoimivuusalustan mukaan sen tietosisältöjä voi
     selata ja ladata omaan käyttöön ilman käyttöoikeuksien hakemista. Käyttäjän tulkinnan
     mukaan sanastoa voi käyttää avustajassa vapaasti.
   - Ehto puhuu lataamisesta omaan käyttöön, ei uudelleenjulkaisusta. Siksi julkiseen säilöön
     ei kopioida koko vientiä (5,9 Mt), vaan vain se, mitä haku tarvitsee:
     - Rakentajan poiminta `lahtoaineistot/sanastot/rakymp_termit.yaml` sisältää
       käsitteen URIn, suositellun termin ja suomenkieliset synonyymit, ei määritelmiä eikä
       huomautuksia.
     - Lähde, vientipäivä ja käyttöehto kirjataan `LAHDE.md`:hen.
     - Koko vienti pysyy säilön ulkopuolella. Poiminta tehdään työkalulla uudelleen, kun
       sanasto päivittyy.
3. **Oma hakusanasto** (käsin ylläpidettävä, `knowledge/rules/sanasto_v1.yaml`, uusi osa
   `hakusanat`). Kaavoituksen omat sanat, joita yleisontologiassa ei ole. Esim. "TP" →
   työpaikka-alue, "keskuspuisto" → virkistysalue.
4. **Käyttäjän omat ratkaisut.**
   - Kun käyttäjä valitsee otsikolle "LOMA-ASUNTOALUE" koodin `vapaaAjanAsumisenAlue`, otsikon
     sanoista tulee hakusanaehdotus.
   - `kma learn` tekee jo sanastoehdotuksia. Niitä laajennetaan hakusanoihin, ja hyväksytyt
     lisätään hakusanastoon.
5. **Liitteen 4 otsikot ja kirjaintunnukset** (ehdotusten lähde, ADR-0024). Esim. rivin 25
   otsikko "Vapaa-ajan asumisen alue" ja tunnus RA. Hakusana "RA" löytää koodin.

Rajaus:
- Haku toimii QGISissa ilman verkkoa.
- YSO haetaan vain tietopohjan rakennusvaiheessa. Lisäosa ei kutsu Fintoa, joten
  taustapalvelua tai verkkoriippuvuutta ei tule.

### Ratkaisu

1. **Hakusanojen aineisto tietopohjaan** (uusi `knowledge/rules/hakusanat.yaml`, rakentajan
   tekemä):
   - Uusi työkalu `tools/fetch_yso_terms.py` hakee Fintosta YSO-käsitteet, jotka liittyvät
     koodien nimiin.
   - Hakuperuste on koodin nimen sanat ja vartalot, esim. "vapaa-ajan asumisen alue" →
     *vapaa-ajan asuminen* ja *vapaa-ajan asunnot*.
   - Työkalu kirjoittaa ehdotuksen tiedostoon `lahtoaineistot/yso/koodit_yso.yaml`. Siinä on
     koodi, YSO-käsitteet ja niiden nimet sellaisinaan.
   - **Käyttäjä tarkistaa kytkennän kerran** ja poistaa väärät, esim. *lomautus*, joka on väärä
     osuma sanalle "loma". Tarkistettu tiedosto on lähdeaineisto, jota ei muokata
     rakennuksessa.
   - Rakennetun ympäristön pääsanasto kytketään koodeihin samalla tavalla: ehdotus kansioon
     `lahtoaineistot/sanastot/koodit_rakymp.yaml`, ja käyttäjä tarkistaa sen.
   - Rakentaja yhdistää neljä lähdettä:
     - YSO-nimet;
     - pääsanaston termit;
     - oman hakusanaston;
     - liitteen 4 otsikot ja kirjaintunnukset.

     Tulos on `hakusanat.yaml`, muotoa `koodi → [hakusana, lähde]`.
2. **Haku ytimeen** (`core/search.py`, testattava): `search_codes(kb, plan_level, query, heading)`
   palauttaa järjestetyn listan, jossa jokaisella osumalla on koodi, pisteet ja syy.
   - Syy on yksi näistä:
     - "nimi";
     - "nimen sana" (sanan alku, väliviiva jakaa sanan, joten "loma" osuu sanaan
       "loma-asunto");
     - "taivutusmuoto" (`same_stem`);
     - "synonyymi: loma-asunnot (YSO)" tai "synonyymi: loma-asunto (Rakennetun ympäristön
       pääsanasto)";
     - "kuvaus";
     - "liite 4: RA";
     - "ruotsiksi".
   - Kaavataso rajaa koodit kuten nyt (`choosable_codes`). Määrityshierarkian ulkopuoliset
     koodit eivät tule mukaan.
3. **Ehdotukset ennen kirjoittamista.** Kortti näyttää heti enintään 5 ehdotusta ryhmän otsikon
   perusteella. Esim. otsikolle LOMA-ASUNTOALUE ensimmäisenä "Vapaa-ajan asumisen alue —
   synonyymi: loma-asunnot (YSO)".
4. **Käyttöliittymä:** yhdistelmäruutu vaihtuu hakukenttään ja tuloslistaan.
   - Jokaisesta tuloksesta näkyy nimi, osuman syy pienellä ja kuvauksen alku. Koko kuvaus on
     vihjeenä.
   - Rivin valinta näyttää koodin tiedot kuten nyt.
   - Samaa hakua käytetään Muokkaa-välilehden koodivalinnoissa.

### Hyväksymiskriteerit

- Haut "loma", "loma-asunto" ja "kesämökki" löytävät koodin `vapaaAjanAsumisenAlue`
  ensimmäisten kolmen tuloksen joukosta.
- Haku "RA" löytää saman koodin liitteen 4 kautta.
- Testiaineiston kymmenen K5-otsikkoa (`tests/data/kaava_asetukset.yaml`): oikea koodi on
  ehdotusten viiden ensimmäisen joukossa ainakin seitsemällä. Tavoite tarkistetaan
  aineistosta, ja se on mittari, ei laatuportti.
- Haku toimii ilman verkkoa, ja ydin ei tuo QGISia (`test_architecture`).

---

## H2 Kaksi tallennuspainiketta

**Tila: toteutettu 13.12.2026 (versio 0.7.2).** Ytimessä `workflow.card_choices`,
`choice_decision`, `rerun_after_decision(RunSettings)`, `saved_status` ja `next_open_question`
(testit `tests/unit/test_workflow_h2.py`); telakka ja kaavan näkymä vain kokoavat widgetit.
Päätöslokin muoto ("koodi:…") ei muuttunut. Haku on ennallaan (H1).

### Nykytila (ennen toteutusta)

- *Tallenna ratkaisu* tallentaa kortin valitun vaihtoehdon (radiopainike) päätöslokiin.
- *Tallenna koodi ratkaisuksi* tallentaa hakulistasta valitun oman koodin (K5, "koodi:…").
- Kumpikin vaikuttaa vasta, kun käyttäjä painaa *Aja uudelleen ratkaisuin*. Siksi painikkeita
  on käytännössä kolme.

### Ratkaisu

- Oma koodi on kortissa yksi vaihtoehto: viimeinen radiopainike **"Valitsen kaavamääräyslajin
  itse"**. Sen valinta avaa haun (H1). Muuten haku on piilossa.
- Painikkeita on yksi: **Tallenna ratkaisu**. Se tallentaa valitun vaihtoehdon tai koodin.
- **Päätös 12.12.2026:** uudelleenajo riippuu kielimallista.
  - Sääntöpohjaisessa muunnoksessa ja kaavan näkymässä *Tallenna ratkaisu* ajaa muunnoksen heti
    uudelleen.
  - Jos muunnoksessa on käytössä maksullinen kielimallirajapinta, muunnosta ei ajeta
    automaattisesti. Tilarivillä lukee "Ratkaisu tallennettu. Paina Aja uudelleen ratkaisuin,
    kun olet valmis (kielimalli on maksullinen)", ja painike *Aja uudelleen ratkaisuin* on
    korostettu.
  - Sääntö on ytimessä (`workflow.rerun_after_decision(settings)`) ja testataan molemmilla
    asetuksilla.
- Tallennuksen jälkeen näkyy selkokielinen tila, esim. "Ratkaisu tallennettu: LOMA-ASUNTOALUE
  → Vapaa-ajan asumisen alue. Muunnos ajettu, avoimia kysymyksiä 3." Seuraava avoin kysymys
  valitaan automaattisesti.
- Logiikka on `core/workflow.py`:ssä (testit): mikä vaihtoehto on valittu ja mikä päätös
  syntyy.

---

## H3 Puuttuva kirjaintunnus Ehdotus-välilehdellä

**Tila: toteutettu 13.12.2026 (versio 0.7.4).** Ytimessä `core/plan.py`: `needs_letter_code`,
`missing_letter_code_count`, `missing_letter_codes_text`, `suggest_letter_code`
(järjestys a → b → c → d; b on valinnainen parametri `imported` H4:ää varten),
`letter_code_view`, `save_letter_code`, `record_edited_letter_code`,
`fill_empty_letter_codes` ja `letter_code_status` (testit `tests/unit/test_plan_letter_codes.py`).
Tallennus noudattaa H2:n sääntöä `workflow.rerun_after_decision(RunSettings)`.

- **Puuttuva = Ryhdin vaatima.** Ryhti vaatii kirjaintunnuksen vain ryhmältä, jossa on
  pääkäyttötarkoitus (R-11, `req-planregulationgroup-letteridentifier-not-null`). Muiden ryhmien
  rivi näkyy, mutta sitä ei korosteta eikä lasketa puuttuviin. Testikaavassa ilman
  asetustiedoston tunnuksia puuttuvia on 4.
- **Muokkaa-välilehden tunnus tallentui ennen eri paikkaan**: käyttäjän versioon
  (`UserVersion.group_letter_code`), vain yhdelle ryhmälle. Nyt kaavan näkymässä muutettu tunnus
  menee myös `letter_codes`-kenttään, ja `letter_codes` ratkaisee muunnoksen (myös käyttäjän
  version) tunnuksen. Tekstimuunnos ennallaan.
- Projektin muoto ei muuttunut (7): vanhat kaavaprojektit latautuvat tunnuksineen.
- **Täydennys 13.12.2026 (versio 0.7.5, käyttäjän pyyntö):** sekoittuneen alueen (vähintään
  kaksi kaavamääräystä, joilla on pääkäyttötarkoitus) ehdotus on pääkäyttötarkoitusten liitteen
  4 tunnukset järjestyksessä kauttaviivalla yhdistettyinä: A/V, C/V, P/TP. Jos jollekin
  pääkäyttötarkoitukselle ei ole liitteen 4 riviä, ehdotus tehdään päämääräyksestä kuten ennen.

### Nykytila (ennen toteutusta)

- Kaavan näkymässä kirjaintunnukset annetaan vaiheen *3 Muunnos* taulukossa.
- Ehdotus-välilehdellä ei kerrota, että tunnus puuttuu tai missä se annetaan.
- Muokkaa-välilehdellä on oma kirjaintunnuskenttä. Kaavaprojektissa se ei välttämättä tallennu
  samaan paikkaan (`PlanSource.letter_codes`), joten tämä tarkistetaan toteutuksessa.

### Ratkaisu

- **Yksi tallennuspaikka.** Kaavaprojektissa jokainen kirjaintunnuksen muutos tallentuu
  `letter_codes`-kenttään:
  - *3 Muunnos* -taulukossa;
  - Ehdotus-välilehdellä;
  - Muokkaa-välilehdellä.

  Tekstimuunnoksessa käyttäytyminen säilyy ennallaan.
- **Ehdotus-välilehdelle rivi "Kirjaintunnus".** Rivillä on kenttä ja painike *Tallenna*.
  - Kun tunnus puuttuu, rivi on korostettu: "Kirjaintunnus puuttuu (Ryhti vaatii sen). Anna se
    tähän."
  - Ehdotus on valmiina kentässä.
- **Ehdotus kirjaintunnukseksi** (ydin, järjestyksessä):
  1. aiemmin tässä projektissa samalle otsikolle annettu tunnus;
  2. tuodut asetukset (H4);
  3. hyväksytyt muunnokset;
  4. liitteen 4 rivi, jolla on sama kaavamääräyslaji ja kaavataso (esim.
     `vapaaAjanAsumisenAlue` → RA).

  Ehdotus näkyy perusteluineen ("liite 4, rivi 25"), eikä sitä tallenneta ilman käyttäjän
  hyväksyntää. Taulukossa *3 Muunnos* on painike **Käytä ehdotuksia**, joka täyttää tyhjät
  kentät ehdotuksilla.
- Vaiheen *3 Muunnos* yhteenvedossa on linkki "Anna puuttuvat kirjaintunnukset (5)", joka vie
  taulukkoon.

---

## H4 Kirjaintunnukset ja muut valinnat tiedostosta

**Tila: toteutettu 13.12.2026 (versio 0.7.6).** Ytimessä `core/plan.py`:
- `settings_to_yaml`: kirjoittaa `kma kaava` -muodon. Kirjaintunnukset tallentuvat
  alkuperäisillä otsikoilla (`PlanSettings.headings`, avatussa projektissa ryhmien otsikot).
  Ratkaisut kirjoittaa `decisions.decision_item`: otsikko ja tunnus, K16 ryhmän tunnisteella.
- `settings_from_yaml`: lukee myös osittaisen tiedoston. `load_settings` vaatii tasot edelleen.
- `import_summary` ja `merge_settings` → `ImportNotice`, sekä `import_status`.
- `write_settings` ja `existing_settings_file`: tiedostoa ei korvata ilman lupaa.

Testit: `tests/unit/test_plan_settings_file.py` ja savutestin osa H4. Tuodut kirjaintunnukset
ovat H3:n lähde b (`PlanSettings.imported_letter_codes`, peruste "tuodut asetukset
(<tiedosto>)"). Ristiriidassa käyttäjän tunnus jää, ja Ehdotus-välilehti kertoo tiedoston
tunnuksen.

Rajaukset:
- Viennin koordinaattijärjestelmää (`srid`) ja tuloskansiota (`ulos`) ei viedä, koska
  `kma kaava` käyttää lähdetasojen järjestelmää. Muuten QGISista viety tiedosto antaisi
  komentorivillä väärän koordinaattijärjestelmän tiedon, koska geometriat ovat lähdetason
  järjestelmässä.
- K16-valinnat sopivat vain samaan aineistoon.
- Projektin muoto ei muuttunut.

Työkalurivillä ovat nyt vain *Tuo asetukset…* ja *Vie asetukset…*. Projektin tallennus ja
avaus siirtyvät sinne H6:ssa.

### Nykytila (ennen toteutusta)

- `tests/data/kaava_asetukset.yaml` on `kma kaava` -komennon asetustiedosto. Siinä ovat
  tasot, kentät, kaavan tiedot, ratkaisut (`ratkaisut`) ja kirjaintunnukset
  (`kirjaintunnukset`).
- QGIS-näkymä ei osaa lukea eikä kirjoittaa sitä. Sama tieto tallentuu `.kma.json`-projektiin,
  mutta sitä ei voi käyttää toisessa kaavassa.

### Ratkaisu

- Kaavan näkymään kaksi toimintoa: **Tuo asetukset…** ja **Vie asetukset…**, esim. vaiheiden
  yläpuolelle yhteiseen työkaluriviin, ks. H6.
  - **Vie asetukset** kirjoittaa nykyiset valinnat samaan YAML-muotoon kuin `kma kaava`
    lukee: tasot ja kentät, kaavan tiedot, ratkaisut ja kirjaintunnukset.
    - Tasojen polut ovat suhteessa tiedostoon, kuten nyt.
    - Tiedostoa ei korvata kysymättä.
  - **Tuo asetukset** lukee tiedoston ja näyttää yhteenvedon ennen käyttöä, esim. "7
    kirjaintunnusta, 10 ratkaisua, kaavan tiedot".
    - Käyttäjä valitsee rasteilla, mitkä otetaan käyttöön.
    - Tuonti ei korvaa käyttäjän jo tekemiä valintoja kysymättä.
    - Tunnukset, joiden otsikkoa kaavassa ei ole, luetellaan tiedoksi.
  - Kirjaintunnukset ja ratkaisut voi tuoda myös pelkkinä, ilman tasoja. Näin toisen kaavan
    tunnuksia voi käyttää uudelleen.
- Logiikka on ytimessä (`core/plan.py`: `settings_to_yaml`, `settings_from_yaml`, `merge_settings`)
  ja testataan edestakaisin: QGISissa viety tiedosto toimii `kma kaava` -komennossa ja
  päinvastoin.
- Vastaus kysymykseen "pystyykö kirjaintunnukset tallentamaan `kaava_asetukset.yaml`:iin
  helposti": ennen tätä muutosta **ei QGISista**, vain käsin tekstieditorilla. **Nyt (0.7.6)
  kyllä**: *Vie asetukset…* kirjoittaa kaavan kirjaintunnukset (ja muut valinnat)
  alkuperäisillä otsikoilla samaan muotoon kuin `kaava_asetukset.yaml`. *Tuo asetukset…*
  lukee myös tiedoston, jossa on pelkät kirjaintunnukset.

---

## H5 Elinkaaren tilan ja oikeusvaikutteisuuden nimet

**Tila: toteutettu 12.12.2026 (versio 0.7.1, tietopohja TP-2026.12-2).**
- Koodistot haettiin koodistopalvelun rajapinnasta (`…/codeschemes/<koodisto>/?embedCodes=true&expand=code&pretty`, sama muoto kuin nykyisissä tiedostoissa); käyttäjän tehtävää vientiin ei tarvittu.
- `plan_form` hakee nimet ja kuvaukset koodistoindeksistä (`schema_code_choices`); `koodien_nimet` on vain varalla. Vihjeessä näkyy koodisto ja sen versio.
- Skeema ja koodistot vastaavat toisiaan, joten uutta ristiriitaa ei kirjattu. Ainoa ero: oikeusvaik_YK-koodi 14 (aurinkovoimala) on koodistossa luonnos (DRAFT) eikä skeemassa, eli kumpikaan ei vielä hyväksy sitä.
- Sivuvaikutus: liitteen 4 neljä avointa havaintoa (yleiskaavan rivit 358–361, oikeusvaik_YK 11 ja 12, "koodisto ei tietopohjassa") ratkesivat.

### Nykytila (ennen toteutusta)

- Sallitut arvot tulevat Ryhti-skeemasta, ja niissä on pelkät koodit.
- Nimiä on vain käyttäjän vahvistamille koodeille (`rules_v1.yaml`: `kaava.koodien_nimet`):
  03 Valmistelu ja 1 Oikeusvaikutteinen.
- Koodistoja ei ole tietopohjassa, koska koodistot.suomi.fi esti tekoälyn haun (403).

### Ratkaisu

1. Koodistot **kaavaelinkaari** ja **oikeusvaik_YK** tuodaan JSON-vientinä kansioon
   `lahtoaineistot/koodistot/`, samaan muotoon kuin nykyiset neljä koodistoa.
   - Tekoäly yrittää ensin hakea ne koodistopalvelun rajapinnasta.
   - Jos haku estetään, ne vie käyttäjä selaimella: koodistot.suomi.fi → koodisto → Lataa →
     JSON. Tästä tulee uusi käyttäjän tehtävä.
2. Rakentaja lisää koodistot koodistoindeksiin. `plan_form` hakee nimet indeksistä, ja
   `koodien_nimet` jää vain varalle.
3. Valinnoissa näkyy koodi ja nimi (esim. "04 Ehdotus"), ja vihjeenä koodin kuvaus. Ryhti-skeeman
   arvot pysyvät sallittujen arvojen lähteenä. Jos skeema ja koodisto eroavat, se on Ryhdin ja
   koodiston ristiriita, joka näytetään käyttäjälle (ADR-0024).

---

## H6 Keskeneräisen työn säilyminen

**Tila: toteutettu 13.12.2026 (versio 0.7.7).** Ytimessä `core/recovery.py`:
- `ChangeTracker`: tila puhdas tai muuttunut, tallennettu polku ja viimeisin muutos.
  Lomakkeiden täyttö ja avaus eivät ole muutoksia (`quiet`).
- `write_recovery` ja `read_recovery`: palautustiedosto `<kaava>.palautus.json`. Kääre
  sisältää kirjoitusajan (tarkka aikaleima tiedostossa), tallennetun projektin polun ja projektin
  muuttumattomassa `.kma.json`-muodossa. Kirjoitus on atominen (`write_atomic`:
  väliaikainen tiedosto ja `os.replace`).
- `is_newer`, `latest_recovery` ja `remove_recovery`.
- `project_summary`, `resume_question` ja `save_question` (yksikkömuodot).
- `sidecar_path`, `qgis_entries` (vain polku) ja `offered_sidecar`.
- `plan.unconverted_project`: tila ennen muunnosta samassa muodossa. Tämän vuoksi palautus ei
  ole H4:n asetustiedosto: YAML ei säilyttäisi käyttäjän versioita eikä kielimallin vastauksia,
  eikä aikaleima olisi dataa.

Projektin muoto ei muuttunut. Testit: `tests/unit/test_recovery.py` ja savutestin osa H6.
Kaavan näkymässä (`plugin/plan_page.py`):
- Työkalurivillä on kaksi otsikoitua riviä, koska telakka on kapea: **Projekti** (*Tallenna*,
  nuolesta *Tallenna nimellä…*, ja *Avaa projekti…*) ja **Asetukset** (*Vie asetukset…* ja
  *Tuo asetukset…*). Tallennus on vasemmalla ja avaus oikealla. Selitysrivi ja vihjeet
  kertovat eron: projekti on koko työ saman kaavan jatkamiseen, asetukset uudelleen käytettävä
  ”resepti” ilman tulosta (versio 0.7.8, käyttäjän palaute 13.12.2026; komentoriviä ei mainita
  käyttöliittymässä).
- `changed()` on yksi muutosilmoitus. Comboissa käytetään `activated`-signaalia ja
  tekstikentissä `textEdited`-signaalia, jotka tulevat vain käyttäjän toimista.
- QGIS-kytkennät: `writeProject`, `readProject`, `aboutToBeCleared` (palautus kirjoitetaan,
  kun tasot ovat vielä olemassa), `cleared` ja tapahtumasuodatin `CloseGuard`. Ne irrotetaan
  `dock.shutdown`issa.

Poikkeamat suunnitelmasta:
- Sulkiessa lisäosan kysymys tulee **ennen** QGISin kysymystä, koska tapahtumasuodatin
  käsittelee sulkemisen ennen QGISia.
- QGIS-projektia vaihdettaessa QGIS kysyy ensin. Jos vastaus tallentaa projektin, lisäosa ei
  ilmoita mitään.

Tekstimuunnos (1 Syöte) on ennallaan. Sille riittää nyt *Vie*. Palautus tarvitaan, jos
pitkiä tekstimuunnoksia tehdään kokeilussa (ks. T-33).

### Nykytila (ennen toteutusta)

- *Tallenna projekti…* ja *Avaa projekti…* ovat vain vaiheessa *1 Tasot*.
- Automaattista tallennusta ei ole. Telakan *Resetoi lomake* kysyy ennen tyhjennystä, mutta
  QGISin sulkeminen ei kysy mitään.

### Ratkaisu (neljä kerrosta)

**Päätös 12.12.2026:** lisäosalla on oma tallennuskysymys (kerros 4). QGIS-projektin
tallennus ei yksin riitä, koska käyttäjä ei välttämättä tallenna QGIS-projektia lainkaan.

1. **Automaattinen palautustiedosto.**
   - Jokainen muutos tallentaa projektin hiljaa profiilin kansioon
     (`…\profiles\default\kaavamaaraysavustaja\palautus\<kaava>.kma.json`). Muutoksia ovat
     tasovalinnat, K16-valinnat, ratkaisut, kirjaintunnukset ja kaavan tiedot.
   - Tallennus tehdään pienellä viiveellä, jottei jokainen näppäily kirjoita levylle.
   - Kun telakka avataan ja palautustiedosto on tallennettua projektia uudempi, käyttäjältä
     kysytään: "Edellinen kaava jäi kesken (12.12. klo 14.05, 12 ratkaisua). Jatketaanko?"
     Vaihtoehdot ovat *Jatka*, *Aloita alusta* ja *Näytä tiedosto*.
   - Palautustiedosto säilyy myös QGISin kaatuessa.
2. **Tallentamaton työ näkyy ja kytkeytyy QGIS-projektiin.**
   - Telakan otsikkoon ja tilariville tulee merkintä "• tallentamattomia muutoksia".
   - Muutos merkitsee QGIS-projektin muuttuneeksi (`QgsProject.setDirty`). Silloin QGIS kysyy
     suljettaessa tavalliseen tapaan, tallennetaanko projekti.
   - Kun QGIS-projekti tallennetaan (`QgsProject.writeProject`), muunnosprojekti tallennetaan
     sen viereen (`<qgis-projekti>.kma.json`). Polku tallentuu QGIS-projektin omaksi
     tiedoksi, mutta ei avaimia eikä muuta salaista (CLAUDE.md sääntö 7).
   - Kun QGIS-projekti avataan uudelleen, kaavan näkymä tarjoaa sen viereen tallennetun
     muunnosprojektin.
3. **Tallennus näkyvämmäksi.**
   - *Tallenna projekti* ja *Avaa projekti* siirtyvät kaavan näkymän yhteiseen työkaluriviin
     kaikkien vaiheiden yläpuolelle, yhdessä H4:n tuonnin ja viennin kanssa.
   - Tallennettu tiedosto muistetaan: toinen tallennus ei kysy nimeä (*Tallenna* ja
     *Tallenna nimellä…*).

4. **Lisäosan oma tallennuskysymys.**
   - Kun QGIS suljetaan ja muunnosprojektissa on tallentamattomia muutoksia, lisäosa kysyy:
     "Kaavan muunnoksessa on tallentamattomia muutoksia (12 ratkaisua, 5 kirjaintunnusta).
     Tallennetaanko?" Vaihtoehdot ovat *Tallenna…*, *Älä tallenna* ja *Peruuta*.
     - *Peruuta* jättää QGISin auki.
     - Toteutus on tapahtumasuodatin QGISin pääikkunan sulkemiselle.
   - Sama kysymys tulee, kun käyttäjä avaa toisen muunnosprojektin, valitsee *Resetoi lomake*
     tai avaa tai aloittaa toisen QGIS-projektin.
     - QGIS-projektin vaihtoa ei voi perua, joten silloin muutokset tallennetaan
       palautustiedostoon ja käyttäjälle kerrotaan siitä.
   - Jos QGIS kysyy myös omaa kysymystään, ne tulevat peräkkäin. Kerroksen 2 vuoksi QGISin
     kysymykseen vastaaminen *Tallenna* tallentaa myös muunnosprojektin, jolloin lisäosan
     kysymystä ei enää tule.

Logiikka ytimessä:
- tallentamattomien muutosten seuranta;
- palautustiedoston nimi ja vertailu ("onko palautus uudempi");
- projektin yhteenveto kysymykseen.

QGIS-savutestiin lisätään palautuksen ja `writeProject`-kytkennän tarkistus.

---

## Testaus ja dokumentointi

- Jokaisen kohdan logiikka testataan ensin ytimessä, CI:ssä ilman QGISia.
- QGIS-savutesti (`tests/qgis/qgis_plan_smoke.py`) laajennetaan:
  - haku "loma" (H1);
  - yhden painikkeen ratkaisu (H2);
  - kirjaintunnuksen ehdotus Ehdotus-välilehdellä (H3);
  - asetusten vienti ja tuonti edestakaisin (H4);
  - elinkaaren nimet (H5);
  - palautustiedosto ja QGIS-projektin tallennus (H6).
- Tietopohjan rakennus ja `--check`, kun lähteitä tai sääntöjä muutetaan (H1 ja H5).
- Kokeiluohje T-28 päivitetään, ja uusi kokeilu kirjataan omana tehtävänään.
- Käyttäjän tehtäviin tulevat:
  - YSO-kytkennän tarkistus (H1);
  - koodistojen vienti, jos tekoälyn haku estetään (H5);
  - sanastot.suomi.fi-tarkistus (H1, valinnainen).

## Päätökset (12.12.2026, paikkatietoasiantuntija)

1. **H1:** synonyymilähteiksi otetaan YSO ja Rakennetun ympäristön pääsanasto, molemmat
   käyttäjän tarkistamin kytkennöin. Lisäksi oma hakusanasto ja liite 4.
2. **H2:** *Tallenna ratkaisu* ajaa muunnoksen heti uudelleen. Poikkeus: jos käytössä on
   maksullinen kielimallirajapinta, muunnosta ei ajeta automaattisesti.
3. **H6:** lisäosalle oma tallennuskysymys. Lisäksi palautustiedosto ja kytkentä
   QGIS-projektiin.

4. **Pääsanaston käyttö (T-29):** Yhteentoimivuusalustan sisältöjä saa ladata omaan käyttöön
   ilman käyttöoikeuksien hakemista, joten sanastoa käytetään. Säilöön tallennetaan vain
   hakuun tarvittavat termit lähdeviitteineen (H1).
