# ADR-0037 Kokeiluhuomiot 0.23.0: seuraava vaihe näkyvissä, vähemmän vieritystä, lajin hierarkia ja luovutus taustalla

- Tila: hyväksytty 23.12.2026 (K-1–K-4 suositusten mukaan, tehtävä T-77). Toteutettu: osat A–C 0.23.1.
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

## Seuraukset

- Muunnoksen tulos, muotoversio ja kielimallille lähtevä pyyntö eivät muutu.
- Tallentamattomat muokkaukset ovat yhä vain istunnossa: ne eivät tallennu projektiin tai palautustiedostoon.
