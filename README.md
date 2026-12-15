# Kaavamääräysavustaja

Työkalu sanallisten kaava- ja yleismääräysten muuntamiseen kaavamääräysryhmiksi, jotka Ryhti hyväksyy ja jotka noudattavat kansallisia koodistoja ja kansallista kaavatietomallia: Ryhti-JSONiksi ja valinnaisesti Arhon kaavamääräysryhmäkirjastoksi. Lisäksi se kokoaa QGISin tasoista koko kaavan Ryhti-JSONin ja tekee kaavakohdepohjia Arhon muodossa. Vaatimukset tulevat vain Ryhdistä, koodistoista ja kaavatietomallista. Katja-asetuksen liitteen 4 vakiomääräysluettelo on ehdotusten lähde, ja Ryhdin ja koodiston ristiriidasta ilmoitetaan käyttäjälle selvästi ([ADR-0024](docs/adr/0024-vaatimusten-lahteet-ryhti-koodisto-ja-kaavatietomalli.md)). Avustaja perustelee jokaisen muunnospäätöksen, nostaa monitulkintaiset kohdat käyttäjän ratkaistaviksi ja kestää koodistojen ja Ryhdin muutokset, koska muuttuva tieto on versioitua tietopohjaa. Se on tehty ennen kaikkea yleiskaavoille (strategiset yleiskaavat, vaiheyleiskaavat ja osayleiskaavat), mutta myös asema- ja maakuntakaavat ovat tuettuja.

