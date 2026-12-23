# ADR-0034 Kokeiluhuomiot 0.20.2: kohteen tyyppi kysytään, Asetukset-ikkuna ja Tekstimuunnoksen välilehdet

- Tila: hyväksytty 23.12.2026 (K-1–K-4 suositusten mukaan, tehtävä T-69). Toteutettu: osa A 0.20.3
  ja osat B–D 0.21.0.
- Lähde: [suunnitelma_kokeiluhuomiot_0_20_2.md](../suunnitelma_kokeiluhuomiot_0_20_2.md)
- Tarkentaa: ADR-0031 (Linjaukset-ikkuna), ADR-0032 (pääkäyttötarkoitus, kysymyskortit), ADR-0033 (haku).

## Tausta

Kun käyttäjä valitsi viivana esitettävälle merkinnälle kaavamääräyslajin Liikennealue, avustaja oletti alueen,
lisäsi pääkäyttötarkoituksen ja poisti avoimen kysymyksen geometriasta. Koodiston mukaan liikennealue voi olla
alue, viiva tai piste. Muut huomiot koskivat Tekstimuunnoksen näkymiä.

## Päätös

### Osa A: kohteen tyyppi kysytään, ei oleteta

1. **Itse valittu kaavamääräyslaji ei kerro kohteen tyyppiä.** Jos lähde ei kerro geometriaa, ryhmä saa vain
   valitun lajin, ja kysymys K8 jää avoimeksi. Tämä koskee kaikkia lajeja, myös niitä, joille liitteessä 4 on
   geometria.
2. **Kortti kysyy *Millaisella kohteella merkintä esitetään?*** Vaihtoehdot ovat Muokkaa-välilehden tyypit:
   aluevaraus, osa-alue, viiva ja piste. Lisätiedot tulevat tyypistä samoin kuin lomakkeella
   (`main_use.fit`). Aluevaraus, jonka laji ei voi olla pääkäyttötarkoitus, avaa kysymyksen *Valitse
   pääkäyttötarkoitus*.
3. **Kysymyskortissa ennen kaavamääräyslajia** (K-1 a), ei uutta kenttää Syötteeseen. Vastausjärjestys ei vaikuta
   tulokseen. Vastattu kysymys jää kortteihin, joten vastauksen voi vaihtaa; aiemmin se katosi.
4. **Kielimallille lähtevä kysymys ei muutu.** Vaihtoehdot ja järjestys ovat vain kortissa
   (`decisions.options_of`, `workflow.ordered_questions`). Kielimallin vaihtoehdot ovat yhä alue, viiva ja piste.
   Vastattu tyyppi on pyynnössä geometriavihjeenä kuten ennen.
5. **Aineiston geometria ratkaisee.** Tason tai `@geometria`-rivin kertomaa geometriaa vastaus ei muuta.
   Laajuudella *Kaikki samankaltaiset* vastaus koskee vain ryhmiä, joilta tyyppiä kysytään.
6. **Syke hyväksyi kaikki neljä tyyppiä** käyttäjän merkinnällä ja koodilla `liikennealue` (testiympäristö,
   23.12.2026, HTTP 200): `paakayttotarkoitus` aluevarauksella, `osaAlue` osa-alueella, viiva ja piste ilman
   kumpaakaan.

### Osat B–D: näkymät

1. **Tulkintakysymykset vain Ehdotus-välilehdellä** kaikissa kolmessa paneelissa (K-2 a). Välilehden otsikko
   kertoo avoimien määrän, ja kysymyksiin vievät toiminnot avaavat välilehden.
2. **Ikkuna *Asetukset…*** korvaa ikkunan *Linjaukset…*: välilehdet *Linjaukset* ja *Kielimalli*. Kielimalli
   koskee vain Tekstimuunnosta, eikä sen valintaa muisteta. Valittu malli ja budjettiraja näkyvät
   *Muunna*-painikkeen yllä. Koodissa `SettingsDialog` ja `LlmSettings`.
3. **Ryhti-JSON on Tekstimuunnoksen viimeinen välilehti *Tekniset tiedot*** (K-3 b). Nimeä *Lisätieto* ei käytetä,
   koska lisätieto on kaavamääräyksen osa.
4. **Teemaprojektin *vain asetukset* → *vain kaavan asetukset*** (K-4 a), jotta se ei sekoitu
   *Asetukset…*-ikkunaan.
5. *Kaavakohdepohjat*-välilehden nimi on *Arhon kaavakohdepohjat*.

## Seuraukset

- Aiemmin tallennettu muunnos, jossa laji on valittu itse mutta tyyppiä ei ole kysytty, saa uudelleenajossa avoimen
  kysymyksen, ja oletettu pääkäyttötarkoitus poistuu, kunnes siihen vastataan. Käyttäjän versio ei muutu.
- Vanha vastaus *alue* toimii kuten ennen.
- Muokkaa-välilehden *Tyyppi* on *ei valittu*, kun tyyppiä ei tiedetä. Ilman tyyppiä tallennettu versio jättää
  kysymyksen avoimeksi.
- Otsikko, joka on suoraan aluevarauksen nimi (esim. LIIKENNEALUE), tulkitaan yhä aluevaraukseksi.
