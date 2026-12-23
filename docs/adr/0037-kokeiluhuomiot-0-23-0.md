# ADR-0037 Kokeiluhuomiot 0.23.0: seuraava vaihe näkyvissä, vähemmän vieritystä, lajin hierarkia ja luovutus taustalla

- Tila: hyväksytty 23.12.2026 (K-1–K-4 suositusten mukaan, tehtävä T-77). Toteutettu: osat A–C 0.23.1, osat D ja E 0.24.0.
- Lähde: [suunnitelma_kokeiluhuomiot_0_23_0.md](../suunnitelma_kokeiluhuomiot_0_23_0.md)
- Tarkentaa: ADR-0022 (luonnos *Muokkaa*-välilehdellä), ADR-0029 (paneelit), ADR-0033 (haku) ja ADR-0036 (tulosrivit).

## Tausta

Avoimet kysymykset eivät erottuneet tuloksista, seuraava vaihe ei käynyt ilmi välilehdiltä, ja lajin haussa oli monta
vierityspalkkia päällekkäin. Samalla löytyi virhe: *Muokkaa*-välilehden tallentamattomat muutokset hävisivät
teemaprojektista ilman ilmoitusta, kun kaava muunnettiin uudelleen, ja jäivät pois luovutuksesta.

## Päätös

### Osa A: tulokset (0.23.1)

1. **Rivin toinen rivi alkaa *Vinkki:*.** Teksti on säännön otsikko, tai tietopohjan kenttä `vinkki`, kun otsikko on pelkkä
   toteamus (`rules_v1.yaml` versio 11, TP-2026.12-28).
2. **Avoimet tulkintakysymykset ovat oma kohta virheiden jälkeen**, yksi rivi ryhmää kohti ja linkki *Ratkaise →*. Ne eivät ole
   virheitä eivätkä estä vientiä. Kohta on vain Teemaprojektissa, koska kysymykset ovat kaavasuunnittelijan.
3. **Tulosten painike kertoo määrän**, ja se rajaa luettelon avoimiin kysymyksiin.

### Osa B: seuraava vaihe (0.23.1)

1. **Painike on välilehden alareunassa vieritettävän osan alla** (K-1 a), joten se näkyy aina.
2. ***Siirry Muokkaa-välilehdelle* on kaikissa paneeleissa**, vaiheisiin 4 ja 5 siirrytään vain Teemaprojektissa (K-4 a).
3. **Mikään ei estä siirtymistä.** *Muokkaa*-välilehden painikkeen vieressä on avoimien kysymysten määrä linkkinä.
4. **Tallentamattomat muokkaukset säilyvät uudessa muunnoksessa**, jos ryhmän lähdeteksti on sama. Jos muunnos muutti ryhmää tai
   ryhmää ei enää ole, avustaja kertoo sen. Sama koskee Tekstimuunnosta.
5. **Siirtyminen vaiheeseen 4 ja luovutus kysyvät niistä**: *Tallenna*, *Hylkää muutokset* tai *Peruuta*.

### Osa C: vähemmän vieritystä (0.23.1)

1. ***Kaavamääräysryhmät* ja *Valittu kaavamääräysryhmä* ovat suljettavia laatikoita** kaikissa paneeleissa. Suljettunakin
   otsikko kertoo määrän ja ryhmän nimen.
2. **Vain käyttäjä sulkee ja avaa ne** (K-3 a). Korkeus palaa avattaessa.
3. **Hakutulosten lista kasvaa tilan mukaan** (170–600 px), joten listaa ja korttia vieritetään vähemmän.

### Osa D: lajin hierarkia haussa (0.24.0)

1. **Yläkoodit ovat nimen alla omalla rivillään** osuman syyn edessä (K-2 a): *Viheralue → Virkistysalue · nimi*.
   Selattavissa ryhmissä polkua ei toisteta, koska rivit ovat jo sisennettyinä.
2. **Valitun lajin kuvauksessa jokainen taso on linkki haaraansa.** Haara korvaa listan sisällön, valinta säilyy, ja
   paluu on listan ylimpänä. Rivi korvaa aiemman *Yleisempi koodi* -rivin.
3. **Koodi, jota ei voi valita, näkyy mutta on merkitty** *(yläkoodi, ei valittavissa)*. Sen haaran voi avata.

### Osa E: tallennus taustalla (0.24.0)

1. **Tiedosto muodostetaan ja kirjoitetaan taustatyönä** projektin kopiosta. Paneelin painikkeet eivät ole käytössä sen aikana.
2. **Luovutuksen eteneminen ja tulos näkyvät painikkeen paikalla.** Jos kirjoitus epäonnistuu, projekti palaa edelliseen
   luovutustilaansa.
3. **Tallennuksen aikana tehty muutos jää tallentamattomaksi**: tallennus tietää, montako muutosta siinä on.
4. **QGISin sulkeminen, toisen projektin avaaminen ja QGIS-projektin tallennus odottavat** kesken olevan kirjoituksen
   (enintään 2 minuuttia; sen jälkeen muutokset ovat tallentamattomia). Ne itse tallentavat yhä heti, koska QGIS ei odota taustatyötä.

## Seuraukset

- Projektin kopiointi tehdään yhä pääsäikeessä. Synteettisellä 410 ryhmän aineistolla se vei noin 0,1 s; käyttäjän hitaan
  luovutuksen syytä ei ole mitattu (T-79).

- Muunnoksen tulos, muotoversio ja kielimallille lähtevä pyyntö eivät muutu.
- Tallentamattomat muokkaukset ovat yhä vain istunnossa: ne eivät tallennu projektiin tai palautustiedostoon.
