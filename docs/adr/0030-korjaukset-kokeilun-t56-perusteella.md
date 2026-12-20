# ADR-0030 Korjaukset kokeilun T-56 perusteella: kaavasuunnittelijan kieli, palaute ja havainnot

- Tila: hyväksytty 20.12.2026 (käyttäjän päätökset K-1–K-10, tehtävä T-57); osat S1 (0.13.3),
  S2 (0.13.4), S3 (0.14.0), S4 (0.14.2–0.14.3), S5 (0.14.4) ja S6 (0.15.0) toteutettu 20.12.2026;
  kokeilu T-56 jatkuu (korjaukset 0.15.1–0.15.4).
- Lähde: [suunnitelma_korjaukset_t56.md](../suunnitelma_korjaukset_t56.md) (hyväksytty
  20.12.2026); palaute kokeilusta T-56 (0.13.2).
- Muuttaa: ADR-0029:n kohtia 3 (*Tarkista* ja *Teemaote* teemaprojekti-paneelissa), 4 (kokoamisen
  tarkistus ja vienti), 5 (palaute teemaprojekteille) ja 7 (tiedostot).

## Tausta

Kokeilussa T-56 roolien paneelit toimivat, mutta kaavasuunnittelijan näkökulmasta näkymissä oli
sisäisiä lyhenteitä, epäselviä tekstejä (valmiuslista, *teemaote*), turha *Tarkista*-painike
(paikallinen skeematarkistus vaatii paketin, jota QGISissa ei ole), huomaamattomia ilmoituksia,
kirjaintunnus usealla välilehdellä, piilossa oleva muistiinpano kokoajalle ja työkalun
havainnot nimellä *palaute*. Tallennus-, avaus-, luovutus- ja asetustoiminnot olivat osin
päällekkäisiä.

## Päätös

1. **Ei sisäisiä tunnuksia näkyvissä teksteissä.** Kysymystyypit ja suunnitelmien kohdat
   korvataan nimillä; sääntöjen tunnukset (R-nn) vain vihjeessä ja raportissa (K-1 a).
2. **Tasot teemojen ryhmiin** asetuksia tuotaessa; jo projektissa olevia tasoja ei siirretä
   (K-2 a).
3. **Ei *Tarkista*-painiketta.** Avustajan tarkistukset päivittyvät itsestään, geometria
   tarkistetaan muunnoksen jälkeen automaattisesti (K-3 a), ja ainoa tarkistuspainike on
   *Tarkista Sykellä*. Valmiuslistassa *Validointivirheitä ei ole (avustajan tarkistus)* ja
   *Ryhdin validointi (Syke)* (K-4 a).
4. **Teemaote on *Teeman Ryhti-JSON (tarkistukseen)***, tiedostonimen loppu `_teema` (K-5 a).
5. **Kirjaintunnus vain Muokkaa-välilehdellä**, valinta *kaikille saman otsikon ryhmille* tai
   *vain tälle ryhmälle* (K-6 a).
6. **Palaute on ihmisen, havainnot työkalun.** Kokoaja kirjoittaa palautteen
   kaavasuunnittelijalle; kaavasuunnittelijan muistiinpano näkyy kokoajan luettelossa. Tiedosto
   `<teemaprojekti>.kokoajalta.json` sisältää palautteen ja havainnot; vanha `.palaute.json`
   luetaan (K-7 a).
7. **Päivämäärä `vvvvkkpp_` nimiehdotusten alkuun** viennissä ja *Tallenna nimellä…*
   -toiminnossa, ei tavallisessa tallennuksessa eikä uudelleenluovutuksessa (K-8 a).
8. **Kokoajan vienti rasteilla**: Ryhti-JSON, Arho-kirjasto, kaavakohdepohjat ja raportti
   (oletuksena päällä, K-9 a); muunnosprojektia ei viedä.
9. **Uusi, Avaa… ja Tallenna.** Asetusten tallennus ja avaus ovat niiden alatoimintoja, avauksessa
   on esikatselu, ja luovutus tehdään tallennusikkunan rastilla *Valmis kokoajalle* ja
   muistiinpanolla (K-10 a).
10. **Ilmoitukset QGISin viestipalkkiin**, myös onnistumiset.

## Seuraukset

