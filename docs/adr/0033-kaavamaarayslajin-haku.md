# ADR-0033 Kaavamääräyslajin haku: tunnukset, kohteen geometria ja kuvausalue

- Tila: hyväksytty 22.12.2026 (käyttäjän päätökset K-1–K-5, tehtävä T-66). Toteutettu: osa S1 0.19.1,
  osat S2 ja S3 0.20.0.
- Lähde: [suunnitelma_kaavamaarayslajin_haku.md](../suunnitelma_kaavamaarayslajin_haku.md)
- Tarkentaa: T-28 H1 (haku). Alakoodien näyttö (palaute 13.12.2026) muuttuu avattavaksi riviksi.

## Tausta

Haku löysi oikean koodin tavallisesti ensimmäisenä, mutta 36 koodia ei löytynyt omalla lyhytnimellään, yhden
kirjaimen haku tuotti kymmeniä sattumanvaraisia rivejä, kohteen geometria ei näkynyt ja koodin kuvaus jäi
piiloon. Mittaukset ovat suunnitelman luvussa 2.

## Päätös

### Osa S1: osumat

1. **Koodiston lyhytnimi on kirjaintunnus.** Haku löytää sen koodistosta ja lisäksi liitteen 4 tunnukset. Sama
   kirjainkoko on ensin, kun tunnus on kahdella koodilla.
2. **1–2 merkkiä on tunnus.** Silloin haetaan vain tunnuksia: ensin sama, sitten sillä alkavat.
3. **Sanan keskeltä** haetaan vasta neljästä merkistä, ja osuma on aina viimeisenä.
4. **Usea käyttötarkoitus** (*asuminen ja virkistys*) haetaan osina, kun mikään koodi ei vastaa koko hakua kuin
   kuvauksessa.
5. **YSOn erisnimet** eivät ole hakusanoja. Rakentaja jättää ne pois; lähdetiedostoa ei muokata.
6. **Uudet hakusanat** otetaan käyttöön vasta, kun käyttäjä on tarkistanut luettelon (K-4, T-67).
   Käyttäjä hyväksyi kaikki 42 sanaa 22.12.2026; käytössä versiosta 0.20.1.

### Osa S2: kohteen geometria (K-1)

1. Geometria luetaan koodiston kuvauksen vakiolauseesta tietopohjaan kaavatasoittain.
2. Kohteen geometrialle sopivat koodit ovat ensin, muut suljettuna osana listan lopussa. **Mitään ei piiloteta
   eikä kielletä**: kuvaus sanoo *lähtökohtaisesti*, eikä geometria ole Ryhdin sääntö muuten kuin
   pääkäyttötarkoituksella ja osa-alueella (R-08).
3. Osa on valmiiksi auki, jos sopivia osumia ei ole tai jokin sen koodeista on täsmälleen haettu (nimi,
   tunnus tai synonyymi). Otsikon ehdotukset näytetään aina kaikki, sopivat ensin.

### Osa S3: näkymä (K-2, K-3, K-5)

1. Osat S2 ja S3 tehtiin samaan versioon, koska molemmat muuttavat samat rivit.
2. Rivillä on nimi, tunnus ja osuman syy. Koko kuvaus ja muut tiedot ovat kuvausalueella listan alla.
3. Osuman tarkemmat koodit ovat yhdellä avattavalla rivillä.
4. Ilman hakua näkyvät ehdotukset otsikosta ja koodiston ryhmät suljettuina, molemmissa paikoissa samalla
   tavalla.

## Seuraukset

- Haku ei vaikuta muunnokseen: valinnan tulos on sama kuin ennen samalla koodilla.
- Koodiston päivitys voi muuttaa kuvauksen lauseita. Testi luettelee koodit, joiden kuvauksesta geometriaa ei
  löydy, joten muutos huomataan.
