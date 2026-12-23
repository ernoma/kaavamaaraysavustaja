# CLAUDE.md

Ohjeet tekoälyavusteiselle kehitykselle tässä säilössä. Kokonaiskuva ja vaiheistus:
[`docs/Toteutussuunnitelma_Kaavamaaraysavustaja.md`](docs/Toteutussuunnitelma_Kaavamaaraysavustaja.md).
Arkkitehtuuripäätökset: [`docs/adr/`](docs/adr/).

Kaavamääräysavustaja muuntaa sanalliset kaava- ja yleismääräykset kaavamääräysryhmiksi, jotka
Ryhti hyväksyy ja jotka noudattavat kansallisia koodistoja: Ryhti-JSONiksi ja valinnaisesti
Arhon kaavamääräysryhmäkirjastoksi (YAML). Käyttöliittymäteksti on suomeksi, koodi englanniksi;
alla jokaisesta termistä molemmat.

**Vaatimukset (ADR-0024, päätös 30.11.2026):** vaatimukset määrittelevät vain Ryhti
(validointisäännöt ja tietomääritykset), kansalliset koodistot (koodistot.suomi.fi) ja
kansallinen kaavatietomalli (tietomallit.suomi.fi). Ristiriidassa noudatetaan muotoa, jonka Ryhdin
validointipalvelu hyväksyy, ja Ryhdin ja koodiston ristiriidasta ilmoitetaan käyttäjälle
selvästi. Katja-asetus liitteineen, opas ja muistio eivät ole vaatimuksia, eikä niiden
ristiriitoja näytetä käyttäjälle. Liitteen 4 vakiomääräysluettelo on vain ehdotusten lähde.

Avustaja on ennen kaikkea **yleiskaavoja** varten (strategiset yleiskaavat, vaiheyleiskaavat,
osayleiskaavat). Käyttäjätestaus, kokeiluohjeet ja esimerkit keskittyvät nyt yleiskaavoihin;
asema- ja maakuntakaava pysyvät tuettuina, mutta niiden kokeiluja ei pyydetä (päätös 30.11.2026).

**Ensisijainen loppukäyttäjä on kaavasuunnittelija (ADR-0027, päätös 15.12.2026).**
Käyttöliittymä, käyttöohje ja kielimallin ohjeet kirjoitetaan hänelle. Paikkatietoasiantuntija
kokeilee työkalua kehitysvaiheessa ja tukee kaavasuunnittelijaa (asennus, avaimet,
paikkatietoaineistot, tietopohjan ylläpito); häntä ei kutsuta päävastuulliseksi käyttäjäksi.
Tehdyt kirjaukset hänen kokeiluistaan ja päätöksistään jäävät ennalleen. Lisäosan on toimittava
QGISissa ilman Arhoa ja ilman kaavoittajia. Arho-integraatio (vaihe 6) sekä
kaavasuunnittelijoita ja kaavoittajia edellyttävät tehtävät (vaihe 5: pilotti, sisällön
vahvistus, linjausten lukitus) tehdään vasta, kun työkalu toimii itsenäisesti (ADR-0012).

**Painopiste toistaiseksi: käyttöliittymä (päätös 6.12.2026).** Kehitystyö keskittyy QGISissa
kokeiltavaan käyttöliittymään ja käyttäjän palautteeseen. Kielimallityötä (kehotteiden
muutoksia, tallenteiden äänitystä, laatuportteja tai raja-arvoja) ei tehdä ilman erillistä
pyyntöä. Ainoa laatuportti on Ryhti-validointi mekaanisin säännöin.

## Sanasto

**Kaavamääräysryhmä (plan regulation group)**:
Otsikon ja kirjaintunnuksen alle koottu joukko kaavamääräyksiä, joka liitetään kaavakohteisiin.
Ryhti `PlanRegulationGroup`, Arho `plan_regulation_groups[]`.
_Vältä_: merkintä (merkintä on kartan esitystapa), määräysryhmä

**Kaavamääräys (plan regulation)**:
Yksi määräys, jolla on kaavamääräyslaji, mahdollinen arvo ja lisätiedot. Ryhti `PlanRegulation`.

