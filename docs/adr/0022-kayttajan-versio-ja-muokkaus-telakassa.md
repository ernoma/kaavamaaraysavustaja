# ADR-0022 Käyttäjän versio ja kaavamääräysryhmän muokkaus telakassa Arhon lomakkeen tapaan

- Tila: hyväksytty 30.11.2026 (versio 0.4.0). Käyttäjän päätökset 30.11.2026 (T-18): muokkaus
  telakassa, käyttäjän versio muutosluettelon tilalle, ja kielimallin on voitava käsitellä myös
  muokattuja ryhmiä.
- Lähde: [`suunnitelma_kaavamaaraysryhman_muokkaus.md`](../suunnitelma_kaavamaaraysryhman_muokkaus.md)
  vaihe B (luvut 4, 5, 6, 9 ja 10, liitteet A ja B); palaute P3-02–P3-04
  ([`palaute_vaihe3.md`](../palaute_vaihe3.md)); ADR-0019 ja sen täydennys 30.11.2026, ADR-0020,
  ADR-0021; Arho-lisäosan lähdekoodi, commit `fe456a8`; Syken testiympäristö 30.11.2026.
- Korvaa: ADR-0019:n ja ADR-0020:n muutosluettelon telakan tallennusmuotona. Asetustiedoston
  `muokkaukset` säilyy komentorivin erätyökaluna.

## Tausta

Versioissa 0.3.4–0.3.6 käyttäjän muutokset tallentuivat muutosluetteloksi (`StructureEdit`), joka
sovellettiin avustajan rakenteeseen uudelleenajossa. Kokeilussa ilmeni kolme ongelmaa:

- lisätiedon kohde oli epäselvä, koska lisätty kaavamääräys oli kohteena vasta uudelleenajon
  jälkeen (P3-02);
- kaavamääräyksen poisto ei vienyt lisätietoja mukanaan, vaan muutos jäi "orvoksi" (P3-03);
- väliaikaisen määräyksen paikka oli epäselvä (P3-04).

Arhossa ryhmää muokataan lomakkeella, jossa lisätiedot ovat kaavamääräyksen kortin sisällä, ja
*OK* tallentaa koko ryhmän. Lisäksi muokattua ryhmää ei voinut lähettää kielimallille, koska
mallin vastaus olisi korvannut käyttäjän rakenteen.

## Päätös

1. **Käyttäjän versio** (`UserVersion`, `core/versions.py`) on ryhmäkohtainen tallennettu ryhmä:
   - otsikko, kirjaintunnus, tyyppi (aluevaraus, osa-alue, viiva, piste) ja geometria;
   - kaavamääräykset järjestyksessä: laji URIna koodistoversioineen, arvo, lisätiedot arvoineen
     ja sanallisen määräyksen lajit;
   - sanallisista määräyksistä ja suosituksista vain kohta lähdetekstissä (`text_span`), ei
     tekstiä. Teksti luetaan aina lähteestä, joten R-19 pysyy voimassa;
   - tunnistus otsikolla ja kirjaintunnuksella kuten ratkaisuissa sekä lähdetekstin tiiviste;
   - tekijä, aika, perustelu, muutokset selkokielellä ja avustajan ehdotuksen tiiviste
     tallennushetkellä;
   - kielimallilta otetut tulkintakysymykset.
2. **Uudelleenajossa** avustaja muuntaa ja kysyy kuten ennen. Käyttäjän versio on lopputulos, ja
   sääntömoottori tarkistaa sen. Avustajan ehdotus säilyy vertailuna
   (`SourceUnit.assistant_proposal`). Jos se on muuttunut tallennuksen jälkeen (uusi linjaus tai
   tietopohja), Muokkaa-välilehti kertoo sen ja näyttää eron. Jos lähdeteksti on muuttunut,
   versiota ei käytetä automaattisesti: käyttäjä valitsee *Käytä silti* tai jatkaa ehdotuksesta.
   Versio ratkaisee ryhmän rakennetta koskevat kysymykset (K1, K2, K5, K7 ja K8). Muut kysymykset
   ovat avustajan, ja niihin vastataan kuten ennen.
3. **Muokkaus telakassa** (`core/editor.py`, `plugin/dock.py`): Muokkaa-välilehti on Arhon
   kaavamääräysryhmälomakkeen kaltainen, osat allekkain kapeassa telakassa:
   - ryhmän tiedot: otsikko, kirjaintunnus ja tyyppi sekä lähteen otsikko vertailuna;
   - kaavamääräyskortit: nimi, päämääräys-merkintä ja poisto, joka vie lisätiedot mukanaan;
   - lisätiedot kortin sisällä (*+ Lisätieto*), kukin omalla arvokentällään;
   - suureen arvo Arhon arvotyypin ja yksikön mukaan (`rules/arvotyypit.yaml`);
   - sanallinen määräys: teksti lukittuna, laji lisättävissä ja poistettavissa (R-03),
     kaavamääräyslaji valittavissa sanallisten joukosta; suositukset lukittuina;
   - kaavamääräyksen haku kaavatason koodeista otsikkotason koodein ryhmiteltynä;
   - elävä tarkistus jokaisen muutoksen jälkeen, viestit kortin kohdalla;
   - *Ero ehdotukseen*, *Tallenna muutokset*, *Peru* ja *Palauta ehdotus*.

   Tallennus päivittää ehdotuksen ja Ryhti-JSONin heti ilman uudelleenajoa ja ⏳-tilaa.
