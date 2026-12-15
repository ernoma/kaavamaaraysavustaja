# ADR-0027 Ensisijainen loppukäyttäjä on kaavasuunnittelija

- Tila: hyväksytty 15.12.2026 (käyttäjän linjaus)
- Lähde: käyttäjän linjaus 15.12.2026
- Muuttaa: ADR-0012 (päävastuullinen käyttäjä); ratkaisijan oletusarvo ADR-0014:n päätöslokissa

## Tausta

ADR-0012 (22.11.2026) kirjasi työkalun päävastuulliseksi käyttäjäksi paikkatietoasiantuntijan,
joka tekee muunnokset, ratkaisee tulkintakysymykset, kytkee kaavamääräysryhmät
vektoriaineistoon ja validoi tuloksen. Kirjaus levisi CLAUDE.md:hen, README:hen,
toteutussuunnitelmaan (lähtöoletukset, tavoite T7, periaate P11, käyttötapaukset ja
vaiheistus), käyttöohjeeseen, kielimallin kehotteisiin (v1–v5: "Työtäsi käyttää
paikkatietoasiantuntija") ja koodin oletusarvoon, joka tallentuu ratkaisijaksi ja käyttäjän
version tekijäksi ja näkyy perusteluissa.

Työkalun ensisijainen loppukäyttäjä on kuitenkin kaavasuunnittelija. Paikkatietoasiantuntija on
kokeillut työkalua kehitysvaiheessa (palautekierrokset 27.11.–15.12.2026) ja tukee
kaavasuunnittelijaa.

## Päätös

- **Ensisijainen loppukäyttäjä on kaavasuunnittelija.** Hän muuntaa ja laatii kaavamääräykset,
  ratkaisee tulkintakysymykset muunnoskohtaisesti, tekee kaavan paikkatietoaineistosta ja vie
  tuloksen. Käyttöliittymä, käyttöohje ja kielimallin ohjeet tehdään hänelle.
- **Paikkatietoasiantuntija on kokeilija ja tuki.** Hän kokeilee työkalua kehitysvaiheessa ja
  antaa palautetta. Hän tukee kaavasuunnittelijaa asennuksessa, API-avaimissa ja
  paikkatietoaineistoissa ja ylläpitää tietopohjaa (pääkäyttäjä, UC5).
- **Vaiheistus pysyy (ADR-0012).** Kaavasuunnittelijat kokeilevat työkalua vaiheen 5 pilotissa;
  siihen asti sitä kokeilee paikkatietoasiantuntija. Vaiheiden 2–4 toiminnot ja
  hyväksymiskriteerit eivät edellytä Arhoa, kaavasuunnittelijoita eivätkä kaavoittajia.
  Kaavoittajat vahvistavat sisällön ja lukitsevat linjaukset vaiheessa 5 kuten ennen.
- **Tehdyt kirjaukset jäävät ennalleen.** Kokeilut, palaute, päätökset (esim. 12.12.2026),
  testiaineiston annotointi ja sanastokytkentöjen tarkistus ovat paikkatietoasiantuntijan.
  Raportit, palautepohjat ja tallennetut projektit säilyvät sellaisinaan.
- **Kielimallin kehote v6.** Järjestelmäohjeissa (VOOKA ja laadinta) käyttäjä on
  kaavasuunnittelija. Muilta osin v6 on sama kuin v5. Pyyntö muuttuu, joten tallennetut
  vastaukset äänitetään uudelleen (CLAUDE.md, sääntö 4).
- **Tallennettava rooli.** Telakka tallentaa ratkaisijaksi, käyttäjän version tekijäksi ja
  hyväksyttävien muunnosten ehdotuksen tekijäksi `kaavasuunnittelija` (ennen
  `paikkatietoasiantuntija`). Vanhojen projektien arvot säilyvät.

## Seuraukset

- ADR-0012:n kohta "Päävastuullinen käyttäjä on paikkatietoasiantuntija" korvautuu tällä
  päätöksellä; muilta osin ADR-0012 on voimassa. ADR-0014:n ja ADR-0016:n maininnat
  paikkatietoasiantuntijasta ratkaisijana ja kokeilijana kuvaavat tilannetta päätöshetkellä.
- Toteutussuunnitelma päivitetään versioksi 0.5: lähtöoletukset, tiivistelmä, tavoite T7,
  käsittelyajan mittari, periaate P11, käyttötapausten tekijät, A10, vaiheistus, työpanos ja
  riskit. Samoin päivitetään CLAUDE.md, README, käyttöohje ja käyttäjän tehtävät.
- Käyttäjän tehtäviin tulee vaiheen 5 tehtävä T-48: pilotti kaavasuunnittelijoiden kanssa.
  Sitä ennen käyttöohje tarkistetaan kaavasuunnittelijan näkökulmasta. Kehityskoneen liitos,
  kielimallin SDK ja avaimet ovat paikkatietoasiantuntijan tehtäviä.
- Uusi riski: kaavasuunnittelijoiden näkemys käyttöliittymästä tulee vasta vaiheessa 5. Sitä
  lievitetään kirjoittamalla käyttöliittymä ja ohjeet kaavoittajan kielellä, kokeilemalla
  kaavasuunnittelijan työtapojen mukaisilla tehtävillä ja pilotoimalla ennen laajempaa
  käyttöä.

## Toteutus (15.12.2026, versio 0.10.2)

- **Kehote v6** (`knowledge/prompts/v6/`, tietopohja TP-2026.12-12): järjestelmäohjeissa
  *Työtäsi käyttää kaavasuunnittelija*. Muut tiedostot ovat samat kuin v5:ssä, ja
  `tests/unit/test_prompts.py` tarkistaa, että v6 eroaa v5:stä vain roolin osalta.
- **Rooli** on vakio `core/versions.USER`, jota telakka käyttää (`core/workflow.py`). Kun vanhan
  projektin muutosluettelosta tehdään käyttäjän versio (`migrate_edits`), tekijäksi tulee
  muutosluetteloon kirjattu tekijä eikä oletusarvo.
- **Kehotteen v6 tallenteet** (äänitetty 15.12.2026 käyttäjän hyväksynnällä, 9,19 $: VOOKA 98
  kutsua 8,03 $ ja 41 min, laadinta 16 kutsua 1,16 $ ja 4,5 min). Kaikki vastaukset päättyivät
  normaalisti, eikä sanalliseen tekstiin tullut poikkeamia (R-19). Mittarit v5:n ja v6:n
  tallenteilla nykyisellä koodilla: VOOKA rakenne oikein 85 → 84/93, hyväksytään sellaisenaan
  78 → 81/107, korkean varmuuden ehdotukset oikein 46/46 → 47/47, lisätietojen F1 0,93 → 0,90
  ja sanallisen määräyksen lajien F1 0,88 → 0,86. Laadinnan mittarit ovat ennallaan paitsi
  hyväksyttävissä sellaisenaan 15 → 14/16 (uusi K13-kysymys: onko julkisivujen puuta koskeva
  kohta kaavamääräys vai kaavasuositus). Erot jakautuvat molempiin suuntiin ja ovat
  todennäköisesti kielimallin vaihtelua: kokonaisvarmuus tai kysymysten määrä muuttui
  14 VOOKA-vastauksessa 96:sta. CI ei aseta kielimallin tuloksille raja-arvoja (ADR-0024).
