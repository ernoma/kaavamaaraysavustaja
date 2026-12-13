# Sanastoista poimitut hakusanat (T-28 H1)

| Tiedosto | Lähde | Versio | Käyttöehto |
|---|---|---|---|
| `koodit_rakymp.yaml` | [Rakennetun ympäristön pääsanasto](https://iri.suomi.fi/terminology/rakymp/), sanastot.suomi.fi (Yhteentoimivuusalusta), yhteyshenkilö ympäristöministeriössä | JSON-LD-vienti 12.12.2026, sanasto muokattu 15.12.2025 | Yhteentoimivuusalustan sisältöjä saa selata ja ladata omaan käyttöön ilman käyttöoikeuksien hakemista (T-29, 12.12.2026) |

Käyttäjä vei sanaston selaimella JSON-LD-muodossa 12.12.2026. Koko vientiä (5,9 Mt) ei
tallenneta säilöön, koska käyttöehto puhuu lataamisesta omaan käyttöön eikä
uudelleenjulkaisusta. Säilöön tulee vain se, mitä haku tarvitsee: kaavamääräyslajin ja
käsitteen kytkentä, käsitteen URI, suositeltu termi ja suomenkieliset synonyymit (`altLabel`,
`notRecommendedSynonym`, `hiddenLabel`). Määritelmiä, huomautuksia ja muunkielisiä termejä ei
tallenneta.

Ehdotus tehtiin komennolla

```
python tools/link_terms.py rakymp "<polku>/Rakennetun ympäristön pääsanasto.jsonld" --vientipaiva 2026-12-12
```

Käyttäjä tarkistaa ehdotuksen kerran (T-38) ja merkitsee `tarkistettu`-päivän. Vasta sitten
`tools/build_knowledge.py` ottaa termit tiedostoon `knowledge/rules/hakusanat.yaml`. Kun sanasto
päivittyy, vienti tehdään uudelleen ja ehdotus ajetaan valitsimella `--korvaa`; tarkistus
tehdään taas.

Käyttäjä tarkisti ehdotuksen muutoksitta 13.12.2026 (T-38).

## YSO

| Tiedosto | Lähde | Versio | Lisenssi |
|---|---|---|---|
| `../yso/koodit_yso.yaml` | [YSO – Yleinen suomalainen ontologia](http://www.yso.fi/onto/yso/), Finto (Kansalliskirjasto), Skosmos-rajapinta `api.finto.fi` | haettu 13.12.2026 | [CC BY 4.0](http://creativecommons.org/licenses/by/4.0/) (tarkistettu Finton sivulta 13.12.2026, T-39) |

Ehdotus tehtiin komennolla `python tools/link_terms.py yso` (96 koodia, 273 käsitettä).
CC BY 4.0 sallii julkaisun säilössä, kun lähde mainitaan; jokaisella käsitteellä on URI.
Kuten pääsanastossa, käyttäjä tarkistaa ehdotuksen kerran ja merkitsee `tarkistettu`-päivän;
vasta sitten termit tulevat hakuun. Käyttäjä tarkisti ehdotuksen 13.12.2026 (T-39) ja tyhjensi
kahden koodin käsitteet (`kasitteet: []`). Korjatulla työkalulla (alakäsitteet omassa kentässään `alakasitteet`) ehdotus tehtiin uudelleen valitsimella `--korvaa` ja tarkistettiin samana päivänä (T-41).
