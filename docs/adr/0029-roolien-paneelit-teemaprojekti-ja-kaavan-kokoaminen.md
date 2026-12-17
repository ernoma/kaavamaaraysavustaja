# ADR-0029 Roolien paneelit: teemaprojekti ja kaavan kokoaminen

- Tila: hyväksytty 17.12.2026 (käyttäjän päätökset K-1–K-11, tehtävä T-55); osa R1 toteutettu
  (0.12.1, 17.12.2026), seuraavaksi R2.
- Lähde: [suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md](../suunnitelma_paneelit_teemaprojekti_ja_kokoaminen.md)
  (hyväksytty 17.12.2026); ADR-0017, ADR-0025, ADR-0027, ADR-0028.
- Muuttaa: ADR-0028:n kohdat 6 ja 7 (teemataulukko ja teemaprojektit telakan näkymässä *Kaava
  aineistosta*) ja päätöksen K-18 jälkimmäisen osan (*Kokoa uudelleen* yhdistetyssä kaavassa);
  ADR-0025:n telakan näkymän *Kaava aineistosta*.

## Tausta

Versiossa 0.12.0 kaavasuunnittelija tekee teemaprojektin ja paikkatietoasiantuntija yhdistää
teemaprojektit samassa telakan näkymässä *Kaava aineistosta*. Vaiheessa *1 Tasot* ovat
rinnakkain kaavasuunnittelijan rasti *Teemaprojekti* ja yhdistäjän *Yhdistä teemaprojektit…*.
Kaavan kysymykset ja muokkaus ovat tekstimuunnoksen välilehdellä *2 Ehdotus*. Telakassa on yksi
projekti kerrallaan, joten teemaprojekti ja yhdistetty kaava eivät voi olla auki yhtä aikaa.
Teemaprojektien tila näkyy vain tekstirivinä, kaavasuunnittelija ei näe teemaprojektinsa
valmiutta, eikä kokoaja voi osoittaa havaintoja teemaprojekteittain.

## Päätös

1. **Kolme paneelia (K-1 a).** Uudet QGIS-paneelit *Kaavamääräysavustaja: teemaprojekti*
   (kaavasuunnittelija) ja *Kaavamääräysavustaja: kaavan kokoaminen* (paikkatietoasiantuntija).
   Nykyinen telakka jää tekstimuunnokselle ja kaavakohdepohjille; sen välilehti *Kaava
   aineistosta* poistuu. Nimet kertovat tehtävän, roolit vihjeessä ja ohjeessa (K-11 a).
2. **Oma projekti kummallakin paneelilla.** Paneelilla on oma istunto: projekti, ratkaisut,
   muokkaukset, muutosten seuranta, palautustiedosto ja QGIS-projektin avain. Molemmat voivat
   olla auki samassa QGISissa. Kokoamisen paneeli lukee teemaprojekteja mutta ei kirjoita niihin.
3. **Teemaprojekti-paneeli**: vaiheet *Teemat*, *Määräykset*, *Muunnos* (kysymykset ja muokkaus
   samassa paneelissa, K-3 a), *Tarkistus* (säännöt, geometria, tarkistuksen kaavatiedot K-8 a,
   teemaote ja Syke) ja *Luovutus* (valmiuslista ja *Luovuta kokoajalle*, K-9 a). Valmius on
   neuvoa-antava, eikä se estä luovutusta.
4. **Kaavan kokoaminen -paneeli**: vaiheet *Teemaprojektit* (pysyvä luettelo tiloineen,
   *Lisää kansiosta…*, K-6 a), *Erot* (kortit), *Kaava*, *Tarkistus* ja *Vienti*. Lähdetasoja ei
   lueta: *Kokoa uudelleen* poistuu (K-7 a). Kokoaja korjaa kaavamääräysryhmiä vain
   poikkeuksena (*Korjaa kokoajana*), ja korjaus säilyy päivityksessä ja menee palautteeseen
   (K-4 b).
5. **Palaute teemaprojekteille (K-5 a).** Kokoajan havainnot kootaan teemaprojekteittain
   tiedostoon `<teemaprojekti>.palaute.json` teemaprojektin viereen. Kohteet yksilöidään
   kaavasuunnittelijan lähteen mukaan (teema, taso, fid), ja teemaprojekti-paneeli näyttää
   palautteen.
