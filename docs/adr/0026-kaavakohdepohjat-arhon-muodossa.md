# ADR-0026 Kaavakohdepohjat Arhon muodossa

- Tila: hyväksytty 13.12.2026 (käyttäjän päätökset K-1–K-10 suunnitelman suositusten mukaan);
  toteutettu osat 5A (ydin ja komentorivi, versio 0.8.0) ja 5B (telakan välilehti, versio 0.8.6).
- Lähde: [suunnitelma_kaavakohdepohjat.md](../suunnitelma_kaavakohdepohjat.md); Arhon lähdekoodi
  `GispoCoding/arho-qgis-plugin` commit `c7371a6` (8.12.2026, luettu 13.12.2026); ADR-0011,
  ADR-0012, ADR-0017, ADR-0024 ja ADR-0025.

## Tausta

Arhossa voi koota kaavamääräysryhmiä **kaavakohdepohjiksi**: pohjalla on kohdetaso, maanalaisuus,
nimi, kuvaus ja yksi tai useampi kokonaisena upotettu ryhmä. Pohjat ovat YAML-kirjastossa
(`format_version: 2`, `library_type: plan_object`, juuressa `plan_objects`). Avustaja tekee jo
kaavamääräysryhmäkirjaston samassa muodossa (`exporters/arho_yaml.py`). Käyttäjä haluaa tehdä,
tallentaa ja ladata pohjia avustajassa.

## Päätös

1. **Arhon kirjasto on pohjien ainoa tallennusmuoto.** Avustaja lukee muodot 1 ja 2 kuten Arho,
   hylkää uudemman ja kirjoittaa aina muodon 2. Kirjaston omaa polkua (`file_path`, jonka Arho
   kirjoittaa) ei kirjoiteta. Versio kasvaa yhdellä, kun muuttunut kirjasto tallennetaan.
   Muunnosprojektin muoto ei muutu.
2. **Kenttiä ei katoa (K-4).** Ladatun pohjan, ryhmän ja kaavamääräyksen kentät, joita avustaja
   ei tunne, säilytetään. Muuttamaton pohja kirjoitetaan takaisin sellaisenaan.
3. **Pohjat muunnoksesta (K-7, K-8):** yksi pohja kutakin (kohdetyyppi, ryhmä) -paria kohden;
   nimi on kirjaintunnus ja otsikko. Kohdetyyppi tulee kaavan kohteista, käyttäjän versiosta tai
   ryhmästä (`group_type_of`). Yhdistelmäpohjat käyttäjä kokoaa itse.
4. **Kohdetyypit ja maanalaisuus ovat dataa.** Arhon kohdetasojen nimet (`Aluevaraus`,
   `Osa-alue`, `Viivat`, `Pisteet`) ovat `rules_v1.yaml`:n osassa `arho`. Koodisto
   RY_MaanalaisuudenLaji tuodaan tietopohjaan; oletus on `02` *Maanpäällinen* (K-6).
   **Korjaus:** kaavan viennin oletus ja synteettinen testikaava käyttivät koodia `01`, joka on
   koodistossa *Maanalainen*; ne vaihdetaan koodiin `02`.
5. **Tarkistus (ADR-0024).** Ryhmät tarkistetaan nykyisillä säännöillä. Pohjat tarkistetaan
   kaavan sääntöjen R-23, R-24, R-26, R-27 ja R-29 metatiedoilla pohjaa koskevin tarkistuksin
   (pohja on yksi kaavakohde, jolla voi olla useita ryhmiä). Syken validointiin pohjista kootaan
   synteettinen kaava, jossa on yksi kohde pohjaa kohden. Kahden pääkäyttötarkoituksen ryhmän
   sääntöä ei lisätä ennen Syken koetta (T-35). **Tulos 14.12.2026:** Syke hylkää kohteen, jolla on
   kaksi pääkäyttötarkoituksen ryhmää; sääntö R-31 lisättiin (osa 5C).
6. **Tuntematon koodi estää tallennuksen**, koska Arho ei lataa kirjastoa lainkaan, jos yksikin
   koodi puuttuu. Muut sääntövirheet noudattavat ryhmäkirjaston käytäntöä (K-5): pohja jätetään
   pois, ellei käyttäjä valitse toisin.
