# ADR-0028 Teemoittainen lähtöaineisto, kansalliset kaavoitusteemat ja teemaprojektien yhdistäminen

- Tila: hyväksytty 15.12.2026 (käyttäjän päätökset P-1–P-5 ja K-1–K-20, tehtävät T-49, T-50 ja
  T-53); osa T1 (ydin ja komentorivi) toteutettu 15.12.2026, osa T2 (telakka) 16.12.2026 ja
  osa T3 (teemaprojektit ja yhdistäminen) 16.12.2026, ks. *Toteutus T1*–*Toteutus T3*.
- Lähde: [suunnitelma_teemoittainen_lahtoaineisto.md](../suunnitelma_teemoittainen_lahtoaineisto.md)
- Täydentää: ADR-0025 (kohta K-7: kaavoitusteemat eivät olleet ensimmäisessä versiossa).
  Muuttaa: ADR-0025:n telakan vaiheen *1 Tasot* (tasoluettelo → teemataulukko) ja ryhmien
  avainten muodostuksen.
- Muutettu: ADR-0029 (17.12.2026) siirtää teemaprojektin ja yhdistämisen telakan näkymästä
  *Kaava aineistosta* omiin paneeleihinsa (kohdat 6 ja 7) ja poistaa *Kokoa uudelleen*
  -toiminnon yhdistetystä kaavasta (K-18).

## Tausta

Tampereen vaiheyleiskaavan luonnosaineisto (elinkaaren tila 03 Valmistelu) koostuu usean
teemakartan tasoista. Jokaisella teemalla on oma kaavarajaustasonsa, jonka kentässä
*yleismaaraykset* ovat teeman yleismääräykset, ja lisäksi aluevaraus-, täydentävien aluekohteiden,
viiva- tai pistetasoja. Pääteeman (esim. Yhdyskuntarakenne) aluevaraustasolla ovat kaikki
aluevaraukset, ja muiden teemojen aluevaraukset ovat niiden kopioita. Osa täydentävistä
aluekohteista, viivoista ja pisteistä on kahdella teemalla. Kaavasuunnittelijat voivat muuntaa
kukin oman teemansa, ja paikkatietoasiantuntija yhdistää ne yhdeksi kaavaksi.

ADR-0025:n näkymä olettaa yhden kartan ja yhden tekijän. Jos kaikki tasot lisätään siihen,
kopiot viedään erillisinä kohteina, aluevaraukset leikkaavat toisiaan, ja Ryhti hylkää kaavan.

## Päätös

1. **Teemat.** Käyttäjä luo teemat ja valitsee niiden tasot (K-1). Tason rooli (kohdetyyppi)
   tunnistetaan tason nimestä: *aluevaraukset*, *taydentava*, *viiva*, *piste* ja rajaukselle
   *rajaus* (P-3). Hakusanat ovat dataa (`rules_v1.yaml`, `kaava.tasoroolit`).
2. **Kopiot ovat yksi kaavakohde.** Saman kohdetyypin kohteet, joiden kärkipisteet ovat pareittain
   enintään 1 cm:n päässä toisistaan (`geometria.yaml`), yhdistetään (P-1, K-5). Geometria ja
   avain tulevat kanonisesta lähteestä (pääteema ja sitten tason nimen aakkosjärjestys). Jos
   kopioiden määräykset eroavat (vastoin P-2:ta), kohteeseen kytketään kummankin ryhmä, ja siitä
   kerrotaan (K-4); kaksi pääkäyttötarkoitusta on virhe R-37 (Ryhti
   `req-planobject-multiple-principalintendeduse-not-allowed`).
3. **Yksi kaava.** Aluerajaus, nimi ja numero tulevat pääteemasta, joka päätellään ja jonka
   käyttäjä voi vaihtaa (K-2, K-6). Muun teeman aluevaraus ilman paria pääteemassa viedään, ja
   siitä kerrotaan (K-3). Kopioiden, pääteeman ja rajausten havainnot ovat aineiston huomioita,
   eivät sääntötuloksia (ADR-0024).
4. **Yleismääräykset teemoittain.** Kunkin teeman rajaustason tekstistä tulee yksi
   yleismääräysryhmä, otsikkona *Yleismääräykset: <teema>* (K-7).
