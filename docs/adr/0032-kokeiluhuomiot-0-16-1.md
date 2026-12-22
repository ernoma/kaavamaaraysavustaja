# ADR-0032 Kokeiluhuomiot 0.16.1: aluevarauksen pääkäyttötarkoitus, lähdeaineisto, luovutus ja kansallinen kaava kartalla

- Tila: hyväksytty 22.12.2026 (käyttäjän päätökset P-a–P-d ja K-1–K-5, tehtävä T-62). Toteutus
  osittain: osa A 0.16.2.
- Lähde: [suunnitelma_kokeiluhuomiot_0_16_1.md](../suunnitelma_kokeiluhuomiot_0_16_1.md)
- Muuttaa: ADR-0022 (käyttäjän version tallennus ei enää sulje kysymystä pääkäyttötarkoituksesta),
  ADR-0025 K-6 (kohteen nimi ja kuvaus), ADR-0029 ja ADR-0030 (luovutus, tallennusikkuna, teeman
  Ryhti-JSON).

## Tausta

Käyttäjän kokeilussa versiolla 0.16.1 löytyi neljä virhettä (V-1–V-4) ja joukko käytettävyyden
puutteita. Virheet toistettiin testikaavalla ennen suunnitelmaa.

## Päätös

### Osa A: virheet

1. **Aluevaraus ilman pääkäyttötarkoitusta on avoin (V-1, P-d).** Ryhmä, jonka tyyppi on
   aluevaraus, tarvitsee kaavamääräyksen, jolla on lisätieto pääkäyttötarkoitus. Jos sitä ei ole,
   kysymys *Valitse pääkäyttötarkoitus* (K17) on avoinna, kunnes koodi on valittu. Käyttäjän version
   tallennus ei sulje sitä. Vastauksen voi antaa kysymyskortissa tai Muokkaa-välilehdellä.
   Avoin K5 muuttuu samaksi kysymykseksi, koska sen vaihtoehdoista ei synny pääkäyttötarkoitusta.
2. **Tyyppi ja lisätiedot vaihtuvat yhdessä.** Aluevaraus: osa-alue pois ja pääkäyttötarkoitus
   koodeille, jotka kuuluvat Aluevaraus-määrityshierarkiaan. Osa-alue: päinvastoin. Viiva ja piste:
   kumpaakaan ei ole (Ryhti, R-08). Kaavassa ryhmän tyyppi tulee tason kohdetyypistä, ei
   lisätiedoista. Koodissa `core/main_use.py`.
3. **Ryhmän tila ottaa huomioon koko kaavan tarkistuksen** ryhmää koskevat virheet ja varoitukset
   (`plan.group_severities`).
4. **Kehittämisvyöhyke (V-2, K-4)** tarjotaan vain osa-alueille. Valinta tekee rakenteen, ja
   käyttötarkoituksen, johon vyöhyke kohdistuu, voi valita samassa kortissa. Vastaus on
   `kehittamisvyohyke` tai `kehittamisvyohyke:<koodi>`.
5. **Kuvauskenttä ei ole määräysteksti (V-3).** Kenttää, jonka nimessä on *kuvaus*, ei valita
   tekstiksi. Jos projektissa on näin valittu, siitä huomautetaan.

### Osat B–F

Hyväksytty suunnitelman luvun 4 mukaan; tarkennukset kirjataan tähän osien valmistuessa.

## Seuraukset

- Aluevaraustason ryhmä, jonka koodi ei voi olla pääkäyttötarkoitus (esim. selvitysalue), näkyy nyt
  avoimena kysymyksenä. Aiemmin se näkyi valmiina, ja vain koko kaavan tarkistus varoitti siitä.
- Aiemmin tallennettu käyttäjän versio, jonka tyyppi on aluevaraus mutta jolla on osa-alue,
  korjautuu seuraavassa muunnoksessa: osa-alue poistuu ja kysymys avautuu.
- **Tunnettu rajaus:** ratkaisu ja käyttäjän versio kohdistuvat ryhmään otsikon ja kirjaintunnuksen perusteella.
  Jos kahdella ryhmällä on sama otsikko, ne kohdistuvat ensimmäiseen.
