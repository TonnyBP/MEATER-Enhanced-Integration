# MEATER Enhanced Integration

Seneste udgivelse: [v0.1.1](https://github.com/TonnyBP/MEATER-Enhanced-Integration/releases/latest).

Uafhængig Home Assistant-integration inspireret af den eksisterende MEATER-integration og MEATER Desktop Widget. Den benytter den officielle [MEATER Cloud REST API](https://github.com/apption-labs/meater-cloud-public-rest-api). Den overskriver ikke Home Assistants indbyggede MEATER-integration.

## Funktioner
- Automatisk opdagelse af prober, også når de bliver aktive efter installationen.
- Alle dokumenterede probe- og tilberedningsfelter (temperaturer, cook-ID, status, navn, forløbet og resterende tid, beregnet sluttid).
- Cloud-tidsstempel, forbindelsesstatus, antal returnerede og aktuelle prober, HTTP-status, sidste API-forsøg, svar og succes, antal API-kald siden opstart.
- Opdateringsknap. Automatisk polling hvert 30. sekund; manuelle opdateringer begrænses også til 30 sekunder mellem forespørgsler. Ved HTTP 429 ventes mindst 60 sekunder.
- Ingen målinger vises som aktuelle, når proben ikke returneres, målinger er over 120 sekunder gamle, tidsstempel mangler, eller API-kald mislykkes.
- Bluetooth-modeller behøver en aktiv MEATER-app i nærheden, logget ind på Cloud. Wi-Fi-modeller skal være forbundet til Cloud.

Cloud er ikke en direkte Bluetooth-forbindelse. Der kan være forsinkelse, før Cloud fjerner en probe; et HTTP 200-svar viser alene, at API-kaldet lykkedes. Aktuelle Cloud-data betyder ikke en garanti for fysisk online-status. Integrationens opdateringsknap henter data fra Cloud, men vækker ikke proben. Behold MEATER-appens alarmer.

## Installation via HACS (afventer praktisk installationstest)

1. Åbn Indstillinger → Marketplace (HACS).
2. Vælg de tre prikker → Brugerdefinerede repositorier.
3. Indsæt `https://github.com/TonnyBP/MEATER-Enhanced-Integration` og vælg kategorien Integration.
4. Tilføj repositoryet og installér v0.1.1.
5. Deaktivér den eksisterende MEATER-integration for at undgå dobbelt polling (slet den ikke).
6. Genstart Home Assistant og tilføj MEATER Enhanced under Indstillinger → Enheder og tjenester, som i trin 7–9 nedenfor.

Hvis HACS-installationen ikke lykkes, benyt den manuelle vejledning. Projektet er uofficielt og ikke godkendt til HACS' standardkatalog.

## Manuel installation
1. Download [ZIP med v0.1.1](https://github.com/TonnyBP/MEATER-Enhanced-Integration/archive/refs/tags/v0.1.1.zip). GitHub-login er ikke nødvendigt.
2. Udpak ZIP lokalt.
3. I Home Assistant File editor/Terminal, åbn mappen med configuration.yaml (typisk /config).
4. Opret custom_components hvis mappen mangler, og upload hele mappen custom_components/meater_enhanced inkl. translations. Slutstien skal være /config/custom_components/meater_enhanced/manifest.json.
5. Deaktivér den eksisterende MEATER-integration midlertidigt for at undgå dobbelt polling (slet den ikke).
6. Genstart Home Assistant via Indstillinger → System.
7. Indstillinger → Enheder & tjenester → Tilføj integration → MEATER Enhanced.
8. Log ind med din MEATER Cloud-konto. Adgangskoden gemmes ikke af integrationen; HA gemmer token og e-mail i sin normale konfigurationslagring. Del ikke .storage eller backups med andre.
9. Åbn integrationens enheder. MEATER Cloud har API-diagnostik og opdateringsknap. En probe oprettes når den returneres af API'et.
10. Ved fejl: deaktivér Enhanced og genaktivér den oprindelige integration.

[MEATER Dashboard Card](https://github.com/TonnyBP/MEATER-Dashboard-Card) understøtter Enhanced fra v0.1.6. Vælg den nye probe i kortets editor, hvis den gamle er valgt.

## Testplan
1. Ingen probe: HTTP 200, 0 returnerede prober. Tidligere kendte prober står som offline og målinger er utilgængelige.
2. Aktivér proben: sensorer oprettes automatisk, temperaturer og Cloud-tid opdateres.
3. Start tilberedning: måltemperatur, status, tid osv. afspejler appen.
4. Læg proben i laderen: værdier forsvinder, når Cloud ikke længere returnerer proben eller tidsstemplet bliver for gammelt.
5. Tryk Opdatér Cloud-data: sidste API-svar ændres ved næste tilladte anmodning. Knappen omgår ikke rate limits.
6. Ved netværksfejl: API-status fejl, prøvens status ukendt, ikke offline.
7. Genstart HA: tidligere registrerede prober bevares, også hvis Cloud returnerer 0. Tidsstempel for sidste måling bevares kun inden for den aktuelle driftssession.

## Udvikling
Python-tests: `python -m unittest discover -s tests -v` (kræver aiohttp).
Integrationens automatiske opdagelse, temperaturvisning, tilberedningsdata, entitetsnavne og overgang fra online til forældet/offline er testet med én fysisk probe i Home Assistant. Flere samtidige prober og manuel opdatering er ikke særskilt verificeret i en live-test.