**Kaavamääräyslaji (regulation type)**:
Koodiston RY_Kaavamaarayslaji koodi, joka luokittelee määräyksen koneluettavasti, esim.
`keskustatoimintojenAlue`. Koodissa `type_code`, tallennetaan aina URI:na.
_Vältä_: määräystyyppi, kaavamerkintä

**Lisätiedon laji (additional information type)**:
Koodiston RY_Kaavamaarayksen_Lisatiedonlaji koodi, joka täydentää kaavamääräystä, esim.
`paakayttotarkoitus`, `osaAlue`, `kayttotarkoituskohdistus`. Osalla on arvo (esim. kohdistuksen
kaavamääräyslaji). Ryhti `AdditionalInformation`.

**Sanallisen määräyksen laji (verbal regulation type)**:
Koodiston RY_Sanallisen_Kaavamaarayksen_Laji koodi, joka luokittelee sanallisen määräyksen
aiheen (esim. `kehittamisperiaate`). Jokaisella sanallisella määräyksellä on vähintään yksi.
Ryhti `verbalRegulations`.

**Sanallinen määräys (verbal regulation)**:
Kaavamääräys, jonka laji on `sanallinenMaarays` tai sen alakoodi ja arvo kielistetty teksti.
Teksti on kaavan oikeusvaikutteista sisältöä; koodit ovat sen luokittelua.

**Yleismääräys (general regulation)**:
Koko kaava-aluetta koskeva määräys, joka ei liity yksittäiseen kaavakohteeseen.
Ryhti `GeneralRegulationGroup`. Arhon kirjastomuodossa ei ole yleismääräyksiä.
_Vältä_: yleinen määräys

**Kaavasuositus (plan recommendation)**:
Ei-velvoittava suositus; ei velvoittavia ilmauksia ("tulee", "täytyy"). Ryhti
`PlanRecommendation`, Arho `plan_propositions[]`.
_Vältä_: kaavaehdotus (kaavaehdotus on elinkaaren vaihe)

**Aluevaraus (area reservation)**:
Kaavakohde, jonka pääkäyttötarkoitus osoitetaan: lisätieto `paakayttotarkoitus` koodille, joka
kuuluu Aluevaraus-määrityshierarkiaan. Alueella on vain yksi aluevaraus.
_Vältä_: käyttötarkoitusalue

**Osa-alue (sub-area)**:
Aluevarauksen päälle osoitettava alue, jolla on lisätieto `osaAlue` (esim. kehittämisvyöhyke).

**Pääkäyttötarkoitus (main use)**:
Lisätieto `paakayttotarkoitus`; vain Aluevaraus-määrityshierarkian koodeille ja aluemaisille
kohteille.

**Suure (quantity)**:
Määräys, jolla on numeerinen arvo ja yksikkö (Suure-määrityshierarkia), esim. sallittu kerrosala.
Suureellinen määräys on yksinkertainen: yksi koodi ja yksi arvo.

**Määrityshierarkia (definition hierarchy, extension)**:
Koodiston laajennus, joka kertoo, mitkä koodit kuuluvat millekin kaavalajille tai roolille:
Aluevaraus, Yleiskaava, Asemakaava, Maakuntakaava, Suure. Jäsenyydellä voi olla
voimassaoloaika. Koodissa `extension` / `memberships`.
_Vältä_: laajennus yksinään ilman koodistoa

**Otsikkotason koodi (header-level code)**:
Koodistoa jäsentävä koodi, jota ei käytetä määräyksissä. Tunnistetaan kuvauksesta
("otsikkotason koodi"), ei hierarkiatasosta. Koodissa `header_level`.

**VOOKA-tila (VOOKA mode)**:
Voimassa olevan kaavan muunnos. Sanallinen teksti siirtyy merkki merkiltä muuttumattomana.
Tulosta käytetään uusien yleiskaavojen pohjana (esim. Arho-kirjastona). Sitä ei toimiteta Ryhtiin
VOOKA-soveltamisprofiilin mukaisena aineistona (ADR-0007), vaikka termi tulee profiilista.

