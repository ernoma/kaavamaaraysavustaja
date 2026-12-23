# Suunnitelma: kokeiluhuomiot versiosta 0.20.2 (Tekstimuunnos)

- Tila: **hyväksytty 23.12.2026** (K-1–K-4 suositusten mukaan, tehtävä T-69). Toteutettu: osa A 0.20.3, osat B–D 0.21.0.
- Lähde: käyttäjän huomiot kokeilusta 23.12.2026.
- Liittyy: ADR-0031 (Tekstimuunnos ja Linjaukset-ikkuna), ADR-0032 (pääkäyttötarkoitus), ADR-0033 (haku).
  Päätökset: ADR-0034.
- Rajaus: kielimallin kehotteisiin, tallenteisiin ja kielimallille lähtevään pyyntöön ei kosketa.

## 1 Yhteenveto

| Huomio | Muutos | Osa |
|---|---|---|
| Liikennealue sai pääkäyttötarkoituksen ja tyypin aluevaraus, vaikka merkintä on viiva | Virhe. Avustaja kysyy kohteen tyypin eikä oleta aluevarausta | A |
| Tulkintakysymykset vain Ehdotus-välilehdelle | Kysymykset siirtyvät *Ehdotus*-välilehden sisään | B |
| Kielimalli Linjaukset-ikkunaan, ikkunan nimeksi Asetukset | Ikkuna *Asetukset…*, jossa ovat linjaukset ja kielimalli | C |
| Ryhti-JSON ylemmän tason välilehdeksi *Lisätieto* | Viimeinen välilehti *Kaavakohdepohjien* jälkeen, nimi *Tekniset tiedot* (K-3) | D |
| *Kaavakohdepohjat* → *Arhon kaavakohdepohjat* | Välilehden nimi | D |
| Teksti ”kaavakohteet tehdään…” | *Kaavamerkinnät muunnetaan paikkatietoaineistosta paneelissa Teemaprojekti.* | D |

## 2 Miksi liikennealueesta tuli aluevaraus

Toistettu ytimessä samalla otsikolla ja ratkaisulla:

| Vaihe | Kaavamääräyslaji | Lisätieto | Geometria | Avoimet kysymykset |
|---|---|---|---|---|
| Muunnoksen jälkeen | vain sanallinen määräys | – | ei tiedossa | kaavamääräyslaji (K5), geometriatyyppi (K8) |
| Lajiksi valittu Liikennealue | `liikennealue` | **`paakayttotarkoitus`** | **alue** | **ei yhtään** |
| Lisäksi K8 = viiva | `liikennealue` | – | viiva | ei yhtään |

- Avustaja kysyi siis geometriaa, mutta lajikysymyksen vastaus **poisti geometriakysymyksen ennen kuin
  siihen ehti vastata**. Kun geometria ei ole tiedossa ja koodi voi olla aluevaraus,
  `convert.structure_from_code` olettaa alueen ja lisää pääkäyttötarkoituksen.
- Oletus on väärä myös koodiston mukaan. Liikennealueen kuvaus sanoo, että koodi voi liittyä kohteeseen, joka
  on *alue, viiva tai piste*. Pääkäyttötarkoitus kuuluu vain aluevaraukselle.
- Sama koskee kaikkia koodeja, jotka voivat olla pääkäyttötarkoitus: yleiskaavassa 88 valittavaa koodia 163:sta.
- Teemaprojektissa geometria tulee tasosta, joten oletusta ei tarvita. Osa A varmistaa sen testillä.

**Kiertotapa nyt (0.20.2):** vastaa ensin kysymykseen *Geometriatyyppi* ja vasta sitten kaavamääräyslajiin,
tai vaihda jälkikäteen *Muokkaa*-välilehdellä tyypiksi *Viiva* ja tallenna. Molemmissa pääkäyttötarkoitus jää
pois.

## 3 Muutokset

### A Kohteen tyyppi kysytään, ei oleteta (0.20.3)

1. **Ei oletusta.** Kun käyttäjä valitsee kaavamääräyslajin itse eikä geometria ole tiedossa, ryhmä saa vain
   valitun lajin. Pääkäyttötarkoitusta ei lisätä, ja kysymys geometriasta jää avoimeksi.
