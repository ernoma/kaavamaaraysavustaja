# ADR-0024 Vaatimusten lähteet ja etusija: Ryhti, kansalliset koodistot ja kaavatietomalli

- Tila: hyväksytty 30.11.2026 (käyttäjän linjaus); **toteutettu 30.11.2026** (versio 0.5.0,
  tietopohja TP-2026.11-6, kehote v5). Toteutus on luvussa *Toteutus*, ja Syken testit ovat
  luvussa *Syken testit 30.11.2026*.
- Lähde: käyttäjän linjaus 30.11.2026; vaiheen 0 Syke-testi 22.11.2026
  ([vaihe0_kayttajan_tehtavat.md](../vaihe0_kayttajan_tehtavat.md) tehtävä 2); Syken
  testiympäristö 29.–30.11.2026 (ADR-0021, ADR-0022 ja tämä ADR); ADR-0006, ADR-0015;
  kansallinen kaavatietomalli rytj-kaava 1.0.5 (18.12.2025) ja sen käsitteet
  (rakymp c785, c786).
- Muuttaa: ADR-0006 (liitteen 4 korjausten asema), ADR-0015 (otsikko ryhmälle ilman sanallista
  määräystä, R-12:n peruste).

## Tausta

Avustaja on nojannut viiteen lähteeseen: Katja-asetukseen liitteineen (liite 4 koneluettavana
LIITE 3 -taulukosta), oppaan luonnokseen 16.2.2026, YM:n muistioon 16.2.2026, kansallisiin
koodistoihin sekä Ryhdin validointisääntöihin ja skeemaan. Lähteet ovat osin ristiriidassa:

- Liitteen 4 taulukossa on poistuneita koodeja ja arvoja väärissä sarakkeissa (laaturaportti,
  ADR-0006).
- Opas edellyttää asioita, joita Ryhti ei tarkista, esimerkiksi kehittämisvyöhykkeen sanallista
  suunnittelumääräystä (R-12, ADR-0015) ja liitteen 4 otsikkoa (R-15).
- Ryhti hyväksyy muotoja, jotka koodisto rajaa pois: kaavalajin määrityshierarkian ulkopuolisen
  koodin (22.11.2026) ja väliaikaisen määräyksen ilman aikaväliä (29.11.2026).

Sääntöjen lähteet oli kirjattu, mutta ei sitä, mikä lähde ratkaisee ristiriidan. Ratkaisut oli
tehty tapauskohtaisesti (esim. R-01:n varoitus, R-12:n ja R-22:n huomio).

## Päätös

