# Arho-lisäosasta kopioidut aineistot

| Tiedosto | Lähde | Versio | Lisenssi |
|---|---|---|---|
| `validointisaantojen_paluuarvot.csv` | [GispoCoding/arho-qgis-plugin](https://github.com/GispoCoding/arho-qgis-plugin), `arho_feature_template/resources/configs/validointisaantojen_paluuarvot.csv` | commit `507633d005b4193ccd3a53a1a0f20dc70f41b2b9` (19.8.2025), haettu 22.11.2026 | GPL-2.0 |
| `additional_information.yaml` | sama säilö, `arho_feature_template/resources/configs/additional_information.yaml` | commit `fe456a8bac3e80df5b556ced9b667ba691ce7f72` (19.11.2026), haettu 29.11.2026 | GPL-2.0 |
| `kaavamaaraykset.yaml` | sama säilö, `arho_feature_template/resources/configs/kaavamaaraykset.yaml` | commit `fe456a8bac3e80df5b556ced9b667ba691ce7f72` (19.11.2026), haettu 29.11.2026 | GPL-2.0 |

Ryhdin validointisäännöt (249 kpl) selkokielisine paluuviesteineen. Tiedosto on kopioitu
tavu tavulta komennolla:

```
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/resources/configs/validointisaantojen_paluuarvot.csv?ref=507633d005b4193ccd3a53a1a0f20dc70f41b2b9" > validointisaantojen_paluuarvot.csv
```

Tietopohjan rakentaja kopioi sen tiedostoksi `knowledge/ryhti/validation_messages.csv`.

## Arvotyypit ja yksiköt (vaihe A, versio 0.3.6)

Arhon asetustiedostot kertovat, millainen arvo lisätiedolla (`additional_information.yaml`:
`code`, `data_type`, `code_list`, `unit`) ja kaavamääräyksellä (`kaavamaaraykset.yaml`:
`regulation_code`, `value_type`, `unit`, `category_only`) on Arhon lomakkeissa. Tiedostot on
kopioitu tavu tavulta Bash-komennoilla (PowerShellin `>` muuttaisi koodausta ja rivinvaihtoja):

```
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/resources/configs/additional_information.yaml?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72" > additional_information.yaml
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/resources/configs/kaavamaaraykset.yaml?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72" > kaavamaaraykset.yaml
```

Tarkistus: tiedoston git-tiiviste (`git hash-object`) on sama kuin GitHubin ilmoittama (`gh api
"repos/GispoCoding/arho-qgis-plugin/contents/<polku>?ref=<commit>" --jq .sha`).

| Tiedosto | Tavuja | git-tiiviste (blob) | sha256 |
|---|---:|---|---|
| `additional_information.yaml` | 1030 | `25524312833f7a7ac985546915272ce3003db999` | `b605ca5e0522eba18eebe3507acfd7e284f1f21f00ab41fd30796ea388d90349` |
| `kaavamaaraykset.yaml` | 6023 | `d614b86b10a1c7d1d9d96ada5da940c99984a025` | `2008a30722e9439f9a46aa48c80f764ae5c1ede5149f2f86bc22af724bc55974` |

Tietopohjan rakentaja tekee niistä ja avustajan täydennyksistä (`knowledge/rules/rules_v1.yaml`,
`lisatietojen_arvot`) tiedoston `knowledge/rules/arvotyypit.yaml`, jota avustaja käyttää
(ADR-0021). Havainnot:

- Lisätiedoista: osuudet `PositiveNumeric` yksiköin `k-m2`, `%` ja `m3` (myös laji
  *…RakennustilavuudestaK-m3*, koodiston kuvauksen mukaan kuutiometri), kerrokset `NumericRange`,
  kohdistus ja poisluettava käyttötarkoitus `Code` (kaavamääräyslaji), rakennusluvan peruste
  `Code` (oikeusvaik_YK), autopaikkojen sijoittuminen sallittu `PositiveNumeric` ilman yksikköä.
  Väliaikaiselle määräykselle ei ole riviä eikä arvokenttää.
- Kaavamääräyksistä: `category_only: true` merkitsee otsikkotason koodin. Yksiköt `k-m2`, `m3`,
  `k-m2/m2`, `m2/m2`, `m2/k-m2`, `prosentti`, `m`, `°` ja `dB`; sanalliset (myös määräaikaiset)
  `LocalizedText`.
- Arhon `AttributeValue.__post_init__` muuttaa tyhjät ja nolla-arvot tyhjiksi (`if not value`), joten
  arvovälin alku 0 katoaa Arhoon ladattaessa.

Samalla haettiin Syken julkisen validointirajapinnan kuvaus
`../ryhti-openapi/ryhti-plan-public-validate-api.json`
([sykefi/Ryhti-rajapintakuvaukset](https://github.com/sykefi/Ryhti-rajapintakuvaukset),
`OpenApi/Alueidenkäyttö/Avoin/`, commit `52b4a708cbadc2c0dff5c30cde09214fc54f1928`, CC BY 4.0).

## Kaavakohdepohjat (osa 5A, versio 0.8.0, ADR-0026)

Kaavakohdepohjakirjaston muoto (`library_type: plan_object`) tarkistettiin Arhon lähdekoodista
commitissa `c7371a61b141848494f695c4b16ac83558a126de` (8.12.2026, monorepo: lisäosa kansiossa
`plugin/`), luettu 13.12.2026 (GPL-2.0). Tiedostoja ei kopioitu säilöön; ne luettiin komennolla

```
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/plugin/arho_feature_template/<polku>?ref=c7371a61b141848494f695c4b16ac83558a126de"
```

polkuina `core/template_manager.py`, `core/models.py`,
`resources/libraries/plan_objects/__init__.py`, `project/layers/plan_layers.py`,
`project/layers/code_layers.py`, `gui/dialogs/manage_libraries.py`,
`gui/dialogs/template_selection_form.py` ja `gui/docks/new_plan_object_dock.py` sekä
`plugin/tests/test_library_format.py`. Havainnot: [suunnitelma_kaavakohdepohjat.md](../../docs/suunnitelma_kaavakohdepohjat.md)
luvut 2 ja 3.

Samalla haettiin koodisto RY_MaanalaisuudenLaji tiedostoon
`../koodistot/codelist_RY_MaanalaisuudenLaji.json` koodistopalvelun rajapinnasta 13.12.2026
(`https://koodistot.suomi.fi/codelist-api/api/v1/coderegistries/rytj/codeschemes/RY_MaanalaisuudenLaji?embedCodes=true&expand=code&pretty`,
sama kysely kuin muissa koodistotiedostoissa; tavut tallennettu sellaisinaan). Koodit:
`01` Maanalainen, `02` Maanpäällinen.

## Kirjastomuodon lähde (vaihe 1)

Arho-viejä (`kaavamaaraysavustaja/exporters/arho_yaml.py`) noudattaa kirjastomuotoa
`format_version: 2`, joka tarkistettiin Arhon lähdekoodista commitissa
`fe456a8bac3e80df5b556ced9b667ba691ce7f72` (19.11.2026), haettu 22.11.2026 (GPL-2.0). Tiedostoja ei
kopioitu säilöön; ne luettiin komennoilla:

```
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/core/template_manager.py?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72"
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/core/models.py?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72"
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/arho_feature_template/resources/libraries/regulation_groups/katja_yleiskaava.yaml?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72"
gh api -H "Accept: application/vnd.github.raw" "repos/GispoCoding/arho-qgis-plugin/contents/tests/test_library_format.py?ref=fe456a8bac3e80df5b556ced9b667ba691ce7f72"
```

Havainnot:

- `TemplateManager`: `LIBRARY_FORMAT_VERSION = 2`; ilman `format_version`-kenttää luettu
  tiedosto on muotoa 1. Uudempi muoto hylätään. `library_type` on `regulation_group`.
  Kirjoitettaessa tyhjät arvot (None, "", []) jätetään pois.
- `RegulationGroup.from_template_dict`: `heading` (kielistetty), `letter_code`,
  `color_code`, `group_number`, `plan_regulations`, `plan_propositions` (`Proposition(**…)`),
  `category` (oletus "Muut"). Arhon oma kirjasto käyttää lisäksi kenttää `geometry`
  (`[Alue, Piste]`).
- `Regulation.from_template_dict`: `regulation_code` (koodiarvo; tuntematon koodi →
  `TemplateSyntaxError`), arvokentät (`value_data_type`, `text_value`, `numeric_value`,
  `unit`, `code_list`, `code_value` …), `additional_information` (`type` + arvokentät),
  `regulation_number`, `subject_identifiers`, `verbal_regulation_types` (koodiarvot).
- `AttributeValue.from_template_dict` (luettu uudelleen 29.11.2026 samasta commitista): kentät
  `value_data_type`, `numeric_value`, `numeric_range_min`, `numeric_range_max`, `unit`,
  `text_value`, `text_syntax`, `code_list`, `code_value`, `code_title` ja
  `height_reference_point`. Aikavälikenttiä ei ole, vaikka `AttributeValueDataType` tuntee tyypit
  `TimePeriod` ja `TimePeriodDateOnly`. `AdditionalInformation.from_template_dict` lukee `type`-
  kentän ja samat arvokentät samasta sanakirjasta.
- `AttributeValueDataType`: `LocalizedText`, `Text`, `Numeric`, `PositiveNumeric`, `Decimal`,
  `PositiveDecimal`, `Code`, … (sama kirjoitusasu kuin Ryhdin enumeraatiossa).
- `katja_yleiskaava.yaml`: koodiarvoinen lisätieto on muotoa `type: kayttotarkoituskohdistus`
  + `code_value: tuulivoimalaAlue` (kaavamääräyslaji koodiarvona). Muiden koodistojen arvo
  on URI (`code_value: http://uri.suomi.fi/codelist/rytj/oikeusvaik_YK/code/12`).
