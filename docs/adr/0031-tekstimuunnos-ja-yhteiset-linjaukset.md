# ADR-0031 Kokeiluhuomiot 0.15.2: Tekstimuunnos, yhteiset linjaukset ja tekstin jako ryhmittäin

- Tila: hyväksytty ja toteutettu 21.12.2026 (käyttäjän päätökset P-a–P-d ja K-1–K-4, tehtävä T-60):
  osat U1 (0.15.5), U2 (0.16.0) ja U3 (0.16.1); kokeilu T-61.
- Lähde: [suunnitelma_kokeiluhuomiot_0_15_2.md](../suunnitelma_kokeiluhuomiot_0_15_2.md);
  käyttäjän huomiot kokeilusta (versio 0.15.2).
- Muuttaa: ADR-0008:n ja ADR-0010:n linjausten valintapaikkaa käyttöliittymässä (ei linjauksia
  itseään eikä komentorivin tai asetustiedostojen valintoja) ja ADR-0029:n telakan nimeä.

## Tausta

Kokeilussa telakan Syöte-välilehden *Tila*-valinnan vaikutus jäi epäselväksi, *Ryhmän tyyppi*
-valinnan arvot olivat kömpelöitä, linjausvalinnat näyttivät koskevan koko lisäosaa, vaikka ne
koskivat vain telakan muunnosta, ja kaavasuunnittelijalle näytettiin linjauksia, joissa ei ole
todellista valintaa (L-02, L-07). Tekstin pilkkomisen (L-03) valinta koski koko muunnosta,
vaikka tarve on ryhmäkohtainen. Telakan nimi oli sama kuin lisäosan.

## Päätös

1. **Telakan nimi on Tekstimuunnos** (P-a): otsikko *Kaavamääräysavustaja: tekstimuunnos* kuten
   muissa paneeleissa, valikon toiminto *Tekstimuunnos*. Lisäosan nimi pysyy.
2. **Tila on *Määräyksen lähde*** (K-1 a): *Voimassa oleva kaava* / *Uusi kaava*, ja valinnan
   alla *Vaikutus*-rivi, joka kertoo konkreettiset erot. Sisäiset arvot `vooka` ja `laadinta`
   pysyvät.
3. **Ryhmän tyyppi on *Määräystyyppi***: *Kaavamääräys* / *Yleismääräys*.
4. **Yhteinen Linjaukset-ikkuna** (P-d): lisäosan valikossa *Linjaukset…*. Ikkuna antaa
   linjausten oletukset kaikille paneeleille; ne tallennetaan QGISin asetuksiin. Projektiin
   tallennetut valinnat menevät oletuksen edelle. Kun oletusta muutetaan ja paneeleissa on
   avoimia muunnoksia, ikkuna kysyy, käytetäänkö muutosta myös niissä (ne ajetaan uudelleen)
   (K-3 b).
5. **Linjauksen näkyvyys on dataa** (`linjaukset.yaml`, kenttä `nakyvyys`, K-2): aina näkyvissä
   L-03, L-06 ja L-15; *Lisää*-kohdan takana L-01, L-04 ja L-05; piilossa L-02 ja L-07, joissa on
   vain yksi käytettävissä oleva vaihtoehto.
6. **L-02 pois telakasta** (P-b): tilalle ohjaus paneeliin *Teemaprojekti*, jossa kaavakohteet
   tehdään paikkatietoaineistosta.
7. **Tekstin jako ryhmittäin** (P-c, K-4 a): kortti *Tekstin jako* tulee jokaiselle ryhmälle,
   jonka sanallisessa tekstissä on vähintään kaksi kappaletta. Vastaus on ryhmän ratkaisu
   (ADR-0014); L-03 on muiden ryhmien oletus. Teksti säilyy merkki merkiltä kummassakin jaossa.
   Yhden kappaleen tekstille, jossa on useita aiheita, kortti kertoo linjauksen kuten ennen.

## Seuraukset

- Telakan linjausosio korvautuu yhteenvetorivillä ja painikkeella *Linjaukset…*.
- Komentorivin `--linjaus`, asetustiedostojen `linjaukset` ja lukitut linjaukset toimivat
  ennallaan. Kielimallin kehotteisiin ei kosketa.
- Muunnosprojektin muoto ei muutu: ryhmän jako tallentuu ratkaisuna.