1. **Vaatimukset tulevat kolmesta lähteestä:**
   - **Ryhti**: validointisäännöt (Syken validointipalvelu, Ryhdin sääntöluettelo ja virhetekstit)
     ja tietomääritykset (rajapintakuvaukset ja OpenAPI-skeema,
     [sykefi/Ryhti-rajapintakuvaukset](https://github.com/sykefi/Ryhti-rajapintakuvaukset), myös
     *Koodistojen väliset suhteet*);
   - **kansalliset koodistot** ([koodistot.suomi.fi](https://koodistot.suomi.fi)): koodit,
     voimassaolo, määrityshierarkiat ja koodien kuvaukset;
   - **kansallinen kaavatietomalli**
     ([tietomallit.suomi.fi, rytj-kaava](https://tietomallit.suomi.fi/fi/model/rytj-kaava)).
2. **Ryhti ratkaisee.** Jos koodisto tai kaavatietomalli on ristiriidassa Ryhdin kanssa,
   noudatetaan muotoa, jonka Ryhdin validointipalvelu hyväksyy. Hyväksyntä todetaan
   ensisijaisesti Syken testiympäristössä (`tools/syke_validate.py`,
   `ryhti_json.synthetic_plan`) ja toissijaisesti Ryhdin julkaistuista säännöistä ja skeemasta.
   Testin päivä ja tulos kirjataan.
   - Ryhdin hylkäämä muoto on aina virhe, vaikka koodisto sallisi sen.
   - Ryhdin hyväksymä muoto ei ole virhe, vaikka koodisto rajaisi sen pois. Ehdotuksissa avustaja
     suosii muotoa, joka täyttää sekä Ryhdin että koodiston vaatimukset, kun sellainen on.
3. **Ryhdin ja koodiston ristiriidasta ilmoitetaan käyttäjälle selvästi.** Ilmoitus kertoo
   selkokielellä, mitä Ryhti hyväksyy, mitä koodisto sanoo, mitä avustaja teki ja miksi (tämä
   päätös). Se erottuu sääntövirheistä ja -varoituksista, näkyy telakassa, raportissa ja
   komentorivillä eikä estä vientiä. Tunnetut ristiriidat ovat dataa tietopohjassa (käsin
   ylläpidettävä luettelo testipäivineen), eikä niitä kovakoodata. Kaavatietomallin ja Ryhdin
   ristiriidat käsitellään samoin.
4. **Katja-asetus ei ole vaatimus.** Katja-asetus liitteineen (myös LIITE 3 -taulukko), opas ja
   muistio eivät määrittele avustajan vaatimuksia, eikä niiden ristiriidoilla ole merkitystä
   käyttäjälle:
   - Sääntö, jonka ainoa peruste on Katja-asetus, opas tai muistio, poistetaan. Jos säännölle
     löytyy peruste Ryhdistä, koodistosta tai kaavatietomallista, se jää, ja lähteeksi kirjataan
     se.
   - Katja-asetuksen ja muiden lähteiden ristiriitoja ei näytetä käyttäjälle sääntötuloksina,
     tulkintakysymyksinä eikä huomioina. Kehittäjän laaturaportti (`laaturaportti_liite3.md`) jää.
   - Liitteen 4 vakiomääräysluettelo jää **ehdotusten lähteeksi**: otsikot, kirjaintunnukset ja
     koodiyhdistelmät, joista sääntöpohjainen täsmäys ja kielimalli ehdottavat. Rivi, joka ei
     täytä Ryhdin ja koodiston vaatimuksia, korjataan korjaustiedostossa (ADR-0006) tai jätetään
     käyttämättä. Perustelu voi kertoa, että rakenne on luettelon mukainen, mutta ei esitä sitä
     vaatimuksena.
   - Linjausten vaihtoehdot, jotka perustuvat Katja-asetukseen tai oppaaseen (L-04
     `kehittamisvyohyke_suunnittelumaarays`, L-06 ja L-15 `katja`), säilyvät käyttäjän valintoina,
     kun Ryhti hyväksyy ne. Niiden kuvaukset eivät esitä Katja-asetusta tai opasta vaatimuksena.
   - ADR-0015:n poikkeus, jonka mukaan ryhmä ilman sanallista määräystä saa aina liitteen 4
     otsikon, perustui oppaaseen (3.1.1). Poikkeus poistuu, ja otsikon ratkaisee linjaus L-15
     kaikille ryhmille.
5. **Lähde näkyy.** Säännön `lahde`- ja `ryhti`-kentät, perustelut ja raportti kertovat, mihin
   kolmesta lähteestä vaatimus perustuu.

## Ryhdin ja koodiston ristiriidat (luettelo `knowledge/ryhti/ristiriidat.yaml`)

Luettelo on käsin ylläpidettävä (CLAUDE.md sääntö 4). Jokainen merkintä on sidottu säännön
alatapaukseen, jonka vakavuus on `ristiriita`, ja rakentaja tarkistaa sidoksen, testipäivät ja
koodiston URIt.

| Tunnus | Tapaus | Ryhti (Syken testiympäristö) | Koodisto | Sääntö |
|---|---|---|---|---|
| RK-01 | Koodi kaavalajin määrityshierarkian ulkopuolelta | hyväksyy (22.11. ja 30.11.2026: `asuinpientaloalue` ja maakuntakaavan `tie` yleiskaavassa) | määrityshierarkiat Yleiskaava, Asemakaava, Maakuntakaava | R-01 `laajennuksen_ulkopuolella` |
| RK-02 | Väliaikainen määräys ilman aikaväliä | hyväksyy (29.11. ja 30.11.2026) | `valiaikainenMaarays`: arvo annetaan alkamis- ja loppumispäivänä | R-21 `valinnainen_arvo_puuttuu` |
| RK-03 | Lisätiedolta puuttuu arvo (esim. osuus kerrosalasta) | hyväksyy (30.11.2026: osuudet kerrosalasta, rakennustilavuudesta ja maapinta-alasta); väärän tyyppisen arvon hylkää | kuvaukset: "annetaan arvoksi positiivinen kokonaisluku" | R-21 `arvo_puuttuu` |
| RK-04 | Kehittämisvyöhyke ilman sanallista määräystä | hyväksyy (30.11.2026) | `kehittamisvyohyke`: "Kaavakohteeseen tulee liittää täsmentävä sanallinen määräys" | R-12 `ei_sanallista` |
| RK-05 | Kehittämisvyöhyke viiva- tai pistemäisenä (ilman osa-aluetta) | hyväksyy (30.11.2026); osa-alueen kanssa hylkää (R-08) | `kehittamisvyohyke`: "liittyy kaavakohteeseen, joka on geometrialtaan alue" | R-12 `ei_aluemainen` |

**Alustavan luettelon tapaukset, jotka eivät olleet ristiriitoja:**

- *Poistunut koodi* (alustava tapaus 1): Syke hylkää nyt poistuneen koodin säännöllä
  `quality/req-codevalue-is-not-valid` ("Koodiarvo ei ole voimassa", 30.11.2026). Sääntöä ei ole
  Arhon viestiluettelossa (22.11.2026), joten se ja viesti on kirjattu `rules_v1.yaml`:n kohtaan
  `ryhti_lisasaannot`. R-01:n alatapaus `poistunut` on virhe, jonka peruste on Ryhti.
- *Väliaikainen määräys muulla kuin määräaikaisella kaavamääräyksellä* (alustava tapaus 3):
  koodisto ei rajaa sitä. `valiaikainenMaarays`-koodin kuvaus kertoo, että kaavamääräys on silloin
  väliaikainen, ja Ryhti vaatii lisätiedon määräaikaisille kaavamääräyksille (R-14). R-22 jää
  huomioksi, jonka peruste on koodin kuvaus.
- *Kehittämisvyöhykkeen sanallinen määräys yläkoodilla* (alustava tapaus 5): koodin kuvaus
  edellyttää sanallista määräystä mutta ei suunnittelumääräystä, joten R-12:n huomio poistui
  (peruste oli vain opas). Kuvauksen muut vaatimukset ovat ristiriidat RK-04 ja RK-05.

Kaavatietomallin ja Ryhdin ristiriitoja ei löytynyt. Kaavatietomalli (rytj-kaava 1.0.5) on
ladattu vain tarkistusta varten: sen lisenssiä ei ole kerrottu, joten sitä ei lisätty säilöön.
Viittaukset ovat mallin ja käsitteiden IRI-tunnuksia.

## Säännöt (lopullinen luokittelu)

| Sääntö | Peruste | Vakavuus | Muutos |
|---|---|---|---|
| R-01 | Ryhti: enumeraatio ja `req-codevalue-is-not-valid`; koodiston määrityshierarkia | virhe; määrityshierarkian ulkopuolinen koodi ristiriita RK-01; koodisto ei tietopohjassa huomio | varoitus → ristiriita; poistunut koodi pysyy virheenä (Ryhti hylkää) |
| R-02 | Ryhti `req-codelist-codevalue-headerlevel` | virhe | – |
| R-03 | Ryhti `verbal-regulation-codevalue`, `verbal-regulation-not-allowed` | virhe | oppaan viite pois |
| R-04 | Ryhti `quantity-value-*`, `only-one-quantity-planregulation-is-valid` | virhe | oppaan viite pois |
| R-05 | vain opas 3.3.9 (alaviite 22); Syke hyväksyi suureelle lisätiedon *uusi* | **poistettu** | Muokkaa-välilehden suureen lisätiedot tulevat koodiston Suure-määrityshierarkiasta (`suureen_lisatiedot`, ehdotus, ei sääntö) |
| R-06 | Ryhti `useclasstarget-not-null`, `codevalue-datatype` (Syke hylkää kohdistuksen ilman arvoa) | virhe | – |
| R-07 | Ryhti `mainuseclass-areareservation`, `only-one-mainuseclass` | virhe | oppaan viite pois |
| R-08 | Ryhti `req-geom-areaobject-…-mandatory`, `req-geom-codelist-…-mainuseclass-section-area`; koodien kuvaukset | virhe; geometria tuntematon huomio | rajattu: aluemaisella kohteella vähintään yksi pääkäyttötarkoitus tai osa-alue, piste- ja viivakohteella ei kumpaakaan. Vaatimus samasta lisätiedosta kaikilla poistui (opas, muistio; Syke hyväksyi sekalaisen ja lisätiedottoman) |
| R-09 | Ryhti `req-spatialplanregulationtype-one-without-quantity-mandatory` | virhe | rajattu: vähintään yksi muu kuin suure. "Muukin kuin sanallinen" poistui (opas; Syke hyväksyi pistekohteen pelkällä sanallisella määräyksellä). Aluemaisella kohteella R-08 vaatii pääkäyttötarkoituksen tai osa-alueen |
| R-10 | Ryhti `generalregulationgroup`-säännöt | virhe | – |
| R-11 | Ryhti `req-planregulationgroup-letteridentifier-not-null` | virhe | – |
| R-12 | koodin kuvaus `kehittamisvyohyke` | ristiriita RK-04, RK-05 | virhe → ristiriita; suunnittelumääräyksen huomio poistui |
| R-13 | vain opas 3.3.3.2; Syke hyväksyi yhteystarpeen pisteenä | **poistettu** | – |
| R-14 | Ryhti `additionalinfotype-temporaryregulation` | virhe | – |
| R-15 | vain opas 3.1.1 ja Katja 2 § | **poistettu** | otsikon ratkaisee L-15 kaikille ryhmille |
| R-16 | kaavatietomalli: yleismääräysryhmä kokoaa koko kaava-alueeseen liittyvät kaavamääräykset (rakymp c785) | huomio | lähde opas → kaavatietomalli |
| R-17 | kaavatietomalli: kaavasuositus on ei-velvoittava ohje (`Kaavasuositus`) | varoitus | lähde opas → kaavatietomalli |
| R-18 | vain opas 3.3.9 | **poistettu** | – |
| R-19 | avustajan periaate P2 (VOOKA-teksti koskematon) | virhe | ennallaan |
| R-20 | Ryhti `req-spatialplanregulationgroup-colorcode-form` | virhe | – |
| R-21 | Ryhti `req-codelist-additionalinfotype-allowed-datatypes`; koodin kuvaus | virhe (väärä tyyppi); puuttuva arvo ristiriita RK-02, RK-03 | huomio → ristiriita; puuttuva arvo virhe → ristiriita |
| R-22 | koodin kuvaus `valiaikainenMaarays` | huomio | ei ristiriita (koodisto ei rajaa); viesti tarkennettu |

Poistettujen sääntöjen tunnuksia ei käytetä uudelleen.

## Syken testit 30.11.2026

Testiympäristö (`api-test.ymparisto.fi`), kaavalaji 21 (yleiskaava), kunta 837. Jokainen
tapaus on yksi ryhmä synteettisessä yleiskaavassa (`ryhti_json.synthetic_plan`); kaavatason
havainnot on suodatettu.

| Tapaus | Tulos | Johtopäätös |
|---|---|---|
| poistunut `muuArkeologinenKohde` + osa-alue (alue) ja pisteenä | 422 `quality/req-codevalue-is-not-valid` | R-01 virhe (ei ristiriita) |
| `asuinpientaloalue` + pääkäyttötarkoitus yleiskaavassa | 200 | RK-01 |
| `sallittuKerrosala` 1000 k-m2 + lisätieto *uusi* | 200 | R-05 poistettu |
| yhteystarve pisteenä (`tie`, `liikennealue`) | 200 | R-13 poistettu; `tie` myös RK-01 |
| kehittämisvyöhyke + osa-alue + kohdistus ilman sanallista | 200 | RK-04 |
| kehittämisvyöhyke + sanallinen määräys yläkoodilla | 200 | R-12:n huomio poistettu |
| kehittämisvyöhyke viivana ilman osa-aluetta | 200 | RK-05 |
| kehittämisvyöhyke + osa-alue viivana | 422 `req-geom-codelist-additionalinfotype-mainuseclass-section-area` | R-08 virhe |
| osuus kerrosalasta (%, k-m2), rakennustilavuudesta (k-m3, %) ja maapinta-alasta ilman arvoa | 200 | RK-03 |
| osuus kerrosalasta tekstiarvona | 422 `req-codelist-additionalinfotype-allowed-datatypes` | R-21 virhe |
| rakennuspaikka + rakennusluvan peruste ilman arvoa (piste) | 422 `req-spatialplanregulationtype-reference-spatialplanobject` (muu syy) | puuttuvan koodiarvon vaikutus ei selvinnyt; RK-03:n huomautus |
| kohdistus ilman arvoa | 422 `useclasstarget-not-null` | R-06 virhe |
| määräaikainen rakentamisrajoitus + osa-alue + väliaikainen määräys ilman aikaväliä | 200 | RK-02 |
| työpaikkojen alue + väliaikainen määräys | 200 | R-22 huomio |
| pääkäyttötarkoitus ja osa-alue samassa ryhmässä; toinen kaavamääräys ilman lisätietoa | 200, 200 | R-08 rajattu |
| piste, vain sanallinen määräys | 200 | R-09 rajattu |
| alue, vain sanallinen määräys | 422 `req-geom-areaobject-additionalinfo-mainuseclass-section-area-mandatory` | R-08 virhe |
| viiva, vain sanallinen määräys (23.12.2026) | 200 | R-09 rajattu |
| alue, sanallinen määräys + osa-alue (23.12.2026) | 200 | avustajan täydennys osa-alueelle kelpaa |
| alue, sanallinen määräys + pääkäyttötarkoitus (23.12.2026) | 422 | sanallinen määräys ei voi olla pääkäyttötarkoitus |
| alue, kaksi ryhmää: pääkäyttötarkoitus tai osa-alue ja vain sanallinen määräys (23.12.2026) | 200, 200 | Ryhti tarkistaa vaatimuksen kaavakohteesta, ei jokaisesta ryhmästä |
| osa-alue aluevarauksen sisällä, sen kokoinen, kahden aluevarauksen päällä tai koko kaavan kokoinen (23.12.2026) | 200 | osa-alueen ei tarvitse olla aluevarauksen sisällä |
| osa-alueen kohdistus yhteen tai useaan käyttötarkoitukseen, myös sellaiseen, jota kohdassa tai kaavassa ei ole (23.12.2026) | 200 | Ryhti ei vertaa kohdistusta aluevarauksiin |
| osa-alue, jonka laji on `vahittaiskaupanSuuryksikko`, `tyopaikkojenAlue`, `virkistysalue` tai `kehittamisvyohyke`, ilman kohdistusta sekä kahdella ja kolmella kohdistuksella; kaavalajit 21 ja 22 (23.12.2026) | 200 | osa-alueen lajin voi valita itse (ADR-0036 C) |
| osa-alue 10 m kaavan aluerajauksen yli (23.12.2026) | 422 `req-geom-spatialplan-spatialplanobject-prohibited-cutting` | geometriatarkistus |
| sekoittunut alue: kaksi kaavamääräystä pääkäyttötarkoituksineen (K2:n oletus) | 200 | avustajan oletusmuoto kelpaa |

Syke ei hylännyt yhtään muotoa, jota avustaja tuottaa oletuksena.

## Toteutus

1. **Säännöt** (`knowledge/rules/rules_v1.yaml` v5, `core/rules/checks.py`): yllä oleva taulukko.
   Uusi vakavuus `ristiriita`, joka ei ole virhe, varoitus eikä huomio. Säännön tulos kertoo
   alatapauksen (`case`) ja ristiriidan tunnuksen (`conflict`); projektin muoto on 5.
2. **Ristiriitaluettelo** (`knowledge/ryhti/ristiriidat.yaml`): rakentaja tarkistaa sen, ja se on
   manifestissa (`ristiriidat`). Logiikka on `core/conflicts.py`:ssä, ja `plugin/` vain näyttää
   sen:
   - telakan *2 Ehdotus*: oma kohta *⇄ Ryhdin ja koodiston ristiriidat* ennen sääntötarkistusta
     (mitä Ryhti hyväksyy, mitä koodisto sanoo, mitä avustaja teki), Ryhti-JSON-näkymän huomautus
     ja tilarivi;
   - *Muokkaa*: kortin ja ryhmän rivit *⇄ Ryhdin ja koodiston ristiriita (RK-nn)* ja yhteenveto;
   - raportti: luku *Ryhdin ja koodiston ristiriidat* ja yksiköittäin oma kohta; CSV-sarake
     `ristiriidat`; `kma convert` ja `kma validate`.
   - Ristiriita ei estä vientiä eikä *hyväksyttävissä sellaisenaan* -tilaa, mutta varmuus on
     enintään keskitaso.
   - **Syke vs. paikallinen tarkistus** (`core.conflicts.compare_with_syke`): telakan *Validoi
     Syken testiympäristössä* ja `kma validate --syke` näyttävät, onko tulos sama, tunnettu
     ristiriita vai tuntematon ero. Tuntemattomasta erosta ja muuttuneesta ristiriidasta tulee
     luonnos luettelon merkinnäksi.
3. **Katja-asetus pois vaatimuksena:** L-15 koskee kaikkia ryhmiä; L-04, L-06 ja L-15
   kirjoitettiin ilman Katja- ja opasperustetta (linjauskirjasto v4). Kysymystyypit: K2:n
   suositus, K4 ilman R-18:aa, K5 *Koodistosta puuttuu sopiva koodi* (koodiston puute), K12 vain
   lakiviittaukset, K14 *vakiomääräysluettelon tunnus*. Perustelujen viitteet ovat Ryhti, koodisto
   tai kaavatietomalli, ja liitteen 4 avoimia havaintoja ei näytetä käyttäjälle.
4. **Kehote v5:** rooli *Ryhti-tietomallin ja kansallisten kaavoituksen koodistojen
   asiantuntija*, vaatimusten lähteet, kontekstin sääntötiivistelmä Ryhdin, koodistojen ja
   kaavatietomallin mukaan, vakiomääräysluettelo ehdotusten lähteeksi ja laadintaohje.
   Tallenteet äänitettiin uudelleen 6.12.2026 (luku *Seuraukset*).
5. **Testit:** säännöt, ristiriidat, telakan näkymät, raportti, CSV ja Syken vertailu
   (`tests/unit/test_rules.py`, `test_conflicts.py`); QGIS-savutesti tarkistaa
   ristiriitailmoituksen Muokkaa-välilehdellä.

## Vaihtoehdot

- **Katja-asetus ja opas ensisijaisina, Ryhti tarkistuksena** (aiempi käytäntö): hylätty.
  Asetus ja opas ovat osin ristiriidassa koodistojen ja Ryhdin kanssa, opas on luonnos, ja
  käyttäjän kannalta ratkaisee, hyväksyykö Ryhti aineiston.
- **Koodisto ensisijaisena, Ryhti toissijaisena**: hylätty. Aineisto toimitetaan Ryhtiin, joten
  sen hyväksymä muoto ratkaisee. Koodiston poikkeamat kerrotaan käyttäjälle.
- **Liitteen 4 poisto kokonaan**: hylätty. Vakiomääräysluettelo on sääntöpohjaisen täsmäyksen ja
  otsikkoehdotusten tärkein lähde, eikä ehdotus ole vaatimus.

## Seuraukset

- **Arviointi ennen ja jälkeen** (`tools/evaluate.py`, sääntöpohjainen ja v4:n tallennetut
  vastaukset): mittarit eivät muuttuneet. VOOKA-testiaineisto: rakenteen osuvuus 47/93
  sääntöpohjaisesti, hyväksyttävissä sellaisenaan 36/107, korkean varmuuden ehdotuksista oikein
  6/6; laadinta 13/13 ja 7/16. Sääntötulokset muuttuivat (VOOKA, sääntöpohjainen): R-09 virheet
  41 → 12 (vain tyhjät ryhmät), R-08 huomiot 1 → 30 (geometria tuntematon), R-12 huomiot 12 → 0,
  R-15 23 → 0 ja R-18 14 → 0. Tallennetuilla vastauksilla yksi ristiriita (RK-04).
- **Kehotteen v5 tallenteet** (äänitetty 6.12.2026 käyttäjän hyväksynnällä, 9,24 $: VOOKA 98
  kutsua 8,09 $, laadinta 16 kutsua 1,15 $). Laadinta: mittarit ennallaan, sanallisen
  määräyksen lajien F1 0,90 → 0,92. VOOKA (v4 → v5): rakenne oikein 88 → 85/93, hyväksytään
  sellaisenaan 84 → 78/107, korkean varmuuden ehdotukset oikein 46/46, lisätietojen F1
  0,95 → 0,93 ja sanallisen määräyksen lajien F1 0,85 → 0,88. Osa eroista on kielimallin
  vaihtelua. Neljässä yksikössä malli jätti geometrian auki (K8), kun pyynnössä oli uusi
  R-08:n huomio tuntemattomasta geometriasta. Käyttäjän linjaus 6.12.2026: CI ei aseta
  kielimallin tuloksille raja-arvoja, eikä kielimallityötä jatketa ilman käyttäjän pyyntöä.
  Hybridin testit tarkistavat vain tekstin koskemattomuuden, skeeman ja sen, että jokaiselle
  yksikölle on vastaus.
- **Otsikot**: ryhmä ilman sanallista määräystä säilyttää lähteen otsikon (L-15 `lahde`), esim.
  *Hautausmaa* (ennen *Hautausmaa-alue*) ja *110-400 kv sähkölinja* (ennen *Sähkölinja tai muu
  voimajohto*); kielimallin rakenteella myös *Erityistoimintojen alue* (ennen *Erityisalue*).
  Vakiomääräysluettelon otsikko näkyy perusteluissa, ja `--linjaus L-15=katja` palauttaa sen.
  Testiaineisto ei arvioi otsikoita.
- Ryhmä, jossa on vain sanallinen määräys ja jonka geometria on auki, saa R-08:n huomion eikä
  R-09:n virhettä. K5 ja K8 jäävät avoimiksi, joten ryhmä ei ole hyväksyttävissä sellaisenaan.
- CLAUDE.md:n arkkitehtuurisäännöt 4 ja 11 ja toteutussuunnitelman periaate P12 kirjaavat
  päätöksen.
- Käyttäjän tehtävä T-12 (liitteen 4 korjausten vahvistus) koskee nyt vain ehdotusten laatua.
  Kokeilutehtävä T-23 käy läpi ristiriitailmoitukset ja Syken vertailun yleiskaavaesimerkillä.
