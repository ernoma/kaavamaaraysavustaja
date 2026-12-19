# ADR-0029 Roolien paneelit: teemaprojekti ja kaavan kokoaminen

- Tila: hyväksytty 17.12.2026 (käyttäjän päätökset K-1–K-11, tehtävä T-55); osat R1 (0.12.1),
  R2 (0.13.0) ja R3 (0.13.1) toteutettu 17.12.2026 ja R4 (0.13.2) 19.12.2026. Kokeilu T-56
  odottaa käyttäjää.
- Lähde: [suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md](../suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md)
  (hyväksytty 17.12.2026); ADR-0017, ADR-0025, ADR-0027, ADR-0028.
- Muuttaa: ADR-0028:n kohdat 6 ja 7 (teemataulukko ja teemaprojektit telakan näkymässä *Kaava
  aineistosta*) ja päätöksen K-18 jälkimmäisen osan (*Kokoa uudelleen* yhdistetyssä kaavassa);
  ADR-0025:n telakan näkymän *Kaava aineistosta*.

## Tausta

Versiossa 0.12.0 kaavasuunnittelija tekee teemaprojektin ja paikkatietoasiantuntija yhdistää
teemaprojektit samassa telakan näkymässä *Kaava aineistosta*. Vaiheessa *1 Tasot* ovat
rinnakkain kaavasuunnittelijan rasti *Teemaprojekti* ja yhdistäjän *Yhdistä teemaprojektit…*.
Kaavan kysymykset ja muokkaus ovat tekstimuunnoksen välilehdellä *2 Ehdotus*. Telakassa on yksi
projekti kerrallaan, joten teemaprojekti ja yhdistetty kaava eivät voi olla auki yhtä aikaa.
Teemaprojektien tila näkyy vain tekstirivinä, kaavasuunnittelija ei näe teemaprojektinsa
valmiutta, eikä kokoaja voi osoittaa havaintoja teemaprojekteittain.

## Päätös

1. **Kolme paneelia (K-1 a).** Uudet QGIS-paneelit *Kaavamääräysavustaja: teemaprojekti*
   (kaavasuunnittelija) ja *Kaavamääräysavustaja: kaavan kokoaminen* (paikkatietoasiantuntija).
   Nykyinen telakka jää tekstimuunnokselle ja kaavakohdepohjille; sen välilehti *Kaava
   aineistosta* poistuu. Nimet kertovat tehtävän, roolit vihjeessä ja ohjeessa (K-11 a).
2. **Oma projekti kummallakin paneelilla.** Paneelilla on oma istunto: projekti, ratkaisut,
   muokkaukset, muutosten seuranta, palautustiedosto ja QGIS-projektin avain. Molemmat voivat
   olla auki samassa QGISissa. Kokoamisen paneeli lukee teemaprojekteja mutta ei kirjoita niihin.
3. **Teemaprojekti-paneeli**: vaiheet *Teemat*, *Määräykset*, *Muunnos* (kysymykset ja muokkaus
   samassa paneelissa, K-3 a), *Tarkistus* (säännöt, geometria, tarkistuksen kaavatiedot K-8 a,
   teemaote ja Syke) ja *Luovutus* (valmiuslista ja *Luovuta kokoajalle*, K-9 a). Valmius on
   neuvoa-antava, eikä se estä luovutusta.
4. **Kaavan kokoaminen -paneeli**: vaiheet *Teemaprojektit* (pysyvä luettelo tiloineen,
   *Lisää kansiosta…*, K-6 a), *Erot* (kortit), *Kaava*, *Tarkistus* ja *Vienti*. Lähdetasoja ei
   lueta: *Kokoa uudelleen* poistuu (K-7 a). Kokoaja korjaa kaavamääräysryhmiä vain
   poikkeuksena (*Korjaa kokoajana*), ja korjaus säilyy päivityksessä ja menee palautteeseen
   (K-4 b).
5. **Palaute teemaprojekteille (K-5 a).** Kokoajan havainnot kootaan teemaprojekteittain
   tiedostoon `<teemaprojekti>.palaute.json` teemaprojektin viereen. Kohteet yksilöidään
   kaavasuunnittelijan lähteen mukaan (teema, taso, fid), ja teemaprojekti-paneeli näyttää
   palautteen.