**Laadintatila (drafting mode)**:
Uuden kaavan laatiminen; avustaja saa ehdottaa muotoiluja erillisinä ja valinnaisina.

**Linjaus (policy decision)**:
Versioitu tulkintakohta (esim. L-03), jolla on vaihtoehdot ja suositeltu oletus. Käyttäjä
valitsee oletukset kaikille paneeleille lisäosan ikkunassa *Asetukset…*, välilehti *Linjaukset* (QGISin
asetukset, näkyvyys `nakyvyys`, ADR-0031, ADR-0034) ja voi vaihtaa vaihtoehdon muunnoskohtaisesti kysymyskortista. Kun Tampere päättää linjauksesta, se **lukitaan**
(`lukittu: true`), jolloin valintaa ei voi muuttaa ja sitä sovelletaan automaattisesti
(ADR-0008). Koodissa `Decision` / `policy`.
_Vältä_: sääntö (sääntö on sääntömoottorin tarkistus)

**Tulkintakysymys (interpretation question)**:
Monitulkintainen kohta vaihtoehtoineen (tyypit K1–K15), jonka käyttäjä ratkaisee.

**Tietopaketti, tietopohja (knowledge package, knowledge base)**:
Versioitu muuttuva tieto `knowledge/`-kansiossa: koodistot, Katja-liite 4, korjaukset, säännöt,
Ryhdin ja koodiston ristiriidat, kehotteet, Ryhti-skeema ja linjaukset. Tietopohja on niiden
yhdistelmä, jolla on tunnus (esim. TP-2026.11-6) ja manifesti tarkistussummineen.

**Vakiomääräysluettelo (standard regulation list)**:
Katja-asetuksen liite 4 koneluettavana (`knowledge/katja/annex4_*.yaml`). Ehdotusten lähde
(otsikot, kirjaintunnukset, koodiyhdistelmät), ei vaatimus (ADR-0024).

**Ryhdin ja koodiston ristiriita (Ryhti–codelist conflict)**:
Tapaus, jossa Ryhdin validointipalvelu hyväksyy muodon, jonka kansallinen koodisto rajaa pois
(tai päinvastoin), esim. poistunut koodi tai määrityshierarkian ulkopuolinen koodi. Avustaja
noudattaa Ryhtiä ja ilmoittaa ristiriidasta käyttäjälle selvästi; ei sääntövirhe (ADR-0024).
Tunnetut ristiriidat: `knowledge/ryhti/ristiriidat.yaml` (RK-01 …). Koodissa vakavuus
`ristiriita`, `RuleResult.conflict`, `core/conflicts.py`.

**Aineiston teema (source theme)**:
Kaavan lähtöaineiston teemakartta (esim. Viherverkko): oma rajaustaso yleismääräyksineen ja
kohdetasot (ADR-0028). Yhden kartan aineisto on yksi teema. Koodissa `ThemeSource`,
`PlanSource.themes`, `themes_of`.
_Vältä_: teema yksinään, kun voi sekoittua kansalliseen kaavoitusteemaan

**Kansallinen kaavoitusteema (national planning theme)**:
Koodiston kaavoitusteema (`http://uri.suomi.fi/codelist/rytj/kaavoitusteema`) koodi, joka
kytketään aineiston teemaan ja viedään kaavamääräyksille ja -suosituksille (`planThemes`).
Koodissa `ThemeSource.national_themes`, `themes.group_themes`.

**Tason rooli (layer role)**:
Tason tehtävä teemassa: `kaavarajaus`, `aluevaraukset`, `taydentavat`, `viivat`, `pisteet`;
tunnistetaan tason nimestä (`rules_v1.yaml` `kaava.tasoroolit`). Koodissa `LayerSource.role`.

**Pääteema (main theme)**:
Aineiston teema, jonka aluevaraustasolla ovat muiden teemojen aluevaraukset; siitä tulevat
kaavan aluerajaus, nimi, numero ja kopioiden geometria ja avain. Päätellään tai valitaan
(`paateema`). Koodissa `main_theme`, `main_theme_used`.

