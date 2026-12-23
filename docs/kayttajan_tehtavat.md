# Käyttäjän tehtävät (seurattava lista)

Tämä on **ainoa seurattava lista** tehtävistä, jotka vaativat käyttäjää: paikkatietoasiantuntijaa
(kokeilija ja tuki), kaavasuunnittelijoita (ensisijaiset loppukäyttäjät, vaiheesta 5),
kaavoittajia, omaa tunnusta tai Tampereen työasemaa. Vaiheraporteissa ja vaiheen 0 ohjeessa on
tehtävien tausta ja tarkat ohjeet; tila pidetään ajan tasalla tässä.

Käytäntö (CLAUDE.md):

- Kun vaihe tai tehtävä tuottaa käyttäjälle jäävän työn, se lisätään tähän ennen committia.
- Kun käyttäjä kertoo tehneensä tehtävän, tila päivitetään ja tulos kirjataan viitattuun paikkaan.
- Jokaisen vaiheen alussa tekoäly käy listan läpi ja ottaa mukaan tehtävät, joiden "Milloin"
  osuu kyseiseen vaiheeseen.

Tila: **avoin**, **odottaa** (edellytys puuttuu), **tehty**, **rajattu pois**.
Painotus 26.11.2026 (ADR-0016): ensin QGISissa kokeiltava käyttöliittymä, myös uusien
määräysten muuntamiseen. Kokeilun palaute ohjaa jatkokehitystä. Ensimmäinen kokeiltava versio
(0.3.0, vaihe 3a) valmistui 26.11.2026: [vaihe3a_raportti.md](vaihe3a_raportti.md). Ensimmäisen
palautekierroksen korjaukset (P1-01–P1-09) ovat versiossa 0.3.1 (27.11.2026):
[palaute_vaihe3.md](palaute_vaihe3.md). Lisätietojen valinta käsin (P3-01 jatko) on versiossa
0.3.4 (27.11.2026); kokeilu on tehtävä T-16. Arvot (luku, arvoväli, aikaväli) ja useampi
kaavamääräys ovat versiossa 0.3.5 (29.11.2026); kokeilu on tehtävä T-17. Kokeilun havaintojen
(P3-02–P3-04) pohjalta on tehty suunnitelma muokkauksesta Arhon tapaan; päätökset ovat
tehtävä T-18. Suunnitelman vaihe A (arvovälit Arho-kirjastoon, yksiköt Arhon kirjoitusasulla,
väliaikaisen määräyksen aikaväli valinnaiseksi) on versiossa 0.3.6 (29.11.2026); kokeilu on
tehtävä T-19. Vaihe B (muokkaus Arhon lomakkeen tapaan, käyttäjän versio ja kielimallin
ehdotukset muokatulle ryhmälle) on versiossa 0.4.0 (30.11.2026); kokeilu (tehtävä T-20) onnistui.
Vaihe C (muokkauksesta takaisin muunnokseen: ehdotus hyväksytyiksi muunnoksiksi, raportin
mittari ja sanastoehdotukset) on versiossa 0.4.1 (30.11.2026); kokeilu on tehtävä T-21 ja
hyväksyttyjen muunnosten hyväksyntä T-22. ADR-0024 (vaatimukset Ryhdistä, kansallisista
koodistoista ja kaavatietomallista; Ryhdin ja koodiston ristiriitailmoitus) on versiossa 0.5.0
(30.11.2026); kokeilu on tehtävä T-23. Lisäosan oma työkalupalkki (valikon kolme toimintoa) on
versiossa 0.5.1 (6.12.2026); kokeilu (tehtävä T-24) onnistui. Työkalupalkin *Resetoi lomake*
on versiossa 0.5.2 (6.12.2026); kokeilu (tehtävä T-25) onnistui.

**Painotus 30.11.2026**: avustaja on ennen kaikkea yleiskaavoja varten (strategiset yleiskaavat,
vaiheyleiskaavat, osayleiskaavat). Käyttäjätestaus keskittyy nyt niihin; asema- ja
maakuntakaavan kokeiluja ei pyydetä.

**Painotus 15.12.2026** ([ADR-0027](adr/0027-ensisijainen-loppukayttaja-kaavasuunnittelija.md)):
ensisijainen loppukäyttäjä on kaavasuunnittelija, ja käyttöliittymä ja ohjeet tehdään hänelle.
Kokeilut tekee edelleen paikkatietoasiantuntija; kaavasuunnittelijat kokeilevat avustajaa
vaiheen 5 pilotissa (T-48). Kirjaa kokeiluissa myös, mikä olisi kaavasuunnittelijalle
epäselvää.

## Nyt ja vaiheessa 3 (paikkatietoasiantuntija; ei edellytä Arhoa, kaavasuunnittelijoita eikä kaavoittajia)