- Osat S1 (tekstit ja ilmoitukset, 0.13.3), S2 (tasoryhmät ja päivämäärä), S3 (tarkistus ja
  kirjaintunnus), S4 (palaute ja havainnot, palautetiedoston muoto 2), S5 (kokoajan vienti) ja
  S6 (Tallenna ja Avaa).
- Ryhti-JSONin sisältö ei muutu; tiedostonimet muuttuvat (`_teema`, päivämäärä).
- CLAUDE.md:n sanasto: *palaute*, *havainnot* ja teemaotteen uusi nimi.
- Kokeilu T-56 jatkuu korjausten jälkeen.

## Toteutus S1 (0.13.3, 20.12.2026)

- Tunnukset pois näkyvistä teksteistä: `workflow.plain_text` poistaa kysymystyyppien (K1…),
  sääntöjen (R-nn, otsikko näytetään), suunnitelmien päätösten (K-n) ja ADR:ien tunnukset;
  linjaus näytetään edelleen nimellä ja tunnuksella. Sääntöjen ja geometrian rivit kertovat
  tunnuksen vain vihjeessä. Aineiston huomioista, *Tuo asetukset…* -ikkunasta ja paneelien
  ohjeista tunnukset on poistettu. Tämä korvaa aiemman päätöksen P1-01 (tunnus sulkuihin nimen
  jälkeen).
- Valmiuslistan tekstit: *Muunnos on tehty nykyisistä tasoista*, *Validointivirheitä ei ole
  (avustajan tarkistus)*, *Ryhdin validointi (Syke)*.
- Kansalliset kaavoitusteemat: sarakkeen solu on näkyvä painike (*Valitse…* / määrä ja ✎),
  teeman valikossa on *Kansalliset kaavoitusteemat…*, ja valmiusrivin kohta avaa valinnan.
- *Teeman Ryhti-JSON (tarkistukseen)*, tiedostonimen loppu `_teema` (ennen `_teemaote`).
  Ryhti-JSONin sisältö ei muuttunut (17 savutestien tiedostoa tavu tavulta samat kuin 0.13.2:ssa).
- `PanelSession.done`: onnistumiset QGISin viestipalkkiin (tallennus, luovutus, vienti painikkeella
  *Avaa kansio*, Syke, palautteen kirjoitus, yhdistäminen, asetusten vienti); viennin ja
  tarkistuksen tulosruudun alussa on yhteenvetorivi. Virheellinen tarkistus on varoitus.
- *Lue palaute uudelleen* poistettu: palaute luetaan myös, kun paneeli tulee näkyviin.

## Toteutus S2 (0.13.4, 20.12.2026)

- Tasot teemojen tasoryhmiin: `linking/layers.find_or_add_layer(…, group=teeman nimi)` lisää
  puuttuvan tason teeman nimiseen ryhmään, joka tehdään tarvittaessa tasopuun alkuun. Jo
  QGIS-projektissa olevaa tasoa ei siirretä (K-2 a). Nimetön teema (yhden kartan aineisto)
  lisätään juureen kuten ennen. Teemojen savutesti tarkistaa ryhmät.
- Päivämäärä tiedostonimien alkuun: `workflow.dated_stem` (`20261220_<nimi>`, vanha päivämäärä
  vaihdetaan) ja `plan.suggested_export_stem`. Käytössä kaavan ja teeman viennin nimiehdotuksessa,
  *Tallenna nimellä…* -ikkunan alkunimessä, asetusten viennissä, kaavakohdepohjakirjaston
  tallennuksessa ja tekstimuunnoksen viennissä. Ei teemaprojektin tavallisessa tallennuksessa
  eikä luovutuksessa (K-8 a). Komentorivin `--tiedostonimi`-oletus ei muuttunut.
- Ryhti-JSONin sisältö ei muuttunut (17 savutestien tiedostoa tavu tavulta samat kuin 0.13.3:ssa).

## Toteutus S3 (0.14.0, 20.12.2026)

- *Tarkista* poistui paneeleista Teemaprojekti ja Kaavan kokoaminen. Vaiheen *4 Tarkistus*
  tulosruutu näyttää avustajan tarkistuksen ja geometrian tilan aina ajan tasalla
  (`plan.local_checks_html`, `PlanPage.show_check_summary`); Syken tai viennin tulos jää näkyviin,
  kunnes kaava muuttuu. Geometria tarkistettiin jo muunnoksen ja yhdistämisen jälkeen; *Tarkista
  geometriat* jää uudelleentarkistukseen (K-3 a). Puuttuvan `jsonschema`-paketin ilmoitus
  poistui (`validation_html`); komentorivillä ja kehityksessä skeematarkistus säilyy.