6. **Yksi tapa tehdä toimitettava kaava (K-2 a).** Yhden tekijän kaava tehdään teemaprojektina
   kaikista teemoista ja kootaan yhtenä projektina (*Kokoa avoimesta teemaprojektista*).
7. **Tiedostot.** Muunnosprojektin muotoversio 12 (`PlanSource.handover`); teemaprojektien polut
   suhteessa yhdistettyyn kaavaan; tallennus väliaikaisen tiedoston kautta. Komentorivi ei muutu.
8. **Logiikka ytimessä** (ADR-0017): roolin päättely, valmius, teemaprojektien tila ja palaute
   ovat moduulissa `core/panels.py` ja testataan CI:ssä. Kysymys- ja muokkausosa erotetaan
   telakasta uudelleenkäytettäväksi (`plugin/review_panel.py`, `plugin/session.py`).

## Seuraukset

- Osat: R1 istunto ja yhteinen kysymys- ja muokkausosa ilman näkyvää muutosta (0.12.1),
  R2 teemaprojekti-paneeli (0.13.0), R3 kaavan kokoaminen -paneeli ja *Kaava aineistosta*
  pois (0.13.1), R4 palaute (0.13.2).
- Kokoamisen paneelin Ryhti-JSON on merkki merkiltä sama kuin `kma kaava yhdista` -komennon;
  vaatimukset ja ydin pysyvät (ADR-0024, ADR-0028).
- Kokeilu T-54 korvautuu kokeilulla T-56 (K-10 a). Käyttöohje kirjoitetaan rooleittain.
- Uusia riippuvuuksia ei tule.

## Toteutus R1 (0.12.1, 17.12.2026)

- **Paneelin istunto, `plugin/session.py`.** `PanelSession` pitää paneelin tilan: projekti,
  edellinen projekti (kielimallin vastausten uudelleenkäyttö), ratkaisut, muokkaukset,
  linjausvalinnat (`set_policy`, `overrides`, `restore_policies`, `choose_policy`), tehtävät
  `QgsTask`issa (`start_task`, `cancel`), ilmoitukset ja tilarivi (`notify`, `status`, edistyminen
  ja *Keskeytä*) sekä tallentamattomien muutosten näytön (`show_unsaved`). Istuntoja voi olla
  useita: moduulissa ei ole tilaa eikä singletonia. Sen, minkä vain paneeli osaa (kysymys- ja
  muokkausosan näyttäminen, *Aja uudelleen ratkaisuin*, kielimalli, kaavan asetukset,
  vientikansio, sulkemisen kysymys), istunto kysyy isännältään (`SessionHost`).
- **Kysymys- ja muokkausosa, `plugin/review_panel.py`.** Telakan välilehden *2 Ehdotus* Qt-koodi
  (yksiköt, ehdotus, kirjaintunnusrivi, ryhmän Ryhti-JSON, Muokkaa-lomake kortteineen ja
  lisätietojen paneeli, tulkintakysymykset) on luokka `ReviewPanel`, joka saa kaiken istunnosta
  eikä viittaa telakkaan. Logiikka on ennallaan ytimessä (`core/workflow.py`, `core/editor.py`,
  `core/plan.py`).
- **Telakka ja kaavan näkymä.** `AvustajaDock` omistaa istunnon ja osan ja näyttää ne kuten
  ennen; sen syöte- ja vientivälilehdet sekä kaavakohdepohjat käyttävät istuntoa telakan
  ominaisuuksien kautta. Kaavan näkymä (`PlanPage`) saa istunnon telakan sijaan. Siirtymä
  välilehdelle *2 Ehdotus* on istunnon metodi `show_review`, jotta osan R2 paneeli voi näyttää
  osan omassa vaiheessaan.
- **Ei näkyvää muutosta.** Ruff, pytest, tietopohjan tarkistus ja kaikki kuusi QGIS-savutestiä
  menivät läpi ennen ja jälkeen muutoksen ilman odotusten muutoksia. Savutesteissä päivitettiin
  vain viittaukset siirrettyihin nimiin (`dock.units` → `dock.review.units` jne.). Savutestien
  viennit verrattiin ennen ja jälkeen: Ryhti-JSONit ovat tavu tavulta samat, ja raporteissa ja
  projekteissa erot ovat vain tallennus- ja vientiajoissa ja niistä lasketuissa
  tarkistussummissa.