5. **Kansalliset kaavoitusteemat.** Kaavoitusteemakoodisto lisätään tietopohjaan. Kukin
   aineiston teema kytketään nollaan tai useampaan kansalliseen teemaan (K-1, K-9). Ryhmän
   kaavamääräykset ja -suositukset saavat niiden teemojen koodien yhdisteen, joiden tasoilla
   ryhmän kohteet tai kopiot ovat (`planThemes`, K-8). Teemat lasketaan viennissä, eikä niitä
   tallenneta ehdotukseen.
6. **Teemataulukko.** Telakan vaiheen *1 Tasot* tasoluettelo korvataan teemataulukolla;
   yhden kartan aineisto on yksi teema (K-10). Asetustiedoston versio 2 (`teemat`), versio 1
   luetaan yhtenä teemana (K-11). Muunnosprojektin muotoversio 10.
7. **Teemaprojektit ja yhdistäminen.** Kaavasuunnittelija tekee teemaprojektin (`*.kma.json`)
   omista tasoistaan ilman yhteisiä asetuksia (K-15 b). Muun teeman aluevaraustaso on mukana
   tavallisesti (K-17 a). Teemaprojektin voi tarkistaa säännöillä ja Sykellä teemaotteena
   (K-19). Paikkatietoasiantuntija yhdistää teemaprojektit (K-14) tallennetuista kohteista
   ilman lähdetasoja (K-18), antaa kaavan tiedot ja ratkaisee kortilla jokaisen ryhmän, joka on
   muunnettu projekteissa eri tavoin (K-16 b). *Päivitä yhdistelmä* lukee muuttuneet projektit
   uudelleen ja säilyttää aiemmat ratkaisut.
8. **Avaimet sisällöstä.** Ryhmän avain muodostetaan viennissä sisällöstä (kohdetyyppi, otsikko,
   teksti, kirjaintunnus), ja yhdistäminen laskee kaavan, kohteiden ja ryhmien avaimet uudelleen
   yhdistetyn kaavan nimiavaruudessa (K-20).
9. **Testiaineisto.** Kehityskoneella ja säilössä synteettinen monen teeman aineisto; todellista
   aineistoa testataan toisella koneella lisäosan zip-paketilla, eikä se tule säilöön (K-12).

## Seuraukset

- Uudet moduulit `core/themes.py` ja `core/merge.py` sekä komento `kma kaava yhdista`; ydin pysyy
  ilman QGISia, eikä uusia riippuvuuksia tule.
- Aiemmin viedyt kaavat saavat uudet ryhmäavaimet, joten Arhon uudelleentuonti tekee niistä uudet
  ryhmät. Luonnosvaiheessa tämä on hyväksyttävää, ja siitä kerrotaan.
- Syken suhtautuminen `planThemes`-koodeihin selvitetään osassa T1 ja kirjataan tietopohjaan.
  Arhon `planThemes`-tuonti tarkistetaan deserialisoijasta ja tehtävässä T-27.
- Osat: T1 ydin ja komentorivi (0.11.0), T2 telakka (0.11.1), T3 teemaprojektit ja
  yhdistäminen (0.12.0). Kokeilut T-51, T-52 ja T-54.

## Toteutus T1 (0.11.0, 15.12.2026)

- **Tietopohja TP-2026.12-13.** Kaavoitusteemakoodisto (`knowledge/codelists/kaavoitusteema/`,
  26 koodia, muokattu 24.6.2024), tasojen roolien hakusanat (`rules_v1.yaml`
  `kaava.tasoroolit`; sananvartalot, esim. *aluevarau*, *rajau*, jotta monikko löytyy) sekä
  säännöt R-37 ja R-38.
- **Malli, muotoversio 10.** `ThemeSource` (nimi, kansalliset teemat, rajaus, tasot),
  `LayerSource.role`, `PlanSource.themes`, `main_theme` ja `main_theme_used`, `general_themes`,
  `PlanFeature.theme` ja `copies` (`FeatureCopy`). `merged_from` on varattu osalle T3. Vanha
  projekti ja asetustiedoston versio 1 ovat yksi nimetön teema (`themes_of`); yksi nimetön teema
  ilman kansallisia teemoja kirjoitetaan ja luetaan kuten ennen.