2. **Kysymys selkokielelle.** *Geometriatyyppi* → **Millaisella kohteella merkintä esitetään?** Vaihtoehdot ovat
   samat kuin Muokkaa-välilehden tyypissä:

   | Vaihtoehto | Vaikutus, joka näkyy kortissa |
   |---|---|
   | Aluevaraus | Laji on alueen pääkäyttötarkoitus. |
   | Osa-alue | Alue aluevarauksen päällä; lisätieto osa-alue. |
   | Viiva | Ei pääkäyttötarkoitusta. |
   | Piste | Ei pääkäyttötarkoitusta. |

   Jos vastaus on *Aluevaraus* mutta laji ei voi olla pääkäyttötarkoitus, avautuu nykyinen kysymys *Valitse
   pääkäyttötarkoitus*.
3. **Järjestys.** Kohteen tyyppi kysytään ennen kaavamääräyslajia. Silloin haku näyttää heti kyseiselle
   geometrialle sopivat koodit ensin (ADR-0033). Käyttäjä voi silti vastata kummassa järjestyksessä tahansa, ja
   tulos on sama.
4. **Aiemmat ratkaisut.** Tallennettu vastaus *alue* toimii kuten ennen. Avatussa muunnoksessa, jossa laji on
   valittu mutta geometriaa ei ole kysytty, kysymys avautuu ja oletettu pääkäyttötarkoitus poistuu, kunnes siihen
   vastataan. Muokkaa-välilehdellä tallennettu käyttäjän versio ei muutu.
5. **Ennallaan:**
   - Otsikko, joka on suoraan aluevarauksen nimi (esim. LIIKENNEALUE), tulkitaan yhä aluevaraukseksi.
   - Kysymyksen *Valitse pääkäyttötarkoitus* vastaus tekee aina aluevarauksen.

**Toteutus:** `core/convert.py` (`structure_from_user_code`, kysymys K8), `core/decisions.py` (vastausten
vaikutus), `core/versions.py` ja `core/workflow.py` (kortin tekstit, seuraava kysymys). K8 kuuluu kielimallille
välitettäviin kysymyksiin, joten uudet vaihtoehdot ja järjestys tehdään **kortin esitykseen**, jos ne
muuten muuttaisivat pyyntöä. Tallennetut vastaukset (`tests/recorded_llm/`) näyttävät, muuttuiko se.

**Testit ensin epäonnistuvina:** käyttäjän otsikko ja Liikennealue ilman geometriaa; vastaukset kummassakin
järjestyksessä neljällä tyypillä; vanha vastaus *alue*; ratkaisun laajuus *Kaikki samankaltaiset*;
teemaprojektin viivataso. Sen jälkeen viivatapaus tarkistetaan Syken testiympäristössä.

### B Tulkintakysymykset vain Ehdotus-välilehdellä (0.21.0)

1. *2 Ehdotus* -näkymän alaosan **Tulkintakysymykset** siirtyvät alivälilehden *Ehdotus* sisään ryhmän tietojen
   alle. Niiden välissä on säädettävä jakaja. *Muokkaa* saa koko korkeuden.
2. Teemaprojektin rivi *Kirjaintunnus* siirtyy kysymysten mukana. Sen *Muokkaa →* toimii kuten ennen.
3. **Avoimet kysymykset eivät katoa näkyvistä:** alivälilehden otsikko kertoo määrän, esim. *Ehdotus (2 avointa)*.
4. Toiminnot, jotka vievät kysymyksiin (*Näytä kysymykset*, *Ratkaise kysymykset ja muokkaa ryhmiä →*), avaavat
   myös alivälilehden *Ehdotus*.

**Toteutus:** `plugin/review_panel.py` (`_review_tab`). Sama osa on kaikissa kolmessa paneelissa (K-2).

### C Linjaukset-ikkunasta Asetukset (0.21.0)

1. **Nimi.** Valikossa, työkalupalkissa ja Tekstimuunnoksessa *Linjaukset…* → **Asetukset…**. Kyseessä on
   ikkuna, kuten nyt, ei uusi telakoitava paneeli.
2. **Kaksi välilehteä:** *Linjaukset* (sisältö ennallaan) ja *Kielimalli* (malli, budjettiraja, *Näytä
   lähetettävä sisältö ennen lähetystä* ja *API-avaimet…*).
3. **Kielimalli koskee vain Tekstimuunnosta**, ja välilehti kertoo sen. Linjaukset ovat oletuksia kaikille
   paneeleille.
4. **Maksullinen ajo ei saa yllättää:**
   - Valintaa ei muisteta: QGISin käynnistyksen ja *Resetoi lomake* -toiminnon jälkeen on aina *Ei kielimallia*.
   - Kun malli on valittu, *1 Syöte* näyttää *Muunna*-painikkeen yllä rivin *Kielimalli: Claude, budjettiraja
     2,00 $*. Ilman mallia riviä ei ole.
   - Kustannusarvio vahvistetaan ennen lähetystä kuten nyt.
