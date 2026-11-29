# ADR-0024 Vaatimusten lähteet ja etusija: Ryhti, kansalliset koodistot ja kaavatietomalli

- Tila: hyväksytty 30.11.2026 (käyttäjän linjaus). Toteutus odottaa: sääntöjen, kehotteiden,
  linjausten, kysymystyyppien, käyttöliittymän ja raportin muutokset tehdään erillisenä tehtävänä
  (luku *Toteutus*). Tämä ADR päivitetään, kun toteutus on valmis.
- Lähde: käyttäjän linjaus 30.11.2026; vaiheen 0 Syke-testi 22.11.2026
  ([vaihe0_kayttajan_tehtavat.md](../vaihe0_kayttajan_tehtavat.md) tehtävä 2); Syken
  testiympäristö 29.–30.11.2026 (ADR-0021, ADR-0022); ADR-0006, ADR-0015.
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
- Ryhti hyväksyy muotoja, jotka koodisto rajaa pois: poistuneen koodin ja kaavalajin
  määrityshierarkian ulkopuolisen koodin (22.11.2026) sekä väliaikaisen määräyksen muulle kuin
  määräaikaiselle kaavamääräykselle (29.11.2026).

Sääntöjen lähteet on kirjattu, mutta ei sitä, mikä lähde ratkaisee ristiriidan. Ratkaisut on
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

## Tunnetut Ryhdin ja koodiston ristiriidat (30.11.2026)

| # | Ryhti (Syken testiympäristö) | Koodisto | Avustaja nyt | Tämän päätöksen jälkeen |
|---|---|---|---|---|
| 1 | Ei tunnistanut poistunutta koodia `muuArkeologinenKohde` (22.11.2026; hylkäys tuli muusta syystä, varmistettava ilman muita virheitä) | Koodi poistettu 18.6.2025 | R-01 virhe | ristiriitailmoitus; ehdotuksissa voimassa oleva koodi |
| 2 | Hyväksyy kaavalajin määrityshierarkian ulkopuolisen koodin (asemakaavan `asuinpientaloalue` yleiskaavassa, 22.11.2026) | Koodi ei kuulu Yleiskaava-määrityshierarkiaan | R-01 varoitus | ristiriitailmoitus |
| 3 | Hyväksyy väliaikaisen määräyksen muulle kuin määräaikaiselle kaavamääräykselle (29.11.2026) | Kuvaus: kuuluu määräaikaisille kaavamääräyksille | R-22 huomio | ristiriitailmoitus |
| 4 | Hyväksyy väliaikaisen määräyksen ilman aikaväliä (29.11.2026) | Kuvaus ohjaa antamaan alkamis- ja loppumispäivän | R-21 huomio | ristiriitailmoitus |
| 5 | Hyväksyy kehittämisvyöhykkeen sanallisen määräyksen yläkoodilla (vaihe 1) | Kuvaus tarkistettava: edellyttääkö se suunnittelumääräystä | R-12 huomio | ristiriitailmoitus, jos kuvaus edellyttää; muuten huomio poistuu (vain opas) |

Luettelo täydentyy, kun Syken validointi ja paikallinen tarkistus ovat eri mieltä.

## Säännöt (alustava luokittelu, tarkistetaan toteutuksessa)

| Peruste | Säännöt | Toteutuksessa |
|---|---|---|
| Ryhti | R-02, R-03, R-04, R-06, R-07, R-08, R-09, R-10, R-11, R-14, R-20, R-21 | lähteeksi Ryhdin sääntö; oppaan viite pois |
| Koodisto, Ryhti hyväksyy toisin | R-01 (poistunut koodi, määrityshierarkia), R-12 (osin), R-21 (valinnainen arvo), R-22 | ristiriitailmoitus |
| Vain Katja-asetus tai opas | R-05, R-13, R-15, R-16, R-17, R-18 | poistetaan, ellei Ryhdistä, koodistosta tai kaavatietomallista löydy perustetta (esim. R-16 ja kaavatietomallin yleismääräys) |
| Avustajan periaate | R-19 (VOOKA-teksti koskematon, P2) | ennallaan |

## Vaihtoehdot

- **Katja-asetus ja opas ensisijaisina, Ryhti tarkistuksena** (aiempi käytäntö): hylätty.
  Asetus ja opas ovat osin ristiriidassa koodistojen ja Ryhdin kanssa, opas on luonnos, ja
  käyttäjän kannalta ratkaisee, hyväksyykö Ryhti aineiston.
- **Koodisto ensisijaisena, Ryhti toissijaisena**: hylätty. Aineisto toimitetaan Ryhtiin, joten
  sen hyväksymä muoto ratkaisee. Koodiston poikkeamat kerrotaan käyttäjälle.
- **Liitteen 4 poisto kokonaan**: hylätty. Vakiomääräysluettelo on sääntöpohjaisen täsmäyksen ja
  otsikkoehdotusten tärkein lähde, eikä ehdotus ole vaatimus.

## Toteutus

Tehdään erillisenä tehtävänä:

1. Sääntöjen lähteet ja luokittelu (`knowledge/rules/rules_v1.yaml`, `core/rules/`); epävarmat
   tapaukset Syken testiympäristössä.
2. Ristiriitaluettelo tietopohjaan ja ilmoitus telakkaan, raporttiin ja komentoriville; Syken
   vastauksen ja paikallisen tarkistuksen erot.
3. Katja-asetuksen ja oppaan viittaukset vaatimuksina pois linjauksista, kysymystyypeistä (esim.
   K2, K5, K12, K14), perusteluista, käyttöliittymästä, raportista ja käyttöohjeesta.
4. Kehote v5 (järjestelmäohjeen rooli, kontekstin sääntötiivistelmä, laadintaohje) ja
   tallenteiden uusinta.
5. Testit, arviointi ennen ja jälkeen, QGIS-savutesti, tietopohjan rakennus ja dokumentit.

## Seuraukset

- Muunnoksen tulos voi muuttua: ryhmä ilman sanallista määräystä säilyttää oletuksena lähteen
  otsikon (L-15), ja oppaaseen perustuvat varoitukset ja huomiot poistuvat.
- CLAUDE.md:n arkkitehtuurisääntö 11 ja toteutussuunnitelman periaate P12 kirjaavat päätöksen.
- Käyttäjän tehtävä T-12 (liitteen 4 korjausten vahvistus) arvioidaan uudelleen: korjaukset
  koskevat ehdotusten lähdettä, eivät vaatimuksia.
