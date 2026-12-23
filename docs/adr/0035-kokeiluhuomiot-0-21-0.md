# ADR-0035 Kokeiluhuomiot 0.21.0: virheet korjataan Ehdotus-välilehdellä, pelkkä sanallinen määräys ja tunnukset aineistosta

- Tila: hyväksytty 23.12.2026 (K-1–K-5 suositusten mukaan, K-1 käyttäjän tarkentamana, tehtävä T-71). Toteutettu:
  osa A 0.21.1, osat B–D 0.22.0.
- Lähde: [suunnitelma_kokeiluhuomiot_0_21_0.md](../suunnitelma_kokeiluhuomiot_0_21_0.md)
- Tarkentaa: ADR-0024 (Ryhti ratkaisee), ADR-0030 (kirjaintunnukset), ADR-0034 (kysymykset Ehdotus-välilehdellä).

## Tausta

Teemaprojektin kokeilussa virheet olivat pitkän tekstin lopussa, puuttuvan sanallisen määräyksen lajin pystyi
korjaamaan vain Muokkaa-välilehdellä, eikä työkalu kertonut, hyväksyykö Ryhti pelkän sanallisen määräyksen.
Aineistossa olevat kirjaintunnukset piti antaa uudelleen käsin.

## Päätös

### Osa A: näkymät ja muokkaus

1. **Ryhmän näkymän järjestys:** Rakenne, Sääntötarkistus (virheet ensin), ristiriidat, Perustelut, Lähdeteksti,
   Tekninen näkymä.
2. **Käyttäjän oma valinta ryhmäluettelosta avaa Ehdotus-välilehden.** Työkalun tekemä valinta ei vaihda
   välilehteä. Tallentamattomat muutokset säilyvät, ja *Muokkaa \** kertoo niistä.
3. **Listasta valittu sanallisen määräyksen laji lisätään heti**, joten tallennus ei voi jättää valintaa pois.
   Hiiren rulla ja nuolinäppäimet eivät valitse.
4. **Otsikot** *Kaavamääräysryhmät* (K-4 b) ja *Valittu kaavamääräysryhmä* (K-5 a). *Kaavamääräykset* tarkoittaa
   Muokkaa-välilehdellä yhden ryhmän määräyksiä.

### Osat B–D (0.22.0)

1. **Puuttuva laji on kysymyskortti** (K-3 a). Kielimallille lähtevä pyyntö ei muutu.
2. ***Vain sanallinen määräys* on suositus** viivalla, pisteellä ja osa-alueella (K-2 a), ja kortti kertoo Ryhdin
   kannan. Ryhti vaatii alueelta pääkäyttötarkoituksen tai osa-alueen, ja se tarkistaa vaatimuksen
   kaavakohteesta, ei jokaisesta ryhmästä erikseen (Syken testiympäristö, 23.12.2026).
3. **Kirjaintunnus luetaan aineiston kentästä arvo kerrallaan** (K-1 a, tarkennettu). Kentän nimi on
   `karttamerkinta_teksti` tai `lahtoaineisto_teksti`, eikä kenttää välttämättä ole. Arvo on useimmiten null, ja se
   voi olla tyhjä tai muuta tekstiä (esim. *VOIMALINJAN YHTEYSTARVE*). Vain tunnuksen muotoinen arvo on tunnus.

### Osan D toteutus

- **Tunnus** on koodiston tai liitteen 4 kirjaintunnus, tai muodoltaan sellainen: osat ovat tunnettuja tunnuksia,
  enintään kaksikirjaimisia tai kolme isoa kirjainta (esim. *A/V*, *VR-1*, *c-1*). Sana (*Länsi*) ei ole tunnus.
- **Kenttä valitaan nimestä** (`kaava.kenttien_nimet.kirjaintunnus`) uusille tasoille. *Kirjaintunnus*-niminen kenttä
  on etusijalla, ja sen arvot käytetään sellaisinaan. Suunnitelmasta poiketen kenttä valitaan, vaikka siinä ei olisi
  yhtään tunnusta: silloin se ei vaikuta mihinkään, eikä tason arvoja tarvitse lukea ennen kohteiden kokoamista.
- **Arvo puuttuu osalta kohteista:** kohde saa saman määräyksen (tyyppi, otsikko ja teksti) toisen kohteen tunnuksen,
  jotta määräys ei jakaudu kahdeksi ryhmäksi. Jos tunnuksia on useita, avustaja ei arvaa niiden välillä.
- **Vastaukset ja käyttäjän versiot seuraavat ryhmää**, kun se saa tunnuksen aineistosta tai menettää sen. Ne
  tunnistetaan otsikosta ja tunnuksesta, joten kentän käyttöönotto olisi muuten hukannut ne.
- Paneeli kertoo aineiston huomioissa, monelleko kohteelle tunnus luettiin ja montako arvoa ohitettiin.

## Seuraukset

- Muutokset näkyvät kaikissa kolmessa paneelissa, koska kysymys- ja muokkausosa on yhteinen.
- Muotoversio ei muutu. Aiemmin tallennetut teemaprojektit ja asetustiedostot muuntuvat kuten ennen: niihin kentän
  valitsee käyttäjä.
- Ryhmän avain Ryhti-JSONissa muuttuu, kun ryhmä saa tunnuksen aineistosta, koska tunnus on osa avainta.
- Koko ketju on tarkistettu Syken testiympäristössä 23.12.2026 kopiolla testikaavasta, jossa oli kenttä
  `karttamerkinta_teksti` ja kortilla valittu sanallisen määräyksen laji: HTTP 200, ei havaintoja.