**Kopio (copy)**:
Saman kohdetyypin kohde toisen teeman tasolla, jonka kärkipisteet ovat 1 cm:n päässä
kanonisesta lähteestä; viedään samana kaavakohteena. Koodissa `PlanFeature.copies`,
`FeatureCopy`, `themes.find_copies`.

**Teemaprojekti (theme project)**:
Kaavasuunnittelijan yhden teeman muunnosprojekti (`*.kma.json`), joka yhdistetään muiden
kanssa yhdeksi kaavaksi (ADR-0028, osa T3). Sen vienti on *teeman Ryhti-JSON (tarkistukseen)*,
tiedostonimen loppu `_teema` (ennen 0.13.3 teemaote, ADR-0030); sen vie kokoaja paneelista
*Kaavan kokoaminen* (ADR-0032, versiosta 0.18.0). Koodissa
`PlanSource.theme_project`, `merged_from`, `core/merge.py`.

**Kaavan kokoaminen (plan assembly)**:
Paikkatietoasiantuntijan työ, jossa teemaprojektit yhdistetään yhdeksi kaavaksi ja kaava
viedään Ryhti-JSONina toimitettavaksi (ADR-0029). Yhdistäminen (`merge`) on sen yksi vaihe.
Koodissa `assembly`.

**Kokoaja (assembler)**:
Henkilö, joka yhdistää teemaprojektit ja vie kaavan: pääkäyttäjä, yleensä paikkatietoasiantuntija.
Käyttöliittymässä jokaisen näkymän ensimmäinen maininta on *kokoaja (pääkäyttäjä)* (ADR-0032).

**Luovutus (handover)**:
Kaavasuunnittelijan kirjaus siitä, että teemaprojekti on valmis yhdistettäväksi: aika,
muistiinpano kokoajalle ja valmiuden yhteenveto (ADR-0029). Tehdään vaiheen *5 Luovutus*
painikkeella *Tallenna ja luovuta…* (ADR-0032, versiosta 0.17.1). Koodissa `Handover`, muistiinpanon
luonnos `PlanSource.handover_note`.

**Valmius (readiness)**:
Teemaprojektin tarkistuslista ennen luovutusta. Neuvoa-antava: ei estä luovutusta (ADR-0029,
K-9). Koodissa `readiness`.

**Palaute ja havainnot teemaprojektille (feedback)**:
Mitä kokoaja lähettää yhdelle teemaprojektille: *palaute* on kokoajan oma teksti
kaavasuunnittelijalle (`Feedback.message`), *havainnot* ovat työkalun tuottamat rivit, jotka
koskevat projektin kohteita tai ryhmiä (`Feedback.items`). Ihmisen kirjoittama teksti on palautetta
tai muistiinpano, työkalun tuotos havaintoja (ADR-0030). Kirjoitetaan teemaprojektin viereen
(`<teemaprojekti>.kokoajalta.json`, muoto 2; ennen 0.14.2 `.palaute.json`, luetaan yhä, ADR-0029).
Koodissa `Feedback`.

**Paneelin istunto (panel session)**:
Paneelin oma tila: projekti, ratkaisut, muokkaukset, linjausvalinnat, tehtävät ja tilarivi.
Jokaisella paneelilla on oma istuntonsa, ja kysymys- ja muokkausosa saa kaiken siltä
(ADR-0029, osa R1). Koodissa `PanelSession` (`plugin/session.py`), `ReviewPanel`
(`plugin/review_panel.py`).

**Kaavan kokoamisen paneeli (assembly panel)**:
Paikkatietoasiantuntijan QGIS-paneeli *Kaavamääräysavustaja: kaavan kokoaminen*: teemaprojektien
luettelo tiloineen, erot, kaavan tiedot, tarkistus ja vienti (ADR-0029, osa R3). Kaavan
kokoaminen tehdään siinä; telakassa ovat tekstimuunnos ja kaavakohdepohjat. Koodissa
`AssemblyPanel`, `AssemblyPage` (`plugin/assembly_panel.py`), `panels.assembly_rows`.

