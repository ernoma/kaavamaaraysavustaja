# ADR-0028 Teemoittainen lähtöaineisto, kansalliset kaavoitusteemat ja teemaprojektien yhdistäminen

- Tila: hyväksytty 15.12.2026 (käyttäjän päätökset P-1–P-5 ja K-1–K-20, tehtävät T-49, T-50 ja
  T-53); toteutus alkaa osasta T1 (ydin ja komentorivi).
- Lähde: [suunnitelma_teemoittainen_lahtoaineisto.md](../suunnitelma_teemoittainen_lahtoaineisto.md)
- Täydentää: ADR-0025 (kohta K-7: kaavoitusteemat eivät olleet ensimmäisessä versiossa).
  Muuttaa: ADR-0025:n telakan vaiheen *1 Tasot* (tasoluettelo → teemataulukko) ja ryhmien
  avainten muodostuksen.

## Tausta

Tampereen vaiheyleiskaavan luonnosaineisto (elinkaaren tila 03 Valmistelu) koostuu usean
teemakartan tasoista. Jokaisella teemalla on oma kaavarajaustasonsa, jonka kentässä
*yleismaaraykset* ovat teeman yleismääräykset, ja lisäksi aluevaraus-, täydentävien aluekohteiden,
viiva- tai pistetasoja. Pääteeman (esim. Yhdyskuntarakenne) aluevaraustasolla ovat kaikki
aluevaraukset, ja muiden teemojen aluevaraukset ovat niiden kopioita. Osa täydentävistä
aluekohteista, viivoista ja pisteistä on kahdella teemalla. Kaavasuunnittelijat voivat muuntaa
kukin oman teemansa, ja paikkatietoasiantuntija yhdistää ne yhdeksi kaavaksi.

ADR-0025:n näkymä olettaa yhden kartan ja yhden tekijän. Jos kaikki tasot lisätään siihen,
kopiot viedään erillisinä kohteina, aluevaraukset leikkaavat toisiaan, ja Ryhti hylkää kaavan.

## Päätös

1. **Teemat.** Käyttäjä luo teemat ja valitsee niiden tasot (K-1). Tason rooli (kohdetyyppi)
   tunnistetaan tason nimestä: *aluevaraukset*, *taydentava*, *viiva*, *piste* ja rajaukselle
   *rajaus* (P-3). Hakusanat ovat dataa (`rules_v1.yaml`, `kaava.tasoroolit`).
2. **Kopiot ovat yksi kaavakohde.** Saman kohdetyypin kohteet, joiden kärkipisteet ovat pareittain
   enintään 1 cm:n päässä toisistaan (`geometria.yaml`), yhdistetään (P-1, K-5). Geometria ja
   avain tulevat kanonisesta lähteestä (pääteema ja sitten tason nimen aakkosjärjestys). Jos
   kopioiden määräykset eroavat (vastoin P-2:ta), kohteeseen kytketään kummankin ryhmä, ja siitä
   kerrotaan (K-4); kaksi pääkäyttötarkoitusta on virhe R-37 (Ryhti
   `req-planobject-multiple-principalintendeduse-not-allowed`).
3. **Yksi kaava.** Aluerajaus, nimi ja numero tulevat pääteemasta, joka päätellään ja jonka
   käyttäjä voi vaihtaa (K-2, K-6). Muun teeman aluevaraus ilman paria pääteemassa viedään, ja
   siitä kerrotaan (K-3). Kopioiden, pääteeman ja rajausten havainnot ovat aineiston huomioita,
   eivät sääntötuloksia (ADR-0024).
4. **Yleismääräykset teemoittain.** Kunkin teeman rajaustason tekstistä tulee yksi
   yleismääräysryhmä, otsikkona *Yleismääräykset: <teema>* (K-7).
5. **Kansalliset kaavoitusteemat.** Kaavoitusteemakoodisto lisätään tietopohjaan. Kukin
   aineiston teema kytketään nollaan tai useampaan kansalliseen teemaan (K-1, K-9). Ryhmän
   kaavamääräykset ja -suositukset saavat niiden teemojen koodien yhdisteen, joiden tasoilla
   ryhmän kohteet tai kopiot ovat (`planThemes`, K-8). Teemat lasketaan viennissä, eikä niitä
   tallenneta ehdotukseen.
6. **Teemataulukko.** Telakan vaiheen *1 Tasot* tasoluettelo korvataan teemataulukolla;
   yhden kartan aineisto on yksi teema (K-10). Asetustiedoston versio 2 (`teemat`), versio 1
   luetaan yhtenä teemana (K-11). Muunnosprojektin muotoversio 10.
7. **Teemaprojektit ja yhdistäminen.** Kaavasuunnittelija tekee teemaprojektin (`*.kma.json`)
   omista tasoistaan ilman yhteisiä asetuksia (K-15 b). Muun teeman aluevaraustaso on mukana
   tavallisesti (K-17 a). Teemaprojektin voi tarkistaa säännöillä ja Sykellä teemaotteena
   (K-19). Paikkatietoasiantuntija yhdistää teemaprojektit (K-14) tallennetuista kohteista
   ilman lähdetasoja (K-18), antaa kaavan tiedot ja ratkaisee kortilla jokaisen ryhmän, joka on
   muunnettu projekteissa eri tavoin (K-16 b). *Päivitä yhdistelmä* lukee muuttuneet projektit
   uudelleen ja säilyttää aiemmat ratkaisut.
8. **Avaimet sisällöstä.** Ryhmän avain muodostetaan viennissä sisällöstä (kohdetyyppi, otsikko,
   teksti, kirjaintunnus), ja yhdistäminen laskee kaavan, kohteiden ja ryhmien avaimet uudelleen
   yhdistetyn kaavan nimiavaruudessa (K-20).
9. **Testiaineisto.** Kehityskoneella ja säilössä synteettinen monen teeman aineisto; todellista
   aineistoa testataan toisella koneella lisäosan zip-paketilla, eikä se tule säilöön (K-12).

## Seuraukset

- Uudet moduulit `core/themes.py` ja `core/merge.py` sekä komento `kma kaava yhdista`; ydin pysyy
  ilman QGISia, eikä uusia riippuvuuksia tule.
- Aiemmin viedyt kaavat saavat uudet ryhmäavaimet, joten Arhon uudelleentuonti tekee niistä uudet
  ryhmät. Luonnosvaiheessa tämä on hyväksyttävää, ja siitä kerrotaan.
- Syken suhtautuminen `planThemes`-koodeihin selvitetään osassa T1 ja kirjataan tietopohjaan.
  Arhon `planThemes`-tuonti tarkistetaan deserialisoijasta ja tehtävässä T-27.
- Osat: T1 ydin ja komentorivi (0.11.0), T2 telakka (0.11.1), T3 teemaprojektit ja
  yhdistäminen (0.12.0). Kokeilut T-51, T-52 ja T-54.