## Toteutus R2 (0.13.0, 17.12.2026)

- **Paneeli *Kaavamääräysavustaja: teemaprojekti*, `plugin/theme_project_panel.py`.** Työkalupalkin
  ja valikon painike *Teemaprojekti* (toinen painike) avaa paneelin; ensimmäisellä avauksella se
  sijoitetaan välilehdeksi avoimen avustajapaneelin kanssa (`tabifyDockWidget`). Paneelilla on oma
  istunto ja projekti, kysymys- ja muokkausosa (`ReviewPanel`), *Tallenna* ja *Avaa projekti…*
  sekä *Uusi*. Otsikkorivi kertoo tehtävän, tuloksen, tiedoston, tallentamattomat muutokset ja
  luovutuksen tilan.
- **Vaiheet.** Paneelin sivu `ThemeProjectPage` on kaavan näkymä (`PlanPage`) teemaprojektin
  roolissa (`theme_role`): *1 Teemat* ilman yhdistämistä ja rastia *Teemaprojekti* (projekti on
  aina teemaprojekti, ja pääteeman rivi kertoo, että kokoaja vahvistaa pääteeman), *2 Määräykset*
  ennallaan, *3 Muunnos* välilehtinä *Tulokset* ja *Kysymykset ja muokkaus*, *4 Tarkistus*
  välilehtinä *Säännöt ja Syke* (tarkistuksen kaavatiedot K-8: kaavalaji, kunta ja elinkaaren tila;
  *Tarkista* ja *Tarkista Sykellä* kirjoittamatta tiedostoja), *Geometria* (kertoo, että
  aluevarausten peittävyys tarkistetaan kootusta kaavasta) ja *Teemaote* (*Vie teemaote…*, K-19)
  sekä *5 Luovutus*. Kaavan näkymään tuli vain roolin koukut (vaiheiden kokoaminen, otsikko,
  työkalut, geometrian ja muunnoksen vaiheen näyttäminen, `validate_syke`); telakan näkymä
  *Kaava aineistosta* toimii ennallaan.
- **Valmius ja luovutus, `core/panels.py`.** `project_role` päättelee projektin paneelin
  (yhdistetty kaava kokoamiselle, muut kaavaprojektit teemaprojektille, muut tekstimuunnokselle);
  väärän roolin projektia ei avata teemaprojektina, ja ilmoitus nimeää oikean paneelin.
  `readiness` antaa valmiuslistan (tallennettu, tasot muunnoksen mukaiset, kysymykset, sääntöjen
  virheet, kirjaintunnukset, kansalliset teemat, geometria ilman peittävyyttä, Syke päivineen,
  myös vanhentuneena). Valmiusrivi on aina näkyvissä, ja sen kohta vie vaiheeseen, jossa asian voi
  korjata. Lista on neuvoa-antava (K-9). *Luovuta kokoajalle…* tallentaa projektin (oletuksena
  viimeksi käytettyyn luovutuskansioon) ja kirjaa luovutuksen (`Handover`: aika, muistiinpano,
  valmiuslista, lisäosan ja tietopohjan versio; tekijän nimeä ei). Tavallinen tallennus
  luovutuksen jälkeen tehdyistä muutoksista merkitsee luovutuksen muuttuneeksi
  (`changed_after`), jotta kokoaja näkee projektin keskeneräisenä (osa R3).
- **Muotoversio 12.** `PlanSource.handover`; vanhat projektit avautuvat, ja teemaprojekti ilman
  luovutusta on *ei luovutettu*. Yhdistetty kaava ei peri teemaprojektien luovutuksia.
- **Tallennus paneeleittain.** Teemaprojekti tallennetaan QGIS-projektin mukana nimellä
  `<qgis-projekti>.kma.json` kuten ennen, ja sen palautustiedostot ovat omassa kansiossaan
  (`…/palautus/teemaprojekti`). Kun teemaprojekti-paneeli on avattu, telakan *Kaava aineistosta*
  ei kirjoita eikä tarjoa QGIS-projektin vieressä olevaa tiedostoa, jotta paneelit eivät
  kirjoita samaan tiedostoon; kokoaminen saa oman tiedostonsa osassa R3. Tallennus tehtiin jo
  väliaikaisen tiedoston kautta (`recovery.write_atomic`). Sulkemisen ja palautuksen kysymykset
  nimeävät paneelin.