**Kansallinen kaava kartalla (national plan map)**:
Muunnetun kaavan kaavakohteet väliaikaisilla karttatasoilla (ryhmä *Kansallinen kaava*), piirrettynä
koodien mukaan Arhon tyyleillä, jotka ovat lisäosan mukana (`plugin/arho_tyylit/`, muuttamattomat kopiot,
lähde ja lisenssi `LAHDE.md`). Kohde ilman tyyliä on harmaa. Vain esitystä (ADR-0032, osa F). Koodissa
`core/national_map.py`, `linking/national_map.py`.

**Käyttäjän versio (user version)**:
Käyttäjän Muokkaa-välilehdellä tallentama koko kaavamääräysryhmä; sanallisesta tekstistä vain
kohta lähteessä (ADR-0022). Koodissa `UserVersion`.

**Hyväksytty muunnos (approved conversion)**:
Linjauksista vastaavan hyväksymä merkinnän rakenne (`org/tampere/hyvaksytyt.yaml`), jota
sääntöpohjainen muunnos käyttää samalle otsikolle, kirjaintunnukselle ja kaavatasolle.
Ehdotukset tehdään käyttäjän versioista (ADR-0023). Koodissa `approved`.

## Arkkitehtuurisäännöt

1. **Ydin ilman QGISia.** `core`, `knowledge`, `exporters` ja `validation` eivät tuo `qgis`-,
   `PyQt`- tai `openpyxl`-moduulia. Vain `plugin` ja `linking` saavat tuoda QGISin.
   Tarkistaa `tests/unit/test_architecture.py`.
2. **Valinnaiset SDK:t laiskasti.** `anthropic` ja `mistralai` tuodaan vain adapterin sisällä
   (funktiossa), jotta ydin toimii ilman niitä.
3. **Muuttuva tieto on dataa.** Koodiarvoja, liitteen 4 rivejä, sääntöjen metatietoa, kehotteita
   tai skeemaa ei kovakoodata. Ne luetaan tietopohjasta. Tallenna aina koodin URI ja
   koodistoversio.
4. **Tietopohja rakennetaan työkalulla.** `knowledge/` on generoitua paitsi käsin ylläpidettävät
   `katja/annex4_corrections.yaml`, `rules/rules_v1.yaml` (sääntöjen metatieto, määräaikaiset
   kaavamääräykset ja avustajan täydennykset lisätietojen arvoihin; arvotyypit ja yksiköt tulevat
   Arhon asetuksista `lahtoaineistot/arho/`, rakentaja tekee `rules/arvotyypit.yaml`, ADR-0021),
   `rules/sanasto_v1.yaml` (täsmäyksen sanasto ja kaavamääräyslajin haun omat hakusanat;
   rakentaja tekee niistä ja käyttäjän tarkistamista sanastokytkennöistä
   `lahtoaineistot/sanastot/koodit_rakymp.yaml` ja `lahtoaineistot/yso/koodit_yso.yaml`
   tiedoston `rules/hakusanat.yaml`, T-28 H1; kytkentäehdotukset tekee `tools/link_terms.py`,
   ja tarkistamaton kytkentä ei ole käytössä), `org/tampere/linjaukset.yaml` (linjaukset,
   ADR-0008, ADR-0010), `org/tampere/hyvaksytyt.yaml` (hyväksytyt muunnokset; lisätään työkalulla
   `tools/approve_conversions.py`, ADR-0023; ensimmäinen merkintä muuttaa samankaltaisten
   ryhmien kehotteen esimerkkejä, joten tallenteet tarkistetaan),
   `ryhti/ristiriidat.yaml` (Ryhdin ja koodiston tunnetut ristiriidat testipäivineen, ADR-0024;
   rakentaja tarkistaa, että jokainen säännön `ristiriita`-alatapaus on luettelossa),
   `prompts/v1/`–`prompts/v6/` (kehotteet, aktiivinen v6: `kehote.yaml`, `jarjestelmaohje.md`,
   `jarjestelmaohje_laadinta.md`, `konteksti.md`, `laadintaohje.md`, `kayttajan_versio.md`,
   `kysymystyypit.yaml`, `esimerkit.yaml`; ADR-0013, ADR-0017, ADR-0022, ADR-0024, ADR-0027; pyynnön
   muutos edellyttää tallenteiden äänittämistä uudelleen, vanhat versiot jäävät
   jäljitettävyyden vuoksi) ja `llm/hinnasto.yaml` (kielimallien hinnat). Muuta lähdettä tai rakentajaa ja aja `python tools/build_knowledge.py`, myös
   käsin ylläpidettävän tiedoston muutoksen jälkeen (tarkistussummat). Kehotteen muutos
   kasvattaa kehoteversiota, ja tallennetut vastaukset (`tests/recorded_llm/`) äänitetään
   uudelleen. Lähdeaineistoja (`lahtoaineistot/`) ei muokata.