7. **Ladattuja ryhmiä ei muunneta eikä muokata pohjan sisällä** ensimmäisessä versiossa (K-2,
   K-3); ne tarkistetaan.
8. **Käyttöliittymä on oma välilehti *Kaavakohdepohjat* (K-1)** osassa 5B. Avustaja ei kirjoita
   Arhon asetuksiin (K-9); käyttöohje neuvoo lisäämään kirjaston Arhossa.

## Seuraukset

- Uudet moduulit `core/arho_library.py` (lukija) ja `core/templates.py` (mallit, pohjat
  muunnoksesta, tarkistus, kirjoitus); `exporters/arho_yaml.py` saa pohjakirjaston;
  `kma pohjat tee` ja `kma pohjat tarkista`.
- Tietopohja TP-2026.12-3 (koodisto RY_MaanalaisuudenLaji, `rules_v1.yaml` versio 7).
- Kaavan Ryhti-JSONin kohteet ovat nyt maanpäällisiä (`02`). Syke hyväksyi aiemmin myös `01`:n;
  muutos korjaa merkityksen, ei validointia.

## Toteutus 5A (13.12.2026, versio 0.8.0)

- `core/arho_library.py`: Arhon kirjastojen luku (muodot 1 ja 2, tyyppi, koodiarvot URI:ksi
  koodistoversioineen, tuntemattomat koodit ongelmiksi).
- `core/templates.py`: mallit `PlanObjectTemplate`, `TemplateGroup` ja `TemplateLibrary`;
  `load_library`, `load_groups`, `library_from_project`, `check_library`, `save_library` ja
  `synthetic_plan`. Ryhmien säännöt ajetaan tilassa *laadinta* (R-19 tarvitsee lähdeyksikön;
  pohjat eivät muuta tekstiä).
- `exporters/arho_yaml.py`: `template_group_dict`, `template_head`, `plan_object_library`.
- `exporters/ryhti_json.py`: synteettisen kaavan runko yhteiseksi (`plan_frame`).
- `kma pohjat tee` ja `kma pohjat tarkista [--syke]`.
- Tietopohja TP-2026.12-3: koodisto RY_MaanalaisuudenLaji (versio 2024-06-24), `rules_v1.yaml`
  versio 7 (osat `arho` ja `pohjien_saannot` R-30, maanalaisuuden korjaus).
- Testit `tests/unit/test_templates.py` ja omatekoinen testikirjasto
  `tests/data/kaavakohdepohjat.yaml` (Arhon kirjoitusjärjestys, tuntemattomia kenttiä).
  Testikaavasta syntyy 38 pohjaa, jotka läpäisevät tarkistukset; avustajan oma kirjasto
  säilyy edestakaisessa kierroksessa tavu tavulta samana.

## Toteutus 5B (13.12.2026, versio 0.8.6)

- `core/template_dock.py` (ei QGISia, ADR-0017): välilehden logiikka osan 5A päälle.
  Pohjaluettelo Arhon kohdetasoittain ja tilamerkit (⛔ estää tallennuksen, ✖ virhe, ⚠ varoitus,
  ⇄ ristiriita, Ⓐ Arho-huomio, ✔); *Lisää ryhmä…* -lähteet (tekstimuunnos, *Kaava aineistosta*,
  avoin kirjasto, luettu ryhmä- tai pohjakirjasto; sama ryhmä kerran sisällön mukaan); uusi
  pohja, kopio (ryhmät säilyttävät luetut kentät) ja poisto; ominaisuudet; kohdetyypin vaihdon
  ohje (`type_advice`: R-23, R-24, R-26 ja ryhmät, joissa on pääkäyttötarkoitus tai osa-alue;
  avustaja ei poista lisätietoja); pohjat muunnoksesta rasteilla (virheelliset valitsematta);
  tallennettavuus (`save_check`) ja tallennus, jonka jälkeen tallennetut pohjat ovat
  muuttumattomia; Syke synteettisenä kaavana ilman estettyjä pohjia.
