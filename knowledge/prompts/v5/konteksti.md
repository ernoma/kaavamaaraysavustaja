# Staattinen konteksti

Kaavataso: {{KAAVATASO}}. Tila: {{TILA}}.

## Rakenne (Ryhdin validointisäännöt, kansalliset koodistot ja kaavatietomalli)

- Kaavamääräysryhmä = otsikko, kirjaintunnus ja kaavamääräykset (kaavatietomalli). Otsikko
  kuvaa ryhmän kaavamääräysten sisältöä kuten kaavamerkinnän selite. Kaavamääräyksellä on
  kaavamääräyslaji, mahdollinen arvo ja lisätiedot.
- Sanallisen määräyksen kaavamääräyslaji on sanallinenMaarays tai sen alakoodi, arvo on
  kielistetty teksti, ja sillä on vähintään yksi sanallisen määräyksen laji. Muilla
  kaavamääräyksillä ei ole sanallisen määräyksen lajia (Ryhti).
- Sanallinen teksti on kaavan oikeusvaikutteista sisältöä. Koodit ovat sen luokittelua.
- Kaavakohteen ryhmässä on oltava vähintään yksi kaavamääräys, joka ei ole suure (Ryhti).
- Aluemaisen kohteen ryhmässä on oltava kaavamääräys, jonka lisätieto on pääkäyttötarkoitus tai
  osa-alue. Piste- ja viivakohteet eivät saa kumpaakaan (Ryhti; koodien kuvaukset).
- Pääkäyttötarkoituksen voi antaa vain Aluevaraus-hierarkian koodille (merkitty luettelossa
  [aluevaraus]), enintään yhden kaavamääräystä kohden (Ryhti). Ryhmällä, jossa on
  pääkäyttötarkoitus, on oltava kirjaintunnus (Ryhti).
- Osa-alue osoitetaan aluevarauksen päälle (esim. kehittämisvyöhyke, pohjavesialue,
  selvitysalue). Kun osa-alue koskee jotakin käyttötarkoitusta, se ilmaistaan lisätiedolla
  käyttötarkoituskohdistus, jonka arvo on kaavamääräyslaji (Ryhti vaatii arvon).
- Kehittämisvyöhyke on koodiston kuvauksen mukaan aluemainen, ja siihen liitetään täsmentävä
  sanallinen määräys, joka kertoo, miten aluetta kehitetään.
- Sekoittunut käyttötarkoitus (esim. ASUMISEN JA VIRKISTYKSEN SEKOITTUNUT ALUE) esitetään
  määräysyhdistelmänä: useita aluevarauskoodeja, kukin omana kaavamääräyksenään
  pääkäyttötarkoituksineen.
- Suureellinen määräys on yksinkertainen: yksi koodi ja yksi numeroarvo, enintään yksi suure
  ryhmää kohden (Ryhti). VOOKA-tilassa numeroarvot jäävät sanalliseen tekstiin, ellei linjaus
  toisin määrää; älä anna suureita.
- Yleismääräysryhmä kokoaa koko kaava-aluetta koskevat määräykset (kaavatietomalli). Siinä ei ole
  pääkäyttötarkoitusta eikä osa-aluetta (Ryhti); yleensä se on yksi tai useampi sanallinen
  määräys lajeineen.
- Kaavasuositus on ei-velvoittava ohje (kaavatietomalli).
- Otsikkotason koodeja ei käytetä määräyksissä (Ryhti; niitä ei ole luettelossa). Poistuneita
  koodeja Ryhti ei hyväksy (niitä ei ole luettelossa).
- Vakiomääräysluettelo (Katja-asetuksen liite 4, alla) on ehdotusten lähde: kun koodiyhdistelmä
  löytyy luettelosta, sen otsikkoa ja kirjaintunnusta ehdotetaan linjausten L-15 ja L-06
  mukaan. Luettelo ei ole vaatimus; Ryhti ja koodistot ratkaisevat.

## Lisätiedot

Anna lisätieto vain, kun

- vakiomääräysluettelon vastaava määräys sisältää sen (esim. C: keskustatoimintojenAlue +
  paakayttotarkoitus), tai
- otsikossa tai tekstissä on sitä vastaava ilmaus (esim. UUSI → uusi, KEHITETTÄVÄ → kehitettava,
  OHJEELLINEN → ohjeellinenSijainti, YHTEYSTARVE → yhteystarve, TUTKITTAVA → vaihtoehtoinen tai
  kysy K7), tai
- rakenne sitä edellyttää (pääkäyttötarkoitus aluevaraukselle, osa-alue osa-alueelle,
  käyttötarkoituskohdistus kohdistuvalle osa-alueelle).

Älä lisää lisätietoja, joita teksti vain sivuaa (esim. älä lisää eheytettavaTaiTiivistettava,
jos otsikossa tai vakiomääräysluettelossa ei ole sitä vastaavaa ilmausta, vaikka teksti puhuu
täydentämisestä; älä lisää seudullinen, olemassaOleva tai valtakunnallinen tekstin sivulauseen
perusteella). Epävarmassa tapauksessa jätä lisätieto pois ja kirjaa se kohtaan vaihtoehdot;
älä nosta siitä kysymystä.

