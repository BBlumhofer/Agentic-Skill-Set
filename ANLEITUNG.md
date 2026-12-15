# Anleitung: So arbeitest du mit dem Setup

Stand 2026-12-15, lean-stack 0.6.0. Warum das Setup so aussieht, steht in [VORSCHLAG.md](VORSCHLAG.md).

## Was installiert ist

Alle eigenen Skills stecken im Plugin lean-stack. In Listen erscheinen sie als `lean-stack:<name>`, von Hand startest du sie mit `/lean-stack:<name>`. Was keinen Präfix hat, kommt von Claude Code selbst oder aus einem anderen Plugin. Ausnahme: Im Repo `agent_transfer` liegen die Pocock-Skills zusätzlich ohne Präfix unter `.claude/skills`.

| Teil | Wo | Wie es startet |
|---|---|---|
| `ponytail`, `ponytail-review` | Plugin lean-stack | automatisch |
| `humanizer` | Plugin lean-stack, läuft als eigener Subagent (`context: fork`) | automatisch; gib ihm den Text oder die Datei mit |
| `ponytail-audit`, `-debt`, `-help` | Plugin lean-stack | nur von Hand: `/lean-stack:ponytail-audit` usw. |
| Pocock-Skills (grilling, to-spec, to-tickets, wayfinder, implement, tdd, handoff …) | Plugin lean-stack, kopiert aus `agent_transfer`; `code-review` heißt dort `spec-review` | teils automatisch, teils von Hand (`/lean-stack:to-spec`, `/lean-stack:handoff` …) |
| `reuse-scan` | Plugin lean-stack | automatisch, oder „gibt es das schon?“ |
| `lean-gate` | Plugin lean-stack | automatisch vor Push/MR, oder „lean gate“ |
| `why` | Plugin lean-stack | automatisch, bei „warum ist das so?“ |
| `scope-cut` und die Skills aus pstack (unten) | Plugin lean-stack | nur von Hand: `/lean-stack:<name>` |
| Agent `lean-scout` (Haiku) | Plugin lean-stack | „lass lean-scout suchen, wo …“ |
| Agent `lean-builder` (Sonnet) | Plugin lean-stack | „setz Schritt X mit lean-builder um“ |
| Git-Guard | Plugin-Hook | immer, bei jedem Git-Befehl des Agenten |
| Zusammenfassungszeile | Plugin-Hook (Stop) | nach jeder Antwort, wenn sich Code geändert hat |
| Subagenten-Standardmodell Sonnet | `~/.claude/settings.json` | immer |

## Ablauf nach Größe

Die Größe schätzt du selbst ein, es gibt keinen Router mehr.

**S: ein Fix, unter etwa 100 Zeilen**
1. Aufgabe beschreiben. ponytail sorgt für die kleinste Änderung.
2. Vor dem Push: „lean gate“. Oder pushen lassen, dann prüft die Push-Schranke.

**M: ein Feature in einer Session**
1. **Wiederverwenden klären:** „Was können wir wiederverwenden?“ oder „Gibt es das schon in den Bibliotheken?“ `reuse-scan` liefert eine Tabelle *Baustein → wiederverwendet: X / neu, weil …*.
2. **Unklares klären:** mit `grilling`. Gefragt werden sollte nur, was Umfang oder Architektur ändert.
3. **Umfang schneiden:** `/lean-stack:scope-cut`. Am Ende stehen eine Liste „Out of scope“ und die Zeile `Budget: N prod lines` in der Spec.
4. **Umsetzen:** selbst in der Session oder Schritt für Schritt mit „setz Schritt 1 mit lean-builder um“. Nach jedem grünen Schritt wird klein committet: Daten, Code mit Tests und Doku jeweils getrennt, unter etwa 200 Zeilen.
5. **Prüfen:** „lean gate“. Das misst den Branch, behebt die Befunde und lässt `ponytail-review` laufen.
6. **Pushen:** am besten selbst im Terminal. Pusht der Agent, prüft der Git-Guard vorher.

**L: mehrere Sessions oder Repos**
1. `wayfinder` oder `to-tickets`.
2. Pro Ticket eine **frische Session**. Den Stand übergibt `handoff`, nicht der Chatverlauf.
3. Jedes Ticket läuft dann wie M, mit eigenem `reuse-scan` und eigenem `scope-cut`.

## Modelle

- Hauptsession (Planung, Grilling, `scope-cut`, Review): dein gewähltes Modell, für Planung am besten Opus.
- Suchen und Inventur: `lean-scout` (Haiku).
- Klar beschriebene Umsetzungsschritte: `lean-builder` (Sonnet).
- Alle anderen Subagenten laufen jetzt automatisch auf Sonnet (`CLAUDE_CODE_SUBAGENT_MODEL`).

## Manuelle Skills aus pstack

Alle starten nur, wenn du sie aufrufst (`/lean-stack:<name>`), und kosten bis dahin keinen Kontext.