- Kirjaintunnus muokataan vain Muokkaa-välilehdellä (K-6 a): valinta *kaikille ryhmille, joilla
  on sama otsikko* (kaavan `letter_codes`, `plan.record_group_letter_code`) tai *vain tälle
  ryhmälle* (`UserVersion.letter_code_own`, muunnosprojektin muotoversio 14; muunnos ei korvaa
  ryhmän omaa tunnusta otsikon tunnuksella, `plan.own_letter_code`). Ehdotus-välilehdellä tunnus
  ja ehdotus näkyvät vain luettavina ja *Muokkaa →* vie Muokkaa-välilehdelle ehdotuksen kanssa.
  Vaiheen *3 Muunnos* taulukko on vain luettava; rivi avaa ryhmän Muokkaa-välilehdelle. Painikkeet
  *Käytä ehdotuksia* ja *Tallenna kirjaintunnukset ja aja uudelleen* poistuivat.
- Korjattu: kokoaminen varoitti jokaisesta edellisen muotoversion teemaprojektista
  "kopioiden geometria tulee kohteesta"; varoitus koskee vain muotoa alle 11.
- Ryhti-JSONin sisältö ei muuttunut (17 savutestien tiedostoa tavu tavulta samat kuin
  0.13.4:ssa), ja Syke hyväksyi teeman Ryhti-JSONin ja kootun kaavan 20.12.2026.
- 0.14.1 (20.12.2026, käyttäjän pyyntö): kertatäyttö palautettiin vaiheen *3 Muunnos*
  taulukkoon painikkeena *Käytä kaikkia ehdotuksia…*. Se näyttää tunnuksettomien otsikoiden
  ehdotukset perusteineen ja tallentaa ne hyväksyttäessä kaikille saman otsikon ryhmille
  (`plan.suggestions_to_save`, `plan.suggestions_question`); taulukko pysyy vain luettavana.

## Toteutus S4 (0.14.2, 20.12.2026)

Versio 0.14.1 käytettiin kirjaintunnusten kertatäyttöön, joten S4 on 0.14.2 ja S5 0.14.3.

- Termit erotettiin: *palaute* on kokoajan kirjoittama teksti kaavasuunnittelijalle,
  *muistiinpano* kaavasuunnittelijan teksti kokoajalle ja *havainnot* työkalun tuotos.
- Tiedosto `<teemaprojekti>.kokoajalta.json` (K-7 a), muoto 2: `Feedback.message` (kokoajan
  palaute) ja `items` (havainnot). Vanha `.palaute.json` (muoto 1) luetaan, jos uutta ei ole;
  sitä ei kirjoiteta eikä poisteta.
- Kaavan kokoaminen, *1 Teemaprojektit*: sarake *Muistiinpano* (alku, *ei muistiinpanoa* tai *ei
  luovutettu*), koko muistiinpano luettelon alla valitulle riville ja kenttä *Palaute
  kaavasuunnittelijalle*. Kentän teksti ei tallennu koottuun kaavaan (muunnosprojektin muoto ei
  muutu); avattaessa kenttä täytetään teemaprojektien vieressä olevista tiedostoista
  (`panels.sent_messages`), eli siinä on viimeksi lähetetty teksti.
- *4 Tarkistus*: *Palaute teemaprojekteille…* → *Lähetä havainnot ja palaute…*. Ennen kirjoitusta
  ikkuna näyttää projekteittain havaintojen määrän, palautteen ja korvattavan tiedoston
  (`panels.feedback_question`), myös ensimmäisellä kerralla.
- Teemaprojekti: avattaessa viestipalkki kertoo luovutusta uudemmasta palautteesta painikkeella
  *Näytä* (`panels.feedback_notice`, `PanelSession.inform`); vaiheen *5 Luovutus* alussa
  *Palaute kokoajalta* ja sen alla *Havainnot kokoajan työkalusta*; valmiuslistan kohta
  *palaute* (`panels.feedback_readiness`): ⚠ nykyisen luovutuksen havaintojen virheistä, –
  aiemman luovutuksen havainnoista.