- **Testit.** `tests/unit/test_panels.py` (rooli, valmiuden kohdat, luovutus, muotoversio 12 ja
  vanhat projektit) ja savutesti `tests/qgis/qgis_panels_smoke.py`: teemaprojektit A ja B tehdään
  paneelissa ilman telakkaa, kysymys ratkaistaan ja ryhmää muokataan paneelissa, ja molemmat
  luovutetaan ja yhdistyvät. A:n teemaote on tavu tavulta sama kuin ennen osaa R2 (telakan
  savutestin teemaote) ja asetustiedostolla tehdyn teemaprojektin. Nykyiset savutestit menivät
  läpi; ainoa odotusten muutos on työkalupalkin ja valikon uusi painike *Teemaprojekti*
  (`qgis_smoke.py`). Kaikkien savutestien Ryhti-JSONit ovat samat kuin ennen.
- **Syke.** Syken testiympäristö hyväksyi teemaprojektin A teemaotteen paneelin *Tarkista
  Sykellä* -toiminnolla 17.12.2026 (kehitysavain, tiedostoja ei kirjoitettu).

## Toteutus R3 (0.13.1, 17.12.2026)

- **Paneeli *Kaavamääräysavustaja: kaavan kokoaminen*, `plugin/assembly_panel.py`.** Työkalupalkin
  ja valikon kolmas painike *Kaavan kokoaminen* avaa paneelin; ensimmäisellä avauksella se
  sijoitetaan välilehdeksi avoimen avustajapaneelin kanssa. Paneelilla on oma istunto ja
  projekti, *Tallenna*, *Avaa projekti…*, asetusten vienti ja tuonti sekä *Uusi*. Otsikkorivi
  kertoo tehtävän, tuloksen (kaavasuunnitelman Ryhti-JSON), tiedoston, tallentamattomat muutokset
  ja teemaprojektien määrän. Paneeli ei lue eikä lisää tasoja: kaava tehdään teemaprojekteihin
  tallennetuista kohteista (K-18), ja *Kokoa uudelleen* poistui (K-7).
- **Vaiheet.** *1 Teemaprojektit*: pysyvä luettelo (tiedosto, teemat ★-pääteemoineen, valmius ja
  luovutusaika luovutuksesta, tila), *Lisää teemaprojekteja…*, *Lisää kansiosta…* (K-6 a; kootut
  kaavat, tekstimuunnokset ja palautustiedostot jäävät pois), *Poista*, *Päivitä luettelo*,
  *Kokoa avoimesta teemaprojektista* (K-2 a) ja *Yhdistä* / *Päivitä yhdistelmä*; luettelon alla
  projektien erot (`check_projects`), teemat (vain luku) ja pääteeman valinta, jonka vaihto
  yhdistää uudelleen. Tilat (`core/panels.py`, `assembly_row`): uusi, ajan tasalla, muuttunut,
  keskeneräinen (tallennettu luovutuksen jälkeen), ei luovutettu, puuttuu ja ei luettavissa;
  vihjeessä syy, versiot ja muistiinpano. Luettelo luetaan uudelleen, kun paneeli tulee
  näkyviin. *2 Erot*: kortit *Kaksi muunnosta samasta kaavamääräyksestä* ja *Sama teema kahdessa
  teemaprojektissa* sekä aineiston huomiot. *3 Kaava*: koko kaavan lomake, teemaprojektit,
  yleismääräykset teemoittain ja puuttuvat kirjaintunnukset sekä välilehti *Korjaa kokoajana*
  (kysymys- ja muokkausosa, poikkeus K-4 b). *Tuo asetukset…* toimii kuten `--asetukset`
  (kaavan tiedot, ratkaisut, linjaukset ja kirjaintunnukset; ennen yhdistämistä ne odottavat
  *Yhdistä*-painiketta, sen jälkeen teemaprojektit yhdistetään uudelleen). *4 Tarkistus*:
  säännöt, Syke ja geometria (myös peittävyys). *5 Vienti*: koordinaattijärjestelmä, kansio,
  tiedostonimi, Syke ja *Vie*; muuttuneet ja keskeneräiset projektit ja valitsemattomat kortit
  mainitaan ennen vientiä (`export_notes`).