- **`core/themes.py`.** Roolin tunnistus nimestä (ä, ö ja å ohitetaan) ja geometrian kanssa,
  kopioiden haku (ehdokasavain: kohdetyyppi, osien ja kärkipisteiden määrä ja rajauslaatikon
  kulma; vertailu ensin sellaisenaan ja sitten normalisoituna: aloituspiste, kiertosuunta,
  viivan suunta ja osien järjestys), kanoninen järjestys, pääteeman päättely ja ryhmien
  kansallisten teemojen yhdiste. Klusterissa on enintään yksi kohde kustakin tasosta, jotta
  saman tason kaksi kohdetta eivät yhdisty toisen tason kopion kautta.
- **Kaava (`core/plan.py`).** Asetustiedosto versio 2 (`teemat`, `kentat`, `paateema`) kirjoitetaan
  aina. Yleismääräysryhmä teemoittain, avain `yleismaarays/<teema>`; yhden teeman aineistolla
  avain ja otsikko pysyvät ennallaan. Aineiston huomiot (K-3, K-4, K-6, sama yleismääräysteksti
  kahdella teemalla) tallennetaan projektiin (`aineiston_huomiot`) ja raporttiin. Ryhmien ja
  niiden kaavamääräysten avaimet muodostetaan sisällöstä (K-20).
- **Vienti.** `planThemes` kaavamääräyksille ja -suosituksille, kopio yhtenä kohteena; raportin
  kohta *Teemat ja kopiot*.
- **Telakka.** Ei muutettu: se näyttää teemat yhtenä tasoluettelona (`flat_source`) osaan T2 asti.
- **Syke (testiympäristö, 15.12.2026).** Synteettinen kolmen teeman kaava
  (`tests/data/teemat/teemat_asetukset.yaml`, kaavalaji vaiheyleiskaava, EPSG:3878):
  38 kaavakohdetta 45 lähdekohteesta, HTTP 200, ei löydöksiä. Rikottu aineisto
  (`tests/data/teemat/rikottu/`): 3 mm:n siirto yhdistyy, 2 cm:n siirrosta tulee päällekkäisyys
  (R-33) ja rajauksen ylitys (R-34), kuten kuuluu.
- **`planThemes`-koodit.** Syke tarkistaa ne: tuntematon koodi (77) ja muun koodiston koodi
  (kaavaelinkaari 03) hylätään (HTTP 422, `quality/req-codelist-property-codevalue-not-allowed`,
  "Tulee kuulua koodistoon …/kaavoitusteema"). Ryhdin ja koodiston ristiriitaa ei ole; sääntö
  R-38 tarkistaa saman paikallisesti.
- **Havainto.** Syken yhdyskäytävä palauttaa HTTP 403 (ei 422), jos tekstissä on kaksi
  sulkulauseketta, esim. kaavan kuvaus *Nimi (a) (b)*. Oletuskuvaus on siksi *Nimi, numero*, kun
  nimessä on sulkeet, ja 403-viesti mainitsee tämän syyn.
- **Arho.** Deserialisoija (GispoCoding/arho-qgis-plugin, commit cd05b8c) tuo `planThemes`-tiedon
  kaavamääräyksille ja -suosituksille, joten Arho-huomiota ei tarvita.

## Toteutus T2 (0.11.1, 16.12.2026)

- **Ydin (`core/plan.py`, testattavissa ilman QGISia).** QGIS-tasot tulevat ytimeen
  `LayerInfo`-olioina (`linking.layers.layer_info`). Teeman teko ja muokkaus (`make_theme`:
  nimi, rooli tason nimestä tai valittuna, geometria, yksi rajaus, taso vain yhdellä teemalla;
  tasot roolien järjestyksessä), solun taso (`set_cell_layer`), yhteiset kentät ja tason
  poikkeukset, kansalliset teemat koodistosta (`national_theme_choices`, ei kovakoodattu),
  taulukon rivit (`theme_rows`: kohdemäärät, kopiot, yleismääräykset, ★), kokoaminen
  (`gather`), kopioiden yhteenveto, Aineiston huomiot kohteineen ja kopioineen
  (`data_note_rows`), yleismääräysrivit teemoittain sekä vaiheiden 4 ja 6 tekstit.
  `flat_source` poistettiin: telakka käsittelee teemoja, ja `source_of_themes` palauttaa yhden
  nimettömän teeman vanhaan muotoon (K-10).