- Raportin luku *Havainnot ja palaute teemaprojekteille* (palaute mukana).
- Ryhti-JSONin sisältö ei muuttunut (17 savutestien tiedostoa tavu tavulta samat kuin 0.14.1:ssä),
  ja Syke hyväksyi teeman Ryhti-JSONin ja kootun kaavan 20.12.2026.

### 0.14.3: palauteluonnos kootun kaavan mukana (käyttäjän päätös 20.12.2026)

- Kehittämisperiaate (käyttäjän sanoin): "Toistaiseksi ei ole ongelma, jos muotoversio nousee
  vaan oleellisempaa on välttää turhia uusia käyttäjille näkyviä tiedostoja." Kirjattu
  CLAUDE.md:n arkkitehtuurisäännöksi 12.
- Kentän *Palaute kaavasuunnittelijalle* luonnos tallentuu kootun kaavan mukana
  (`merged_from[].message`, muunnosprojektin muotoversio 15; `panels.store_messages`,
  `AssemblyPage.current_state`), myös palautustiedostoon. Luonnoksen muutos on kootun kaavan
  muutos (● tallentamaton). Kenttä on käytössä yhdistetyille teemaprojekteille. Ennen muotoa 15
  tallennettu koottu kaava näyttää viimeksi lähetetyn tekstin (`panels.saved_messages`).
- S5 on siksi 0.14.4.

## Toteutus S5 (0.14.4, 20.12.2026)

- Kaavan kokoamisen vaihe *5 Vienti* valitsee rasteilla (suunnitelman luku 3.11):
  - **Ryhti-JSON** aina (rasti lukittu).
  - **Raportti (Markdown ja HTML)**, oletuksena valittu (K-9 a).
  - **Arho-kirjasto** (`.arho.yaml`), samalla viejällä kuin tekstimuunnoksen vienti
    (`arho_yaml.library`); ryhmät, joissa on sääntövirheitä, jätetään pois, ja viennin tulos
    kertoo niiden määrän.
  - **Kaavakohdepohjat** (`_pohjat.yaml`, `templates.library_from_project` ja `save_library`).
- Muunnosprojektia ei enää viedä kummastakaan paneelista: kokoaminen ja teemaprojekti
  tallennetaan painikkeella *Tallenna*. Teemaprojektin vienti kirjoittaa teeman Ryhti-JSONin ja
  raportin. `plan.export_plan(..., formats=)`: oletus `PLAN_EXPORT_DEFAULT` (Ryhti-JSON ja
  Markdown); `"projekti"` ei ole enää vientimuoto. Komento `kma kaava` kirjoittaa projektin
  edelleen, koska sillä ei ole muuta tallennusta.
- Kootun kaavan raportissa on uusi luku *Teemaprojektit*: tiedosto, teemat, tallennusaika,
  lisäosan, tietopohjan ja muodon versio. Kun Sykellä validoidaan viennin yhteydessä, raportissa
  on luku *Ryhdin validointi (Syke)*. Syke ajetaan siksi ennen tiedostojen kirjoittamista.
- HTML-raportti tehdään samasta Markdownista (`report.markdown_html`).
- Arho-kirjaston ja Ryhti-JSONin ryhmät tarkistetaan testissä
  (`test_assembly_export_formats`): kirjaston ryhmät (otsikko ja kirjaintunnus) ovat
  Ryhti-JSONin kaavamääräysryhmiä, ja pois jätetyistä kerrotaan.
- Savutestin odotus muuttui: teemaprojektin vienti kirjoittaa kaksi tiedostoa (ennen kolme,
  myös `.kma.json`).
- Syke hyväksyi teeman Ryhti-JSONin ja kootun kaavan 20.12.2026. Kootun testikaavan
  kaavakohdepohjien synteettisestä kaavasta jää ennestään tunnettu kaavatason havainto
  `…area-reservation-cover` (ADR-0026: pohja *Selvitysalue* ilman pääkäyttötarkoitusta).

## Toteutus S6 (0.15.0, 20.12.2026)