5. **Kielimallille ei koskaan lähetetä PDF:iä tai kuvia**, vain käyttäjän hyväksymä
   määräysteksti ja tarvittava konteksti. Mallin koodikentät ovat enumeraatioita.
6. **VOOKA-tilassa sanallinen teksti on koskematon.**
7. **Ei salaisuuksia säilöön tai lokeihin.** API-avaimet `QgsAuthManager`iin
   (`plugin/auth.py`); kehityksessä ympäristömuuttujat `ANTHROPIC_API_KEY`, `MISTRAL_API_KEY`,
   `RYHTI_API_KEY`. Avainta ei kirjoiteta projektitiedostoon, `QgsSettings`iin, lokiin,
   testiaineistoon eikä commitiin.
8. **Pidä yksinkertaisena.** Yksi kehittäjä tekoälyavusteisesti: stdlib + PyYAML ytimessä, ei
   omaa sääntökieltä, ei taustapalvelua.
9. Lisenssi GPL-2.0-or-later. Uudet riippuvuudet GPL-yhteensopivia.
10. **Ei Arho-riippuvuutta.** Mikään toiminto tai hyväksymiskriteeri ei saa edellyttää Arhoa,
    Arhon tietokantaa tai kaavasuunnittelijoiden tai kaavoittajien työpanosta ennen vaiheita
    5–6 (ADR-0012, ADR-0027). Arhon kirjasto-YAML on valinnainen vientimuoto.
11. **Vaatimukset Ryhdistä, koodistoista ja kaavatietomallista (ADR-0024).** Säännön, virheen,
    varoituksen tai huomion peruste on Ryhdin validointisääntö tai tietomääritys, kansallinen
    koodisto tai kansallinen kaavatietomalli; Katja-asetus, liite 4, opas tai muistio ei riitä.
    Ristiriidassa ratkaisee Ryhdin validointipalvelun hyväksymä muoto, todettuna Syken
    testiympäristössä (päivä ja tulos kirjataan). Ryhdin ja koodiston ristiriidat ovat dataa
    tietopohjassa (`knowledge/ryhti/ristiriidat.yaml`), ja niistä ilmoitetaan käyttäjälle
    selvästi erillään sääntövirheistä (vakavuus `ristiriita`, ei estä vientiä).
12. **Ei turhia uusia tiedostoja; muotoversion nosto on sallittu (päätös 20.12.2026).** Toistaiseksi
    ei ole ongelma, jos muotoversio nousee, vaan oleellisempaa on välttää turhia uusia käyttäjille
    näkyviä tiedostoja. Kun tieto on tallennettava, lisää se mieluummin olemassa olevaan tiedostoon
    (esim. muunnosprojektiin, `FORMAT_VERSION` +1, vanhat tiedostot avautuvat) kuin uuteen
    sivutiedostoon, ja jos tieto katoaisi tallentamatta, tallenna se olemassa olevaan tiedostoon.

## Komennot