- **Tuo asetukset… versiolla 2.** Teemat yhdistetään nimen mukaan: samanniminen teema pitää
  käyttäjän tasot ja saa tiedoston kansalliset teemat, jos sillä ei ole niitä (muuten
  ristiriita), uusi teema lisätään löytyvine tasoineen ja pääteema otetaan, jos sitä ei ole
  valittu.
- **Rajausten vertailu QGISissa** (`linking/geometry.boundary_differences`): muiden teemojen
  rajausten symmetrinen erotus pääteeman rajaukseen, toleranssia leveämmät osat. Tulos korvaa
  kärkipistevertailun huomion (*ero N m²*) ja näkyy vaiheessa 5 Geometria huomiona K-6.
- **Telakka.** Vaihe *1 Tasot* on teemataulukko (`plugin/theme_dialogs.py`: *+ Uusi teema…* ja
  *Tasot…*, *Kentät…*, *Kansalliset*); sarakkeet kapenevat telakan leveyteen, ja koko teksti on
  vihjeessä. Aluerajauksen lomake, *+ Lisää taso* ja *Lisää kaikki* poistuivat. Vaiheessa 2
  sarake Teemat, kopioiden rivi, yleismääräysrivi teemaa kohden ja Aineiston huomiot; ryhmän ja
  huomion valinta valitsee kohteet ja kopiot kartalla kaikilla tasoilla. Pääteeman vaihto
  muunnetussa kaavassa kysyy ensin. *Yhdistä teemaprojektit…* tulee osassa T3.
- **Hyväksyntä.** Savutesti `tests/qgis/qgis_themes_smoke.py`: synteettisestä aineistosta
  telakassa 38 kaavakohdetta, kolme yleismääräysryhmää ja `planThemes`; telakan Ryhti-JSON on
  merkki merkiltä sama kuin `kma kaava` -komennon (ytimen `build`). Vanhat savutestit (kaava,
  geometria) toimivat yhden teeman aineistolla.
- **Syke (testiympäristö, 16.12.2026).** Telakasta tarkistettu synteettinen kolmen teeman kaava:
  ei virheitä, Syke hyväksyi (kehitysavain luettiin käyttäjän ympäristöstä vain ajon
  prosessille).

## Toteutus T3 (0.12.0, 16.12.2026)

- **Malli, muotoversio 11.** `PlanSource.theme_project` (teemaprojekti, asetus `teemaprojekti`),
  `theme_boundaries` (jokaisen teeman rajaus ja yleismääräykset sellaisenaan), `merged_from`
  (tiedosto, SHA-256, teemat, tallennusaika, avustajan, tietopohjan ja muodon versio),
  `merge_questions` ja `merge_inputs` (teemaprojekteista kopioidut ratkaisut ja versiot);
  `FeatureCopy.geometry` (tyhjä, kun sama kuin kohteen), `name`, `description` ja
  `source_unit_id`. Vanhat projektit avautuvat; muodon 10 kopioille käytetään kohteen geometriaa.