Työkalu on QGIS-lisäosa, jonka ensisijainen loppukäyttäjä on kaavasuunnittelija. Paikkatietoasiantuntija kokeilee sitä kehitysvaiheessa ja tukee kaavasuunnittelijaa asennuksessa, avaimissa ja paikkatietoaineistoissa ([ADR-0027](docs/adr/0027-ensisijainen-loppukayttaja-kaavasuunnittelija.md)). Lisäosa toimii itsenäisesti ilman [Arhoa](https://github.com/GispoCoding/arho-qgis-plugin). Arhon kirjastomuoto on yksi vientimuodoista, ja Arho-integraatio tehdään, kun työkalu toimii itsenäisesti. Kaavoittajat validoivat muunnetut määräykset ennen kuin aineistoa toimitetaan eteenpäin, esimerkiksi Ryhtiin ([ADR-0012](docs/adr/0012-itsenainen-qgis-tyokalu-ensin.md)).

**Tila (15.12.2026, versio 0.10.2):** kokeiluversio, ei vielä tuotantokäyttöön. Vaiheet 0–2 ovat valmiit (käynnistys, ydin ja sääntöpohjainen muunnos komentoriviltä, kielimalli, perustelut ja tulkintakysymykset), ja vaiheissa 3 ja 4 rakennetaan QGIS-lisäosaa, jota paikkatietoasiantuntija kokeilee. Lisäosan telakassa voi

- muuntaa uuden (laadinta) tai voimassa olevan (VOOKA) sanallisen määräyksen sääntöpohjaisesti ja valinnaisesti kielimallilla (kustannusarvio näytetään ennen lähetystä), ratkaista tulkintakysymykset, muokata kaavamääräysryhmää Arhon lomakkeen tapaan, ehdottaa korjauksia hyväksytyiksi muunnoksiksi ja viedä tuloksen (ADR-0017, ADR-0022–ADR-0024)
- koota koko kaavan QGISin tasoista (aluevaraukset, osa-alueet, viivat, pisteet ja aluerajaustason yleismääräykset), tarkistaa geometriat kartalla ja viedä kaavan Ryhti-JSONiksi, valinnaisesti Syken validoinnilla (vaihe 4, ADR-0025)
- tehdä ja tarkistaa kaavakohdepohjia Arhon muodossa (ADR-0026).

Ohje: [`docs/kayttoohje.md`](docs/kayttoohje.md). Avoimet kokeilut ja niiden palaute: [`docs/kayttajan_tehtavat.md`](docs/kayttajan_tehtavat.md). Seuraavaksi käsitellään kokeilujen palaute ja tehdään kaavoitusteemat. Kaavasuunnittelijat ja kaavoittajat tulevat mukaan vaiheessa 5 (pilotti, testiaineiston vahvistus ja linjausten lukitus), ja Arho-integraatio tehdään vaiheessa 6 ([toteutussuunnitelman](docs/Toteutussuunnitelma_Kaavamaaraysavustaja.md) luku 12).

Kehittäjän ohjeet ja komennot: [`CLAUDE.md`](CLAUDE.md).

## Sisältö

| Polku | Sisältö |
|---|---|
| [`docs/Toteutussuunnitelma_Kaavamaaraysavustaja.md`](docs/Toteutussuunnitelma_Kaavamaaraysavustaja.md) | Toteutussuunnitelma: tavoitteet, arkkitehtuuri, vaiheistus, riskit ja avoimet kysymykset |
| [`docs/adr/`](docs/adr/) | Arkkitehtuuripäätökset |
| [`docs/laaturaportti_liite3.md`](docs/laaturaportti_liite3.md) | Katja-liitteen 4 taulukon tarkistus koodistoja vasten |
| [`docs/kayttajan_tehtavat.md`](docs/kayttajan_tehtavat.md) | **Käyttäjän tehtävät: seurattava lista ja tila** |
| [`docs/vaihe0_kayttajan_tehtavat.md`](docs/vaihe0_kayttajan_tehtavat.md) | Vaiheen 0 tehtävät, jotka tehdään Tampereen työasemalla tai kaavoittajien kanssa |
| [`docs/vaihe1_raportti.md`](docs/vaihe1_raportti.md) | Vaiheen 1 tulokset, mittarit, Syke-testi ja Arhon testiohje (vaihe 6) |
| [`docs/vaihe2_raportti.md`](docs/vaihe2_raportti.md) | Vaiheen 2 tulokset: hybridi vs. sääntöpohjainen, kustannukset, Syke-testi |
| [`docs/kayttoohje.md`](docs/kayttoohje.md) | **Käyttöohje kaavasuunnittelijalle** (asennus, avaimet, muunnos, ratkaisut, vienti) |
| [`docs/vaihe3a_raportti.md`](docs/vaihe3a_raportti.md) | Vaihe 3a: kokeiltava versio, kokeiluaskeleet, tulokset ja puutteet |
| [`docs/palaute_vaihe3.md`](docs/palaute_vaihe3.md) | Palautepohja kokeilulle (T-01, T-02) |
| `kaavamaaraysavustaja/` | Python-paketti ja QGIS-lisäosa (`core` ilman QGISia, `knowledge`, `exporters`, `validation`, `plugin`) |
| `knowledge/` | Tietopohja: koodistot ja indeksi, Katja-liitteen 4 vakiomääräysluettelo ja korjaukset, Ryhti-skeema, validointiviestit, säännöt, sanasto, Tampereen linjaukset, manifesti |
| `tools/` | Tietopaketin rakentaja, hyväksyttyjen muunnosten hyväksyntä, PDF:n tekstinpoiminta, arviointi, Claude-piikki, Syken validointitesti, SDK-ympäristön tarkistus |
| `tests/` | Yksikkö- ja arkkitehtuuritestit, testiaineistot ja laatuportit (`tests/golden/`; pytest, ilman QGISia) sekä QGIS-savutesti (`tests/qgis/`, paikallinen) |
| `lahtoaineistot/koodistot/` | Kaavamääräyslaji-, lisätiedon laji- ja sanallisen kaavamääräyksen laji -koodistot (koodistot.suomi.fi, JSON) |
| `lahtoaineistot/ryhti-openapi/` | Ryhdin planService-, planDataSharingService- ja julkisen validointirajapinnan kuvaukset (OpenAPI) |
| `lahtoaineistot/katja/` | Katja-asetus liitteineen, opas tietomallimuotoisten kaavamääräysten laatimiseen (luonnos 16.2.2026), muutostarvemuistio (16.2.2026) ja esitystavan tekniset yksityiskohdat (xlsx) |
| `lahtoaineistot/arho/` | Ryhdin validointisäännöt paluuviesteineen Arho-lisäosasta (ks. `LAHDE.md`) |

## Lähdeaineistojen alkuperä ja lisenssit

`lahtoaineistot/`-kansion tiedostot ovat kolmansien osapuolten (ympäristöministeriö, Suomen ympäristökeskus, Digi- ja väestötietovirasto) julkaisemia aineistoja; `lahtoaineistot/arho/` on peräisin Arho-lisäosasta (GPL-2.0). Ne on tallennettu tähän työkalun tietopakettien lähtötiedoiksi sellaisinaan, eikä säilön lisenssi koske niitä. Opas ja muistio ovat luonnosvaiheen asiakirjoja; ajantasaiset versiot löytyvät julkaisijoiden sivuilta.

## Lisenssi

Säilön oma sisältö (koodi ja dokumentaatio): [GNU General Public License v2.0 tai myöhempi](LICENSE) – yhteensopiva Arho-lisäosan GPLv2-lisenssin kanssa.