| Wann | Skill |
|---|---|
| Kann dieses Protokoll hängen bleiben oder doppelt vergeben? Ablauf zeichnen | `statechart`: TLA+-Spezifikation, TLC-Lauf, Mermaid-Diagramm für Obsidian |
| Ein Protokoll dauerhaft absichern, auch nach Codeänderungen | `model-check`: legt einen Prüf-Skill im Repo an und hält ihn aktuell |
| End-to-end prüfen, ob ein Verhalten im laufenden System stimmt | `create-verification`: erzeugt einmalig einen `verify`-Skill fürs Repo |
| Was bricht meine Änderung außerhalb des Diffs (andere Repos, Node-IDs, idShorts)? | `blast-radius` |
| Kritische Änderung hart prüfen lassen | `interrogate`: drei Prüfer, jeder Befund muss durch einen Lauf belegt sein |
| Wichtige Entwurfsentscheidung, mehrere Varianten vergleichen | `arena`: Kandidaten, Richter, Zusammenführen |
| Viele unabhängige Teilaufgaben parallel | `swarm` |
| MR grün bekommen (Konflikte, Pipeline, Kommentare) | `babysit-mr`: fragt vor jedem Push, merged nie |
| MR reviewbar machen, Beschreibung schreiben | `make-mr-easy-to-review` |
| Merge-Konflikte | `fix-merge-conflicts` |
| Derselbe Review-Kommentar kommt immer wieder | `correct`: macht daraus Checks oder Tests |
| Langer Lauf ohne Aufsicht, danach nachvollziehen | `show-me-your-work`: Entscheidungslog unter `.audit/` |

`interrogate`, `arena` und `swarm` zeigen zuerst Agenten, Modelle und eine grobe Kostenschätzung und warten auf dein Ja. Die GitLab-Skills brauchen das GitLab-Plugin, einmal mit `/mcp` angemeldet. `statechart` braucht `tla2tools.jar` 1.7.4 unter `~\.lean-stack\` (das Skript sagt, woher).

## Was die Hooks tun

- **Force-Push:** wird immer abgelehnt.
- **Push auf `main`/`master` und `git reset --hard`:** Claude Code fragt dich vorher.
- **Push-Schranke:** Hat der Branch harte Befunde, lehnt der Guard den Push des Agenten ab. Hart sind Dopplungsblöcke, ein Commit mit über 1.000 neuen Zeilen und mehr als 20 % über dem Budget. Der Agent soll die Befunde dann mit `lean-gate` beheben oder dir erklären, warum sie bleiben. Deine eigenen Pushes im Terminal prüft der Guard nicht.
- **Nach jeder Antwort mit Codeänderung:** eine Zeile `lean_check: prod +… | … | OK/WARN/FAIL`. Sie blockiert nichts.

## Pflege

| Wann | Was |
|---|---|
| Eine Bibliothek hat sich geändert, neue Jars in `~\.m2` | `python plugins\lean-stack\skills\reuse-scan\scripts\reuse_index.py build` |
| Neue Bibliothek | `… reuse_index.py add <Pfad>` |
| Ab und zu: Spart das Setup etwas? | `python plugins\lean-stack\scripts\session_stats.py --last 10`. Vergleichswert ist die Carrier-Session `b4cdeac1` mit 59 Subagenten auf Opus und 1,9 Mrd. Cache-Reads. |
| Nach einem Update von ponytail oder humanizer | Prüfen, ob `disable-model-invocation: true` (ponytail-audit/-debt/-help) und `context: fork` (humanizer) noch drinstehen |
| Änderungen am Plugin | wirken ab der nächsten Session oder nach `/reload-plugins` (das Plugin wird direkt aus diesem Repo geladen) |

## Wenn etwas hakt

- **Der Agent darf nicht pushen:** Die Push-Schranke hat angeschlagen. „lean gate“ sagen, oder selbst pushen, wenn die Befunde bleiben sollen. Ganz abschalten: `LEAN_STACK_PUSH_GATE=0` in den `env`-Block von `~/.claude/settings.json`. Zählt sie fremde Commits mit, weil der Branch auf einem anderen Branch als `main` aufsetzt: einmal `git branch -u origin/<MR-Ziel>` setzen, dann misst sie ab dort.
- **humanizer findet keinen Text:** Als Subagent sieht er den Chat nicht. Text oder Dateipfad mitgeben, oder `context: fork` in seiner `SKILL.md` wieder entfernen.
- **`reuse-scan` findet nichts:** Mit dem Vokabular der Bibliothek noch einmal fragen, also „bid, offer“ statt „Preis“, „submodel element collection“ statt „Liste“. Prüfen, ob die Bibliothek registriert ist (`reuse_index.py list`).
- **Pocock-Skills, ponytail oder humanizer aktualisieren:** die neue Version nach `plugins/lean-stack/skills/<name>` kopieren. Pococks `code-review` dort als `spec-review` ablegen, denn der Name ist in Claude Code schon vergeben. Danach `/<name>` in den Texten zu `/lean-stack:<name>` machen und die Tests laufen lassen. Nicht mehr nach `~/.claude/skills` kopieren, sonst taucht jeder Skill doppelt auf. Die alten globalen Kopien liegen in `~/.claude/skills-backup-2026-12-15`.
