# Paradigma-Heizung

Lokale Home-Assistant-Integration für **Paradigma SystaSmartC** Heizungsregler über das lokale TCP-ETP-Protokoll (Port `7260`, keine Cloud erforderlich).

## Funktionen

- **Lokales Polling** mit kurzlebigen TCP-Verbindungen (belegt nicht dauerhaft das Regler-Limit von max. 3 gleichzeitigen Verbindungen).
- **Logische Geräte-Gruppierung:** Regler/Allgemein, Heizkreis 1 & 2, Heizkreise (Allgemein), Warmwasser & Zirkulation, Pufferspeicher, Wärmepumpe / Wärmeerzeuger, Frischwasserstation / Speicher und Smarthome / SmartGrid / Netzwerk.
- **Sensoren (`sensor`):** Alle kuratierten Mess- und Statuswerte sowie optional alle aktiven Regler-Parameter inkl. Min-/Max-/Step-Attributen.
- **Endbenutzer-Einstellungen** (ohne Fachhandwerker-/Systemparameter, automatisch nur für auf der Anlage aktive Parameter angelegt):
  - **Auswahl (`select`):** Betriebsart, Programme Zone 1/2, Niveau Dauerbetrieb/Abwesend/Warmwasser, Solarvorrang
  - **Zahlenwerte (`number`):** Warmwasser-Solltemperaturen (Normal/Komfort), Max. Vorlauftemperaturen, Raumeinfluss, E-Heizstab-Grenze, Frischwasserstation-Sollwert, PV-Überschuss
  - **Schalter (`switch`):** Programm aller Zonen gleich, WW wie Heizung, Warmwasservorrang, Zirkulation, Überschusswärme abführen, Smarthome-Regelung
  - **Aktionen (`button`):** Warmwasser einmalig erwärmen (Zone 1/2)

## Installation

### Manuell
1. Den Ordner `custom_components/paradigma_systasmartc` in das `config/custom_components/`-Verzeichnis von Home Assistant kopieren.
2. Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **Paradigma-Heizung** suchen.

### HACS (Benutzerdefiniertes Repository)
1. In HACS unter **Integrationen → Benutzerdefinierte Repositories** dieses Repository als Typ **Integration** hinzufügen.
2. **Paradigma-Heizung** installieren und Home Assistant neu starten.

## Konfiguration

- **IP-Adresse des Reglers**
- **Regler-Passwort (`macPass`)**
- **TCP-Port** (Standard: `7260`)
- **Abfrageintervall** (Standard: `30` Sekunden, Bereich `10–3600` s)
- **Alle aktiven Regler-Parameter als Sensoren anlegen** (Standard: aktiviert)

## Hinweis

Dies ist eine inoffizielle Community-Integration und steht in keiner Verbindung zu Paradigma / Ritter Energie- und Umwelttechnik GmbH & Co. KG. Die Nutzung erfolgt auf eigene Verantwortung.