- **Uusi, Avaa… ja Tallenna.** Paneelien *Teemaprojekti* ja *Kaavan kokoaminen* työkalurivillä
  on yksi rivi: *Uusi*, *Avaa…* ja *Tallenna* (nuolesta *Tallenna nimellä…*). Rivit *Projekti*
  ja *Asetukset* sekä painikkeet *Avaa projekti…*, *Vie asetukset…* ja *Tuo asetukset…*
  poistuivat.
- **Tallennus- ja avausikkuna** (`plugin/file_dialog.py`, Qt:n oma tiedostoikkuna): valinta
  *Tallennettava* / *Avattava*: *Projekti* tai *Vain asetukset*. Asetustiedosto (`.yaml`)
  avautuu aina asetuksina. *Avaa… → Vain asetukset* lukee myös tallennetun projektin
  asetukset (`plan.settings_from_file`: projektin asetukset luetaan kuten tiedostoon viedyt,
  joten osat ja yhteenveto ovat samat). Kohteen pääte: `panels.save_target`.
- **Esikatselu** avausikkunan sivussa ja kokoajan *Lisää teemaprojekteja…* -ikkunassa
  (`panels.preview_lines`): laji (teemaprojekti, koottu kaava, tekstimuunnos, palautustiedosto,
  asetukset), tallennusaika, teemat, muunnoksen tila, luovutus, muistiinpano kokoajalle,
  valmiuden yhteenveto, kokoajan palaute ja havaintojen määrä, versiot. Lukuvirhe kerrotaan
  esikatselussa.
- **Luovutus tallennusikkunassa (K-10 a).** Teemaprojektin tallennusikkunassa on rasti
  *Valmis kokoajalle* ja kenttä *Muistiinpano kokoajalle* (edellinen muistiinpano valmiina).
  Vaiheen 5 kenttä *Muistiinpano kokoajalle* ja painike *Luovuta kokoajalle…* poistuivat; vaihe
  näyttää luovutuksen tilan muistiinpanoineen, ja painike **Tallenna ja luovuta…** avaa
  tallennusikkunan rasti valmiina viimeksi käytetyssä luovutuskansiossa. Luovutuksen logiikka
  on ennallaan (`make_handover`, `changed_after`).
- **Telakan tekstimuunnos** (*1 Syöte*): samat *Uusi*, *Avaa…* (esikatselu) ja *Tallenna*;
  *Avaa aiempi muunnos* ja *Uusi muunnos* poistuivat. Viennin rasti *Muunnosprojekti* säilyy.
- Muotoversiot ennallaan; uusia käyttäjille näkyviä tiedostoja ei tule (CLAUDE.md sääntö 12).
- Savutestien odotukset muuttuivat (painikkeiden nimet, työkalurivi yhdeksi riviksi, luovutus
  tallennusikkunan kautta, asetusten tallennuksen viesti *Asetukset tallennettu*). Uudet
  tarkistukset: vain asetukset tallennuksessa ja projektista avattaessa, tallennusikkunan rasti
  ja muistiinpano, esikatselu ja telakan *Tallenna* ja *Avaa…*. Ryhti-JSONit ovat samat kuin
  0.14.4:ssä, ja Syke hyväksyi teeman Ryhti-JSONin ja kootun kaavan 20.12.2026.

## Korjaus 0.15.1 (20.12.2026): kaavan nimi teemoista

Kokeilussa T-56 (B, todellinen aineisto) käsin tehtyjen teemojen muunnos pysähtyi virheeseen
*Kaavan nimi puuttuu: anna aluerajauksen nimikenttä tai kaava.nimi.* Rajaustasolla ei ollut
kenttää, jonka nimessä on *nimi*, joten nimikenttää ei arvattu, ja teemaprojektin nimikenttä on
piilossa (K-8). Kaavasuunnittelija ei voinut korjata virhettä mistään.

- Kun kaavan tiedoissa ei ole nimeä eikä rajaustason nimikenttä anna sitä, nimenä on teemojen
  nimet pilkuin eroteltuina (`plan.default_plan_name`), yhden kartan aineistossa *Nimetön kaava*.
  Muunnos ei enää pysähdy nimen puuttumiseen.
- Kaavan tietojen lomakkeella (kokoamisen vaihe *3 Kaava*) tyhjä nimikenttä näyttää tämän nimen
  harmaana ja vihjeen, kunnes käyttäjä kirjoittaa nimen. Teemaprojektissa nimi pysyy piilossa
  (K-8); tarkistuksen kaavatietojen ohje kertoo, mistä nimi tulee.