6. **Yksi tapa tehdä toimitettava kaava (K-2 a).** Yhden tekijän kaava tehdään teemaprojektina
   kaikista teemoista ja kootaan yhtenä projektina (*Kokoa avoimesta teemaprojektista*).
7. **Tiedostot.** Muunnosprojektin muotoversio 12 (`PlanSource.handover`); teemaprojektien polut
   suhteessa yhdistettyyn kaavaan; tallennus väliaikaisen tiedoston kautta. Komentorivi ei muutu.
8. **Logiikka ytimessä** (ADR-0017): roolin päättely, valmius, teemaprojektien tila ja palaute
   ovat moduulissa `core/panels.py` ja testataan CI:ssä. Kysymys- ja muokkausosa erotetaan
   telakasta uudelleenkäytettäväksi (`plugin/review_panel.py`, `plugin/session.py`).

## Seuraukset

- Osat: R1 istunto ja yhteinen kysymys- ja muokkausosa ilman näkyvää muutosta (0.12.1),
  R2 teemaprojekti-paneeli (0.13.0), R3 kaavan kokoaminen -paneeli ja *Kaava aineistosta*
  pois (0.13.1), R4 palaute (0.13.2).
- Kokoamisen paneelin Ryhti-JSON on merkki merkiltä sama kuin `kma kaava yhdista` -komennon;
  vaatimukset ja ydin pysyvät (ADR-0024, ADR-0028).
- Kokeilu T-54 korvautuu kokeilulla T-56 (K-10 a). Käyttöohje kirjoitetaan rooleittain.
- Uusia riippuvuuksia ei tule.

## Toteutus R1 (0.12.1, 17.12.2026)

- **Paneelin istunto, `plugin/session.py`.** `PanelSession` pitää paneelin tilan: projekti,
  edellinen projekti (kielimallin vastausten uudelleenkäyttö), ratkaisut, muokkaukset,
  linjausvalinnat (`set_policy`, `overrides`, `restore_policies`, `choose_policy`), tehtävät
  `QgsTask`issa (`start_task`, `cancel`), ilmoitukset ja tilarivi (`notify`, `status`, edistyminen
  ja *Keskeytä*) sekä tallentamattomien muutosten näytön (`show_unsaved`). Istuntoja voi olla
  useita: moduulissa ei ole tilaa eikä singletonia. Sen, minkä vain paneeli osaa (kysymys- ja
  muokkausosan näyttäminen, *Aja uudelleen ratkaisuin*, kielimalli, kaavan asetukset,
  vientikansio, sulkemisen kysymys), istunto kysyy isännältään (`SessionHost`).
- **Kysymys- ja muokkausosa, `plugin/review_panel.py`.** Telakan välilehden *2 Ehdotus* Qt-koodi
  (yksiköt, ehdotus, kirjaintunnusrivi, ryhmän Ryhti-JSON, Muokkaa-lomake kortteineen ja
  lisätietojen paneeli, tulkintakysymykset) on luokka `ReviewPanel`, joka saa kaiken istunnosta
  eikä viittaa telakkaan. Logiikka on ennallaan ytimessä (`core/workflow.py`, `core/editor.py`,
  `core/plan.py`).
- **Telakka ja kaavan näkymä.** `AvustajaDock` omistaa istunnon ja osan ja näyttää ne kuten
  ennen; sen syöte- ja vientivälilehdet sekä kaavakohdepohjat käyttävät istuntoa telakan
  ominaisuuksien kautta. Kaavan näkymä (`PlanPage`) saa istunnon telakan sijaan. Siirtymä
  välilehdelle *2 Ehdotus* on istunnon metodi `show_review`, jotta osan R2 paneeli voi näyttää
  osan omassa vaiheessaan.
- **Ei näkyvää muutosta.** Ruff, pytest, tietopohjan tarkistus ja kaikki kuusi QGIS-savutestiä
  menivät läpi ennen ja jälkeen muutoksen ilman odotusten muutoksia. Savutesteissä päivitettiin
  vain viittaukset siirrettyihin nimiin (`dock.units` → `dock.review.units` jne.). Savutestien
  viennit verrattiin ennen ja jälkeen: Ryhti-JSONit ovat tavu tavulta samat, ja raporteissa ja
  projekteissa erot ovat vain tallennus- ja vientiajoissa ja niistä lasketuissa
  tarkistussummissa.
