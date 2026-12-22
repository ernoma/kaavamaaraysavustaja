# Arhon karttatyylit

Kaavakohteiden QGIS-tyylit Arho-lisäosasta, muuttamattomina kopioina.

- Lähde: https://github.com/GispoCoding/arho-qgis-plugin, kansio
  `plugin/arho_feature_template/resources/styles`
- Versio: commit `072fb473371c58e17ee9514c22f11d418d209662`, haettu 22.12.2026
- Tekijä: Gispo Oy ja Arhon kehittäjät
- Lisenssi: GNU General Public License, versio 2 (`LICENSE` tässä kansiossa)

Avustaja käyttää tyylejä karttatasoilla *Kansallinen kaava* (ADR-0032, osa F). Arhoa tai sen
tietokantaa ei tarvita. Tyylien kentät (`primary_use`, `sub_area`, `type_regulations`,
`regulation_values`, `short_names`) laskee `core/national_map.py`. Avustaja vaihtaa tasolle
ladatun tyylin viimeisen säännön (kohde ilman tyyliä) harmaaksi; tiedostoja ei muuteta.

Päivitys: kopioi tiedostot uudesta versiosta ja kirjaa commit ja päivä tähän.