- Yhdistäminen ei ota teemaprojektin teemoista tullutta nimeä kootun kaavan nimeksi eikä vertaa
  sitä projektien välillä (`merge.given_name`): kootun kaavan nimi tulee kokoajan lomakkeelta,
  pääteeman rajauksen nimikentästä tai kootun kaavan teemoista.
- Savutesti `qgis_panels_smoke`: uusi tarkistus, jossa teemaprojekti A muunnetaan ilman
  rajaustason nimikenttää ja lomakkeen nimeä (nimi *Kaupunkirakenne, Viherverkko*). Muut odotukset
  ennallaan.

## Korjaus 0.15.2 (20.12.2026): tietokantatasot (PostGIS)

Kokeilussa T-56 (B) Tampereen aineiston tasot olivat PostGIS-tietokannassa. Teemataulukon solut
näyttivät *puuttuu* (vihje: tasoa ei löydy projektista), solun valikosta valittu taso ei näkynyt
solussa, eikä rajaussolun *Kentät…* tarjonnut rajaustason kenttiä. *+ Uusi teema…* ja *Kokoa
kaavamääräykset* toimivat.

- **Syy:** tason tunniste oli tiedostopolku ja GeoPackage-taulu (`linking.layers.layer_identity`).
  PostGIS-tasolla QGIS ei anna polkua eikä taulua, joten polkuna oli koko yhteysmerkkijono ja
  tason avain (`plan.layer_key`) tehtiin siitä tiedostonimen tapaan. Avain ei vastannut tason
  nimeä, jolla kohdemäärät ja kentät haettiin, ja saman skeeman tauluilla se oli sama.
- **Tunniste:** tietokantatason lähde on `postgres:` + palvelu tai palvelin, portti, tietokanta,
  `table="skeema"."taulu" (geometriasarake)` ja mahdollinen suodatin (`plan.database_path`), ja
  taso on *skeema.taulu* (`plan.database_table`). Käyttäjätunnus, salasana, authcfg ja tarjoajan
  omat valinnat (key, srid, type …) eivät kuulu tunnisteeseen. Sama taulu on näin sama lähde
  toisellakin työasemalla, eikä tunnisteeseen tule tunnuksia (CLAUDE.md sääntö 7).
- **Vanhat tiedostot:** 0.15.0–0.15.1 tallensi yhteysmerkkijonon sellaisenaan, mahdollisesti
  käyttäjätunnuksen ja salasanan kanssa. Kun lähde luetaan (`model.without_credentials`,
  `BoundarySource` ja `LayerSource`), tunnukset poistetaan, joten niitä ei kirjoiteta uudelleen.
  Avattaessa lähde tunnistetaan samaksi tauluksi ja saa nykyisen tunnisteen
  (`linking.layers.adopt_identity`). Käyttäjän tehtävä T-58: tarkista jo tallennetut tiedostot.
- **Asetustiedosto:** tietokantalähdettä ei tehdä suhteelliseksi poluksi eikä ratkaista tiedoston
  kansiosta. Puuttuvaa tietokantatasoa ei lisätä kartalle (se vaatisi tunnukset): käyttäjä lisää
  sen QGISiin. Komentorivi kertoo, että tietokantataso luetaan vain QGISissa.
- Rajaustason kentät arvataan kuten ennenkin: Tampereen aineistossa nimi *yleiskaavan_nimi*,
  yleismääräysten otsikko *yleismaarays_otsikko* ja teksti *yleismaaraykset*. Tyhjä nimi korvataan
  teemojen nimillä (0.15.1).
- Testit: yksikkötestit (tunniste, teemataulukon solut ja kentät, asetustiedosto, vanhan lähteen
  tunnusten poisto) ja savutestin `qgis_themes_smoke` uudet tarkistukset QGISin URI-jäsennyksellä.
  Oikeaa PostGIS-tietokantaa ei ollut testeissä käytössä; muut savutestien odotukset ennallaan.

## Korjaus 0.15.3 (20.12.2026): Syken API-avaimen testi

Kokeilussa T-56 (B) toisella koneella Syke-tarkistus päättyi virheeseen *HTTP 401: API-avain
puuttuu, on väärä tai tilaus ei kata rajapintaa*, vaikka avain oli tallennettu kohdassa
*API-avaimet…*.