- **`core/merge.py` (ilman QGISia).** Teemaprojektin tallennetut kohteet ja kopiot palautetaan
  lähdekohteiksi oman ryhmänsä otsikolla, tekstillä ja kirjaintunnuksella (K-18), järjestetään
  kuten yksi projekti lukisi ne (teemat, tasot, fid) ja muunnetaan `plan.build`illa. Siksi
  yhdistetty kaava saa samat kohteet, kopiot, ryhmät, avaimet ja Ryhti-JSONin kuin sama kaava
  yhdessä projektissa, eikä projektien järjestys vaikuta (K-20, 4.7). Ennen yhdistämistä
  tarkistetaan muoto- ja tietopohjaversiot, teemat, kaavan tiedot, linjaukset ja
  koordinaattijärjestelmät (erot näytetään, K-15 b). Kortti *Kaksi muunnosta samasta
  kaavamääräyksestä* (`KY`) kysytään jokaisesta ryhmästä (myös aluevarauksista, K-16 b), jonka
  rakenne (`versions.proposal_hash`) tai K16-yhdistäminen eroaa; kortti *Sama teema kahdessa
  teemaprojektissa* (`KT`). Oletus on pääteeman projekti ja sitten viimeksi tallennettu. Valinta
  kirjataan päätöslokiin; vain valitun projektin ratkaisut ja käyttäjän versio siirtyvät.
  Ratkaisut ja versiot tunnistavat ryhmän otsikolla ja kirjaintunnuksella, joten ryhmien
  uudelleennumerointi ei riko niitä; K16-ratkaisut siirretään sisältöavaimella.
  *Päivitä yhdistelmä* (`update_merge`) lukee projektit uudelleen ja säilyttää yhdistäjän omat
  ratkaisut, versiot, kirjaintunnukset, kaavan tiedot ja hyväksytyt geometriakorjaukset; valinta
  säilyy, kun sen vaihtoehdot (muunnokset) ovat ennallaan, muuten kortti kysytään uudelleen.
  `rebuild`/`stored_data` muuntaa yhdistetyn kaavan tallennetuista kohteista ilman tasoja.
- **Teemaote (K-19).** Teemaprojektin viennin tiedostonimen loppu on `_teemaote`, ja raportti ja
  vaihe *6 Vienti* kertovat, ettei sitä toimiteta.
- **Raportti.** Kohta *Teemaprojektit ja yhdistäminen*: tiedostot tarkistussummineen,
  yhdistämisen ratkaisut ja huomiot.
- **Komentorivi.** `kma kaava yhdista <a.kma.json> <b.kma.json> … --ulos <kansio> [--asetukset
  kaava.yaml] [--syke]`; asetukset antavat kaavan tiedot ja korttien valinnat (`ratkaisut`,
  tyyppi `KY` tai `KT`, valinta tiedostonimellä). Komentorivi ei muunna koordinaatteja: eri
  järjestelmissä tallennetut projektit yhdistetään QGISissa.
- **Telakka.** Vaiheessa *1 Tasot* rasti *Teemaprojekti*, painike *Yhdistä teemaprojektit…*
  (`plugin/merge_dialog.py`: tiedosto, teemat, ryhmiä, kohteita, tallennettu ja tarkistusten
  tulos) ja yhdistetyssä kaavassa *Päivitä yhdistelmä*, muuttuneiden projektien rivi ja
  teemataulukon sarake *Projekti*. Vaiheessa *3 Muunnos* erojen kortit (*Tallenna valinta*
  yhdistää heti uudelleen), vaiheessa *4 Kaava* teemaprojektit ja vaiheessa *6 Vienti* teemaote.
  Ilman tasoja yhdistetty kaava muunnetaan tallennetuista kohteista, ja vienti toiseen
  koordinaattijärjestelmään muuntaa tallennetut geometriat QGISissa
  (`linking.layers.transform_geojson`).
- **Hyväksyntä.** Yksikkötestit `tests/unit/test_merge.py` (synteettiset teemaprojektit
  `tests/data/teemat/projektit/`). Savutesti `tests/qgis/qgis_merge_smoke.py`: kaksi
  teemaprojektia telakassa, teemaotteen vienti, yhdistäminen, kortin valinta, päivitys,
  tallennus ja avaus ilman tasoja; yhdistetyn kaavan Ryhti-JSON on merkki merkiltä sama kuin
  kolmen teeman kaava yhdessä projektissa. Vanhat savutestit (teemat, kaava, geometria) toimivat.
- **Syke (testiympäristö, 16.12.2026).** Kaksi synteettistä teemaprojektia yhdistettynä:
  `kma kaava yhdista … --syke` HTTP 200, ei havaintoja; telakasta (savutesti `KMA_SYKE=1`)
  ei virheitä, Syke hyväksyi. Kehitysavain luettiin käyttäjän ympäristöstä vain ajon prosessille.
