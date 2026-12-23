# ADR-0036 Kokeiluhuomiot 0.22.0: tilaa vaiheille, virhe kerran ryhmää kohti, osa-alueen laji itse ja nopeampi tallennus

- Tila: hyväksytty 23.12.2026 (K-1–K-5 suositusten mukaan, tehtävä T-74). Toteutettu: osat A ja B 0.22.1, osat C ja D 0.23.0.
- Lähde: [suunnitelma_kokeiluhuomiot_0_22_0.md](../suunnitelma_kokeiluhuomiot_0_22_0.md)
- Tarkentaa: ADR-0029 (paneelit), ADR-0032 (kehittämisvyöhyke), ADR-0034 (avoimien määrä välilehden otsikossa
  poistuu) ja ADR-0035 (*Korjaa →*).

## Tausta

Teemaprojektin yläosa vei tilaa vaiheilta, sama virhe toistui jokaisesta kohteesta ja viesteissä oli työkalun
sisäisiä tunnuksia (*u007*). Osa-alueelle, jonka kirjaintunnus on pienaakkosin (esim. *km*), ei voinut valita
kaavamääräyslajia itse, ja *Tallenna ratkaisu* oli hidas.

## Päätös

### Osa A: tilaa vaiheille (0.22.1, vain Teemaprojekti, K-5 a)

1. **Yläosa on suljettava laatikko**, jonka otsikossa ovat tiedosto, ● tallentamaton ja luovutuksen tila. Se on auki,
   kun paneeli avautuu, ja sulkeutuu, kun jokin sen toiminto tai *+ Uusi teema…* on tehty. Peruttu toiminto ei
   sulje sitä. Tilaa ei muisteta istunnosta toiseen.
2. **Pitkä otsikko lyhenee** paneelin leveyteen: ensin poistuu pääte *.kma.json*, sitten nimen keskiosa.
   ● tallentamaton ja luovutuksen tila näkyvät aina.
3. ***Keskeytä* ja edistyminen näkyvät vain työn aikana** paneelin alareunassa (K-1 a). Tyhjä tilarivi ei vie tilaa,
   ja erillinen rivi *tallentamattomia muutoksia* on poistettu.
4. **Välilehden otsikko on aina *Ehdotus*** kaikissa paneeleissa.

### Osa B: ymmärrettävät virheet (0.22.1)

1. **Virhe, jonka syy on ryhmässä, kerrotaan kerran** ryhmän nimellä ja kohteiden määrällä (R-23, R-24). Saman viestin
   saavat kohteet kootaan yhdeksi riviksi. Geometriavirheet jäävät kohteittain. Kohteiden tasot ja numerot ovat
   rivin vihjeessä. Virheiden määrä on rivien määrä.
2. **Syy kerrotaan täsmällisesti:** tyhjä ryhmä, hylätty ryhmä ja merkintä, jota ei tulkittu kaavamääräykseksi, ovat
   eri viestejä.
3. **Sisäisiä tunnuksia ei näytetä käyttäjälle.** Samannimiset ryhmät erotetaan kohteen tyypillä. Tunnukset jäävät
   tiedostoihin, raporttiin ja komentoriville, joissa niitä tarvitaan jäljitykseen.
4. ***Korjaa →* on myös *Tulokset*-välilehdellä.** Se avaa ryhmän, vaikka luettelon suodatin piilottaisi sen, ja tyhjän
   ryhmän kohdalla kaavamääräyslajin kysymyksen.
5. ***Vain sanallinen määräys* poistuu kortilta, kun määräystekstiä ei ole**, koska ryhmä jäisi tyhjäksi ja Ryhti
   hylkäisi kaavan.

### Osa C: osa-alueen laji ja kohdistukset (0.23.0)

1. **Osa-alueen kaavamääräyslajin voi valita itse** (K-3 a). Kun kohde on osa-aluetasolla ja sen tunnus on
   pienaakkosin, kysymys on *Valitse osa-alueen kaavamääräyslaji*. Vaihtoehdot ovat tunnusta vastaava laji
   osa-alueena (suositus), kehittämisvyöhyke ja *Valitsen kaavamääräyslajin itse*.
2. **Kohdistuksia voi antaa useita** (K-4 a), kehittämisvyöhykkeelle ja itse valitulle lajille. Kohdistus on
   valinnainen. Itse valitulle lajille ei ehdoteta kohdistusta.
3. **Aiemmat ratkaisut toimivat.** Osa-alueelle aiemmin tallennettu *Aluevaraus* tarkoittaa nyt vastaavaa lajia
   osa-alueena, koska osa-aluetason kohde ei voi olla aluevaraus.
4. **Tekstimuunnoksessa kysymys *Aluevaraus vai osa-alue* ja sen oletus ovat ennallaan.** Siellä kohteen tyyppi ei
   ole tiedossa, ja kysymys on osa kielimallille lähtevää pyyntöä, johon ei kosketa.

Syken testiympäristö hyväksyi muodot 23.12.2026 (ADR-0024).

### Osa D: nopeampi tallennus (0.23.0)

1. **Ratkaisun tallennus käyttää jo luettuja kohteita** (K-2 a). Tasot luetaan uudelleen, kun kaava muunnetaan tai
   kun teemat, kentät, pääteema tai koordinaattijärjestelmä ovat muuttuneet. Tasolla tehty muutos ei siis näy
   ennen uutta muunnosta.
2. **Tietopohjan tiedosto jäsennetään uudelleen vain, kun se on muuttunut**, ja sääntöjen tulokset lasketaan kerran.
3. **Geometriatarkistusta ei toisteta**, jos vietävät geometriat ja kohteiden tyypit ovat ennallaan. Syken havaintoja
   ei säilytetä.
4. **Tilarivi kertoo keston**, esim. *Ratkaisu tallennettu (0,3 s)*.

Mittaus synteettisellä kolmen teeman aineistolla (38 kaavakohdetta, GeoPackage, kehityskone): 0.22.0 noin 0,5 s,
0.22.1 noin 1,1 s ja 0.23.0 noin 0,3 s. Versio 0.22.1 oli hitaampi, koska tulosten *Korjaa →* -linkit lukivat
tietopohjan tiedostoja uudelleen jokaista riviä kohti. Tietokantatasoilla kestoa ei ole mitattu (T-76).

## Osa-alue ja aluevaraus

Osa-alueen ei tarvitse olla aluevarauksen sisällä: Ryhti hyväksyy sen aluevarauksen osalla, usean aluevarauksen päällä
ja koko kaavan kokoisena. Kohdistus osoittaa käyttötarkoituksen, ei tiettyä aluetta kartalla, eikä Ryhti vertaa sitä
aluevarauksiin (Syken testiympäristö 23.12.2026, taulukko ADR-0024:ssä).

## Seuraukset

- Yläosan muutos koskee vain Teemaprojektia. Muut muutokset näkyvät kaikissa paneeleissa.
- Kokoajan havainnot teemaprojektille ovat samoja koottuja rivejä.
- Muotoversio ei muutu, ja aiemmat ratkaisut säilyvät.
