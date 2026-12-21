# Suunnitelma: kokeiluhuomiot versiosta 0.15.2 (telakka ja linjaukset)

- Tila: **hyväksytty 21.12.2026.** Käyttäjä päätti pääkohdat (luku 3, P-a–P-d) ja hyväksyi
  suositukset K-1–K-4 (luku 5, tehtävä T-60). Päätös on kirjattu ADR:ksi
  [ADR-0031](adr/0031-tekstimuunnos-ja-yhteiset-linjaukset.md). Osat U1 (0.15.5), U2 (0.16.0) ja
  U3 (0.16.1) toteutettu 21.12.2026; kokeilu T-61.
- Lähde: käyttäjän huomiot kokeilusta (versio 0.15.2, 21.12.2026): telakan Syöte-välilehti
  (*Yksi määräys*), linjaukset ja telakan nimi.
- Liittyy: ADR-0008 ja ADR-0010 (linjaukset), ADR-0014 (ratkaisut), ADR-0027
  (kaavasuunnittelija ensisijainen käyttäjä), ADR-0029 (roolien paneelit). Päätösten jälkeen
  kirjataan ADR-0031.
- Rajaus: käyttöliittymä ja sen logiikka. Kielimallin kehotteisiin (`prompts/v6/`) ja
  tallenteisiin ei kosketa. Ryhti-JSON muuttuu vain, jos käyttäjä valitsee ryhmälle toisen
  jaon kuin ennen (osa U3).

## 1 Huomiot ja nykytila

| # | Huomio | Nykytila koodissa |
|---|---|---|
| H-1 | *Tila*-valinta: mitä se käytännössä tekee? Vihje ei kerro. | `plugin/dock.py` rivi *Tila*: *Uusi määräys (laadinta)* / *Voimassa oleva määräys (VOOKA)*. Vihje kertoo vain tekstin käsittelystä. Todelliset erot (`core/convert.py`): laadintatilassa (1) yksi numeroarvo ehdotetaan suureeksi (teksti säilyy), (2) kysymys K13 tarjoaa suositusmuotoisten kappaleiden siirtoa kaavasuosituksiksi, (3) vanhentuneen lakiviittauksen kysymys K12 jää käyttäjälle (VOOKA-tilassa se ratkeaa automaattisesti: teksti ennallaan) ja (4) kielimalli saa ehdottaa muotoiluja erillisinä. Teemaprojekti käyttää aina VOOKA-tilaa (`core/plan.py`). |
| H-2 | *Ryhmän tyyppi* → otsikoksi *Määräystyyppi*, arvot *Kaavamääräys* ja *Yleismääräys* | Arvot *Kaavakohteen määräys (merkintä)* ja *Yleismääräys (koko kaava-alue)* |
| H-3 | Vaikuttavatko linjausvalinnat muissa paneeleissa? Jos vaikuttavat, paikka olisi yhteiset asetukset. | Eivät vaikuta. Jokaisella paneelilla on oma istuntonsa (`PanelSession`, ADR-0029 R1) suositelluin oletuksin. Telakassa valinnat tehdään Syöte-välilehdellä; Teemaprojektissa ja kokoamisessa vain kysymyskortista (*vaihda linjaus*) tai tuoduista asetuksista. Valinnat tallentuvat muunnosprojektiin. |
| H-4 | Pitääkö kaikki linjaukset näyttää kaavasuunnittelijalle? | Telakka näyttää kaikki kahdeksan (L-01–L-07, L-15). L-02 ja L-07 ovat vain yhden toteutetun vaihtoehdon varassa (*Muita vaihtoehtoja ei ole vielä…*). |
| H-5 | L-01 Muunnoksen yksikkö: suositus on hyvä | Oletus `kooste`; vaikuttaa vain, kun tekstissä on useita lähdekaavoja |
| H-6 | L-02 Rakenteistamisen laajuus: pitäisi olla myös kaavakohteet | Vaihtoehto `koko_kaava` ei ole toteutettu telakassa (`core/policy.py` `IMPLEMENTED`). Kaavakohteet tehdään paikkatietoaineistosta paneelissa *Teemaprojekti*. |
| H-7 | L-03 Sanallisen tekstin pilkkominen: kätevä tapa valita kaavasuunnittelijalle | Valinta koskee koko muunnosta. Kortti K10 (vain kun tekstissä on useita aiheita) vaihtaa linjauksen ja ajaa kaiken uudelleen (`review_panel.switch_policy`). |
| H-8 | Telakan nimi *Kaavamääräysavustaja* voisi olla parempi | Sama kuin lisäosan nimi: telakan otsikko (`dock.TITLE`), valikon toiminto ja ilmoitusten otsikot (56 esiintymää `plugin/`-kansiossa ja käyttöohjeessa, osa tarkoittaa lisäosaa) |