4. **Rajoitusmerkinnät** (rr, mrr, tr, mrk): rajoitus (sanallisen määräyksen alakoodi, joka ei
   ole sanallinen määräys, suunnittelu-, rakentamis- tai suojelumääräys) on sanallinen
   kaavamääräys, joka kantaa lähdetekstin ja ottaa lisätietoja (osa-alue, väliaikainen määräys).
   Muunnos siirtää tekstin rajoitukselle, ja tarkistussäännöt pitävät rajoitusta ryhmän omana
   kaavamääräyksenä (R-08, R-09, R-15). R-03 vaatii sille sanallisen määräyksen lajin kuten
   Ryhti. Väliaikainen määräys ei vaikuta liitteen 4 vertailuun (R-15, kirjaintunnus), koska
   liitteen 4 rivit eivät luettele sitä, vaikka Ryhti sen vaatii (R-14).
5. **Kielimalli ja muokattu ryhmä** (`core/suggestions.py`, kehote v4):
   - Muokattu ryhmä lähetetään kielimallille kuten muut, kun kielimalli on valittu eikä ryhmä ole
     varma (virheitä, varoituksia tai avoimia kysymyksiä). Painike *Pyydä kielimallin ehdotus*
     lähettää valitun ryhmän aina, ja kustannusarvio näytetään ensin.
   - Tehtävässä vaiheen 1 tulos on avustajan ehdotus, ja käyttäjän versio on oma osansa
     (`kayttajan_versio`) ohjeineen (`prompts/v4/kayttajan_versio.md`). Järjestelmäohjeet,
     staattinen konteksti ja muokkaamattomien ryhmien tehtävät ovat merkki merkiltä samat kuin
     v3:ssa, joten tallennetut vastaukset pätevät (testi).
   - Pyynnön avain sisältää käyttäjän version, joten saman version vastaus käytetään uudelleen
     ilman kutsua.
   - Vastaus ei korvaa versiota. Erot näytetään ehdotuksina: lisätieto, sanallisen määräyksen
     laji, kaavamääräys, tulkintakysymys ja huomautus (esim. malli ei ehdottanut käyttäjän
     lisäämää kaavamääräystä). Käyttäjä ottaa ehdotukset käyttöön tai hylkää ne yksitellen, ja
     ne tallentuvat versioon tallennettaessa.
   - Vastausmuoto ei muuttunut. Luku-, arvoväli- ja aikaväliarvot jäävät käyttäjälle, koska niiden
     lisääminen muuttaisi myös VOOKA-pyyntöä (erillinen päätös).
6. **Siirtymä ja komentorivi**: projektin muoto on 4. Muotojen 2–3 muutosluettelot muuttuvat
   avattaessa käyttäjän versioiksi. Tallennetussa ehdotuksessa muutokset ovat jo mukana, joten
   versio tehdään siitä, ja avustajan ehdotuksen tiiviste täydentyy ensimmäisessä
   uudelleenajossa. Asetustiedoston `muokkaukset` tehdään käyttäjän versioon (tai avustajan
   ehdotukseen) ja tallennetaan versiona. `kma convert --projekti` tuo aiemman projektin versiot.
7. **Alakohdat** (K9) eivät enää peri yläkohdan muokkauksia: muokkaus koskee vain ryhmää, jolle
   se tehtiin, kuten Arhossa.
8. **Tietopohja TP-2026.11-5**: kehote v4. Muunnostulos muuttuu vain rajoitusmerkinnöillä, joita
   testiaineistossa ei ole.

## Syken testiympäristö 30.11.2026

Synteettinen yleiskaava, yksi ryhmä kerrallaan (`ryhti_json.synthetic_plan`):

| Tapaus | Ryhti |
|---|---|
| määräaikainen rakentamisrajoitus (osa-alue, väliaikainen) ilman tekstiä ja lajia + erillinen sanallinen määräys | hylkää: rajoitukselta puuttuu sanallisen määräyksen laji |
| sama ilman erillistä sanallista määräystä | hylkää (sama syy) |
| rajoitus, jolla teksti ja laji (osa-alue, väliaikainen) | hyväksyy |
| rajoitus, jolla teksti mutta ei lajia | hylkää |
| rakentamisrajoitus (osa-alue), laji ilman tekstiä | hyväksyy |
| rajoitus tekstein ja lajein + toinen sanallinen määräys | hyväksyy |
| pelkkä sanallinen määräys aluemaisessa ryhmässä ilman osa-aluetta | hylkää: pääkäyttötarkoitus tai osa-alue puuttuu |
| muokatut esimerkkiryhmät avustajan viennistä: Työpaikkojen alue + Asumisen alue + osuus 30 %; mrr + väliaikainen (aikavälin kanssa ja ilman) + laji; Työpaikkojen alue + sallittu kerrosala 6 000 `k-m2` käsin | hyväksyy kaikki |

## Seuraukset

- Muutosluettelon telakkatoiminnot (`edit_view`, `add_info`, `pending_edits` …) poistuivat.
  `core/edits.py` sisältää yhteiset apufunktiot ja asetustiedoston muutokset.
- Testit: `test_versions.py` (tallennus, palautus, uudelleenajo, vanhentuminen, poisto, siirtymä,
  komentorivi, viennit), `test_editor.py` (lomake, arvot, lajit, tarkistus, ero) ja
  `test_suggestions.py` (pyyntö, ehdotukset, muokkaamattomien pyynnöt ennallaan). QGIS-savutesti
  käy läpi yleiskaavaesimerkin kuvakaappauksin.
- Avustajan parannukset (uusi linjaus tai tietopohja) eivät päivity muokattuun ryhmään, mutta ero
  näytetään. Vaihe C (muokkauksesta hyväksytyksi muunnokseksi) hyödyntää käyttäjän versioita.
- Ruotsinkielinen otsikko, kaavoitusteemat, ryhmänumero ja yleismääräysryhmien muokkaus ovat
  vaiheessa D.