- **Selvitys 20.12.2026:** tunnistetietovarastoon tallennettu avain palautuu muuttumattomana, ja
  Syke hyväksyi sinne tallennetun kehitysavaimen (savutesti `qgis_smoke`, `KMA_SYKE=1`). Avaimen
  säilytys ja lähetys toimivat siis. Syken yhdyskäytävä vastaa HTTP 401 sekä puuttuvaan avaimeen
  (*missing subscription key*) että avaimeen, jota se ei hyväksy (*invalid subscription key*);
  tyhjä pyyntö hyväksytyllä avaimella saa vastauksen HTTP 400. Avaimen perään jäänyt sitova
  välilyönti riitti siihen, ettei avainta hyväksytty.
- **Korjaus:** avaimesta poistetaan välilyönnit ja näkymättömät merkit tallennettaessa ja
  lähetettäessä (`syke_public_api.clean_key`), ja tallennus varoittaa, jos avain ei näytä Syken
  tilausavaimelta (32 merkkiä 0–9, a–f). HTTP 401 -viesti kertoo Syken oman syyn (puuttuu tai ei
  hyväksytty), että avustaja käyttää testiympäristöä (tuotantoympäristön avain ei käy) ja mitä
  tehdä (`rejection_text`). *API-avaimet…*-ikkunassa on Syken rivillä **Testaa**, joka kysyy
  Sykeltä tyhjällä pyynnöllä, hyväksyykö se avaimen, ja kertoo, mistä avain luettiin
  (`check_key`). Kaavaa ei lähetetä.
- Testit: yksikkötesti (siivous, viestit, Testaa tekaistulla vastauksella) ja savutestin
  `qgis_smoke` uudet API-avaimet-tarkistukset. Muut savutestien odotukset ennallaan.

## Korjaus 0.15.4 (20.12.2026): Syken ympäristön valinta

Toisen koneen HTTP 401 (korjaus 0.15.3) johtui siitä, että avain oli tehty Syken
tuotantoympäristön kehittäjäportaalissa (`api-developer.ymparisto.fi`), kun lisäosa käytti aina
testiympäristöä (`api-test.ymparisto.fi`, portaali `api-test-developer.ymparisto.fi`).
Komentorivillä ympäristön sai valita (`--ymparisto`), lisäosassa ei.

- *API-avaimet…*-ikkunassa on kummallekin ympäristölle oma avainrivi (testi `syke`, tuotanto
  `syke_prod`, molemmat tunnistetietovarastossa) omalla **Testaa**-painikkeellaan, linkit
  kehittäjäportaaleihin ja valinta **Syken validoinnissa käytetään** (oletus testiympäristö).
  Valinta ei ole salaisuus: se tallentuu `QgsSettings`iin (`kaavamaaraysavustaja/syke/ymparisto`).
  Erillinen avain kummallekin ympäristölle, jotta vaihto ei vaadi avaimen kirjoittamista uudelleen.
- Kaikki lisäosan Syke-kutsut (kaavan tarkistus ja vienti paneeleissa, telakan Validoi Sykellä,
  kaavakohdepohjat) käyttävät valittua ympäristöä ja sen avainta (`auth.syke_key`). Tuloksen
  otsikko kertoo ympäristön. Painikkeiden ja rastien tekstit eivät enää sano *testiympäristö*.
- HTTP 401 -viesti kertoo käytetyn ympäristön, sen portaalin ja että toisen ympäristön avain ei käy.
- Kehityksessä tuotantoavain on ympäristömuuttujassa `RYHTI_PROD_API_KEY`; komentorivin
  `--ymparisto prod` lukee sen (ennen `RYHTI_API_KEY`).
- Ryhdin ja koodiston ristiriitojen toteamiset (ADR-0024) kirjataan yhä testiympäristöstä.
- Testit: yksikkötesti (tuotantoympäristön osoite ja viesti), savutestin `qgis_smoke`
  API-avaimet-tarkistukset (valinta, tuotantoavain, Testaa kummallekin; `KMA_SYKE=1`: Syken
  tuotantoympäristö vastaa tyhjään pyyntöön ja torjuu väärän avaimen). Telakan Syke-ryhmän otsikko
  pidettiin lyhyenä, ettei kapea telakka levene. Muut savutestien odotukset ennallaan.