## 2 Periaatteet

1. **Kaavasuunnittelijan kieli.** Valinnan nimi ja vihje kertovat, mitä tulokselle tapahtuu,
   ei sisäistä termiä (VOOKA, linjauksen tunnus).
2. **Valinta siellä, missä asia tulee vastaan.** Ryhmää koskeva valinta tehdään ryhmän
   kortissa, koko kaavaa koskeva oletus yhteisessä ikkunassa.
3. **Ei valintaa ilman vaihtoehtoa.** Linjausta, jolla on vain yksi käytettävissä oleva
   vaihtoehto, ei näytetä valintana.
4. **Muuttuva tieto on dataa** (CLAUDE.md sääntö 3). Linjauksen näkyvyys kirjataan
   `linjaukset.yaml`iin, ei koodiin.

## 3 Käyttäjän päätökset 21.12.2026

- **P-a** Telakan nimi on **Tekstimuunnos** (sama termi kuin ADR-0029:ssä ja sanastossa).
  Lisäosan nimi pysyy Kaavamääräysavustajana.
- **P-b** L-02 poistetaan telakasta. Tilalle tulee maininta, että kaavakohteet tehdään
  paneelissa *Teemaprojekti*, ja painike, joka avaa sen.
- **P-c** L-03 valitaan ryhmäkohtaisesti kortissa K10. Koko muunnoksen linjaus on muiden
  ryhmien oletus.
- **P-d** Linjaukset siirtyvät yhteiseen **Linjaukset…**-ikkunaan lisäosan valikossa (kuten
  *API-avaimet…*). Ikkuna antaa oletukset kaikille paneeleille. Kaavasuunnittelijalle
  näkyvät vain olennaiset linjaukset, muut ovat *Lisää*-kohdan takana.

## 4 Muutokset osittain

### U1 Tekstit ja nimi (0.15.5)

1. **Tila** (H-1). Rivin nimeksi ja arvoiksi K-1:n mukaan, esim. *Määräyksen lähde*:
   *Voimassa oleva kaava* / *Uusi kaava*. Valinnan alle *Vaikutus:*-rivi kuten linjauksissa,
   jossa on konkreettiset erot luvun 1 kohdasta H-1 (suure-ehdotus, kaavasuosituksiksi siirto,
   lakiviittaukset, kielimallin muotoiluehdotukset). Teksti tulee `workflow`-moduulista
   (testattava CI:ssä). Sisäinen arvo (`vooka`/`laadinta`) ja tallennusmuoto pysyvät.
2. **Määräystyyppi** (H-2). Rivin nimi *Määräystyyppi*; arvot *Kaavamääräys* ja
   *Yleismääräys*. Vihje: kaavamääräykset kootaan kaavamääräysryhmäksi, joka liitetään
   kaavakohteisiin; yleismääräys koskee koko kaava-aluetta. Samat sanat tarkistetaan Ehdotus-
   ja Muokkaa-välilehdillä sekä raportissa, jos niissä näkyy *kaavakohteen määräys (merkintä)*.
3. **Nimi Tekstimuunnos** (P-a). Telakan otsikko, valikon ja työkalurivin toiminto,
   ikkunoiden otsikot, jotka tarkoittavat telakkaa (ei lisäosaa), käyttöohje ja CLAUDE.md:n
   sanaston maininta telakasta. *Resetoi lomake* → tarkistetaan, että viittaa Tekstimuunnokseen.
   Telakan `objectName` pysyy, jotta QGIS palauttaa sen paikan.

### U2 Yhteinen Linjaukset-ikkuna (0.16.0)

1. **Näkyvyys dataan** (P-d, H-4). `linjaukset.yaml`iin kenttä `nakyvyys`: `perus`
   (näkyy aina), `lisa` (*Lisää*-kohdan takana) tai `piilo` (ei näytetä; oletus käytössä).
   Jako K-2:n mukaan. Tiedoston versio 5; rakentaja ja `workflow.policy_options` välittävät
   kentän. L-02:n ja L-07:n selitteisiin maininta, miksi ne eivät ole valittavissa.
2. **Ikkuna** `plugin/dialogs.py`: *Linjaukset…* lisäosan valikkoon. Rivi linjausta kohden
   kuten nykyisessä telakan osiossa (nimi, selite, valinta, vaikutus, 🔒). Valinnat
   tallennetaan `QgsSettings`iin (vain linjauksen tunnus ja arvo; ei uutta tiedostoa,
   sääntö 12). *Palauta suositukset* -painike.
3. **Oletukset istunnoille.** `PanelSession.use_knowledge` lukee oletukset asetuksista;
   ikkunan muutos välitetään avoimille paneeleille (lisäosa tuntee ne). Avoimen tai avatun
   projektin omat valinnat menevät oletuksen edelle (`restore_policies`, ennallaan); käytös
   ikkunan muutoksen jälkeen K-3:n mukaan.