- Keskeneräinen kirjasto (T-28 H6): palautustiedosto `kaavakohdepohjat.pohjapalautus.json`
  samaan profiilin kansioon kuin kaavan palautus, mutta eri päätteellä, joten kaavan palautus ei
  tarjoa sitä. Tiedostossa ovat kaikki pohjat (myös keskeneräiset ja estetyt), luettu kirjasto
  versioineen ja polku, joten palautettu kirjasto saa tallennettaessa oikean version.
  Sulkemiskysymys koskee kaavaa ja pohjia (`AvustajaDock.ask_save_on_close`), ja telakka tarjoaa
  molempia palautuksia avattaessa (`offer_recoveries`).
- `plugin/templates_page.py`: vain widgetit ja `QgsTask` Syke-tarkistukselle. Tallennus ei
  korvaa olemassa olevaa tiedostoa kysymättä (oma tiedosto lasketaan kysytyksi); pohja, josta
  jäi jotain pois, pysyy tallentamattomana työnä.
- Testit `tests/unit/test_template_dock.py` (CI) ja QGIS-savutesti
  `tests/qgis/qgis_templates_smoke.py` (paikallinen; läpi QGIS 3.44.7:llä 13.12.2026).
- Kokeilu: tehtävä T-37. Osaan 5C jäävät Syke-koe kahdesta pääkäyttötarkoituksesta (T-35) ja
  sen mukainen sääntö, Arhon latautumistestin (T-36) havainnot sekä riskiluettelon kysymys
  ryhmän muutoksesta kaikkiin pohjiin, joissa se on (ryhmiä ei vielä muokata pohjassa).

## Korjaukset (14.12.2026, versio 0.8.7)

- Pohjat muunnoksesta: ryhmät valitaan viennin tapaan (`templates.template_units`: ei
  kaksoiskappaleita eikä hylättyjä), mutta mukana ovat myös ryhmät, joilla ei vielä ole
  kaavamääräyksiä (kaavamääräyslaji on yhä kysymys). Ennen ne jäivät luettelosta pois
  huomaamatta, koska `exported_units` ohittaa tyhjät ryhmät. Valmiiksi valittuina ovat vain
  valmiit pohjat. Valitsematta ovat ryhmät, joissa on muunnoksen tai pohjan tarkistuksen
  sääntövirheitä, tyhjät ryhmät, estetyt pohjat ja kirjastossa jo olevat pohjat (sama sisältö,
  `content_key`, kuten R-30). Syy kerrotaan rivillä. Ilman keskeneräisiä (`kma pohjat tee`)
  huomautus kertoo, miksi pohjaa ei tehty.
- Tuntematon kohdetaso tai maanalaisuuskoodi tarkistetaan pohjan nykytilasta (`head_problems`),
  eikä sitä tallenneta luettaessa. Oikean arvon valinta poistaa eston. Lomake jättää
  tuntemattoman arvon ennalleen, kun muuta kenttää muokataan, ja hylätty lomake ei muuta mitään.
- Telakka: napit pysyvät pois käytöstä koko taustatyön ajan, tarkistus päivittyy kaavatason
  vaihtuessa, ja valintaluettelon valinnat säilyvät, kun se täytetään uudelleen.

## Toteutus 5C (14.12.2026, versio 0.8.8)

- **Syke-koe T-35 (Syken testiympäristö 14.12.2026, kaavalaji 21, synteettinen kaava
  synthetic_planilla).** Toistettava ajo: `kma pohjat tarkista <kirjasto> --syke --tallenna
  <vastaus.json>` testikirjastoilla 	ests/data/pohjat_t35_kaksi_paakayttotarkoitusta.yaml
  (aluevarauspohja, ryhmät *C Keskustatoimintojen alue* ja *TP Työpaikkojen alue*, kummassakin
  pääkäyttötarkoitus) ja 	ests/data/pohjat_t35_vertailu.yaml (yksi pääkäyttötarkoitus ja
  sanallinen ryhmä). Tulos: kaksi pääkäyttötarkoitusta **HTTP 422**, yksi havainto
  quality/req-planobject-multiple-principalintendeduse-not-allowed (*Vain yksi
  kaavamääräysryhmä, jolla on pääkäyttötarkoitus, on sallittu kullekin kaavakohteelle*);
  vertailu **HTTP 200** ilman havaintoja. Peruste on Ryhdin oma sääntö, eikä koodisto sano
  toisin, joten kyse ei ole Ryhdin ja koodiston ristiriidasta (istiriidat.yaml ennallaan).
  Arvaus …area-reservation-prohibited-cutting (suunnitelman luku 4) ei ollut oikea sääntö.