5. *Syöte*-välilehden linjausyhteenveto säilyy, ja sen painike on *Asetukset…*. Kielimallin vaihto ei aja
   muunnosta uudelleen eikä kysy avoimista muunnoksista.
6. Tallennetut linjausvalinnat ja budjetti säilyvät, koska QGISin asetusten avaimet eivät muutu.
7. **Samanniminen asia:** Teemaprojektissa on jo *Tallenna vain asetukset…* ja *Avaa vain asetukset…*, jotka
   tarkoittavat kaavan tasoja, kenttiä ja tietoja (K-4).

**Toteutus:** `plugin/dialogs.py` (`PolicyDialog` → `SettingsDialog`), `plugin/plugin.py`, `plugin/dock.py`,
viittaukset *Linjaukset…*, *Avaimet…* ja *Syöte-välilehden kielimalli* teksteissä (`core/workflow.py`,
`plugin/review_panel.py`, `plugin/templates_page.py`).

### D Välilehdet ja tekstit (0.21.0)

1. **Välilehdet:** *1 Syöte*, *2 Ehdotus*, *3 Vienti*, *Arhon kaavakohdepohjat*, *Tekniset tiedot* (K-3 b).
2. **Ryhti-JSON** poistuu Ehdotuksen alivälilehdistä ja tulee viimeiselle välilehdelle.
   - Alussa lukee: *Ryhti-JSON on tekninen tiedostomuoto. Et tarvitse sitä muunnoksessa, mutta siitä voi olla
     apua esimerkiksi keskustelussa kokoajan (pääkäyttäjän) kanssa.*
   - Valinta *Valittu yksikkö / Koko muunnos* ja *Kopioi* säilyvät. Koska yksikkölista on toisella
     välilehdellä, valitun ryhmän otsikko näkyy tässä.
   - Kaavan kokoamisen *4 Tarkistus* → *Ryhti-JSON* ei muutu.
3. **Teksti** *1 Syöte* -välilehdellä: *Tekstimuunnos tekee kaavamääräysryhmät. Kaavamerkinnät muunnetaan
   paikkatietoaineistosta paneelissa Teemaprojekti.* Painikkeen *Siirry Teemaprojektiin* vihje samoin.

**Toteutus:** `plugin/dock.py`, `plugin/review_panel.py` (`_json_page` pois), `plugin/templates_page.py` ja
`core/template_dock.py` (viittaukset välilehden nimeen).

### Jokaisessa versiossa

Yksikkötestit, muuttuneiden paneelien QGIS-savutestit (`qgis_smoke`, `qgis_templates_smoke`, `qgis_plan_smoke`,
`qgis_panels_smoke`, `qgis_merge_smoke`; niissä on välilehtien nimiä ja järjestysnumeroita), käyttöohje,
CLAUDE.md:n sanasto (*Linjaus*: ikkunan nimi), ADR-0034 ja kokeilutehtävä.

**Järjestys:** A ensin omana versionaan, koska se korjaa väärän tuloksen. B, C ja D muuttavat samoja näkymiä ja
savutestejä, joten ne tehdään yhteen versioon.

## 4 Kysymykset (tehtävä T-69, suositukset hyväksytty 23.12.2026)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | Missä kohteen tyyppi kysytään, kun se ei ole tiedossa? | a) kysymyskortissa ennen kaavamääräyslajia; b) lisäksi valinnaisena kenttänä *1 Syöte* -välilehdellä | **a**: kysytään vain, kun tieto puuttuu, eikä Syöte pitene. Kentän voi lisätä myöhemmin |
| K-2 | Missä paneeleissa kysymykset siirtyvät Ehdotus-välilehdelle? | a) kaikissa kolmessa; b) vain Tekstimuunnoksessa | **a**: sama näkymä toimii kaikkialla samoin |
| K-3 | Ryhti-JSON-välilehden nimi | a) *Lisätieto* (toiveesi); b) *Tekniset tiedot*; c) *Ryhti-JSON* | **b**: *lisätieto* on jo kaavamääräyksen osa (esim. pääkäyttötarkoitus), joten välilehti voisi näyttää niiden muokkauspaikalta |
| K-4 | Teemaprojektin *vain asetukset* -toiminnot, kun ikkunan nimi on *Asetukset* | a) *Tallenna vain kaavan asetukset…* ja *Avaa vain kaavan asetukset…*; b) ennallaan | **a**: kaksi eri asiaa erottuu nimestä |
