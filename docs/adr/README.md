# Arkkitehtuuripäätökset (ADR)

Lyhyet päätöskirjaukset: tausta, päätös, seuraukset. Tila: *ehdotettu*, *hyväksytty*,
*toteutettu*, *avoin* (päätös odottaa tietoa) tai *korvattu*.

| # | Päätös | Tila |
|---|---|---|
| [0001](0001-erillinen-lisaosa-ja-qgis-riippumaton-ydin.md) | Erillinen QGIS-lisäosa ja QGIS:stä riippumaton ydin | hyväksytty |
| [0002](0002-riippuvuuksien-toimitus-qgisiin.md) | Riippuvuuksien toimitus QGISiin | hyväksytty (C: oma `kma_deps`-kansio) |
| [0003](0003-tietopakettien-muoto.md) | Tietopakettien muoto ja rakentaminen | hyväksytty |
| [0004](0004-api-avaimet-qgsauthmanagerissa.md) | API-avaimet QgsAuthManagerissa | hyväksytty, testattu QGIS 3.44.7:ssä |
| [0005](0005-kielimalliadapteri-ja-rakenteinen-tuloste.md) | Kielimalliadapteri ja rakenteinen tuloste | hyväksytty, live-ajo tehty |
| [0006](0006-liitteen-4-korjaukset-erillisessa-tiedostossa.md) | Liitteen 4 korjaukset erillisessä tiedostossa | hyväksytty (liite 4 on ehdotusten lähde, ei vaatimus: ADR-0024) |
| [0007](0007-voimassa-olevat-maaraykset-uusien-kaavojen-pohjaksi.md) | Voimassa olevat määräykset uusien kaavojen pohjaksi, ei VOOKA-toimitusta Ryhtiin | hyväksytty |
| [0008](0008-linjaukset-kayttajan-valintoina-lukittavissa.md) | Linjaukset käyttäjän valintoina, jotka voidaan lukita | hyväksytty |
| [0009](0009-syotteen-muoto-ja-normalisointi.md) | Syötteen muoto: tekstitiedosto, ohjerivit ja normalisoinnin erolista | hyväksytty |
| [0010](0010-linjauskirjasto-ja-valinnat.md) | Linjauskirjaston muoto ja muunnoksen valinnat | hyväksytty |
| [0011](0011-viejat-ja-validointi-vaiheessa-1.md) | Viejät ja validointi vaiheessa 1 | hyväksytty |
| [0012](0012-itsenainen-qgis-tyokalu-ensin.md) | Itsenäinen QGIS-työkalu ensin, Arho ja kaavoittajat myöhemmin | hyväksytty (päävastuullinen käyttäjä korvattu: ensisijainen loppukäyttäjä on kaavasuunnittelija, ADR-0027) |
| [0013](0013-hybridiputki-kehotteet-ja-kustannus.md) | Hybridiputki, kehotteet datana, kustannusarvio ja Mistral-adapteri | hyväksytty |
| [0014](0014-tulkintakysymysten-ratkaisut-ja-paatosloki.md) | Tulkintakysymysten ratkaisut ja päätösloki muunnosprojektissa | hyväksytty (ratkaisijan oletus `kaavasuunnittelija`: ADR-0027) |
| [0015](0015-otsikkolinjaus-l15-ja-l04-r12.md) | Otsikkolinjaus L-15 sekä L-04:n ja R-12:n suhde | hyväksytty (otsikkopoikkeus poistettu, L-15 koskee kaikkia ryhmiä; R-12:n peruste on koodin kuvaus: ADR-0024) |
| [0016](0016-kokeiltava-kayttoliittyma-ja-uudet-maaraykset-ensin.md) | Kokeiltava käyttöliittymä ja uusien määräysten muunnos ensin | hyväksytty |
| [0017](0017-telakka-laadintatila-ja-kehote-v3.md) | Kokeiltava telakka, laadintatilan käsittely ja kehote v3 | hyväksytty |
| [0018](0018-palautekierros-1-selkokieli-ja-linjauksen-vaihto.md) | Palautekierros 1: selkokieli, linjauksen vaihto kortista ja vienti ilman korvaamista | hyväksytty |
| [0019](0019-lisatietojen-valinta-ja-rakennemuokkaukset.md) | Lisätietojen valinta käsin: rakennemuokkausten luettelo muunnosprojektissa | hyväksytty (telakan muutosluettelo korvattu: ADR-0022) |
| [0020](0020-arvolliset-lisatiedot-ja-kaavamaaraysten-lisays.md) | Luku-, arvoväli- ja aikaväliarvot sekä kaavamääräyksen lisäys käsin | hyväksytty (Arho-kirjaston arvovälit korjattu: ADR-0021; telakan muutosluettelo korvattu: ADR-0022) |
| [0021](0021-arvotyypit-arhosta-yksikot-ja-valiaikainen-maarays.md) | Arvotyypit ja yksiköt Arhon asetuksista, aikaväli ja väliaikainen määräys | hyväksytty (T-18 kohdat 3–4 vahvistettu 30.11.2026) |
| [0022](0022-kayttajan-versio-ja-muokkaus-telakassa.md) | Käyttäjän versio ja kaavamääräysryhmän muokkaus telakassa Arhon lomakkeen tapaan | hyväksytty (korvaa ADR-0019:n ja ADR-0020:n muutosluettelon telakassa) |
| [0023](0023-muokkauksesta-hyvaksytyiksi-muunnoksiksi-ja-sanastoon.md) | Muokkauksesta takaisin muunnokseen: hyväksytyt muunnokset, sanastoehdotukset ja mittari | hyväksytty |
| [0024](0024-vaatimusten-lahteet-ryhti-koodisto-ja-kaavatietomalli.md) | Vaatimusten lähteet ja etusija: Ryhti, kansalliset koodistot ja kaavatietomalli; Katja-asetus ei ole vaatimus | toteutettu 30.11.2026 (versio 0.5.0): säännöt, ristiriitaluettelo RK-01–RK-05, kehote v5 |
| [0025](0025-kaavasuunnitelman-ryhti-json-paikkatietoaineistosta.md) | Kaavasuunnitelman Ryhti-JSON paikkatietoaineistosta: kohdetyypit, koordinaattijärjestelmän valinta (oletus 3067), Arho-huomiot omana luokkanaan | hyväksytty 6.12.2026, toteutus osasta 4A |
| [0026](0026-kaavakohdepohjat-arhon-muodossa.md) | Kaavakohdepohjat Arhon muodossa: teko, tallennus ja lataus ilman tiedon katoamista; maanalaisuuden oletus `02` | hyväksytty 13.12.2026; osa 5A (ydin ja CLI) toteutettu versiossa 0.8.0, osa 5B (telakan välilehti *Kaavakohdepohjat*) versiossa 0.8.6, korjaukset versiossa 0.8.7, osa 5C (Syke-koe T-35: sääntö R-31; ryhmän korvaus kaikissa pohjissa) versiossa 0.8.8 |
| [0027](0027-ensisijainen-loppukayttaja-kaavasuunnittelija.md) | Ensisijainen loppukäyttäjä on kaavasuunnittelija; paikkatietoasiantuntija kokeilijana ja tukena, vaiheistus ennallaan | hyväksytty ja toteutettu 15.12.2026 (versio 0.10.2): kehote v6 ja sen tallenteet, tallennettava rooli `kaavasuunnittelija` |
| [0028](0028-teemoittainen-lahtoaineisto-ja-teemaprojektit.md) | Teemoittainen lähtöaineisto: teemojen kopiot yhdeksi kaavaksi, kansalliset kaavoitusteemat, kaavasuunnittelijoiden teemaprojektit ja niiden yhdistäminen | hyväksytty 15.12.2026, toteutus osasta T1 (telakan näkymä ja *Kokoa uudelleen* yhdistetyssä kaavassa muutettu: ADR-0029) |
| [0029](0029-roolien-paneelit-teemaprojekti-ja-kaavan-kokoaminen.md) | Roolien paneelit: teemaprojekti (kaavasuunnittelija) ja kaavan kokoaminen (paikkatietoasiantuntija), palaute teemaprojekteille | hyväksytty 17.12.2026, toteutettu osat R1–R4 (19.12.2026); kohtia 3–5 ja 7 muutettu: ADR-0030 |
| [0030](0030-korjaukset-kokeilun-t56-perusteella.md) | Korjaukset kokeilun T-56 perusteella: kaavasuunnittelijan kieli, *Tarkista* pois, kirjaintunnus yhteen paikkaan, palaute ja havainnot erilleen, päivämäärä tiedostonimiin, kokoajan vienti, Uusi/Avaa/Tallenna | hyväksytty 20.12.2026 |
| [0031](0031-tekstimuunnos-ja-yhteiset-linjaukset.md) | Kokeiluhuomiot 0.15.2: telakan nimi Tekstimuunnos, Määräyksen lähde ja Määräystyyppi, yhteinen Linjaukset-ikkuna, linjausten näkyvyys, tekstin jako ryhmittäin | hyväksytty ja toteutettu 21.12.2026 (0.15.5–0.16.1) |
| [0032](0032-kokeiluhuomiot-0-16-1.md) | Kokeiluhuomiot 0.16.1: aluevarauksen pääkäyttötarkoitus, lähdeaineiston HTML, nimi ja kuvaus, luovutus, kokoajan asiat, kansallinen kaava kartalla Arhon tyyleillä | hyväksytty 22.12.2026, toteutettu (osat A–F, 0.16.2–0.19.0) |
| [0033](0033-kaavamaarayslajin-haku.md) | Kaavamääräyslajin haku: kirjaintunnukset, kohteen geometria koodistosta, kuvausalue | hyväksytty 22.12.2026, toteutettu (0.19.1 ja 0.20.0) |
| [0034](0034-kokeiluhuomiot-0-20-2.md) | Kokeiluhuomiot 0.20.2: kohteen tyyppi kysytään, Asetukset-ikkuna, Tekstimuunnoksen välilehdet | hyväksytty 23.12.2026, toteutettu (0.20.3 ja 0.21.0) |
| [0035](0035-kokeiluhuomiot-0-21-0.md) | Kokeiluhuomiot 0.21.0: virheet korjataan Ehdotus-välilehdellä, pelkkä sanallinen määräys ja tunnukset aineistosta | hyväksytty 23.12.2026, toteutettu (0.21.1 ja 0.22.0) |
| [0036](0036-kokeiluhuomiot-0-22-0.md) | Kokeiluhuomiot 0.22.0: tilaa vaiheille, virhe kerran ryhmää kohti, osa-alueen laji itse ja nopeampi tallennus | hyväksytty 23.12.2026, toteutettu (0.22.1, 0.23.0) |
| [0037](0037-kokeiluhuomiot-0-23-0.md) | Kokeiluhuomiot 0.23.0: seuraava vaihe näkyvissä, vähemmän vieritystä, lajin hierarkia ja luovutus taustalla | hyväksytty 23.12.2026, osat A–C toteutettu (0.23.1) |
