# ADR-0023 Muokkauksesta takaisin muunnokseen: hyväksytyt muunnokset, sanastoehdotukset ja mittari

- Tila: hyväksytty 30.11.2026 (versio 0.4.1). Hyväksytyt muunnokset hyväksyy linjauksista vastaava;
  ensimmäiset hyväksynnät ovat tehtävä T-22.
- Lähde: [`suunnitelma_kaavamaaraysryhman_muokkaus.md`](../suunnitelma_kaavamaaraysryhman_muokkaus.md)
  vaihe C (luvut 7 ja 8); toteutussuunnitelman luvut 6.5 (kohta 4a, hyväksytyt muunnokset), 6.8
  (kohta 3, esimerkit) ja 6.10 (laajuus *Tampereen linjaus*); ADR-0008, ADR-0012, ADR-0022.
- Täydentää: ADR-0022 (käyttäjän versio).

## Tausta

Vaiheessa B (ADR-0022) käyttäjä korjaa ryhmän Muokkaa-välilehdellä, ja korjaus tallentuu
käyttäjän versiona. Korjaus koskee kuitenkin vain kyseistä muunnosprojektia. Seuraavassa
muunnoksessa sama otsikko muuntuu taas samalla tavalla väärin, ja käyttäjä korjaa saman asian
uudelleen. Tavoite on, että muokattavaa on vähän ja yhä vähemmän (suunnitelma luku 7).

Tietopohjassa on hyväksyttyjen muunnosten tiedosto (`org/tampere/hyvaksytyt.yaml`), jota
sääntöpohjainen täsmäys käyttää ensimmäisenä. Tiedosto oli tyhjä, sen muoto tunsi vain
koodiarvoiset lisätiedot, eikä siihen ollut reittiä käyttäjän korjauksista.

## Päätös

1. **Käyttäjän versio ehdotukseksi** (`core/approved.py`). Käytössä olevista käyttäjän
   versioista tehdään ehdotustiedosto (`*_hyvaksyttavat.yaml`): telakan vienti *Ehdotus
   hyväksytyiksi muunnoksiksi* tai `kma learn`. Merkintä sisältää:
   - lähteen tunnistuksen: otsikko, kirjaintunnus, kaavataso ja lähdetekstin tiiviste;
   - ryhmän: otsikko, kirjaintunnus, tyyppi, geometria, kaavamääräykset arvoineen (luku,
     arvoväli, aikaväli yksikköineen) ja lisätietoineen (koodi, muun koodiston koodi tai arvo),
     rajoituksen sanallisen määräyksen lajit sekä lähdetekstin sanalliset määräykset
     järjestyksessä lajeineen (`sanalliset`);
   - ehdotuksen tiedot: tekijä, päivä, muunnos, yksikkö, tila, tietopohja, avustajan versio,
     perustelu ja käyttäjän muutokset selkokielellä.

   Sanallista tekstiä ei tallenneta (R-19). Tarkistusta varten ehdotustiedostossa on
   kommentteina lähdeteksti, rakenne selkokielellä ja muutokset. Ehdotukseen ei oteta ryhmää,
   jossa on sääntövirheitä, jolla ei ole otsikkoa tai joka on jo hyväksytty muunnos sellaisenaan.
   Sama otsikko ehdotetaan kerran; jos rakenteet eroavat, ero kerrotaan.
2. **Hyväksyntä** (`tools/approve_conversions.py`). Linjauksista vastaava hyväksyy valitut
   merkinnät. Työkalu tarkistaa koodit tietopohjasta, lisää `hyvaksytty`-tiedot (päivä,
   hyväksyjä ja perustelu) ja korvaa saman otsikon, tunnuksen ja kaavatason aiemman merkinnän.
   Käsin ylläpidettävän tiedoston otsakekommentit säilyvät. Hyväksyjäksi kirjataan yksikkö tai
   rooli, ei henkilön nimeä, koska säilö on julkinen. Tietopohjan rakentaja hylkää merkinnän,
   jolta puuttuu hyväksyjä tai päivä, jonka koodi ei ole koodistossa tai joka toistuu.
3. **Muunnos käyttää hyväksyttyä** (`convert.structure_from_approved`). Kun yksikön otsikko,
   kirjaintunnus ja kaavataso vastaavat merkintää, ryhmä muunnetaan hyväksytyn mukaisesti
   korkealla varmuudella. Otsikko ja kirjaintunnus tulevat hyväksytystä, eikä otsikkolinjausta
   (L-15) sovelleta. Rakennetta koskevia kysymyksiä K2 ja K7 ei kysytä eikä K14:ää. Sanalliset
   määräykset saavat hyväksytyn kaavamääräyslajin ja sanallisen määräyksen lajit, jos
   lähdeteksti on sama (tiiviste) ja sanallisia määräyksiä on yhtä monta. Muuten rakenne on
   hyväksytyn mukainen, lajit tulevat sanastosta ja varmuus on keskitaso. Käsin kirjoitetussa
   merkinnässä voi olla koko ryhmän `sanallisen_lajit`. Laadintatilassa tekstin numeroarvosta ei
   tehdä toista suuretta, jos ryhmässä on jo suure (R-04).