4. **Telakan Syöte-välilehti.** Linjausosio korvataan yhdellä rivillä: *Linjaukset:
   suositukset* tai *Linjaukset: 2 muutettu* ja painike *Linjaukset…*. L-02:n tilalle
   (P-b) rivi *Kaavakohteet paikkatietoaineistosta: paneeli Teemaprojekti* ja painike
   *Avaa Teemaprojekti*.
5. **Ennallaan:** komentorivin `--linjaus` ja asetustiedostojen `linjaukset`, lukitut
   linjaukset, raportin *Linjausvalinnat* ja kysymyskorttien *vaihda linjaus* muille kuin
   L-03:lle.

### U3 Tekstin jako ryhmäkohtaisesti (0.16.1)

1. **K10 ryhmän kysymykseksi** (P-c, H-7). Linjauskysymyksestä tulee tavallinen kysymys:
   vaihtoehdot *Koko teksti yhtenä määräyksenä* ja *Kappaleittain*, suositus L-03:n arvo.
   Kortti tulee K-4:n mukaan. Vastaus on ratkaisu (`Decision`, laajuus *merkintä*; *kaikille*
   = laajuus *projekti*, jo olemassa ADR-0014). Ei uutta tiedostoa eikä muotoversion nostoa.
2. **Muunnos** (`core/convert.py`, kohta `ctx.policy("L-03")`): ryhmän ratkaisu ensin,
   muuten linjaus. Toimii samoin Teemaprojektissa (`core/plan.py` käyttää samaa muunnosta).
   VOOKA-tilassa teksti säilyy merkki merkiltä kummassakin jaossa (kappaleiden kohdat
   lähteessä).
3. **Kielimalli:** K10 on `mallin_ratkaistavissa: false`, eikä kehotetta muuteta. Jos
   hybridin tallennetut vastaukset (`tests/recorded_llm/`) eivät enää täsmää, työ pysähtyy
   ja käyttäjältä kysytään ennen äänitystä.

### Testit ja dokumentaatio (jokaisessa osassa)

- Yksikkötestit CI:hin: `workflow`-tekstit (Tila, Määräystyyppi), linjausten näkyvyys ja
  oletusten järjestys (projekti > ikkuna > suositus), K10-ratkaisu ja jako.
- QGIS-savutestit `qgis_smoke.py` ja `qgis_panels_smoke.py` (telakan nimi, Linjaukset-ikkuna,
  oletus Teemaprojektissa).
- Käyttöohje, CLAUDE.md:n sanasto (Tekstimuunnos, linjauksen ryhmäkohtaisuus), ADR-0031,
  kokeilutehtävä `kayttajan_tehtavat.md`:hen.

## 5 Avoimet kysymykset (tehtävä T-60)

| # | Kysymys | Vaihtoehdot | Suositus |
|---|---|---|---|
| K-1 | *Tila*-rivin nimi ja arvot | a) *Määräyksen lähde*: *Voimassa oleva kaava* / *Uusi kaava*; b) *Tila* ennallaan, vain vihje ja *Vaikutus*-rivi; c) *Käyttötarkoitus*: *Voimassa olevan kaavan siirto* / *Uuden kaavan laadinta* | **a**: kertoo, mistä teksti tulee, ja vaikutusrivi kertoo seuraukset |
| K-2 | Mitkä linjaukset näkyvät kaavasuunnittelijalle | Perus / Lisää / piilo linjauksittain | **Perus:** L-03 (oletus ryhmien kortteihin), L-06 Kirjaintunnukset, L-15 Ryhmän otsikko. **Lisää:** L-01 Muunnoksen yksikkö, L-04 Sanallisen määräyksen tyyppi, L-05 Tiettyjä alueita koskevat yleismääräykset. **Piilo:** L-02 ja L-07 (vain yksi käytettävissä oleva vaihtoehto) |
| K-3 | Mitä avoimelle muunnokselle tapahtuu, kun oletusta muutetaan ikkunassa | a) koskee vain uusia muunnoksia, avoin projekti pitää valintansa; b) ikkuna kysyy, käytetäänkö muutosta myös avoimissa paneeleissa (ajetaan uudelleen); c) koskee heti kaikkia | **b**: valinta on näkyvä, eikä avointa työtä muuteta kysymättä |
| K-4 | Milloin kortti K10 tulee | a) aina, kun sanallisessa tekstissä on vähintään kaksi kappaletta; b) kuten nyt, vain kun tekstissä on useita aiheita | **a**: jako on mahdollinen vain kappaleiden välillä, ja kaavasuunnittelija voi haluta jaon myös yhden aiheen tekstille |