- **Sääntö R-31** (ules_v1.yaml versio 8, pohjien_saannot; vakavuus virhe, kaikki
  kaavatasot): pohjassa enintään yksi ryhmä, jolla on lisätieto paakayttotarkoitus
  (	emplates.main_use_group_labels, _plan_rule_findings). Ryhdin sääntötunniste on osassa
  yhti_lisasaannot, koska se puuttuu Arhon viestiluettelosta. 	ype_advice näyttää R-31:n
  pohjan alla. Pohja, jossa on R-31-virhe, jää tallennuksesta pois, ellei käyttäjä valitse
  keskeneräisiä (K-5). Kaavan viennissä (kma kaava) kohteella on aina yksi ryhmä, joten
  sääntöä ei tarvita kaavan säännöissä. Tietopohja TP-2026.12-8.
- **Korjaus: Syke ei lukenut kirjastosta luettujen pohjien kaavaa.** Lukija antoi määräyksille
  ja suosituksille avaimet muotoa `<ryhmän UUID>/r1`, ja Syke hylkäsi koko sanoman
  (`quality/req-json-deserialization-failure`: *could not be converted to System.Guid*).
  Avaimet ovat nyt UUID:itä (rho_library._sub_key). Muunnoksesta tehdyissä pohjissa vikaa ei
  ollut. Skeematesti ei huomannut vikaa, koska jsonschema ei tarkista ormat: uuid -muotoa;
  uusi testi tarkistaa avaimet.
- **Korjaus: synteettisen kaavan kohteet pysyvät kaava-alueella.** Muut kuin aluevarauskohteet
  siirtyivät 5 m pohjaa kohden, joten testikaavan 38 pohjan kaavassa 21 kohdetta ylitti kaavan
  rajan (`…spatialplan-spatialplanobject-prohibited-cutting`). Siirtymä kiertää nyt 12
  paikan välillä (INNER_POSITIONS). Testikaavan pohjista jää yksi kaavatason havainto
  (`…area-reservation-cover`), koska pohja *Selvitysalue* on aluevaraus ilman
  pääkäyttötarkoitusta (R-26-varoitus): Ryhti ei laske sitä aluevaraukseksi. Telakka suodattaa
  kaavatason havainnot kuten ennen. Säilön testikirjasto 	ests/data/kaavakohdepohjat.yaml
  läpäisee Syken (HTTP 200, 14.12.2026).
- **Sama ryhmä monessa pohjassa (suunnitelman luku 10; käyttäjä valitsi 14.12.2026).** *Lisää
  ryhmä…* tunnistaa kirjaston ryhmät, joilla on sama kirjaintunnus ja suomenkielinen otsikko
  mutta eri sisältö (	emplate_dock.other_versions), ja kysyy: *Kyllä* korvaa ne kaikissa
  pohjissa samalle paikalle ja lisää ryhmän nykyiseen pohjaan
  (eplace_group_everywhere), *Ei* lisää vain nykyiseen, *Peruuta* ei lisää. Ryhmää ei
  edelleenkään muokata pohjassa (K-2).
- **Arho-testi T-36 (käyttäjä 14.12.2026):** kirjasto latautui Arhoon, pohjat ja ryhmät olivat
  oikein ja edestakainen kierros onnistui. Korjattavaa ei löytynyt. T-37: välilehteä kokeiltiin
  yhdellä pohjalla, ja se toimi.
- Testit: 	est_templates.py (R-31 molemmat tapaukset, UUID-avaimet, kohteet kaava-alueella),
  	est_template_dock.py (R-31:n ohje, eri sisältöiset ryhmät ja korvaus), QGIS-savutesti
  (kysymys esitetään, *Peruuta* ei muuta).