4. **Käyttäjän versio ja hyväksytty muunnos.** Hyväksynnän jälkeen avustajan ehdotus vastaa
   käyttäjän versiota. Muokkaa-välilehti ja raportti kertovat, että version voi palauttaa
   (*Palauta ehdotus*).
5. **Mittari** (`core/learning.py`, raportin luku *Muokkaukset ja oppiminen*). Raportti kertoo:
   - kuinka moni ryhmä muunnettiin sellaisenaan ja kuinka moni muokattiin;
   - rakenteen lähteen mukaan: Katja-liite 4, hyväksytty muunnos, koodien nimet, sanaston
     avainsana, käyttäjän ratkaisu, kielimalli, muu;
   - muutosten lajit ja yleisimmät koodit;
   - vanhentuneet versiot ja versiot, joiden ehdotus on muuttunut;
   - kielimallin ehdotusten käyttöönoton.

   CSV-raportissa on sarakkeet `rakenteen_lahde`, `muokattu` ja `muutokset`. Ero lasketaan
   samalla funktiolla kuin *Ero ehdotukseen* (`editor.changes`).
6. **Sanastoehdotukset** (`learning.vocabulary_suggestions`). Toistuvat korjaukset (oletuksena
   vähintään kahdessa ryhmässä) näytetään ehdotuksina sanaston kohtiin:
   - otsikon alun sana → lisätieto (`maareet`); poistettu määreen lisätieto tarkistettavaksi;
   - otsikon sana → käyttäjän valitsema kaavamääräyslaji, kun eri otsikoissa on sama sana
     (`otsikon_avainsanat`; myös K5-ratkaisut);
   - lisätty sanallisen määräyksen laji ja tekstien yhteiset sanat sekä poistettu laji ja sen
     tuonut vartalo (`sanallisen_lajit`);
   - sanallisen määräyksen kaavamääräyslajin vaihto (`sanallisen_maarayksen_tyypit` tai
     linjaus L-04);
   - numeroarvon tuntematon yksikkö → suure (`suureet`).

   Ehdotukset näkyvät raportissa, ja `kma learn --sanasto` kirjoittaa ne YAML-tiedostoon.
   Mikään ei muutu itsestään: kehittäjä päättää sanaston muutoksista (CLAUDE.md, sääntö 4).
7. **Kielimallin esimerkit.** Hyväksytyt muunnokset ovat jo nyt esimerkkejä (luku 6.8). Ne
   muunnetaan esimerkkien muotoon (`approved.example_result`: koodit, ei lukuja, sanallisen
   määräyksen lajit ryhmän tasolla). Kehote ei muutu, koska kirjasto on tyhjä. Ensimmäinen
   hyväksyntä muuttaa samankaltaisten ryhmien pyyntöä, joten silloin ajetaan arviointi ja
   tallenteet uusitaan tarvittaessa (`approved.NEXT_STEPS`, työkalun tuloste).

## Vaihtoehdot

- **Hyväksyntä suoraan telakasta tietopohjaan**: hylätty. Tietopohja on versioitu ja yhteinen,
  ja hyväksyntä on linjauspäätös (ADR-0008), joten se tehdään säilössä tarkistettavana
  muutoksena.
- **Lähdetekstin tallennus hyväksyttyyn muunnokseen**: hylätty. Teksti luetaan aina lähteestä
  (R-19). Tiiviste riittää kertomaan, onko teksti sama.
- **Sanaston automaattinen päivitys**: hylätty. Ehdotukset ovat heuristisia (esim. tekstien
  yhteiset sanat), ja sanaston muutos vaikuttaa kaikkiin muunnoksiin ja kehotteisiin.

## Seuraukset

- Uudet moduulit `core/approved.py` ja `core/learning.py`, komento `kma learn`, työkalu
  `tools/approve_conversions.py`, vientimuoto `hyvaksyttavat` ja raportin uusi luku.
  `match.find_approved` siirtyi `approved.find`-funktioksi, ja se ottaa huomioon kaavatason.
- `hyvaksytyt.yaml`-tiedoston otsake kuvaa uuden muodon. Kirjasto on edelleen tyhjä, joten
  muunnoksen tulos, kehotteet ja tallenteet eivät muutu. Tietopohjan tunnus pysyy
  TP-2026.11-5 (vain kommentit ja tarkistus muuttuivat).
- Projektin muoto ei muuttunut (4).
- Testit: `test_learning.py` kattaa ehdotuksen, hyväksynnän ja yhdistämisen, uuden muunnoksen,
  muuttuneen tekstin ja kappalejaon, rajoituksen ja suureen, käsin kirjoitetun merkinnän,
  rakentajan tarkistuksen, työkalun, mittarin, sanastoehdotukset, viennin ja `kma learn`
  -komennon. QGIS-savutesti tarkistaa raportin mittarin ja ehdotustiedoston.
- Kun linjauksista vastaava hyväksyy ensimmäiset muunnokset (vaihe 5, T-22), arviointi ajetaan
  uudelleen (toteutussuunnitelma luku 11). Kielimallin esimerkkien valinta käyttäjän
  versioista on vaiheessa D.