- **Tiedostot.** Muotoversio 13: kootun kaavan teemaprojekteilla on myös polku suhteessa kootun
  kaavan tiedostoon (`MergedProject.relative`), joten jaetun kansion voi siirtää; avattaessa
  puuttuva absoluuttinen polku korvataan suhteellisella (`recovery.resolve_merged_paths`).
  Kokoaminen tallennetaan QGIS-projektin mukana nimellä `<qgis-projekti>.kokoaminen.kma.json`
  omalla QGIS-projektin avaimellaan (`kokoaminen`), ja sen palautustiedostot ovat kansiossa
  `…/palautus/kokoaminen`. QGISin sulkeminen kysyy kummastakin paneelista erikseen ja nimeää
  paneelin. Väärän paneelin projekti tarjotaan avattavaksi omassa paneelissaan (myös telakasta).
- ***Kaava aineistosta* pois telakasta.** Telakassa ovat tekstimuunnos ja kaavakohdepohjat.
  Kaavakohdepohjien lähde valitaan: tekstimuunnos, teemaprojekti, koottu kaava tai tallennettu
  muunnosprojekti. Yhdistämisen ikkuna (`plugin/merge_dialog.py`) poistui. Kaavan näkymä
  (`plugin/plan_page.py`) on nyt vain paneelien yhteinen pohja.
- **Testit.** `tests/unit/test_assembly.py` (luettelon tilat, lukukelvoton projekti syineen,
  *Lisää kansiosta*, siirretty jaettu kansio, oma tiedosto QGIS-projektin vieressä, päivitys
  luettelon projekteista ja yhden projektin kokoaminen samaksi kuin `kma kaava`).
  Savutestit siirrettiin paneeleihin: kaavan, geometrian ja teemojen testit tekevät kaavan
  teemaprojekti-paneelissa ja vievät koko kaavan kokoamisen paneelista, yhdistämisen testi tekee
  A:n ja B:n teemaprojekti-paneelissa ja kokoaa ne. `qgis_panels_smoke.py` avaa molemmat paneelit
  ja tarkistaa luettelon, yhdistämisen (Ryhti-JSON sama kuin `kma kaava yhdista`), kortin,
  kaavan tiedot, B:n muutoksen ja *Päivitä yhdistelmä* -toiminnon valintoineen, QGIS-projektin
  kaksi tiedostoa ja suhteelliset polut, palautuskansion, sulkemisen kysymykset, *Kokoa avoimesta
  teemaprojektista* ja kaavakohdepohjien lähteen. Kaikkien savutestien Ryhti-JSONit ovat tavu
  tavulta samat kuin ennen osaa R3 (yhden tekijän kaavan vienti teemaprojekti-paneelista on
  teemaote, jonka sisältö on sama).
- **Syke.** Syken testiympäristö hyväksyi 17.12.2026 kootut kaavat (teemaprojektit A ja B
  yhdistämisen ja paneelien savutesteissä) ja teemaprojektin A teemaotteen (kehitysavain).

## Toteutus R4 (0.13.2, 19.12.2026)

- **Palaute ytimessä, `core/panels.py`.** `feedback` kokoaa kootun kaavan havainnot
  teemaprojekteittain: sääntöjen virheet ja varoitukset ryhmistä, joiden kohteet tai kopiot ovat
  projektin teemoilla (myös yleismääräykset teemoittain); geometrian virheet ja varoitukset (kahden
  projektin kohteiden päällekkäisyys menee kummallekin omine kohteineen) ja rajausten ero;
  puuttuvat kirjaintunnukset ja kansalliset kaavoitusteemat; kortit, joissa kokoaja valitsi toisen
  projektin muunnoksen tai teeman (tai ei ole vielä valinnut); kokoajan omat korjaukset (ratkaisut,
  *Korjaa kokoajana* -versiot ja kokoajan kirjaintunnukset, K-4 b). Kohteet yksilöidään
  kaavasuunnittelijan lähteen mukaan (teema, taso, fid; kanoninen kohde ja `PlanFeature.copies`),
  ei kootun kaavan avaimilla. Havaintojen lähteet: `plan.line_sources` (tarkistusrivit, myös
  ryhmän tunnus `CheckLine.unit_id`) ja `geometry.issue_sources` (havainnon kohteet
  `GeometryIssue.features`, muuten taso ja fid, rajaustaso tai pääteema).