| # | Tehtävä | Milloin | Tila | Ohje / tulos |
|---|---|---|---|---|
| T-01 | **Kokeile QGIS-käyttöliittymää uudelleen** (versio 0.3.2, palautekierros 3). Käynnistä QGIS uudelleen, jotta uusi koodi latautuu, ja kokeile ensin kierroksen 2 korjaukset (P2-01–P2-03) suomenkielisten kokeiluaskelten mukaan. Jatka sitten alkuperäistä kokeilua: uuden sanallisen määräyksen muunnos sekä voimassa olevan merkinnän muunnos, tulkintakysymyksen ratkaisu, vienti ja halutessasi kielimalli (Claude-avain *API-avaimet…*-dialogiin) ja Syke-validointi. Kirjaa mikä toimii, mikä puuttuu ja millaisia muunnostarpeita ja käyttötapauksia sinulla on. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi vain savutestin ja kuvakaappaukset ilman näkyvää ikkunaa). | vaihe 3, nyt (0.3.2 valmis 27.11.2026) | tehty 27.11.2026: palautekierrokset 1–3 annettu ja korjattu (0.3.1–0.3.3) ja korjaukset kokeiltu toimiviksi; myös kielimalli (Claude) ja Syken validointi toimivat. Uudet havainnot kirjataan palaute_vaihe3.md:hen | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "Palautekierros 3"; kokeiluaskeleet: [vaihe3a_raportti.md](vaihe3a_raportti.md) luku 2 ja [kayttoohje.md](kayttoohje.md) |
| T-16 | **Kokeile lisätietojen valintaa** (versio 0.3.4, havainto P3-01 jatko). Käynnistä QGIS uudelleen ja käy läpi kokeiluaskeleet 1–9: voimassa oleva määräys *Työpaikkojen ja elinkeinojen alue, jolla ympäristö asettaa…*, kaavamääräyslaji koodistosta, *2 Ehdotus → Lisätiedot*: lisätiedon *ympäristö asettaa toiminnan laadulle erityisiä vaatimuksia* lisäys, uudelleenajo, poisto ja palautus, arvollinen lisätieto, tallennus ja avaus sekä kapea telakka. Kirjaa tulos taulukkoon tai kerro keskustelussa; kerro myös, puuttuuko jotain (esim. laajuus *kaikki samankaltaiset*, lisätiedot joiden arvo on luku, useamman kaavamääräyslajin valinta). QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ja tarkisti kuvakaappaukset ilman näkyvää ikkunaa). | vaihe 3, nyt (0.3.4 valmis 27.11.2026) | tehty 29.11.2026: kaikki kokeiluaskeleet toimivat | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "P3-01 jatko (versio 0.3.4)"; ohje: [kayttoohje.md](kayttoohje.md) luku 7, *Lisätietojen lisäys ja poisto* |
| T-17 | **Kokeile arvoja ja useampaa kaavamääräystä** (versio 0.3.5). Käynnistä QGIS uudelleen ja käy läpi kokeiluaskeleet 1–7: *2 Ehdotus → Muokkaa* (uusi nimi), toinen käyttötarkoitus (*Asumisen alue*), käyttötarkoituksen osuus kerrosalasta 30 %, väliaikainen määräys, uudelleenajo, Ryhti-JSON ja kaavamääräyksen poisto. Kirjaa tulos taulukkoon tai kerro keskustelussa. | vaihe 3, nyt (0.3.5 valmis 29.11.2026) | tehty 29.11.2026 osittain: lisäys, arvot ja uudelleenajo toimivat; havainnot P3-02–P3-04 (lisätiedon kohde, poisto, väliaikainen määräys) | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "P3-01 jatko 2 (versio 0.3.5)"; ohje: [kayttoohje.md](kayttoohje.md) luku 7, *Rakenteen muokkaus* |
| T-18 | **Käy läpi suunnitelma kaavamääräysryhmän muokkauksesta Arhon tapaan** ja päätä sen luvun 9 kohdat: oma ikkuna vai telakka, käyttäjän versio vai muutosluettelo, yksiköiden kirjoitusasu, väliaikaisen määräyksen aikaväli, ruotsinkielinen otsikko ja kaavoitusteemat. Vahvista erityisesti kohdat 3 ja 4, jotka vaihe A (0.3.6) toteutti suositusten mukaan: yksiköt Arhon kirjoitusasulla (`k-m2`, `m3`; Syke hyväksyi) ja väliaikaisen määräyksen aikaväli valinnainen (puuttuminen on huomio). Kerro myös, aloitetaanko vaihe B (muokkausikkuna). | vaihe 3, nyt | tehty 30.11.2026: 1 telakka; 2 käyttäjän versio, ja kielimallin on voitava käsitellä myös muokattuja ryhmiä (suunnitelma luku 5); 3 ja 4 suosituksen mukaan (vahvistettu); 5 vaiheessa D | [suunnitelma_kaavamaaraysryhman_muokkaus.md](suunnitelma_kaavamaaraysryhman_muokkaus.md) luku 9; [ADR-0021](adr/0021-arvotyypit-arhosta-yksikot-ja-valiaikainen-maarays.md) |
| T-19 | **Kokeile vaiheen A muutoksia** (versio 0.3.6). Käynnistä QGIS uudelleen ja käy läpi kokeiluaskeleet 1–7: väliaikainen määräys ilman aikaväliä (valintaruutu *Anna aikaväli*) ja aikavälin kanssa, huomiot R-21 ja R-22, yksikkö `k-m2`, vienti ja huomautus siitä, ettei aikaväli siirry Arho-kirjastoon, arvoväli Arho-kirjastoon (asemakaava, *Kerrokset, jota määräys koskee*) ja kapea telakka. Kirjaa tulos taulukkoon tai kerro keskustelussa. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ja tarkisti kuvakaappaukset ilman näkyvää ikkunaa). | vaihe 3, nyt (0.3.6 valmis 29.11.2026) | tehty 30.11.2026: kaikki onnistui; asemakaavaa koskeva osa (arvoväli, kerrokset) jätettiin pois yleiskaavapainotuksen vuoksi | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "Suunnitelman vaihe A (versio 0.3.6)"; ohje: [kayttoohje.md](kayttoohje.md) luvut 7, 8 ja 10 |
| T-20 | **Kokeile vaiheen B muokkausta** (versio 0.4.0). Käynnistä QGIS uudelleen ja käy läpi yleiskaavaesimerkin kokeiluaskeleet 1–11: *Muokkaa*-välilehti Arhon lomakkeen tapaan, *Työpaikkojen alue* + *Asumisen alue*, osuus kerrosalasta 30 % Asumisen alueen kortille, sanallisen määräyksen laji, tallennus ilman uudelleenajoa, poisto lisätietoineen ja *Peru*, määräaikainen rakentamisrajoitus ja väliaikainen määräys, *Pyydä kielimallin ehdotus* (kustannusarvio ensin, noin 0,05–0,30 $), tallennus ja avaus sekä kapea telakka. Kirjaa tulos taulukkoon tai kerro keskustelussa; kerro myös, puuttuuko lomakkeesta jotain, mitä Arhossa on. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ja tarkisti kuvakaappaukset ilman näkyvää ikkunaa sekä validoi esimerkkiryhmät Syken testiympäristössä). | vaihe 3, nyt (0.4.0 valmis 30.11.2026) | tehty 30.11.2026: kaikki kokeiluaskeleet toimivat | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "Suunnitelman vaihe B (versio 0.4.0)"; ohje: [kayttoohje.md](kayttoohje.md) luku 7, *Kaavamääräysryhmän muokkaus*; [ADR-0022](adr/0022-kayttajan-versio-ja-muokkaus-telakassa.md) |
| T-21 | **Kokeile vaiheen C toimintoja** (versio 0.4.1). Käynnistä QGIS uudelleen ja käy läpi kokeiluaskeleet 1–6: muokatun ryhmän vihje Muokkaa-välilehdellä, vienti *Ehdotus hyväksytyiksi muunnoksiksi* ja ehdotustiedoston sisältö, muunnosraportin luku *Muokkaukset ja oppiminen* (mittari), sanastoehdotus kahdesta samalla tavalla korjatusta ryhmästä, halutessasi hyväksyntä kokeiluna ja uusi muunnos (tietopohja palautetaan lopuksi) sekä kapea telakka. Kirjaa tulos taulukkoon tai kerro keskustelussa; kerro myös, onko mittarista ja sanastoehdotuksista hyötyä ja mitä niistä puuttuu. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ja tarkisti kuvakaappaukset ilman näkyvää ikkunaa). | vaihe 3, nyt (0.4.1 valmis 30.11.2026) | avoin | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "Suunnitelman vaihe C (versio 0.4.1)"; ohje: [kayttoohje.md](kayttoohje.md) luku 8, *Muokkauksesta oppiminen*; [ADR-0023](adr/0023-muokkauksesta-hyvaksytyiksi-muunnoksiksi-ja-sanastoon.md) |
| T-23 | **Kokeile Ryhdin ja koodiston ristiriitailmoituksia ja Syken vertailua** (versio 0.5.0, ADR-0024). Käynnistä QGIS uudelleen ja käy läpi yleiskaavaesimerkin kokeiluaskeleet 1–9: *KEHITTÄMISVYÖHYKE* ilman tekstiä (ristiriita RK-04 kohdassa *⇄ Ryhdin ja koodiston ristiriidat*), *Validoi Syken testiympäristössä* (*Tunnettu ristiriita RK-04*), määräaikainen rakentamisrajoitus ennen korjausta (Syke ja paikallinen tarkistus: *Sama tulos* R-03, R-14), väliaikainen määräys ilman aikaväliä Muokkaa-välilehdellä (RK-02) ja Syken hyväksyntä, aikavälin lisäys (ristiriita poistuu), raportin luku *Ryhdin ja koodiston ristiriidat*, *HAUTAUSMAA* ilman tekstiä (lähteen otsikko säilyy, L-15) ja kapea telakka. Tarvitset Syken avaimen. Kirjaa tulos taulukkoon tai kerro keskustelussa; kerro myös, onko ilmoitus selkeä ja tiedätkö, mitä pitää tehdä. Jos Syke ja avustaja ovat eri mieltä (*Tuntematon ero*), kopioi ehdotus palautteeseen. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ilman näkyvää ikkunaa ja validoi esimerkkiryhmät Syken testiympäristössä 30.11.2026). | vaihe 3, nyt (0.5.0 valmis 30.11.2026) | avoin | kokeiluaskeleet: [palaute_vaihe3.md](palaute_vaihe3.md) luku "ADR-0024 (versio 0.5.0)"; ohje: [kayttoohje.md](kayttoohje.md) luku 6, *Ryhdin ja koodiston ristiriitailmoitus*, ja luku 8; [ADR-0024](adr/0024-vaatimusten-lahteet-ryhti-koodisto-ja-kaavatietomalli.md) |
| T-24 | **Kokeile lisäosan työkalupalkkia** (versio 0.5.1). Käynnistä QGIS uudelleen (tai lataa lisäosa uudelleen). Tarkista, että työkalupalkki *Kaavamääräysavustaja* näkyy ja siinä on kolme painiketta: telakka (päällä/pois), *API-avaimet…* (lukko) ja *Tietoja*. Piilota palkki valikosta *Lisäosat → Kaavamääräysavustaja → Näytä työkalupalkki*, käynnistä QGIS uudelleen ja tarkista, että palkki pysyy piilossa; tuo se takaisin. Kerro, ovatko kuvakkeet selkeitä ja haluatko palkkiin muita toimintoja. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ilman näkyvää ikkunaa). | vaihe 3, nyt (0.5.1 valmis 6.12.2026) | tehty 6.12.2026: työkalupalkki toimii kuten pitää | ohje: [kayttoohje.md](kayttoohje.md) luku 1, kohta 4 |
| T-25 | **Kokeile työkalupalkin *Resetoi lomake* -painiketta** (versio 0.5.2). Käynnistä QGIS uudelleen (tai lataa lisäosa uudelleen). Tee muunnos, muuta jokin linjausvalinta ja vientivalinta ja paina *Resetoi lomake*: avustaja kysyy ensin (*No* peruu), *Yes* tyhjentää syötteen, tuloksen ja muokkaukset, palauttaa valinnat oletuksiin ja näyttää *1 Syöte* -välilehden; tila, kaavataso, kielimalli ja vientikansio pysyvät. Kokeile myös painiketta, kun telakka on suljettu (telakka avautuu). Kerro, palautuuko jotain, minkä haluaisit säilyvän, tai jääkö jotain palautumatta. QGISin käynnistys ja klikkaus jäävät sinulle (tekoäly ajoi savutestin ilman näkyvää ikkunaa). | vaihe 3, nyt (0.5.2 valmis 6.12.2026) | tehty 6.12.2026: lomake palautuu kuten pitää | ohje: [kayttoohje.md](kayttoohje.md) luku 1, kohta 4 |
| T-02 | Kuvaa 3–5 tyypillistä **uuden määräyksen** muunnostarvetta (millaisia tekstejä, kaavataso, mitä tuloksella tehdään). Riittää vapaamuotoinen kuvaus tai esimerkkitekstit. Todelliset esimerkit **korvaavat tai täydentävät** laadintatilan synteettisen testiaineiston (`tests/golden/laadinta_odotetut.yaml`, 16 yksikköä, vahvistamaton), jolla laadintatila nyt arvioidaan; merkitse, saako tekstin julkaista säilössä. | vaihe 3, ennen tai kokeilun yhteydessä | avoin | [palaute_vaihe3.md](palaute_vaihe3.md) kohta T-02 |
| T-03 | Tarkista testiaineiston epävarmat annotoinnit (`tarkistettava: true`, 23 yksikköä) ja kolme mallin löytämää lisävaihtoehtoa. | ei kiireellinen; ennen kuin automaatioastetta käytetään päätöksiin | avoin | `tests/golden/keskusta_odotetut.yaml`, `kartat2_4_odotetut.yaml`; [vaihe2_raportti.md](vaihe2_raportti.md) luku 6 |
| T-04 | Tarkista normalisoinnin vahvistettavat kohdat (tekstinpoiminta, esim. `vapaa-⏎ajan`, `MRL128`, `pvpv`). | kun koko koostetta muunnetaan | avoin | muunnosraportin kohta "Vahvistettavat normalisoinnit"; [vaihe1_raportti.md](vaihe1_raportti.md) luku 6 |
| T-05 | Tee koosteen käsikorjaukset (palstajärjestys kartalla 1a, `KAUPUNKIRAKE NTEEN`) tai vahvista, että ne tehdään käyttöliittymän jäsennystaulukossa. | kun koko koostetta muunnetaan | avoin | otosten otsakekommentit `tests/golden/keskusta_otos.txt` |
| T-06 | Hanki **Mistral-avain** (`MISTRAL_API_KEY`), jos Mistral-vertailu halutaan; tarkista Mistralin hinnat. | valinnainen | odottaa (avain) | [vaihe2_raportti.md](vaihe2_raportti.md) luku 5; `knowledge/llm/hinnasto.yaml` |
| T-07 | Valinnainen: SDK-tarkistus käyttöliittymässä. Riittää *Lisäosat → Kaavamääräysavustaja → Tietoja*: "Kielimallien SDK:t: claude ✓" (tekoäly tarkisti QGISin Pythonilla ilman ikkunaa 26.11.2026: anthropic 2.12.0 latautuu `kma_deps`-kansiosta). Kirjaa tulos T-01:n palautteeseen. | vaihe 3, T-01:n yhteydessä | tehty 27.11.2026: kielimalli (Claude) toimi QGISissa, joten SDK latautuu | [kayttoohje.md](kayttoohje.md) luku 1; [vaihe0_kayttajan_tehtavat.md](vaihe0_kayttajan_tehtavat.md) tehtävä 1, kohta E |
| T-08 | Vaihda `metadata.txt`:n sähköpostiosoite (nyt `noreply@example.invalid`). | ennen julkaisua lisäosarekisteriin | avoin | `kaavamaaraysavustaja/metadata.txt` |
| T-15 | Valinnainen: jos haluat paikallisen Ryhti-skeematarkistuksen myös QGISissa, asenna `jsonschema` `kma_deps`-kansioon (`python -m pip install --only-binary=:all: --target "%APPDATA%\QGIS\QGIS3\profiles\default\python\kma_deps" jsonschema` OSGeo4W Shellissä). Ilman sitä vienti ilmoittaa tarkistuksen ohitetuksi; Syken validointi kattaa saman. | valinnainen, vaihe 3 | avoin | [kayttoohje.md](kayttoohje.md) luku 8 |

## Vaihe 4 (kytkentä vektoriaineistoon)