Kehitysympäristö (Windows, PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev,llm]"
```

| Tehtävä | Komento |
|---|---|
| Testit | `.\.venv\Scripts\python -m pytest` |
| Lint ja muotoilu | `.\.venv\Scripts\ruff check .` ja `.\.venv\Scripts\ruff format .` |
| Tietopohjan rakennus | `.\.venv\Scripts\python tools\build_knowledge.py` |
| Tietopohja ajan tasalla? (CI) | `.\.venv\Scripts\python tools\build_knowledge.py --check` |
| Hakusanojen sanastokytkentä (ehdotus käyttäjän tarkistettavaksi; YSO verkosta) | `.\.venv\Scripts\python tools\link_terms.py rakymp <vienti.jsonld>` ja `.\.venv\Scripts\python tools\link_terms.py yso [--kuiva]` |
| Claude-piikki (kuiva / live) | `.\.venv\Scripts\python tools\spike_claude.py [--live]` |
| Syken validointitesti | `.\.venv\Scripts\python tools\syke_validate.py` |
| PDF:n tekstinpoiminta (paikallinen, `work/`) | `.\.venv\Scripts\python tools\extract_pdf_text.py <pdf> --out work\kooste.txt` |
| Muunnos (sääntöpohjainen) | `.\.venv\Scripts\kma convert work\kooste.txt --kartta 1 [--linjaus L-03=kappaleittain] [--asetukset valinnat.yaml]` |
| Hybridimuunnos (arvio / ajo) | `.\.venv\Scripts\kma convert work\kooste.txt --kartta 1 --kielimalli claude --arvio` ja `… --budjetti 3 [--projekti aiempi.kma.json]` |
| Tarkistus (säännöt, skeema, Syke) | `.\.venv\Scripts\kma validate <projekti>.kma.json [--syke]` |
| Koko kaava GeoPackage-tasoista (ADR-0025; lähdetason koordinaatisto, ei topologiaa) | `.\.venv\Scripts\kma kaava tests\data\kaava_asetukset.yaml --ulos work\kaava [--syke]` |
| Monen teeman kaava (ADR-0028; synteettinen aineisto ja sen teko, rikottu aineisto `tests\data\teemat\rikottu\`) | `.\.venv\Scripts\python tools\make_theme_test_data.py` ja `.\.venv\Scripts\kma kaava tests\data\teemat\teemat_asetukset.yaml --ulos work\teemat [--syke]` |
| Teemaprojektien yhdistäminen (ADR-0028 T3; synteettiset teemaprojektit `tests\data\teemat\projektit\`, asetukset antavat kaavan tiedot ja korttien valinnat) | `.\.venv\Scripts\kma kaava yhdista <a>.kma.json <b>.kma.json --ulos work\yhdistetty [--asetukset tests\data\teemat\teemat_asetukset.yaml] [--syke]` |
| Kaavakohdepohjat Arhon muodossa (ADR-0026; pohjat muunnoksesta / kirjaston tarkistus) | `.\.venv\Scripts\kma pohjat tee <projekti>.kma.json --ulos work\pohjat.yaml` ja `.\.venv\Scripts\kma pohjat tarkista work\pohjat.yaml [--syke]` |
| Muokkauksista oppiminen (mittari, sanastoehdotukset, hyväksyttävät) | `.\.venv\Scripts\kma learn <projekti>.kma.json [toinen.kma.json …] [--sanasto work\sanastoehdotukset.yaml]` |
| Hyväksytyt muunnokset tietopohjaan (sitten rakennus) | `.\.venv\Scripts\python tools\approve_conversions.py <nimi>_hyvaksyttavat.yaml --hyvaksyja <yksikkö> [--valitse 1,3] [--kuiva]` |
| Arviointi testiaineistolla | `.\.venv\Scripts\python tools\evaluate.py [--yksikot] [--hybridi claude] [--vertailu]` |
| Laadintatilan arviointi (uudet määräykset) | `.\.venv\Scripts\python tools\evaluate.py --laadinta [--hybridi claude] [--vertailu]` |
| Hybridin arviointi live (arvio ensin, tallentaa vastaukset) | `.\.venv\Scripts\python tools\evaluate.py --hybridi claude --live --arvio` |
| Verkkotestit (avain tarvitaan) | `.\.venv\Scripts\python -m pytest -m live` |
| Lisäosan zip toiselle koneelle (tietopohja mukana `tietopohja/`-kansiossa) | `.\.venv\Scripts\python tools\package_plugin.py` → `work\kaavamaaraysavustaja-<versio>.zip` |
| QGIS-savutesti, kaavakohdepohjat (paikallinen, ei CI) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_templates_smoke.py work\pohjat_savu` |
| Rikottu testikaava (geometriatarkistukset, 4C) ja sen Syke-vastausten tallennus (avain tarvitaan) | `.\.venv\Scripts\python tools\make_broken_plan.py` ja `.\.venv\Scripts\python tools\record_syke_geometry.py [--kuiva]` |
| QGIS-savutesti, geometriatarkistukset (paikallinen, ei CI) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_geometry_smoke.py` |
| QGIS-savutesti, kaava paneeleissa Teemaprojekti ja Kaavan kokoaminen (paikallinen, ei CI) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_plan_smoke.py work\kaava_savu` |
| QGIS-savutesti, teemataulukko (paikallinen, ei CI; `$env:KMA_SYKE="1"` lisää Syken tarkistuksen kehitysavaimella) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_themes_smoke.py work\teemat_savu` |
| QGIS-savutesti, teemaprojektien yhdistäminen (paikallinen, ei CI; `$env:KMA_SYKE="1"` lisää Syken tarkistuksen kehitysavaimella) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_merge_smoke.py work\yhdistys_savu` |
| QGIS-savutesti, paneelit Teemaprojekti ja Kaavan kokoaminen sekä palaute (ADR-0029 R2–R4; paikallinen, ei CI; `$env:KMA_SYKE="1"` lisää Syken tarkistuksen kehitysavaimella) | `$env:QT_QPA_PLATFORM="offscreen"; C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_panels_smoke.py work\paneelit_savu` |
| QGIS-savutesti (paikallinen, ei CI) | `C:\OSGeo4W\bin\python-qgis.bat tests\qgis\qgis_smoke.py` tai `$env:KMA_QGIS_PYTHON="C:\OSGeo4W\bin\python-qgis.bat"; .\.venv\Scripts\python -m pytest -m qgis` |