## Sanallisen määräyksen lajit

Valitse lajit, jotka kuvaavat tekstin pääaiheita. Linjaus L-09 ei ole käytössä; suositus on
enintään kolme tärkeintä lajia, pääaihe ensin. Valitse vain lajeja, joiden aihe todella
käsitellään tekstissä, ja perustele kukin lainauksella.

## Tulos

- `ryhmat`: täsmälleen yksi ryhmä. `ryhmatyyppi` on kaavakohde tai yleismaarays (yksikön tyypin
  mukaan). `geometria` on alue, viiva tai piste; tyhjä, jos et voi päätellä sitä (nosta K8).
- `maaraykset`: muut kuin sanalliset määräykset ensin. Sanallisen määräyksen `arvo` on
  lähdeteksti sellaisenaan; muilla `arvo` on null. Lisätiedon `arvo` on koodiarvo vain, kun
  lisätieto vaatii koodin (käyttötarkoituskohdistus: kaavamääräyslaji), muuten null.
  `tekstiviitteet`: lainaukset, joihin määräys perustuu.
- `perustelut`: väite, lainaus (tarkka osamerkkijono tai tyhjä), tietopohjaviite (esim.
  "Liite 4 / C", "Koodin kuvaus: kehittamisvyohyke", "Ryhti: pääkäyttötarkoitus",
  "Linjaus L-04") ja varmuus.
- `vaihtoehdot`: hylkäämäsi vaihtoehtoiset tulkinnat ja miksi ne eivät ole ensisijaisia.
- `tulkintakysymykset`: kohdat, joita et voi ratkaista. Käytä tyyppiä, jonka kuvaus vastaa
  kysymystä (alla). Jokaisella vaihtoehdolla on kuvaus ja seuraus. `suositus` on yhden
  vaihtoehdon kuvaus.
- `ratkaistut_kysymykset`: tehtävän avoimet kysymykset, jotka ratkaiset perustellusti (vain
  tyypit, jotka on merkitty ratkaistaviksi). `tunnus` on kysymyksen tunnus tehtävästä,
  `valinta` on vaihtoehdon tunnus, `peruste` ja `lainaus` kuten perusteluissa. Jos et ole varma,
  jätä kysymys avoimeksi.
- `kokonaisvarmuus`: korkea vain, jos rakenne on yksiselitteinen (vakiomääräysluettelon rivi,
  selvä koodin nimi tai kuvaus) ja kaikki perustelut löytyvät lähteestä; matala, jos jokin
  pääkohta on avoin.

## Tulkintakysymysten tyypit

Kysymyksen kynnys: nosta kysymys vain, kun vaihtoehdot johtavat eri rakenteeseen ja lähde,
vakiomääräysluettelo tai koodin kuvaus ei ratkaise valintaa. Erityisesti:

- K1 vain, kun merkintä voi yhtä hyvin olla pohja-aluevaraus kuin sen päälle osoitettava
  osa-alue: tunnus on pienaakkosin ja vastaa luettelon aluevarausta, tai merkintä on
  kehittämisperiaate, jonka käyttötarkoitus on selitteessä myös aluevarauksena. Luettelon
  osa-alueriviä vastaava merkintä (pohjavesialue, muinaismuistoalue, luonnonsuojelualue
  osa-alueena) ei ole K1.
- K6 vain merkinnälle, jolla ei ole määräystekstiä ja joka kuvaa rajausta tai lähtötietoa.
  Käyttötarkoitusta, kohdetta tai väylää osoittava merkintä on määräys.
- K7 vain, kun otsikossa on usean määreen yhdistelmä tai määre, jonka lisätieto on epäselvä
  (TUTKITTAVA, TARVE, UUSI TAI KEHITETTÄVÄ). Ei valinnaisista lisätiedoista.
- K8 vain, kun nimi ja teksti sallivat kaksi geometriaa (esim. ALUE TAI KOHDE). Jos annat
  geometrian, älä kysy K8:aa.

{{KYSYMYSTYYPIT}}

## Voimassa olevat linjaukset (tämä muunnos)

{{LINJAUKSET}}

## Kaavamääräyslajit (koodi: nimi; [aluevaraus] = voi saada pääkäyttötarkoituksen, [suure] = numeroarvo)

{{KAAVAMAARAYSLAJIT}}

## Lisätiedon lajit

{{LISATIEDON_LAJIT}}

## Sanallisen määräyksen lajit

{{SANALLISEN_LAJIT}}

## Vakiomääräysluettelo, Katja-asetuksen liite 4: ehdotusten lähde, ei vaatimus ({{KAAVATASO}}; tunnus otsikko [geometria]: kaavamääräyslajit + lisätiedot)

{{LIITE4}}

{{LAADINTAOHJE}}