| # | Tehtävä | Milloin | Tila | Ohje / tulos |
|---|---|---|---|---|
| T-09 | Toimita tai osoita voimassa olevan yleiskaavan vektoriaineisto (taso ja kenttä, jossa merkintätunnus on). Ratkaisee myös K1:n (osa-alue vai aluevaraus) päällekkäisyydellä. | vaihe 4 | tehty 6.12.2026: testiaineisto (aluerajaus ja neljä kohdetasoa) `tests/data/` (K-8) | [suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md](suunnitelma_kaavasuunnitelma_paikkatietoaineistosta.md) luku 2 |
| T-26 | Tarvittaessa **Syken toleranssikokeet**: jos testiaineiston kaava ei läpäise Syken peittävyys- tai leikkaussääntöjä (`req-geom-spatialplan-area-reservation-cover`, `…-area-reservation-prohibited-cutting`), validoi kaava, johon on tehty pieni rako ja pieni päällekkäisyys, ja kirjaa tulos. Tarvitset Syken avaimen (`RYHTI_API_KEY`). Tekoäly valmistelee aineistot ja ajon. | vaihe 4 (4A–4C) | tehty 14.12.2026 (tekoäly ajoi kehitysavaimella Syken testiympäristössä): toleranssi noin 1 cm (9 mm hyväksytään, 10 mm hylätään) raoille, päällekkäisyyksille ja rajan ylityksille; peittävyyssääntö koskee kaavalajeja 21, 23 ja 25, ei vaiheyleiskaavaa 22; havainnot GH-01 (moniosainen aluevaraus) ja GH-02 (kohteiden järjestys). Kirjattu `knowledge/ryhti/geometria.yaml` (TP-2026.12-9). Toisto: `python tools\syke_toleranssikoe.py [--kaavalaji 21] [--koko]` | [suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md) luku 2 |
| T-27 | **Arhon latautumistesti**: luo tai valitse Arhossa kaava-asia ja tuo avustajan viemä `<kaava>.ryhti.json` (koordinaattijärjestelmä 3067) *Tuo kaavasuunnitelma* -toiminnolla. Tarkista, että kohteet ovat oikeilla tasoilla (aluevaraus, osa-alue, viiva, piste) ja ryhmät oikean tyyppisiä. Tampereen Arho-ympäristö. | vaihe 4 (4D) / vaihe 6 | avoin: voi aloittaa 10.12.2026 (4B valmis, vienti 3067:ssä; tiedosto syntyy T-28:ssa) | suunnitelma luvut 7.1 ja 9; [ADR-0025](adr/0025-kaavasuunnitelman-ryhti-json-paikkatietoaineistosta.md) |
| T-28 | **Kokeilu: kaava testiaineistosta QGISissa** ilman kehittäjää (ohje alla). Kirjaa, mikä vaihe oli epäselvä tai hidas, ja palauta viety `.ryhti.json`, raportti ja havainnot. | vaihe 4 (4B) | tehty 12.12.2026: kuusi havaintoa, suunnitelma [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) | ohje alla; [ADR-0025](adr/0025-kaavasuunnitelman-ryhti-json-paikkatietoaineistosta.md) |
| T-29 | **Rakennetun ympäristön pääsanaston lisenssi**: tarkista sanastot.suomi.fi:stä sanaston *Rakennetun ympäristön pääsanasto* (`https://iri.suomi.fi/terminology/rakymp/`) käyttöehdot (esim. CC BY 4.0) ja kirjaa ne tähän. Vasta sitten sanaston JSON-LD-vienti (tallennettu 12.12.2026 kansioon `kaavamaaraysavustaja_testailua`) voidaan lisätä julkiseen säilöön hakusanojen lähteeksi. | vaihe 4 (palaute T-28, H1) | tehty 12.12.2026: Yhteentoimivuusalustan sisältöjä saa ladata omaan käyttöön ilman käyttöoikeuksien hakemista; säilöön vain hakuun tarvittavat termit lähdeviitteineen | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1 |
| T-30 | **Kokeile yhtä tallennuspainiketta (H2)** versiolla 0.7.3: ratkaise tulkintakysymyksiä tekstimuunnoksessa ja kaavan näkymässä painikkeella *Tallenna ratkaisu* (myös vaihtoehdolla *Valitsen kaavamääräyslajin itse*). Kirjaa, onko tilarivi selvä ja siirtyykö kortti oikeaan seuraavaan kysymykseen. | vaihe 4 (palaute T-28, H2) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H2; käyttöohje luku 7 |
| T-31 | **Kokeile puuttuvaa kirjaintunnusta (H3)** versiolla 0.7.5 kaavan näkymässä ilman asetustiedoston tunnuksia: yhteenvedon *Anna puuttuvat kirjaintunnukset (N)*, Ehdotus-välilehden korostettu rivi ja ehdotus perusteineen, *Tallenna*, taulukon *Käytä ehdotuksia* ja Muokkaa-välilehden tunnus. Kirjaa, ovatko ehdotukset (esim. liitteen 4 rivi) oikeita ja onko selvää, että tunnus koskee kaikkia saman otsikon ryhmiä. | vaihe 4 (palaute T-28, H3) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H3; käyttöohje luku 7, *Kirjaintunnukset kaavan näkymässä* |
| T-32 | **Kokeile asetusten vientiä ja tuontia (H4)** versiolla 0.7.6 (ohje alla): vie testikaavan asetukset, tuo ne tyhjään näkymään rasteilla, tuo pelkät kirjaintunnukset toiseen kaavaan (ristiriita ja tuntematon otsikko) ja aja viety tiedosto `kma kaava` -komennolla. Kirjaa, onko yhteenveto selvä ja jäävätkö omat valinnat voimaan. | vaihe 4 (palaute T-28, H4) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H4; käyttöohje luku 7, *Asetukset tiedostosta* |
| T-33 | **Kokeile keskeneräisen työn säilymistä (H6)** versiolla 0.7.8 (ohje alla): *Tallenna* ja *Tallenna nimellä…* työkalurivillä, QGISin sulkeminen ilman tallennusta (kysymys ja *Peruuta*), QGIS suljettuna väkisin Tehtävienhallinnasta ja uudelleen avattuna (palautus ja *Jatka*), QGIS-projektin tallennus ja uudelleenavaus (muunnosprojekti tarjotaan) sekä QGIS-projektin vaihto. Kirjaa, olivatko kysymykset selviä ja oikeaan aikaan. | vaihe 4 (palaute T-28, H6) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H6; käyttöohje luvut 9 ja 11 |
| T-38 | **Tarkista Rakennetun ympäristön pääsanaston kytkentä (H1)**: avaa `lahtoaineistot/sanastot/koodit_rakymp.yaml` (31 koodia, 47 käsitettä), poista väärät käsitteet ja synonyymit (esim. *kanala* koodille *Kanava*, *ydinvoimala* koodille *Aurinkovoimala-alue*), merkitse `tarkistettu: <päivä>` ja `tarkistaja: <yksikkö>`, ja aja `python tools\build_knowledge.py`. Vasta sitten synonyymit (esim. *loma-asunto*) tulevat hakuun. Ohje tiedoston alussa. | vaihe 4 (palaute T-28, H1) | tehty 13.12.2026: tarkistettu muutoksitta; merkintä ja tietopohja TP-2026.12-5 tekoälyn tekemänä | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1 |
| T-39 | **YSO-kytkentä (H1)**: tarkista YSOn lisenssi Finton sivulta (<https://finto.fi/yso/fi/>, odotus CC BY 4.0), aja `python tools\link_terms.py yso` (tekoälyn verkkohaku Fintoon estettiin 13.12.2026; ensin `--kuiva` näyttää haut), tarkista `lahtoaineistot/yso/koodit_yso.yaml` kuten T-38 ja rakenna tietopohja. Jos työkalu kaatuu (Finton vastauksen muoto tarkistamatta), liitä virheilmoitus. | vaihe 4 (palaute T-28, H1) | tehty 13.12.2026: lisenssi CC BY 4.0 tarkistettu, työkalu ajettu (96 koodia, 273 käsitettä), kytkentä tarkistettu (kahdelle koodille `kasitteet: []`); merkintä ja tietopohja TP-2026.12-6 tekoälyn tekemänä | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1; `tools/link_terms.py` |
| T-40 | **Kokeile kaavamääräyslajin hakua (H1)** versiolla 0.8.5 (pääsanaston ja YSOn synonyymit sekä alakoodit hakutuloksissa): kaavan näkymän K5-kortissa *Valitsen kaavamääräyslajin itse* → ehdotukset otsikon perusteella; hae "loma", "RA", "työpaikka", "keskuspuisto"; Muokkaa-välilehden *Lisää kaavamääräys*. Kirjaa, löytyikö oikea koodi ja onko osuman syy ymmärrettävä. | vaihe 4 (palaute T-28, H1) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1; käyttöohje luku 7 |
| T-41 | **YSO-kytkentä uudelleen korjatulla työkalulla (H1)**: aja `python tools\link_terms.py yso --korvaa`. Työkalu ei enää kytke yläkäsitettä alakäsitteen kautta (esim. *erityisalueet* koodille Hautausmaa), ja alakäsitteet ovat omassa kentässään `alakasitteet`. Tarkista tiedosto `lahtoaineistot/yso/koodit_yso.yaml` uudelleen. Komento `git diff lahtoaineistot/yso/koodit_yso.yaml` näyttää muutokset edelliseen tarkistettuun versioon; myös aiemmat poistosi on tehtävä uudelleen. Kerro tekoälylle, niin se merkitsee tarkistuksen ja rakentaa tietopohjan. Siihen asti käytössä on edellinen tarkistettu tiedosto. | vaihe 4 (palaute T-28, H1) | tehty 13.12.2026: ajettu ja tarkistettu; tietopohja TP-2026.12-7 tekoälyn tekemänä | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1; `tools/link_terms.py` |
| T-42 | **Kysy kaavoittajalta: liittyvät kaavamääräyslajit otsikoille (H1)**. Ehdotetaanko otsikolle *elinkeinojen alue* myös *palvelujen aluetta*, ja onko muita vastaavia otsikko–kaavamääräyslaji-pareja? Haku näyttää jo koodiston alakoodit: haku "työpaikka" näyttää työpaikkojen alueen alla toimitilojen alueen ja sen alla palvelujen alueen. Otsikon perusteella tehdyt ehdotukset eivät näytä alakoodeja. Jos kaavoittaja haluaa parin ehdotuksiin, tekoäly lisää sen hakusanastoon (`knowledge/rules/sanasto_v1.yaml`, `hakusanat`), esim. *elinkeinojen alue* → `palvelujenAlue`. | vaihe 5 (kaavoittajat) | avoin | [suunnitelma_palaute_T28.md](suunnitelma_palaute_T28.md) H1 |
| T-43 | **Ilmoita Sykelle peittävyystarkistuksen havainnoista GH-01 ja GH-02** (Ryhdin tuki tai Syken yhteyshenkilö): yleiskaavassa (kaavalaji 21) moniosainen aluevaraus saa peittävyysvirheen (`req-geom-spatialplan-area-reservation-cover`), vaikka aluevaraukset peittävät kaava-alueen, ja samat aluevaraukset hylätään tai hyväksytään kohteiden järjestyksen mukaan. Kysy samalla, onko toleranssi tarkoituksella 1 cm (sääntöjen kuvaus: 0,5 mm) ja onko tarkoitus, ettei sääntöä sovelleta vaiheyleiskaavaan. Mainitse myös GH-03 (14.12.2026): kun yksikin geometria on virheellinen, Syke palauttaa vain kelvollisuusvirheen eikä tarkista topologiaa (`python tools\record_syke_geometry.py`, vastaukset `tests\data\syke_geometria\`). Tekoäly valmistelee viestin ja toistettavat esimerkit (`python tools\syke_toleranssikoe.py --kaavalaji 21 --tapaukset jarjestys` ja `--tapaukset moniosainen`; pyynnöt ja vastaukset `work\t26\`). Kirjaa vastaus tähän. | osa 4C (ei estä toteutusta) | avoin | [suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md) luku 2; `knowledge/ryhti/geometria.yaml` |
| T-44 | **Päätä osan 4C kysymykset K-1–K-10** (suositukset suunnitelman luvussa 11): peittävyys vaiheyleiskaavassa, toleranssi, moniosainen aluevaraus, vientijärjestys, kytketty GeoPackage, välilehti ja ajoitus, komentorivi, osa-alueet ilman aluevarausta, tarkistustason säilyvyys ja kelvottomien geometrioiden korjaus. | ennen osaa 4C-1 | tehty 14.12.2026: suositukset K-1–K-9 hyväksytty; K-10: viejä korjaa käyttäjän hyväksynnällä, ja ohjeeksi QGISin työkalut käsin korjaamiseen | [suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md) luku 11 |
| T-45 | **Kokeile geometriatarkistusta QGISissa** (osa 4C-2, versio 0.9.1; ohje alla): tahallaan rikottu testikaava ja testiaineisto yleiskaavana. Kirjaa, löytyivätkö virheet, pystyitkö paikantamaan ne kartalla ja olivatko viestit ymmärrettäviä. | osa 4C-2 | tehty 15.12.2026 (versio 0.9.1): kokeiltu ohjeen mukaan, toimi hyvin; ei korjattavaa | ohje alla; [suunnitelma_kaavasuunnitelma_4c_geometria.md](suunnitelma_kaavasuunnitelma_4c_geometria.md) luvut 5 ja 8 |
| T-46 | **Päätä yleismääräysten kysymykset K-1–K-9** (suositukset suunnitelman luvussa 6): lähde (aluerajaustason kentät vai erillinen taulu), pilkkominen, puuttuva otsikko, kenttien arvaus, muokkaus, osaa alueista koskeva kysymys, kaavakohdepohjat, testiaineisto ja ryhmänumerot. Kerro myös, voitko toimittaa testikaavan todelliset yleismääräykset (K-8) ja saako ne julkaista säilössä. | ennen osaa Y1 | tehty 15.12.2026: suositukset K-1–K-9 hyväksytty | [suunnitelma_yleismaaraykset_paikkatietoaineistosta.md](suunnitelma_yleismaaraykset_paikkatietoaineistosta.md) luku 6 |
| T-47 | **Kokeile yleismääräyksiä QGISissa** (osa Y2, versio 0.10.1; ohje alla): testikaava yleismääräyksineen telakassa ilman kehittäjää. Kirjaa, löytyivätkö kentät, oliko rivi *Yleismääräys* selvä ja tuliko vientiin oikea ryhmä. | osa Y2 | odottaa | ohje alla; käyttöohjeen luku *Yleismääräykset aluerajaustasolta* |
| T-49 | **Päätä teemoittaisen lähtöaineiston kysymykset K-1–K-13** (suositukset suunnitelman luvussa 12): tunnistus tason nimestä, pääteema, aluevaraus ilman paria pääteemassa, kopio jolla on eri määräys, kopioiden toleranssi, eroavat rajaukset, yleismääräykset teemoittain, kaavamääräysryhmän kansalliset teemat, teema ilman koodia, vaihe *1 Tasot* teemataulukoksi, asetustiedosto, testiaineisto ja kaavakohdepohjat. Aineiston rakenne P-1–P-4 on päätetty 15.12.2026. | ennen osaa T1 | tehty 15.12.2026: suositukset hyväksytty, tarkennukset K-1 (käyttäjä valitsee teemat, kohdetyyppi tason nimestä), K-8 (Tampereen teema voi olla useita kansallisia teemoja) ja K-12 (synteettinen aineisto kehityskoneella, todellinen toisella koneella) | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luku 12.1 |
| T-50 | **Toimita Tampereen vaiheyleiskaavan luonnosaineiston tasojen nimet ja kentät**: tasojen nimistä tunnistettavat kohdetyypit, kenttien nimet (myös *yleismaaraykset*) ja teemat. | ennen osaa T1 | tehty 15.12.2026: kohdetyyppi tason nimestä (*aluevaraukset*, *taydentava*, *viiva*, *piste*), teemat valitsee käyttäjä, yleismääräykset kentässä *yleismaaraykset*. Rajaustason tunniste (*rajaus*) ja otsikko- ja tekstikenttien nimet tarkistetaan todellisella aineistolla (T-52); telakassa ne voi valita itse | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luvut 2.2 ja 4.2 |
| T-51 | **Kokeile monen teeman synteettistä testikaavaa QGISissa** (osa T2, kehityskone): luo teemat, tarkista tunnistetut kohdetyypit ja pääteema, valitse kansalliset kaavoitusteemat, kokoa, tarkista kopiot kartalla ja vie. Kirjaa, oliko teemataulukko selvä ja tunnistuivatko tasot oikein. | osa T2 | **voi alkaa** (0.11.1, 16.12.2026). Ohje: avaa QGIS ja lisää tiedostojen `tests/data/teemat/kaupunkirakenne.gpkg`, `viherverkko.gpkg` ja `liikennejarjestelma.gpkg` kaikki tasot; telakka → *Kaava aineistosta* → *1 Tasot* → *+ Uusi teema…* kolmesti (nimet Kaupunkirakenne, Viherverkko, Liikennejärjestelmä; rastita kunkin tiedoston tasot); *Kansalliset* (Kaupunkirakenne 01 ja 02, Viherverkko 17 ja 18, Liikennejärjestelmä 12) tai *Tuo asetukset…* tiedostosta `teemat_asetukset.yaml`; *Kokoa kaavamääräykset* (odotus: 38 kaavakohdetta 45 lähdekohteesta, ★ Kaupunkirakenne, yleismääräysrivi jokaiselle teemalle); valitse ryhmä KESKUSPUISTOVERKOSTO, niin kohteet ja kopiot valitaan kartalla; *Muunna ja tarkista*, ratkaise kysymykset ja vie (*6 Vienti*, valinnaisesti Syke). Kokeile myös rikottua aineistoa `tests/data/teemat/rikottu/` (*Tuo asetukset…* tiedostosta `teemat_rikottu_asetukset.yaml`, Aineiston huomiot). Käyttöohje: *Aineiston teemat* | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luvut 5 ja 10; [kayttoohje.md](kayttoohje.md) *Aineiston teemat* |
| T-52 | **Muunna Tampereen vaiheyleiskaavan luonnosaineisto toisella koneella** (osa T2): asenna lisäosan zip-paketti (`tools\package_plugin.py`) koneelle, jossa todellinen aineisto on, vie kaava ja tarkista se Sykellä. Kirjaa ilman aineistoa: tason nimet, joiden kohdetyyppiä ei tunnistettu, rajaustason ja kenttien nimet, kopioiden ja aineiston huomiot sekä Syken tulos. | T-51:n jälkeen | **voi alkaa** (0.11.1, 16.12.2026): zip `work\kaavamaaraysavustaja-0.11.1.zip` (tietopohja mukana). Asenna QGISissa *Lisäosat → Hallitse ja asenna → Asenna zip-tiedostosta*, lisää teemakarttojen tasot, tee teemat kuten T-51:ssä (rooli tunnistetaan tason nimestä, muuten valitse), valitse kentät rivillä *Kentät (kaikki tasot)* ja rajaussolun *Kentät…*, kokoa, muunna, vie ja tarkista Sykellä (API-avain *API-avaimet…*) | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luvut 9 ja 10 |
| T-53 | **Päätä hajautetun työn kysymykset K-14–K-20** (suositukset suunnitelman luvussa 12.2): mitä yhdistetään, yhteiset asetukset, sama kaavamääräys eri tavoin muunnettuna, muiden teemojen aluevaraukset teemaprojektissa, lähdetasot yhdistäessä, teemaprojektin tarkistus ja ryhmien avaimet. | ennen osaa T1 (K-20) ja T3 | tehty 15.12.2026: K-14, K-17 (muun teeman aluevaraustaso mukana tavallisesti), K-18, K-19 ja K-20 suosituksen mukaan, K-15 b (ei yhteisiä asetuksia), K-16 b (eroista kysytään aina); ADR-0028 | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luvut 4.11 ja 12.2 |
| T-54 | **Kokeile teemaprojektien yhdistämistä** (osa T3): ensin synteettisillä teemaprojekteilla kehityskoneella, sitten toisella koneella todellisella aineistolla. Tee roolit vaihdellen kaksi teemaprojektia (kaavasuunnittelijana) ja yhdistä ne (paikkatietoasiantuntijana). Kirjaa, olivatko teemaprojektin tekeminen, erojen kortit ja *Päivitä yhdistelmä* selviä ja hyväksyikö Syke yhdistetyn kaavan. | osa T3 | rajattu pois 17.12.2026: korvautuu roolien paneelien kokeilulla T-56 (paneelisuunnitelman K-10 a). Ohje alla kohdassa *T-54: teemaprojektien yhdistäminen* jää nykyisen käyttöliittymän (0.12.0) kuvaukseksi | [suunnitelma_teemoittainen_lahtoaineisto.md](suunnitelma_teemoittainen_lahtoaineisto.md) luvut 4.11 ja 10 |
| T-55 | **Päätä roolien paneelien kysymykset K-1–K-11** (suositukset suunnitelman luvussa 11): paneelien määrä ja tekstimuunnos, yhden tekijän kaava, kysymykset ja muokkaus teemaprojektissa, kokoajan muokkausoikeus, palaute teemaprojekteille, teemaprojektien löytäminen, *Kokoa uudelleen* kokoamisessa, teemaprojektin kaavan tiedot, luovutus ja valmius, avoin kokeilu T-54 sekä paneelien nimet. | ennen osaa R1 | tehty 17.12.2026: kaikki suositukset hyväksytty (K-4 b: kokoaja korjaa ryhmiä vain poikkeuksena, korjaus palautteeseen; K-10 a: T-54 korvautuu T-56:lla); ADR-0029 | [suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md](suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md) luku 11 |
| T-56 | **Kokeile roolien paneeleja** (osat R2–R4): ensin synteettisillä teemaprojekteilla kehityskoneella, sitten toisella koneella todellisella aineistolla. Tee kaavasuunnittelijana paneelissa *Teemaprojekti* kaksi teemaprojektia ja luovuta ne, ja kokoa ne paikkatietoasiantuntijana paneelissa *Kaavan kokoaminen* (molemmat paneelit auki yhtä aikaa). Kirjaa, olivatko valmiusrivi, luovutus, teemaprojektien luettelo, erojen kortit, palaute ja *Päivitä yhdistelmä* selviä ja hyväksyikö Syke kootun kaavan. | osat R3–R4 | palaute annettu 20.12.2026 (0.13.2); korjaukset S1–S6 tehty ([suunnitelma_korjaukset_t56.md](suunnitelma_korjaukset_t56.md)). **Voi jatkua** versiolla 0.15.2 (korjattu: *Kaavan nimi puuttuu* käsin tehdyillä teemoilla, 0.15.1; PostGIS-tasot teemataulukossa, 0.15.2; Syken avaimen Testaa, 0.15.3; Syken ympäristön valinta, 0.15.4): ohje alla kohdassa *T-56: roolien paneelit* | [suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md](suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md) luvut 5 ja 9 |
| T-57 | **Päätä korjaussuunnitelman kysymykset K-1–K-10** (suositukset suunnitelman luvussa 4): sääntöjen tunnukset näkyvissä, jo lisättyjen tasojen ryhmät, geometrian automaattinen tarkistus, avustajan tarkistuksen nimi, teemaotteen uusi nimi, kirjaintunnuksen muokkauspaikka, palautetiedosto, päivämäärä tiedostonimissä, raportti kokoajan viennissä ja luovutus tallennuksen kautta. | ennen osaa S1 | tehty 20.12.2026: kaikki suositukset hyväksytty; ADR-0030 | [suunnitelma_korjaukset_t56.md](suunnitelma_korjaukset_t56.md) luku 4 |
| T-58 | **Tarkista PostGIS-aineistolla tallennetut tiedostot**: versiot 0.15.0–0.15.1 tallensivat tietokantatason yhteysmerkkijonon sellaisenaan teemaprojektiin (`*.kma.json`), asetustiedostoon (`*.yaml`) ja palautustiedostoon (`%APPDATA%\QGIS\QGIS3\profiles\default\kaavamaaraysavustaja\palautus\`). Jos QGISin tietokantayhteyteen on tallennettu käyttäjätunnus ja salasana (ei authcfg-tunnistautumista), ne voivat olla tiedostoissa. Hae tiedostoista sanaa `password`. Jos sitä löytyy, avaa tiedosto versiolla 0.15.2 ja tallenna se uudelleen, tai poista se. Jos tiedosto on ollut jaetussa kansiossa tai muiden nähtävillä, vaihda tietokannan salasana. Älä lähetä tiedostoja eteenpäin ennen tarkistusta. | ennen kuin jaat T-56:n tiedostoja | odottaa | [ADR-0030](adr/0030-korjaukset-kokeilun-t56-perusteella.md) *Korjaus 0.15.2* |
| T-59 | **Syken API-avain toisella koneella**: Syke-tarkistus antoi HTTP 401 (kokeilu T-56, B). Syy (käyttäjä 20.12.2026): avain oli tehty tuotantoympäristön portaalissa (`api-developer.ymparisto.fi`), kun lisäosa käytti testiympäristöä. Asenna 0.15.4 ja avaa *API-avaimet…*. Joko tallenna avain riville *Syke Ryhti, tuotantoympäristö*, valitse *Syken validoinnissa käytetään: Tuotantoympäristö* ja paina sen rivin **Testaa**, tai tee avain testiympäristön portaalissa (`api-test-developer.ymparisto.fi`) ja tallenna se testiympäristön riville. Kirjaa Testaa-painikkeen viesti (ilman avainta) ja kumpaa ympäristöä käytät. | ennen T-56:n Syke-tarkistusta | syy selvitetty, kokeilu odottaa | [käyttöohje](kayttoohje.md) luku 2; [ADR-0030](adr/0030-korjaukset-kokeilun-t56-perusteella.md) *Korjaukset 0.15.3 ja 0.15.4* |
| T-60 | **Päätä kokeiluhuomioiden (0.15.2) suunnitelman kysymykset K-1–K-4** (suositukset suunnitelman luvussa 5): *Tila*-rivin nimi ja arvot, kaavasuunnittelijalle näkyvät linjaukset (perus, lisää, piilo), oletuksen muutos avoimissa paneeleissa ja milloin tekstin jaon kortti tulee. Pääkohdat päätetty 21.12.2026: telakan nimi Tekstimuunnos, L-02 pois telakasta, L-03 ryhmäkohtaisesti, yhteinen Linjaukset-ikkuna. | ennen osaa U1 | tehty 21.12.2026: kaikki suositukset hyväksytty; ADR-0031 | [suunnitelma_kokeiluhuomiot_0_15_2.md](suunnitelma_kokeiluhuomiot_0_15_2.md) luku 5 |
| T-61 | **Kokeile kokeiluhuomioiden 0.15.2 muutoksia** (versio 0.16.1): paneelin nimi *Tekstimuunnos*; *1 Syöte* -välilehden *Määräyksen lähde* ja sen *Vaikutus*-rivi sekä *Määräystyyppi*; valikon ja työkalupalkin **Linjaukset…** (näkyvät linjaukset, *Lisää*, *Palauta suositukset*, oletus myös paneelissa *Teemaprojekti*, kysymys avoimesta muunnoksesta oletusta muutettaessa); kortti *Tekstin jako* ryhmälle, jonka tekstissä on vähintään kaksi kappaletta. Kirjaa, ovatko nimet ja vaikutukset selviä ja onko jaon valinta kätevä. | 0.16.1 | osittain tehty 22.12.2026: huomiot suunnitelmassa [suunnitelma_kokeiluhuomiot_0_16_1.md](suunnitelma_kokeiluhuomiot_0_16_1.md). Avoin: *Linjaukset…*-ikkuna ja kortti *Tekstin jako*, joista huomioissa ei ollut mainintaa | [suunnitelma_kokeiluhuomiot_0_15_2.md](suunnitelma_kokeiluhuomiot_0_15_2.md); [käyttöohje](kayttoohje.md) luvut 3, 4 ja 7 |
| T-62 | **Päätä kokeiluhuomioiden (0.16.1) suunnitelman kysymykset K-1–K-5** (suositukset suunnitelman luvussa 5): pienimmän tekstin koko, teeman Ryhti-JSON kokoajalla, laajuuden oletus Tekstimuunnoksessa, kehittämisvyöhyke-vaihtoehto ja järjestys. Kommentoi myös *Määräyksen lähde* -valinnan selitystä. Tarkista nykyisistä teemaprojekteista, ettei tekstikenttänä ole `kuvaus_teksti` (*1 Teemat* → *Kentät…*). | ennen osaa A (0.16.2) | tehty 22.12.2026: kaikki suositukset hyväksytty; ADR-0032. *Määräyksen lähde* -selityksen kommentti odottaa | [suunnitelma_kokeiluhuomiot_0_16_1.md](suunnitelma_kokeiluhuomiot_0_16_1.md) |
| T-63 | **Suunnittelutehtävä: kaavamääräysryhmän näkymä** (Teemaprojekti, *3 Muunnos* → *Kysymykset ja muokkaus*, tekstilaatikko, jossa ovat ryhmän rakenne ja lähdeteksti). Kaavasuunnittelijan tärkein näkymä muunnoksessa: suunnitellaan mahdollisimman käytettäväksi. Tekoäly tekee suunnitelman, kun pyydät; kerro silloin, mitä tietoa tarvitset ensimmäisenä ja mitä et tarvitse lainkaan. | ajankohta avoin | odottaa pyyntöä | [suunnitelma_kokeiluhuomiot_0_16_1.md](suunnitelma_kokeiluhuomiot_0_16_1.md) luku 4 |
| T-64 | **Suunnittelutehtävä: kaavamääräyslajin haku** (kysymyskortti ja *Lisää kaavamääräys*). Lähtökohtia: mitä merkintä *aluevaraus* tarkoittaa, hakutulosten rajaus kohdetyypin mukaan (aluevaraus, osa-alue, viiva, piste) ja koodin kuvauksen näyttäminen. Tekoäly tekee suunnitelman, kun pyydät. | pyydetty 22.12.2026 | tehty 22.12.2026: suunnitelma hyväksytty (T-66), toteutus ADR-0033 | [suunnitelma_kaavamaarayslajin_haku.md](suunnitelma_kaavamaarayslajin_haku.md) |
| T-65 | **Kokeile kokeiluhuomioiden 0.16.1 muutoksia** (versio 0.19.0). *Teemaprojekti*: (1) tallennus- ja avausikkunat ja viimeksi käytetty kansio; (2) kohteen nimi kentästä `paikan_nimi_julkinen` ja `kuvaus_teksti` taustakuvauksena; tarkista, ettei `kuvaus_teksti` ole tekstikenttänä (*1 Teemat* → *Kentät…*); (3) HTML-merkinnät pois teksteistä; (4) aluevaraus ilman pääkäyttötarkoitusta jää avoimeksi, ja kehittämisvyöhykkeen valinta tekee rakenteen; (5) *4 Tarkistus*: Sykestä kaavamääräysten havainnot, muista vain määrä; (6) *5 Luovutus*. *Kaavan kokoaminen*: *4 Tarkistus* → *Ryhti-JSON* ja *Vie teeman Ryhti-JSON…*. Molemmat: **Näytä kansallinen kaava kartalla**; ovatko tyylit hyödyllisiä ja harmaiden syyt selviä. Kommentoi myös *Määräyksen lähde* -valinnan selitystä. | 0.19.0 | avoin; ensimmäiset huomiot 23.12.2026 (päivämäärä nimiehdotuksissa, vihje *Lisää teemaprojekteja…*) korjattu versiossa 0.20.2, jatka sillä | [käyttöohje](kayttoohje.md) luku 7; [ADR-0032](adr/0032-kokeiluhuomiot-0-16-1.md) |
| T-66 | **Päätä kaavamääräyslajin haun suunnitelman kysymykset K-1–K-5** (suositukset suunnitelman luvussa 6): muulle geometrialle kuuluvat koodit, kuvauksen paikka, tarkemmat koodit osuman alla, puuttuvien sanojen lisäys ja lista ilman hakua. Kirjaa myös sanoja, joilla itse hakisit, erityisesti jos haku ei löytänyt niitä (T-40). | ennen osaa S1 | tehty 22.12.2026: suositukset hyväksytty | [suunnitelma_kaavamaarayslajin_haku.md](suunnitelma_kaavamaarayslajin_haku.md) luku 6 |
| T-67 | **Tarkista ehdotetut hakusanat** (42 sanaa) kaavamääräyslajin hakuun: kerro, mitkä rivit poistetaan tai muutetaan, erityisesti huomautuksilla *tulkinta* ja *lähin*. Lisää sanoja, joilla itse hakisit. Sanat eivät ole käytössä ennen tarkistusta (K-4). | milloin sopii | tehty 22.12.2026: kaikki 42 sanaa hyväksytty, käytössä 0.20.1 | [suunnitelma_kaavamaarayslajin_haku.md](suunnitelma_kaavamaarayslajin_haku.md) luku 7 |
| T-68 | **Kokeile uutta kaavamääräyslajin hakua** (0.20.1, uudet hakusanat mukana) kysymyskortissa ja Muokkaa-välilehdellä: 1) hae viittä oman kaavasi kohdetta omilla sanoillasi ja kirjaa sanat, joilla oikea koodi ei löytynyt; 2) hae kirjaintunnuksella (esim. A, VP); 3) avaa pisteen tai viivan kysymys: ovatko sopivat koodit ensin, ja löysitkö tarvittaessa koodin osasta *Koodiston mukaan muulle geometrialle*; 4) riittääkö kuvausalue listan alla, ja ovatko *Tarkempia koodeja* ja koodiston ryhmät helppoja avata. Korvaa tehtävän T-40 haun osalta. | milloin sopii | avoin | [ADR-0033](adr/0033-kaavamaarayslajin-haku.md), [käyttöohje](kayttoohje.md) |
| T-69 | **Päätä kokeiluhuomioiden (0.20.2) suunnitelman kysymykset K-1–K-4** (suositukset suunnitelman luvussa 4): missä kohteen tyyppi kysytään, missä paneeleissa tulkintakysymykset siirtyvät Ehdotus-välilehdelle, Ryhti-JSON-välilehden nimi ja Teemaprojektin *vain asetukset* -toimintojen nimet. | ennen osaa A (0.20.3) | tehty 23.12.2026: suositukset hyväksytty; ADR-0034 | [suunnitelma_kokeiluhuomiot_0_20_2.md](suunnitelma_kokeiluhuomiot_0_20_2.md) luku 4 |
| T-70 | **Kokeile versiota 0.21.0** Tekstimuunnoksessa ja yhdessä teemaprojektissa: 1) muunna merkintä *Kaupunkirakenteen kannalta merkittävä liikenteen kokoojakatu ja joukkoliikenteen laatukäytävä*, valitse tyypiksi viiva ja lajiksi Liikennealue: ryhmään ei saa tulla pääkäyttötarkoitusta; 2) onko kysymyksille ja ryhmän tiedoille riittävästi tilaa *Ehdotus*-välilehdellä, ja helpottaako koko korkeus muokkausta; 3) löytyykö kielimalli ikkunasta *Asetukset…*, ja onko *Muunna*-painikkeen yllä oleva rivi riittävä; 4) ovatko *Tekniset tiedot* ja *Arhon kaavakohdepohjat* selkeitä nimiä. | milloin sopii | avoin | [ADR-0034](adr/0034-kokeiluhuomiot-0-20-2.md), [käyttöohje](kayttoohje.md) |
| T-71 | **Päätä kokeiluhuomioiden (0.21.0) suunnitelman kysymykset K-1–K-5** (suositukset suunnitelman luvussa 5): milloin kenttä *lahtoaineisto_teksti* on kirjaintunnuksen oletus, onko *Vain sanallinen määräys* suositus, miten puuttuva sanallisen määräyksen laji korjataan Ehdotus-välilehdellä sekä listan ja tekstialueen otsikot. Kerro samalla pari esimerkkiarvoa kentästä *lahtoaineisto_teksti*, jos siinä on muutakin kuin tunnuksia. | ennen osaa A (0.21.1) | tehty 23.12.2026: suositukset hyväksytty, K-1 tarkennettu (kenttä *karttamerkinta_teksti*, arvo kerrallaan) | [suunnitelma_kokeiluhuomiot_0_21_0.md](suunnitelma_kokeiluhuomiot_0_21_0.md) luku 5 |
| T-72 | **Kokeile kokeiluhuomioiden 0.21.0 muutoksia, osa A** (versio 0.21.1), Teemaprojekti *3 Muunnos* → *Kysymykset ja muokkaus*: ryhmän valinta avaa *Ehdotus*-välilehden, kysymykset alkavat yläreunasta ja otsikko pysyy näkyvissä, sääntötarkistus on heti rakenteen jälkeen ja valittu sanallisen määräyksen laji lisätään heti. Kerro, ovatko otsikot *Kaavamääräysryhmät* ja *Valittu kaavamääräysryhmä* selkeät. | 0.21.1 jälkeen | avoin | [suunnitelma_kokeiluhuomiot_0_21_0.md](suunnitelma_kokeiluhuomiot_0_21_0.md) luku 4 A |
| T-73 | **Kokeile versiota 0.22.0** teemaprojektissa, jonka tasolla on kenttä *karttamerkinta_teksti* tai *lahtoaineisto_teksti*: 1) onko kenttä valmiiksi *1 Teemat* → *Kentät* → *Kirjaintunnus*, ja kertooko aineiston huomio oikein, montako tunnusta luettiin ja mitä ohitettiin (jos arvo tulkittiin väärin, kirjaa se); 2) valitse puuttuva sanallisen määräyksen laji *Ehdotus*-välilehden kortilla ja kokeile virheen linkkiä *Korjaa →*; 3) onko kortin teksti pelkästä sanallisesta määräyksestä selkeä viivalla, osa-alueella ja aluevarauksella. Aiemmin tallennettuun teemaprojektiin valitse kenttä itse. | 0.22.0 jälkeen | avoin | [ADR-0035](adr/0035-kokeiluhuomiot-0-21-0.md), [käyttöohje](kayttoohje.md) luvut 6–7 |
| T-74 | **Päätä kokeiluhuomioiden (0.22.0) suunnitelman kysymykset K-1–K-5** (suositukset suunnitelman luvussa 6): *Keskeytä*-painikkeen paikka, luetaanko tasot uudelleen ratkaisua tallennettaessa, pienaakkostunnuksen (esim. *km*) suositus, usean kohdistuksen valinta kortilla ja koskeeko yläosan laatikko myös paneelia *Kaavan kokoaminen*. Kerro samalla, ovatko tasosi tietokannasta ja kauanko *Tallenna ratkaisu* suunnilleen kestää. | ennen osaa A (0.22.1) | tehty 23.12.2026: suositukset hyväksytty; tasojen tietolähde ja tallennuksen kesto kysytään tehtävässä T-76 | [suunnitelma_kokeiluhuomiot_0_22_0.md](suunnitelma_kokeiluhuomiot_0_22_0.md) luku 6 |
| T-75 | **Kokeile versiota 0.22.1** teemaprojektissa, jossa oli toistuvia virheitä: 1) jääkö vaiheille riittävästi tilaa, kun yläosa sulkeutuu, ja sulkeutuuko se sopivassa kohdassa; 2) onko virheen teksti ymmärrettävä ja näkyykö jossain vielä tunnuksia kuten *u007* (kirjaa paikka); 3) viekö *Tulokset*-välilehden *Korjaa →* kohtaan, jossa virheen voi korjata. | 0.22.1 jälkeen | osittain tehty 23.12.2026: virheiden tekstilaatikko on paljon parempi kuin ennen. Avoin: yläosan sulkeutuminen ja *Korjaa →*, joista huomioissa ei ollut mainintaa | [ADR-0036](adr/0036-kokeiluhuomiot-0-22-0.md), [käyttöohje](kayttoohje.md) luku 7 |
| T-76 | **Kokeile versiota 0.23.0** teemaprojektissa, jossa on täydentäviä aluekohteita: 1) löytyykö osa-alueelle (esim. *km*) sopiva kaavamääräyslaji kortilta; 2) onko *Kohdistus käyttötarkoituksiin* ymmärrettävä ja tarvitaanko sitä; 3) kerro, luetaanko tasot tietokannasta vai tiedostosta ja minkä keston tilarivi näyttää: *Ratkaisu tallennettu (… s)*; 4) onko haittaa siitä, että tasolla tehty muutos tulee mukaan vasta, kun kaava muunnetaan uudelleen. | 0.23.0 jälkeen | osittain tehty 23.12.2026: *Tallenna ratkaisu* on riittävän nopea, joten kohtaa 3 ei enää tarvita. Avoin: kohdat 1, 2 ja 4 | [ADR-0036](adr/0036-kokeiluhuomiot-0-22-0.md), [käyttöohje](kayttoohje.md) luku 7 |
| T-77 | **Päätä kokeiluhuomioiden (0.23.0) suunnitelman kysymykset K-1–K-4** (suositukset suunnitelman luvussa 4): siirtymispainikkeen paikka, hierarkian esitys hakutuloksessa, laatikoiden sulkeutuminen haun avautuessa ja missä paneeleissa muutokset tulevat käyttöön. | ennen osaa A (0.23.1) | tehty 23.12.2026: suositukset hyväksytty; ADR-0037 | [suunnitelma_kokeiluhuomiot_0_23_0.md](suunnitelma_kokeiluhuomiot_0_23_0.md) luku 4 |
| T-78 | **Kokeile versiota 0.23.1** teemaprojektissa: 1) ovatko *Tulokset*-välilehden **Vinkki**-rivit neuvoja (kirjaa rivit, jotka eivät auta) ja huomaatko **avoimet tulkintakysymykset**; 2) löytyykö seuraava vaihe painikkeista *Siirry … →*; 3) riittääkö tila, kun suljet laatikot *Kaavamääräysryhmät* ja *Valittu kaavamääräysryhmä*, vai pitäisikö niiden sulkeutua itsestään haun avautuessa; 4) onko kysymys tallentamattomista muokkauksista selvä. | 0.23.1 jälkeen | avoin | [ADR-0037](adr/0037-kokeiluhuomiot-0-23-0.md), [käyttöohje](kayttoohje.md) luvut 6 ja 7 |
| T-79 | **Kokeile versiota 0.24.0** teemaprojektissa: 1) auttaako **hierarkia** hakutulosten alla ja kuvauksen linkeissä valitsemaan oikean lajin (kirjaa haut, joissa polku on liian pitkä); 2) luovuta projekti tavalliseen kansioosi: näkyykö *Tallennetaan luovutusta…* heti, ja kirjaa **kesto** valmis-riviltä ja se, jumittuuko QGIS yhä. | 0.24.0 jälkeen | avoin | [ADR-0037](adr/0037-kokeiluhuomiot-0-23-0.md), [käyttöohje](kayttoohje.md) luku 7 |

### T-28: kaava testiaineistosta QGISissa

1. Päivitä lisäosa versioon 0.7.0 ja käynnistä QGIS uudelleen. Kehityskoneella liitos
   osoittaa säilöön, joten päivitys tulee sellaisenaan. Toisella koneella asenna zip-paketti
   (`tools\package_plugin.py`, [kayttoohje.md](kayttoohje.md) luku 1).
2. Lisää projektiin säilön testiaineiston viisi GeoPackagea (vedä ne QGISiin). Kehityskoneella
   ne ovat kansiossa `F:\tyo\Arho_ja_tekoaly\kaavamaaraysavustaja\tests\data`; toiselle koneelle
   kopioi kansio `tests\data`. Projektin koordinaatisto voi olla mikä tahansa.
3. Avaa telakka ja välilehti **Kaava aineistosta**.
4. **1 Tasot**: valitse *Kaavan aluerajaus → Taso* -kohtaan rajaustaso; kaavan nimi- ja
   numerokenttä arvataan. Paina **Lisää kaikki**. Tarkista jokaisen tason kohdetyyppi
   (aluevaraus, osa-alue, viiva, piste) sekä otsikko- ja tekstikentät. Kohteen nimi jää
   valitsematta. Paina **Kokoa kaavamääräykset →**.
5. **2 Määräykset**: valitse taulukosta rivi, niin ryhmän kohteet valitaan ja näytetään
   kartalla. Jos näkyy lähes samojen ryhmien kysymys, lue ero, valitse vaihtoehto ja paina
   **Tallenna valinta**. Paina **Muunna ja tarkista →**.
6. **3 Muunnos**: jos on kysymyksiä, paina **Siirry ratkaisemaan kysymyksiä ja muokkaamaan ryhmiä →** ja
   ratkaise ne korteilla. Palaa ja paina **Aja muunnos uudelleen**. Anna kirjaintunnukset
   ryhmille, joilla sitä ei ole (esimerkiksi `tests/data/kaava_asetukset.yaml`:n tunnuksilla),
   ja paina **Tallenna kirjaintunnukset ja aja uudelleen**. Virheitä ei saa jäädä.
   Arho-huomiot eivät estä vientiä.
7. **4 Kaava**: tarkista kaavan nimi, numero, kaavalaji (ehdotus Vaiheyleiskaava), elinkaaren
   tila, oikeusvaikutteisuus, mittakaava 8000 ja kunta 837. Paina **Tallenna kaavan tiedot**.
8. **5 Vienti**: pidä koordinaattijärjestelmä 3067 ja valitse kansio **Valitse…**-painikkeella.
   Rastita halutessasi *Validoi myös Syken testiympäristössä* (Syken avain API-avaimissa).
   Paina **Vie** ja sitten **Tarkista**. Tuloksena on kolme tiedostoa: `.ryhti.json`,
   `.kma.json` ja raportti.
9. Paina työkalurivin **Tallenna** (versiosta 0.7.7 alkaen; aiemmin vaiheen 1 *Tallenna
   projekti…*) ja sulje telakka. Avaa telakka uudelleen ja paina **Avaa projekti…**: tasot,
   ratkaisut ja kaavan tiedot palautuvat. Vie uudelleen samaan
   kansioon, jolloin avustaja kysyy ennen kuin se korvaa tiedostoja; avaimet pysyvät samoina.
10. Kirjaa havainnot. Vietyä `.ryhti.json`-tiedostoa voi käyttää Arhon latautumistestissä
    T-27.

### T-32: asetusten vienti ja tuonti (H4)

1. Päivitä lisäosa versioon 0.7.6 ja käynnistä QGIS uudelleen. Lisää testiaineiston viisi
   GeoPackagea projektiin (kuten T-28:n kohdassa 2).
2. **Vie testikaavasta**: tee kaava kuten T-28:n kohdissa 3–7 (tai paina **Tuo asetukset…** ja
   valitse `tests\data\kaava_asetukset.yaml`). Paina **Vie asetukset…** ja tallenna esim.
   `kaava_asetukset_viety.yaml` eri kansioon kuin aineisto. Tilarivi kertoo, mitä vietiin.
   Avaa tiedosto tekstieditorissa: polut ovat suhteessa tiedostoon ja kirjaintunnukset
   alkuperäisillä otsikoilla. Vie uudelleen samalla nimellä: avustaja kysyy ennen korvaamista.
3. **Tuo tyhjään näkymään**: paina työkalupalkin **Resetoi lomake**. Paina **Tuo
   asetukset…** ja valitse viety tiedosto. Tarkista yhteenveto (esim. "7 kirjaintunnusta,
   10 ratkaisua, kaavan tiedot, 4 tasoa"). Poista ensin rasti kohdasta *Kirjaintunnukset* ja
   paina **Ota käyttöön**: tasot, kaavan tiedot ja ratkaisut täyttyvät, ja tila kertoo, että
   valinnat odottavat muunnosta. Kokoa ja muunna kaava. Tuo sitten sama tiedosto uudelleen pelkin
   kirjaintunnuksin: muunnos ajetaan heti, ja kirjaintunnus puuttuu 0 ryhmältä.
4. **Pelkät kirjaintunnukset toiseen tilaan**: tee tekstieditorissa tiedosto, jossa on vain
   kirjaintunnukset, esim.

   ```yaml
   kirjaintunnukset:
     ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE: A/V-x
     KESÄMÖKKIALUE: RM
   ```

   Tuo se kaavaan, jossa sekoittuneella alueella on jo tunnus A/V. Yhteenveto kertoo
   ristiriidan (omasi jää) ja otsikon, jota kaavassa ei ole. Ehdotus-välilehdellä ryhmän
   kirjaintunnusrivillä lukee "Tuoduissa asetuksissa (…) tunnus on A/V-x."
5. **Komentorivi**: aja viety tiedosto komennolla

   ```powershell
   .\.venv\Scripts\kma kaava <polku>\kaava_asetukset_viety.yaml --ulos work\kaava_viety
   ```

   Ryhmien ja kirjaintunnusten pitää olla samat kuin QGISissa. Koordinaattijärjestelmä on
   lähdetasojen (3878), koska komentorivi ei muunna koordinaatteja.
6. Kirjaa havainnot: oliko yhteenveto selvä, jäivätkö omat valinnat voimaan ja puuttuiko
   tiedostosta jotain.

### T-33: keskeneräisen työn säilyminen (H6)

1. Päivitä lisäosa versioon 0.7.8 ja käynnistä QGIS uudelleen. Lisää testiaineiston viisi
   GeoPackagea projektiin ja tee kaava kuten T-28:n kohdissa 3–6 (tai **Tuo asetukset…**
   tiedostosta `tests\data\kaava_asetukset.yaml` ja muunna).
2. **Tallenna ja Tallenna nimellä**: paina työkalurivin **Tallenna**. Ensimmäisellä kerralla
   kysytään nimi. Muuta kaavan kuvausta (vaihe 4 Kaava, *Tallenna kaavan tiedot*): telakan
   alareunaan ja otsikkoon tulee *• tallentamattomia muutoksia*. Paina **Tallenna** uudelleen:
   nimeä ei kysytä, ja merkintä häviää. Kokeile painikkeen nuolesta **Tallenna nimellä…**.
3. **Sulkeminen ilman tallennusta**: tee muutos (esim. ratkaise kysymys) ja sulje QGIS.
   Lisäosa kysyy *Tallennetaanko?* yhteenvetoineen. Valitse **Peruuta**: QGIS jää auki.
4. **Väkisin suljettu QGIS**: tee muutos, odota pari sekuntia ja sulje QGIS
   Tehtävienhallinnasta (*Lopeta tehtävä*). Käynnistä QGIS ja avaa telakka: se kysyy
   *Edellinen kaava jäi kesken (…). Jatketaanko?* Valitse **Jatka**: tasot, ratkaisut,
   kirjaintunnukset ja kaavan tiedot palautuvat. Tallenna. Kokeile myös **Näytä tiedosto**:
   palautustiedoston kansio avautuu.
5. **QGIS-projektin tallennus**: tallenna QGIS-projekti (esim. `hervanta.qgz`). Sen viereen
   tulee `hervanta.kma.json`. Sulje QGIS (ei kysymyksiä), käynnistä se ja avaa QGIS-projekti:
   telakka kysyy, avataanko muunnosprojekti. Kyllä palauttaa kaavan.
6. **QGIS-projektin vaihto**: tee muutos ja avaa toinen QGIS-projekti; vastaa QGISin
   kysymykseen *Älä tallenna*. Viestipalkki kertoo, että kaavan muutokset tallennettiin
   palautustiedostoon.
7. Kirjaa havainnot: olivatko kysymykset selviä ja oikeaan aikaan, löytyikö palautustiedosto
   (käyttöohje luku 11) ja tuliko kysymyksiä liikaa (lisäosan ja QGISin kysymys peräkkäin).

### T-45: geometriatarkistus QGISissa (osa 4C-2)

Arhoa ei tarvita. Käyttöohjeen luku 8, *Kaavan geometria*. Kohdan 7 Syke-vienti tarvitsee avaimen.

1. Päivitä lisäosa versioon 0.9.1 ja käynnistä QGIS uudelleen.
2. **Rikottu testikaava:** lisää projektiin kansion `tests\data\rikottu\` GeoPackaget ja tuo
   asetukset tiedostosta `tests\data\rikottu\kaava_rikottu_asetukset.yaml` (**Tuo asetukset…**).
   Kokoa ja muunna. Välilehti **5 Geometria** täyttyy itsestään muunnoksen jälkeen.
3. Vertaa luetteloa tiedostoon `tests\data\rikottu\odotetut.yaml`: aukko, päällekkäisyys,
   aluevaraus ja viiva rajan yli, piste rajan ulkopuolella, itseleikkaava osa-alue ja moniosainen
   aluevaraus. 5 mm:n raon ja päällekkäisyyden ei pidä näkyä.
4. Valitse kukin rivi: kohde valittuna lähdetasolla, kartta kohdistettuna virheeseen ja
   rivin koko kuvaus luettelon alla.
   Tarkista ryhmä *Ryhti-tarkistus* tasoluettelossa (alueet, viivat, pisteet) ja kokeile
   valintaruutua *Näytä virheet kartalla*.
5. Korjaa yksi virhe lähdetasolla (esim. siirrä viivan päätepiste rajan sisäpuolelle), tallenna
   taso, kokoa ja muunna kaava uudelleen (*2 Määräykset*): rivi poistuu. Kokeile myös, että
   tila kertoo vanhentuneesta tuloksesta, kun vaihdat kaavalajin kohdassa 4 Kaava, ja että
   **Tarkista geometriat** päivittää sen.
6. **Korjaus viennissä (K-10):** paina **Korjaa viennissä…** (itseleikkaava osa-alue).
   Tarkista esikatselu (pinta-ala ennen ja jälkeen, korjattu geometria kartalla) ja hyväksy:
   rivi poistuu, mutta lähdetaso pysyy ennallaan. Tallenna projekti, avaa se uudelleen ja
   tarkista, että korjaus on voimassa. Muuta sitten kohteen geometriaa lähdetasolla:
   hyväksyntä raukeaa ja kysytään uudelleen. Lue myös ohje käsin korjaamisesta QGISin
   työkaluilla.
7. **Syke:** vie kaava Syken validoinnilla (välilehti 6 Vienti). Syken havainnot tulevat samaan
   luetteloon lähteenä *Syke* ja kohdistuvat samoihin kohteisiin.
8. **Testiaineisto yleiskaavana:** tee testikaava (`tests\data\kaava_asetukset.yaml`) ja vaihda
   kohdassa 4 Kaava kaavalajiksi *Yleiskaava*: luetteloon tulee aukko *Selvitysalueen*
   kohdalle (aluevaraus ilman pääkäyttötarkoitusta). Vaiheyleiskaavana aukkoa ei näytetä, ja
   välilehti kertoo miksi.
9. Kirjaa havainnot: olivatko viestit ymmärrettäviä ilman sääntötunnuksia, oliko karttataso
   selvä ja oliko automaattinen ajo oikeaan aikaan (vai hidas suurella aineistolla).

### T-47: yleismääräykset QGISissa (osa Y2)

Arhoa ei tarvita. Kohdan 6 Syke-vienti tarvitsee avaimen. Testiaineiston yleismääräysteksti on
synteettinen (kolme kappaletta: hulevedet, viheryhteydet, melu).

1. Päivitä lisäosa versioon 0.13.1 ja käynnistä QGIS uudelleen.
2. Lisää projektiin testiaineiston tasot (`tests\data\kaavarajaus.gpkg` ja kaavakohdetasot) ja
   avaa paneeli *Teemaprojekti* → *1 Teemat* (*+ Uusi teema…*). Tarkista, että *Yleismääräysten otsikko* ja
   *Yleismääräysten teksti* päätellään (`yleismaaraykset_otsikko`, `yleismaaraykset_teksti`).
3. Kokoa kaavamääräykset. Vaiheessa *2 Määräykset* taulukon viimeinen rivi on
   *YLEISMÄÄRÄYKSET*, kohdetyyppi *Yleismääräys*, kohteita *koko kaava-alue*. Valitse rivi:
   aluerajaus valitaan kartalla.
4. Muunna. Avaa ryhmä vaiheen *3 Muunnos* välilehdellä *Kysymykset ja muokkaus* → *Muokkaa*: kolme sanallista määräystä
   (linjaus L-03 kappaleittain) ja niiden sanallisen määräyksen lajit. Muuta jotain ja tallenna.
5. Tallenna teemaprojekti ja paina paneelissa *Kaavan kokoaminen* **Kokoa avoimesta
   teemaprojektista**. Vaiheessa *3 Kaava* lomakkeen alla kerrotaan yleismääräysryhmä ja
   kentät. Vie kaava (*5 Vienti*): raportin luku *Yleismääräykset* ja Ryhti-JSONin
   `generalRegulationGroups`.
6. Vie Syken validoinnilla: ei havaintoja yleismääräyksistä.
7. Valitse tekstikenttään *(ei valittu)*, kokoa ja muunna: riviä ei ole, ja yhteenveto kertoo
   miksi. Tallenna asetukset ja tuo ne uudelleen: valinta säilyy.
8. Kirjaa havainnot: olivatko kenttien nimet ja rivin merkintä selviä, ja tarvitaanko
   yleismääräyksille muuta lähdettä kuin aluerajaustaso.

### T-54: teemaprojektien yhdistäminen (osa T3)

Arhoa ei tarvita. Syke-tarkistus tarvitsee avaimen. Teet vuorotellen kaksi roolia:
kaavasuunnittelija tekee teemaprojektin, ja yhdistäjä yhdistää projektit. Kaikki tapahtuu
näkymässä *Kaava aineistosta*.

**A. Synteettinen aineisto kehityskoneella**

1. Asenna `work\kaavamaaraysavustaja-0.12.0.zip` ja käynnistä QGIS uudelleen. Aloita tyhjästä
   QGIS-projektista.
2. *Kaavasuunnittelija 1:* Paina *Tuo asetukset…*, valitse
   `tests\data\teemat\projektit\projekti_a_asetukset.yaml` ja pidä kaikki rastit. Taulukkoon
   tulevat teemat Kaupunkirakenne ja Viherverkko, ja niiden tasot lisätään kartalle. Rastita
   **Teemaprojekti**. Paina *Kokoa kaavamääräykset* ja *Muunna ja tarkista*. Vie kaava
   vaiheessa *6 Vienti*: tiedostonimen loppu on `_teemaote`. Tallenna projekti nimellä
   `projekti_a.kma.json` (*Tallenna*).
3. *Kaavasuunnittelija 2:* Tyhjennä näkymä (*Resetoi lomake*) ja tuo samoin
   `projekti_b_asetukset.yaml` (teema Liikennejärjestelmä, kaavanumero 999). Rastita
   **Teemaprojekti**, kokoa ja muunna. Tee yksi oma muutos, jotta yhdistäjä näkee eron: valitse
   välilehdellä *2 Ehdotus* ryhmä *KESKUSTATOIMINTOJEN ALUE*, vaihda kirjaintunnus C → LX ja
   tallenna. Tallenna projekti nimellä `projekti_b.kma.json`.
4. *Yhdistäjä:* Tyhjennä näkymä. Paina *Yhdistä teemaprojektit…*, lisää molemmat tiedostot ja
   lue luettelo: siinä pitäisi näkyä ero kaavanumerossa. Paina *Yhdistä*.
   - *1 Tasot*: kolme teemaa ja sarake *Projekti*.
   - *3 Muunnos*: kortti *Kaksi muunnosta samasta kaavamääräyksestä – KESKUSTATOIMINTOJEN ALUE*.
     Valitse projekti B ja paina *Tallenna valinta*.
   - *4 Kaava*: tarkista kaavan tiedot. Vie kaava *6 Vienti* -vaiheessa Syken tarkistuksella ja
     tallenna yhdistetty kaava omaksi projektikseen.
5. *Kaavasuunnittelija 2:* Avaa `projekti_b.kma.json`, tee jokin pieni muutos (esim. kaavan
   kuvaus vaiheessa *4 Kaava*) ja tallenna.
6. *Yhdistäjä:* Avaa yhdistetty kaava. Vaiheessa *1 Tasot* lukee, että B on muuttunut. Paina
   *Päivitä yhdistelmä* ja tarkista, että kortin valintasi (B, LX) säilyi.

Teemat voi tehdä myös käsin, kuten todellisella aineistolla: *+ Uusi teema…*, anna teeman nimi
ja rastita **vain sen teeman tasot** (rooli tunnistetaan tason nimestä; tarkista se). Tee näin
jokainen omista teemoistasi. Jos aluevaraukset ovat toisen teeman tasolla, rastita myös se taso
omaan teemaansa (ks. ohjeen luku *Teemaprojektit ja niiden yhdistäminen*).

**B. Todellinen aineisto toisella koneella**

Toista vaiheet 2–6 teemakarttojen tasoilla, ja tee teemat käsin. Jaa teemat kahteen
teemaprojektiin, esim. Kaupunkirakenne ja Viherverkko yhteen ja Liikennejärjestelmä toiseen.
Kokeile lopuksi avata yhdistetty kaava koneella tai QGIS-projektissa, jossa teemojen tasoja ei
ole: kaava muunnetaan tallennetuista kohteista.

**Kirjaa** (ilman aineistoa): oliko jokin vaihe epäselvä, montako korttia tuli ja olivatko ne
ymmärrettäviä, toimiko *Päivitä yhdistelmä*, ja mikä oli Syken tulos.

### T-56: roolien paneelit (versio 0.15.0, korjausten S1–S6 jälkeen)

Arhoa ei tarvita. Syke-tarkistus tarvitsee avaimen. Teet vuorotellen kaksi roolia samassa
QGISissa: kaavasuunnittelijana paneelissa **Teemaprojekti** ja kokoajana paneelissa **Kaavan
kokoaminen**. Avaa paneelit työkalupalkin painikkeista. Ne voivat olla auki yhtä aikaa, ja
kummallakin on oma projektinsa. Paneelin yläreunassa ovat **Uusi**, **Avaa…** ja **Tallenna**
(nuolesta *Tallenna nimellä…*). Tarkemmat ohjeet ovat [käyttöohjeen](kayttoohje.md) kohdissa
*Kaavasuunnittelija: paneeli Teemaprojekti* ja *Paikkatietoasiantuntija: paneeli Kaavan kokoaminen*.
Ensimmäisen kokeilun (0.13.2) palaute ja sen korjaukset: [suunnitelma_korjaukset_t56.md](suunnitelma_korjaukset_t56.md).

**A. Synteettinen aineisto kehityskoneella**

1. Käynnistä QGIS uudelleen (kehityskoneella lisäosa tulee säilöstä) ja aloita tyhjästä
   QGIS-projektista. Tee jaettu kansio, esim. `work\jaettu`.
2. *Kaavasuunnittelija 1, paneeli Teemaprojekti:*
   - Paina **Avaa…**, valitse `tests\data\teemat\projektit\projekti_a_asetukset.yaml`
     (asetustiedosto avautuu asetuksina) ja pidä yhteenvedon kaikki rastit.
     Vaiheeseen *1 Teemat* tulevat Kaupunkirakenne ja Viherverkko, ja niiden tasot lisätään
     kartalle teemojen tasoryhmiin.
   - Paina vaiheessa *2 Määräykset* **Muunna ja tarkista →**.
   - Katso valmiusrivi paneelin yläreunassa: napsauta jotakin kohtaa, niin pääset vaiheeseen,
     jossa sen voi korjata. Ratkaise yksi tulkintakysymys välilehdellä *Kysymykset ja muokkaus*.
   - Vaiheessa *4 Tarkistus* paina **Tarkista Sykellä** (avustajan tarkistukset ja geometria
     päivittyvät itsestään).
   - Vaiheessa *5 Luovutus* kirjoita muistiinpano kokoajalle (*Lisävalinnat*), paina
     **Tallenna ja luovuta…** ja tallenna nimellä `work\jaettu\projekti_a.kma.json`. QGISin viestipalkki kertoo luovutuksesta.
3. *Kaavasuunnittelija 2, sama paneeli:* Paina **Uusi** ja avaa samoin asetuksina
   `projekti_b_asetukset.yaml` (teema Liikennejärjestelmä). Muunna. Tee yksi oma muutos: valitse
   välilehdellä *Kysymykset ja muokkaus* ryhmä *KESKUSTATOIMINTOJEN ALUE*, vaihda välilehdellä
   *Muokkaa* kirjaintunnus C → LX (*vain tälle ryhmälle*) ja paina **Tallenna muutokset**.
   Luovuta nimellä `work\jaettu\projekti_b.kma.json`.
4. *Kokoaja, paneeli Kaavan kokoaminen:*
   - *1 Teemaprojektit*: paina **Lisää kansiosta…** ja valitse `work\jaettu` (tai **Lisää
     teemaprojekteja…**). Katso tilat ja sarake *Muistiinpano*;
     valitse rivi, niin koko muistiinpano näkyy luettelon alla. Paina **Yhdistä**.
   - *2 Erot*: kortissa *Kaksi muunnosta samasta kaavamääräyksestä – KESKUSTATOIMINTOJEN ALUE*
     valitse projekti B ja paina **Tallenna valinta**.
   - *3 Kaava*: tarkista kaavan tiedot.
   - *4 Tarkistus*: paina **Tarkista Sykellä** ja katso välilehdellä *Geometria* sarake
     *Teemaprojekti*. Valitse vaiheessa *1 Teemaprojektit* projekti A ja kirjoita kenttään
     *Palaute kaavasuunnittelijalle* lyhyt teksti. Paina sitten **Lähetä havainnot ja palaute…**:
     jaettuun kansioon tulevat `projekti_a.kokoajalta.json` ja `projekti_b.kokoajalta.json`.
   - *5 Vienti*: valitse rasteilla vietävät tiedostot (Ryhti-JSON aina, raportti oletuksena,
     Arho-kirjasto ja kaavakohdepohjat valinnaisina) ja vie. Tallenna kokoaminen (**Tallenna**);
     palauteluonnos tallentuu sen mukana.
5. *Kaavasuunnittelija 1, paneeli Teemaprojekti:* Paina **Avaa…** ja valitse
   `projekti_a.kma.json`. Viestipalkki kertoo palautteesta. Katso vaiheessa *5 Luovutus*
   kohdat *Palaute kokoajalta* ja *Havainnot kokoajan työkalusta*: havainnoissa pitäisi olla
   kortti, jossa kokoaja valitsi B:n muunnoksen (LX). Valitse rivejä: kohteet valitaan kartalla.
6. *Kaavasuunnittelija 2:* Avaa `projekti_b.kma.json`, tee pieni muutos ja luovuta uudelleen
   (**Tallenna ja luovuta…**; edellinen muistiinpano on valmiina). *Kokoaja:* tilan pitäisi olla
   *muuttunut*. Paina **Päivitä yhdistelmä** ja tarkista, että kortin valintasi (B, LX) säilyi.

**B. Todellinen aineisto toisella koneella**

Asenna `work\kaavamaaraysavustaja-0.15.4.zip` ja toista vaiheet 2–6 teemakarttojen tasoilla.
Tee teemat käsin (**+ Uusi teema…**) ja jaa ne kahteen teemaprojektiin, esim. Kaupunkirakenne
ja Viherverkko yhteen ja Liikennejärjestelmä toiseen. Käytä jaettuna kansiona oikeaa
verkkolevyä, jos mahdollista.

**Kirjaa** (ilman aineistoa): oliko jokin vaihe tai painike epäselvä, olivatko Uusi, Avaa… ja
Tallenna sekä luovutus selviä, olivatko palaute ja
havainnot erillään ymmärrettäviä ja osuivatko havainnot oikeisiin kohteisiin, toimiko *Päivitä
yhdistelmä*, ja mikä oli Syken tulos.

## Vaihe 5 (kaavasuunnittelijoiden ja kaavoittajien kanssa)

| # | Tehtävä | Milloin | Tila | Ohje / tulos |
|---|---|---|---|---|
| T-48 | **Pilotti kaavasuunnittelijoiden kanssa** (ensisijaiset loppukäyttäjät, ADR-0027): 2–3 kaavasuunnittelijaa muuntaa ja laatii yleiskaavan määräyksiä ja tekee kaavan paikkatietoaineistosta QGISissa käyttöohjeen avulla ilman kehittäjää. Paikkatietoasiantuntija asentaa lisäosan ja avaimet. Ennen pilottia käyttöohje tarkistetaan kaavasuunnittelijan näkökulmasta. Kirjataan, mikä oli epäselvää tai hidasta ja mitä puuttuu, sekä käsittelyaika merkintää kohden. | vaihe 5 | odottaa | [Toteutussuunnitelma](Toteutussuunnitelma_Kaavamaaraysavustaja.md) luvut 2.3 ja 12; [ADR-0027](adr/0027-ensisijainen-loppukayttaja-kaavasuunnittelija.md) |
| T-10 | Testiaineiston vahvistus (`tila: vahvistettu`) ja mittarien uusinta. | vaihe 5 | odottaa | `tests/golden/*_odotetut.yaml` |
| T-11 | Linjausten lukitus, erityisesti L-04, L-05 ja L-15 (ADR-0015). | vaihe 5 | odottaa | `knowledge/org/tampere/linjaukset.yaml`; ADR-0008, ADR-0010 |
| T-12 | Liitteen 4 korjausten vahvistus (`vahvistettava: true`, 10 korjausta). **Arvioitu uudelleen 30.11.2026 (ADR-0024):** liite 4 on ehdotusten lähde, ei vaatimus, joten vahvistus koskee vain ehdotusten laatua (esim. onko korjattu rivi hyvä otsikko- ja rakenne-ehdotus). Vahvistamaton korjaus laskee ehdotuksen varmuuden keskitasoon, eikä rivin avoimia havaintoja näytetä käyttäjälle. Tehtävä ei estä mitään, ja sen voi tehdä kaavoittajien kanssa tai jättää tekemättä. | vaihe 5, valinnainen | odottaa (ei kiireellinen) | [vaihe0_kayttajan_tehtavat.md](vaihe0_kayttajan_tehtavat.md) tehtävä 7; `knowledge/katja/annex4_corrections.yaml` |
| T-13 | Koosteen tekstin tarkistus alkuperäisiä kaava-asiakirjoja vasten. | vaihe 5 | odottaa | suunnitelma luku 3.7 |
| T-22 | **Hyväksytyt muunnokset**: linjauksista vastaava (kaavoittajat) käy läpi käyttäjän versioista viedyt ehdotukset (`*_hyvaksyttavat.yaml`) ja hyväksyy valitut (`python tools/approve_conversions.py <tiedosto> --hyvaksyja <yksikkö>`); hyväksyjäksi yksikkö tai rooli, ei henkilön nimeä. Sen jälkeen tietopohja rakennetaan ja arviointi ajetaan uudelleen. Päätä myös, kuka hyväksyy ennen vaihetta 5 (esim. paikkatietoasiantuntija kokeiluna). | vaihe 5 (kokeiluna jo vaiheessa 3) | odottaa | [ADR-0023](adr/0023-muokkauksesta-hyvaksytyiksi-muunnoksiksi-ja-sanastoon.md); `knowledge/org/tampere/hyvaksytyt.yaml` |

## Vaihe 6 (Arho)

| # | Tehtävä | Milloin | Tila | Ohje / tulos |
|---|---|---|---|---|
| T-14 | Arho-kirjaston latautumistesti. | vaihe 6 | odottaa | [vaihe1_raportti.md](vaihe1_raportti.md) luku 5 |
| T-34 | **Päätä kaavakohdepohjien kysymykset K-1–K-10** (suositukset suunnitelman luvussa 11): sijainti telakassa, ryhmien muokkaus pohjassa, ladattujen ryhmien käsittely, tuntemattomien kenttien säilytys, virheellisten pohjien tallennus, maanalaisuuden oletus, pohjat muunnoksesta, nimeäminen, rekisteröinti Arhoon ja aloitusajankohta. | ennen osaa 5A | tehty 13.12.2026: kaikki suositukset hyväksytty ([ADR-0026](adr/0026-kaavakohdepohjat-arhon-muodossa.md)) | [suunnitelma_kaavakohdepohjat.md](suunnitelma_kaavakohdepohjat.md) luku 11 |
| T-35 | **Syke-koe: kaksi pääkäyttötarkoituksen ryhmää samalla aluevarauksella.** Tekoäly valmistelee synteettisen kaavan ja ajon; tarvitset Syken avaimen (`RYHTI_API_KEY`). Tulos ja päivä kirjataan, ja sen mukaan päätetään pohjasääntö. | osa 5C | tehty 14.12.2026 (tekoäly ajoi kehitysavaimella): kaksi pääkäyttötarkoitusta HTTP 422 `req-planobject-multiple-principalintendeduse-not-allowed`, vertailu HTTP 200 → sääntö R-31 (versio 0.8.8). Toisto: `kma pohjat tarkista tests\data\pohjat_t35_kaksi_paakayttotarkoitusta.yaml --syke` | [suunnitelma_kaavakohdepohjat.md](suunnitelma_kaavakohdepohjat.md) luku 4; [ADR-0026](adr/0026-kaavakohdepohjat-arhon-muodossa.md) *Toteutus 5C* |
| T-36 | **Kaavakohdepohjakirjaston latautumistesti Arhossa**: lisää avustajan tallentama kirjasto Arhon *Hallitse kirjastoja* → *Kaavakohdepohjat* -dialogissa, piirrä kohde kustakin kohdetyypistä *Uusi kaavakohde* -telakan pohjalla ja tarkista ryhmät. Tallenna lisäksi Arhossa yksi kohde kirjastoon ja avaa kirjasto avustajassa (edestakainen kierros, `kma pohjat tarkista`). Kirjaston saa testikaavasta komennoilla `kma kaava tests\data\kaava_asetukset.yaml --ulos work\kaava` ja `kma pohjat tee work\kaava\<kaava>.kma.json --ulos work\pohjat.yaml`. | osa 5C / vaihe 6 | tehty 14.12.2026: kirjasto latautui, pohjat ja ryhmät oikein, edestakainen kierros onnistui; ei korjattavaa. Toistetaan, kun Arho tai koodisto päivittyy | [suunnitelma_kaavakohdepohjat.md](suunnitelma_kaavakohdepohjat.md) luvut 2 ja 8 |
| T-37 | **Kokeile *Kaavakohdepohjat*-välilehteä** QGISissa: pohjat testikaavan muunnoksesta, yhdistelmäpohja, tallennus, uudelleenavaus ja tarkistus. Kirjaa epäselvät kohdat. | osa 5B | osittain tehty 14.12.2026: kokeiltu yhdellä pohjalla, toimi. Avoin: laajempi kokeilu versiolla 0.8.8 (uutta: kohta 3, sama ryhmä monessa pohjassa), ohje alla | [suunnitelma_kaavakohdepohjat.md](suunnitelma_kaavakohdepohjat.md) luku 5; käyttöohjeen luku 8 (*Kaavakohdepohjat*) |

### T-37: Kaavakohdepohjat-välilehti (osa 5B)

Arhoa ei tarvita. Kokeilu tehdään yleiskaavan testiaineistolla; Syke-tarkistus on valinnainen.

1. Päivitä lisäosa versioon 0.8.8 (`python tools\package_plugin.py` tai säilöstä) ja käynnistä
   QGIS uudelleen. Avaa telakka: viimeisenä on välilehti **Kaavakohdepohjat**.
2. **Pohjat kaavan muunnoksesta**: tee kaava testiaineistosta paneelissa *Teemaprojekti*
   (versiosta 0.13.1; **Tuo asetukset…** tiedostosta `tests\data\kaava_asetukset.yaml` ja
   muunna). Jätä osa kysymyksistä ratkaisematta. Siirry *Kaavakohdepohjat*-välilehdelle, valitse
   **Lähde: teemaprojekti** ja paina **Tee pohjat muunnoksesta…**. Luettelossa on pohja jokaisesta kohdetyypin ja ryhmän
   yhdistelmästä (nimi kirjaintunnus ja otsikko), myös keskeneräisistä. Keskeneräiset eivät
   ole valmiiksi valittuina, ja syy on suluissa (esim. *1 sääntövirhe*, *ei vielä
   kaavamääräyksiä*). Valitse muutama ja paina OK. Uusi kirjasto syntyy, ja pohjat näkyvät
   kohdetyypeittäin (Aluevaraus, Osa-alue, Viivat, Pisteet) merkkeineen (✔, ✖, ⚠, ⇄, Ⓐ, ⛔;
   selitys vihjeessä). Ratkaise sitten pari kysymystä (**Ratkaise kysymykset ja muokkaa
   ryhmiä →**, *2 Ehdotus*) ja paina **Tee pohjat muunnoksesta…** uudelleen. Nyt valmiiksi
   valittuina ovat vain uudet valmiit pohjat; kirjastossa jo olevilla lukee *sama pohja on jo
   kirjastossa*.
3. **Yhdistelmäpohja**: valitse aluevarauspohja ja paina **Lisää ryhmä…**. Valitse
   suojelumääräys tai muu sanallinen ryhmä (lähde näkyy rivillä) ja paina OK. Kokeile ↑ ↓ ja
   **Poista ryhmä**. Ryhmää ei voi muokata pohjassa. Kokeile myös toista aluevarausryhmää samaan
   pohjaan: pohjan alle tulee R-31 (vain yksi pääkäyttötarkoitus). (Versio 0.8.8) Kopioi pohja,
   muuta sen ryhmää *Muokkaa*-välilehdellä ja lisää muutettu ryhmä **Lisää ryhmä…** -painikkeella:
   avustaja kysyy, korvataanko eri sisältöinen ryhmä kaikissa pohjissa (Kyllä / Ei / Peruuta).
4. **Kohdetyypin vaihto**: vaihda aluevarauspohjan kohdetyypiksi *Piste*. Tarkistusrivi muuttuu
   heti (✖), ja pohjan alle tulee ohje siitä, mitä pitää muuttaa (pääkäyttötarkoitus). Avustaja
   ei poista lisätietoja itse. Paina **Näytä**: tarkistus selkokielellä. Vaihda takaisin.
5. **Uusi pohja, kopio ja poisto**: paina **Uusi pohja** (tarkistus kertoo, että ryhmä puuttuu),
   anna nimi ja maanalaisuus ja lisää ryhmä. Kokeile **Kopioi** ja **Poista**.
6. **Tallennus**: paina **Tallenna** ja anna nimi (esim. `work\pohjat.yaml`). Pohja, jossa on
   sääntövirheitä, jää pois, ja tilarivi kertoo sen; rasti **Myös keskeneräiset** ottaa sen
   mukaan. Kokeile **Tallenna nimellä…** olemassa olevaan tiedostoon: avustaja kysyy ennen
   korvaamista.
7. **Avaus ja tarkistus**: paina **Avaa kirjasto…** ja avaa tallentamasi tiedosto. Kokeile myös
   tiedostoa `tests\data\kaavakohdepohjat.yaml` ja jotain avustajan *3 Vienti* -välilehden
   tekemää Arho-kirjastoa (kaavamääräysryhmäkirjasto): avustaja kertoo, että se on
   ryhmäkirjasto, ja sen ryhmät tulevat *Lisää ryhmä…* -luetteloon.
8. **Keskeneräinen työ**: muuta kirjaston nimeä tai pohjaa ja sulje QGIS: lisäosa kysyy
   *Tallennetaanko?* (Peruuta jättää QGISin auki). Sulje QGIS väkisin (Tehtävienhallinta) muutoksen
   jälkeen, käynnistä se ja avaa telakka: se tarjoaa kesken jäänyttä kirjastoa (**Jatka**).
9. (Valinnainen) **Tarkista Sykellä**, jos Syken avain on tallennettu (*Avaimet…*).
10. Kirjaa havainnot: oliko luettelo ja merkit selviä, löytyikö oikea ryhmä *Lisää ryhmä…*
    -luettelosta, oliko ohje kohdetyypin vaihdossa ymmärrettävä ja mahtuiko välilehti kapeaan
    telakkaan. Arhon latautumistesti on erillinen tehtävä T-36.

## Tehdyt ja rajatut (vaihe 0)

Vaiheen 0 tehtävät 1–6 (SDK-asennus, Syke-avain, Claude-piikki, mittarien tavoitteet,
QgsAuthManager, VOOKA-selvitys) on tehty tai rajattu pois; tulokset
[vaihe0_kayttajan_tehtavat.md](vaihe0_kayttajan_tehtavat.md). Tehtävä 7 on nyt T-12.