CI (`.github/workflows/ci.yml`) ajaa ruffin, tietopohjan `--check`-tarkistuksen ja pytestin
ilman QGISia ja ilman verkkoa. `@pytest.mark.live`- ja `@pytest.mark.qgis`-testit eivät aja
oletuksena. Telakan logiikka on `core/workflow.py`:ssä, jotta se testataan CI:ssä; `plugin/`
vain kokoaa widgetit ja ajaa työn `QgsTask`issa (ADR-0017). Hybridin laatuportti toistaa tallennetut
vastaukset (`tests/recorded_llm/`). Paikalliset työtiedostot
(PDF-poiminnat, muunnostulokset) kuuluvat `work/`-kansioon, joka ei mene säilöön.

Ympäristöhuomio: tämän kehityskoneen Bash-työkalu kaatuu, jos komennossa on ä/ö-merkkejä.
Kirjoita Python-skriptit tiedostoihin, käytä glob-kuvioita (esim. `"LIITE 3*.xlsx"`) tai
PowerShelliä.

## Käyttäjän tehtävät

Käyttäjälle jäävät tehtävät (paikkatietoasiantuntija, kaavasuunnittelijat, kaavoittajat, avaimet,
työasema) kirjataan **aina** tiedostoon [`docs/kayttajan_tehtavat.md`](docs/kayttajan_tehtavat.md)
tunnisteella T-nn, vaiheella ja tilalla, ennen committia. Vaiheen alussa käy lista läpi; kun
käyttäjä kertoo tehneensä tehtävän, päivitä tila. Vaiheraporttiin riittää viittaus listaan.

Painotus (ADR-0016): ensin QGISissa kokeiltava käyttöliittymä, myös uusien sanallisten
määräysten muuntamiseen; käyttäjän palaute ohjaa jatkokehitystä.

## Git ja GitHub

- Tee commitit ja pushaa ne GitHubiin (`origin`, haara `main`) kysymättä erikseen varmistusta. Kysy ensin vain, jos siihen on erityisen hyvä syy, esimerkiksi:
  - muutos on vaikeasti peruttava (force push, historian uudelleenkirjoitus, haarojen tai tiedostojen poistaminen)
  - commitiin päätyisi salaisuuksia, henkilötietoja tai aineistoja, joiden julkaisuoikeus on epävarma (säilö on julkinen)
  - muutos poikkeaa siitä, mitä on pyydetty
- Commit-viestit kirjoitetaan suomeksi.