- **Palautetiedosto.** `<teemaprojekti>.palaute.json` teemaprojektin vieressä (`Feedback`,
  `core/model.py`; oma muotoversio 1): aika, lisäosan ja tietopohjan versio, kootun kaavan
  tiedosto, luovutus, jota palaute koskee (vain jos tarkistussumma täsmää), ja rivit. Tekijän
  nimeä ei tallenneta. Tiedosto on tilannekuva: uusi palaute korvaa vanhan, ja se kirjoitetaan
  väliaikaisen tiedoston kautta. Muunnosprojektin muotoversio pysyy 13:ssa.
- **Kokoamisen paneeli, vaihe *4 Tarkistus*.** Havainnoissa on tieto *Teemaprojekti*
  (geometriassa oma sarake, säännöissä rivin lopussa; kopioiden vuoksi projekteja voi olla
  useampi). **Palaute teemaprojekteille…** kirjoittaa tiedostot, kysyy ennen kuin korvaa
  olemassa olevan ja kertoo tilarivillä ja paneelissa, mitä kirjoitettiin; puuttuvasta tai
  vanhentuneesta geometrian tarkistuksesta se huomauttaa. Raportissa on kohta *Palaute
  teemaprojekteille*. Kokoaminen ei muuten kirjoita teemaprojekteihin.
- **Teemaprojekti-paneeli, vaihe *5 Luovutus*.** Kohta *Palaute kokoajalta* lukee tiedoston, kun
  projekti avataan tai tallennetaan (ja painikkeella *Lue palaute uudelleen*). Rivin valinta
  valitsee kohteet lähdetasoilla; kohde, jonka taso tai fid on muuttunut, kerrotaan rivillä.
  Palautteen ikä suhteessa luovutukseen näkyy (nykyinen tai aiempi luovutus).
- **Korjaus.** Teemaprojektin päätöslokin ratkaisut ilman aikaa ja yksikköä (asetuksista tuodut)
  saivat kootussa kaavassa ajan, joten `merge.merger_own` piti niitä kokoajan omina ja palaute
  olisi kertonut ne kokoajan korjauksina. Yhdistäminen vertaa nyt ratkaisua siihen muotoon, jonka
  päätösloki siitä tekee (`_recorded_as`).
- **Rajaus.** Rajausten vertailu (K-6) tarvitsee teemojen rajaustasot, joten se tehdään
  teemaprojekti-paneelissa; kokoaminen ei lue tasoja, joten K-6-rivejä tulee palautteeseen vain,
  jos kootun kaavan geometrian tarkistuksessa on niitä.
- **Testit.** `tests/unit/test_assembly.py`: kopio kahden projektin teemoilla, kahden projektin
  kohteiden päällekkäisyys, kokoajan valitsema toisen projektin muunnos, kokoajan korjaukset,
  puuttuvat kirjaintunnukset ja kansalliset teemat, projektien omat ratkaisut ilman aikaa,
  palautetiedoston kirjoitus ja luku sekä puuttuva kohde. `qgis_panels_smoke.py` tekee rikotusta
  aineistosta teemaprojektit A (Kaupunkirakenne) ja B (Viherverkko ja Liikennejärjestelmä),
  kokoaa ne ja antaa palautteen: Viherverkon eri tekstillä ja 2 cm sivuun piirretyt kopiot ovat
  kootussa kaavassa päällekkäisiä aluevarauksia (R-33), jotka menevät kummallekin omine
  kohteineen, ja rajauksen ylitys (R-34) vain B:lle; teemaprojekti-paneeli näyttää palautteen,
  ja rivin valinta valitsee kohteet kartalla. Kaikkien seitsemän savutestin Ryhti-JSONit ovat
  tavu tavulta samat kuin osan R3 jälkeen.
- **Syke.** Syken testiympäristö hyväksyi 19.12.2026 kootut kaavat (paneelien ja yhdistämisen
  savutestit) ja teemaprojektin A teemaotteen (kehitysavain).
