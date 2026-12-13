# Vorschlag: eigenes Skill-Set für schlanken, wiederverwendenden Code

Stand 2026-12-13. Grundlage:
- Work Vault: [[Agentic Skills Best Practices]], [[Repo-Landkarte]], `KI/Sessions/*`, [[Development Workflow]];
- Claude-Code-Transkripte auf diesem Rechner, vor allem die drei agent_transfer-Sessions zum Carrier Management;
- installierte Skills: ponytail-Familie, humanizer und Matt Pococks Skills in `agent_transfer/.claude/skills`;
- Recherche zu pstack, gstack, superpowers und dem Star-Ranking (Quellen am Ende).

## 1. Was in deinen Sessions schiefläuft

Am deutlichsten zeigt es die Carrier-Management-Arbeit (wayfinder → 28 Tickets → implement → Review):

| Befund | Beleg |
|---|---|
| **Wiederverwendung kam zu spät.** Das Review lehnte ab, weil aus den spronx-`javalibraries` fast nichts genutzt wurde. Die Bibliotheken liegen in einer anderen GitLab-Gruppe, also außerhalb des Repos, das ponytail durchsucht. | Session d552f089, Memory `carrier-mgmt-delivery-rules` |
| **Den Umfang hat die Planung aufgebläht, nicht die Umsetzung.** Das Grilling lief über rund 60 Fragen und ergab Tickets 03–27, darunter externer Modus, Island-übergreifende Moves, CMS-Parity-Replay und Restart-Recovery. ponytail kam erst danach. | Session b4cdeac1 |
| **Ergebnis:** 16.600 Zeilen Produktionscode gegen 12.400 im CMS-Kern. Nach drei ponytail-Runden waren es 13.300, dazu 2.100 Zeilen Wrapper in der Bibliothek. Allein im CarrierHolon standen 368 Kommentarzeilen, dazu kamen ca. 15 Config-Optionen, die nie gesetzt wurden. | Session d552f089 |
| **Commits passten nicht zum Repo.** Erst zwei große, dann im Nachhinein zerlegt; Commit-Namen folgten nicht der Konvention. Das Zerlegen im Nachhinein war teuer. | Session d552f089 |
| **Tokens:** Eine Session hatte 1,45 Mio. Output-Tokens, 373 Mio. Cache-Reads, 59 Subagenten, mehrere Kompaktierungen und rund 100 Nutzernachrichten, die meisten davon Antworten auf nummerierte Fragen. | Transkript-Auswertung |
| **Regeln stehen in Memory statt in Hooks.** "Nie force-push, nie main" hast du in der Session gesagt. Durchgesetzt wird das nur, solange der Agent die Memory liest. | Memory agent-transfer |

Deine eigene Notiz [[Development Workflow]] fragt in Schritt 1 schon: *"Welche Verhalten gibt es im Bestandssystem, die ich bereits verwenden kann?"* Diese Frage fehlt in der Skill-Kette als Pflichtschritt mit einem Werkzeug dahinter.

## 2. Diagnose: Die Skills sind gut, die Lücken liegen dazwischen

- **ponytail** fragt an der richtigen Stelle ("Already in this codebase?"), sieht aber nur das aktuelle Repo. Ein Index der Hausbibliotheken über Repos hinweg fehlt ihm.
- **Pocock** (grilling, wayfinder, to-tickets, implement) klärt Entscheidungen sehr gründlich. Weder Umfangsbudget noch Nicht-Umfang sind dort feste Ausgabe, deshalb wird mit jeder Frage mehr gebaut. `implement` committet am Ende "to the current branch" und kennt keine Commit-Konvention.
- **Gemessen wird nichts.** Zeilen, Dopplungen und Kommentaranteil hast du erst nach dem Review per Rückfrage erfahren ("wie viel Zeilen…?"). Ein Skript liefert das in Sekunden, und zwar vor dem Review.
- **Kontext:** Lange Sessions über viele Tickets sind der größte Tokenposten. humanizer allein hat 5.400 Wörter (ca. 7k Tokens) und bleibt nach dem Laden für den Rest der Session im Kontext.

**Folgerung:** Kein weiteres großes Framework. Pocock und ponytail bleiben unverändert (upstream, aktualisierbar). Darüber kommt eine **dünne Hausschicht**: wenige eigene Skills, die die Lücken schließen, deterministische Skripte, die messen, und Hooks, die durchsetzen.

## 3. Was die etablierten Stacks beitragen

| Stack (Sterne, Okt. 2026) | Übernehmen | Weglassen |
|---|---|---|
| **superpowers** (~305k) | `verification-before-completion` als Beweis-Gate. Ein frischer Subagent pro Task hält den Hauptkontext klein. | Strenges TDD bei jeder Änderung: zu teuer für SARL/TIA/Hardware-Code. |
| **Matt Pocock** (~304k) | grilling, wayfinder, to-tickets, codebase-design (deep modules). Schon im Einsatz. | – |
| **ECC** (~289k) | – | Zu breit, viel passiver Kontext. |
| **Karpathy-Skills** (~224k) | "surgical changes" steckt schon in ponytail. | – |
| **ponytail** (~177k) | Bleibt Standardmodus, `ponytail-review` als Teil des Gates. | – |
| **gstack** (~138k) | Kleiner Standardkern plus Opt-in-Pakete (laut gstack 75 % weniger passive Tokens). Guard-Hook gegen destruktive Befehle. Skills löschen, die in Evals nichts bringen. Optional ein Zweitmodell-Review (Codex ist bei dir installiert). | Viele Rollen-Reviews (CEO, Design, Eng); laut gstack ohne gemessenen Gewinn. |
| **pstack** (Lauren Tan, Port von michael-denyer) | **Ein Router** als Einstieg, der nach Aufgabengröße das passende Vorgehen wählt. **Modell und Effort pro Rolle** festlegen. | 57–69 Skills sind zu viele für dich. |

### 3.1 pstack im Detail: was sich lohnt

Gelesen: Router, Setup und 15 der 66 Skills im Port `michael-denyer/pstack-claude`; das Original liegt unter `cursor/plugins/pstack`.

| pstack-Teil | Wofür bei dir | Form |
|---|---|---|
| **Modell-Sheet pro Rolle** (`setup-pstack`: Datei `pstack-models.md`, per `@`-Include in CLAUDE.md, Zeilen wie `swarm workers: opus @high`) | In der Carrier-Management-Session liefen **alle 71 Subagenten** als `general-purpose` auf Opus, kein einziger mit eigenem Modell. Suchen und Inventuren brauchen das nicht. | Eigene Datei `lean-models.md`: Suche/Inventar → Haiku oder Sonnet, Feature-Umsetzung → Sonnet, Planung, scope-cut, Review → Opus |
| **Routing per SessionStart-Hook** (rund 160 Wörter Kontext, Body von `poteto-mode` lädt erst bei Bedarf) | Der Router `lean` löst sonst nur über seine Description aus | Ein Hook mit ca. 150 Wörtern, abschaltbar |
| **thermo-nuclear-code-quality-review**: dünne Wrapper melden, kanonische Helfer erzwingen, "code judo" (Umbauten, die Komplexität löschen), Datei wächst über 1.000 Zeilen | Genau die Befunde aus deinem Review (Adapter um Bibliotheks-Wrapper, CarrierHolon 2.300 Zeilen) | Als Prüfpunkte in `lean-gate`, mechanische Teile in `lean_check` |
| **Prinzipien** `subtract-before-you-add`, `migrate-callers-then-delete-legacy-apis` (keine Kompatibilitätsschichten) | ergänzen ponytail an zwei Stellen, die ihm fehlen | 3 Zeilen in der Hausschicht |
| **no-comments** | 368 Kommentarzeilen im CarrierHolon | Kommentaranteil als Messwert in `lean_check`, kein eigener Opus-Reviewer |
| **why** (beantwortet "warum ist das so" aus Commits und MR-Diskussionen) | Hauskonventionen verstehen, bevor man abweicht | optional, ca. 180 Wörter |
| **show-me-your-work** (TSV-Entscheidungslog bei langen Läufen) | Deine Rückfragen "was hast du jetzt wo angepasst?" | optional für wayfinder-Tickets ohne Aufsicht |

**Nicht übernehmen:** `arena`, `interrogate` und `swarm` vervielfachen Opus-Läufe (mehrere Läufer plus Richter), das ist das Gegenteil von Token sparen. Die 24 Prinzipien-Skills und den `poteto-mode`-Body (ca. 2.800 Wörter) brauchst du nicht, ponytail deckt den Kern ab. `babysit` kollidiert mit der Craft-Policy (Merge = Verantwortung).

**Prüfen statt raten:** `unslop` hat 330 Wörter, humanizer 5.400. Wenn eine kurze Variante für deutsche Doku gleich gut ist, spart das bei jedem Doku-Schritt ca. 6k Tokens. Das testet Stufe 1 in Abschnitt 6.

### 3.2 Was du reduzieren kannst

Gemessen an den installierten Skills (`~/.claude/skills` und `agent_transfer/.claude/skills`):

- **Passive Descriptions sind nicht das Problem:** Alle Skills, die das Modell selbst aufrufen darf, kosten zusammen ca. 3.900 Zeichen (rund 1k Tokens) pro Session. Hier lässt sich kaum etwas sparen.
- **Teuer sind geladene Bodies und die Form der Sessions:** humanizer mit 5.400 Wörtern, lange Sessions und Opus-Subagenten. Hier liegt der Hebel (Abschnitt 5).
- **Pocock entschlacken, der Klarheit wegen:** 27 Skills sind installiert, aufgerufen wurden in den Sessions vier (grilling, domain-modeling, wayfinder, pr). Behalten würde ich grilling, wayfinder, to-tickets, handoff, implement, code-review, codebase-design, diagnosing-bugs, domain-modeling, pr und tdd. Streichen könntest du ask-matt, wizard, teach, retro, triage, to-questionnaire, prototype, research, wait-what, grill-me und grill-with-docs (Dopplungen zu grilling) sowie improve-codebase-architecture. writing-for-agents gehört nur in dieses Repo.
- **Drei Reviewer sind zu viele:** Pococks `code-review`, `ponytail-review` und das eingebaute `/code-review` überschneiden sich. In `lean-gate` würde ich nur noch `ponytail-review` (Schlankheit, Korrektheit) und die Spec-Achse von Pocock einsetzen.
- **ponytail-help, -debt, -audit** auf `disable-model-invocation: true` setzen, du startest sie ohnehin selbst.

Keiner der Stacks hat einen Schritt "erst die Hausbibliotheken über Repos hinweg durchsuchen". Genau den brauchst du, weil deine Plattform aus vielen Repos besteht (spronx-javalibraries, aas_pythonlib, pyuaadapter, opensmi, neo4j-Clients …).

## 4. Das Skill-Set (Arbeitsname `lean-stack`)

Ein Plugin in diesem Repo, verteilt wie `craft-workflow-skills` als Git-Marketplace. Skills auf Englisch (Portabilität, Codex/Copilot über den agentskills-Standard), Chat auf Deutsch.

### 4.1 Ablauf

```
/lean <Aufgabe>   Router: Größe S / M / L bestimmen
   │
   ├─ S (ein Fix, < ~100 Zeilen) ──► ponytail ──► lean-gate ──► Commit
   │
   ├─ M (ein Feature, 1 Session) ──► reuse-scan ─► scope-cut ─► implement (Pocock)
   │                                   │               │             │ commit-slice pro Schritt
   │                                   ▼               ▼             ▼
   │                               Wiederverwenden  Budget +       lean-gate
   │                               -Liste           Nicht-Umfang
   │
   └─ L (mehrere Sessions) ──► wayfinder (Pocock) mit reuse-scan + scope-cut pro Ticket,
                               ein Ticket = eine frische Session (handoff), dann wie M
```

### 4.2 Eigene Skills (nur fünf)

| Skill | Wann | Was er tut | Fertig, wenn |
|---|---|---|---|
| `lean` (Router) | Einstieg, vom Modell aufrufbar | Bestimmt die Größe S/M/L nach festen Kriterien (Dateien, Repos, geschätzte Zeilen) und ruft die Kette auf. Nennt das Modell pro Rolle. | Größe genannt, nächster Skill aufgerufen |
| `reuse-scan` | vor jeder neuen Klasse, jedem Modul, jedem Helfer, auch aus ponytail heraus | Lässt `scripts/reuse_index` über den **Bibliotheksindex** laufen (siehe 4.3) und über das aktuelle Repo. Gibt Kandidaten mit Pfad und Signatur aus. Der Agent liest nur die Treffer, nicht die Bibliotheken. | Für jeden geplanten Baustein steht da: *wiederverwendet: X* oder *neu, weil: …* |
| `scope-cut` | nach dem Grilling, vor `to-tickets` | Schätzt die Zeilen gegen vergleichbaren Bestandscode im Repo (Hausstil inkl. Tests). Legt eine Tabelle *Feature → Zeilen → nötig für den ersten Einsatz?* vor. Schreibt **Nicht-Umfang** in die Spec. Das ist ponytail-ultra auf Planungsebene. | Budget pro Ticket steht in der Spec, Nicht-Umfang ist bestätigt |
| `commit-slice` | während `implement`, nach jedem grünen Schritt | Leitet die Konvention aus `git log` ab (Präfixe, Größe, Sprache), committet klein: Daten/JSON getrennt von Code, Tests zum Code. Kein Nachzerlegen am Ende. | Jeder Commit baut, folgt der Konvention, < ~200 geänderte Zeilen außer generierten Daten |
| `lean-gate` | vor Push/MR, auch als Abschluss von `implement` | Führt `scripts/lean_check` aus und danach `ponytail-review` plus den Spec-Check aus Pococks `code-review`. | Bericht mit Zahlen, alle Überschreitungen erklärt oder behoben |

`scope-cut` und `reuse-scan` ersetzen nichts von Pocock. Sie werden aus einer kurzen Projektdatei aufgerufen (Pococks `setup-matt-pocock-skills` legt die Repo-Konventionen ohnehin in Dateien ab). So bleiben die Pocock-Skills upstream-aktualisierbar.

### 4.3 Skripte, das eigentliche Herzstück

Skripte kosten im Kontext nur ihre Ausgabe und liefern bei jedem Lauf dasselbe.

1. **`reuse_index build`**: erzeugt pro Ökosystem einen kompakten Index (eine Zeile pro öffentlicher Klasse/Funktion: Paket, Name, Signatur, erste Docstring-Zeile). Quellen: Repo-Liste in einer Config (spronx-javalibraries, aas_pythonlib, pyuaadapter, opensmi-*, neo4j-*; aus [[Repo-Inventar]] ableitbar). Technik: `ctags`/tree-sitter, das reicht für Java, SARL (Java-ähnlich), Python, C#. Ablage im Plugin-Cache, nicht im Kontext.
   **`reuse_index query "<Begriff>"`**: liefert die 10 besten Treffer, BM25 reicht; Embeddings erst, wenn die Treffer schlecht sind.
2. **`lean_check <base>`**: misst den Diff gegen die Basis:
   - hinzugefügte und gelöschte Zeilen getrennt nach Produktion, Test und Daten, verglichen mit dem Budget aus der Spec;
   - Kopien innerhalb des Diffs und zwischen Diff und Bestand/Bibliotheken (`jscpd`, kann Java, Python, C#, TS);
   - Kommentaranteil im Vergleich zum Repo-Durchschnitt;
   - neue Config-Optionen, die nirgends gesetzt werden;
   - neue Klassen oder Interfaces mit genau einer Verwendung;
   - Commit-Größen.

   Ausgabe als JSON plus eine Zeile Zusammenfassung, Exit 1 bei harten Überschreitungen.
3. **`session_stats`**: wertet die Transkripte aus (Tokens, Subagenten, Kompaktierungen, Nutzer-Rückfragen pro Ticket). Damit misst du, ob das Set wirklich spart. Eine erste Version liegt schon im Scratchpad dieser Session.

### 4.4 Hooks: was immer gelten muss

| Hook | Regel |
|---|---|
| PreToolUse Bash/PowerShell | Blockt `push --force*`, Push auf `main`, `reset --hard` (bisher nur Memory) |
| PostToolUse Write (neue Datei unter `src/`) | Kurzer Hinweis: "reuse-scan für <Dateiname> gelaufen?" Eine Zeile, kein Block. |
| Stop | `lean_check --summary` gegen den Branch-Start, wenn sich Code geändert hat (eine Zeile Ausgabe) |

## 5. Tokens sparen, konkret

Sortiert nach erwarteter Wirkung:

1. **Eine Session pro Ticket.** Wayfinder-Map und `handoff` (Pocock) tragen den Stand, nicht der wachsende Chat. Das verhindert Kompaktierungen und hunderte Millionen Cache-Reads. Superpowers macht dasselbe mit einem frischen Subagenten pro Task.
2. **Suchen machen Skripte und kleine Modelle.** `reuse_index` statt Agenten, die Bibliotheken lesen. Explore-Subagenten auf Sonnet oder Haiku (`model:` im Agent-Aufruf bzw. im Skill-Frontmatter). Opus bleibt für Planung, scope-cut und Review. Das ist pstacks "Modell pro Rolle".
3. **Grilling mit Budget:** Fakten recherchiert der Agent selbst, gefragt werden nur Entscheidungen, die Umfang oder Architektur ändern, in Runden zu 5–8 Fragen. Dein Antwortstil "8: ja 9: ja" passt dazu. Fertig ist das Grilling, wenn keine *umfangsrelevante* Frage mehr offen ist, nicht wenn alles geklärt ist.
4. **Wenig passiver Kontext:** schwere oder seltene Skills auf `disable-model-invocation: true` setzen (humanizer, ponytail-audit/-debt/-help, wayfinder, to-tickets). humanizer nur für Doku und MR-Texte, oder als `context: fork`, dann landen die 7k Tokens nicht im Hauptkontext.
5. **Weniger Code ist weniger Token.** Jede nicht geschriebene Zeile muss auch nicht gelesen, getestet, reviewt und zerlegt werden. Die drei ponytail-Kürzungsrunden in d552f089 haben vermutlich mehr gekostet als der ursprüngliche Code.

## 6. Messen statt glauben

Grundidee: **Eine teure Stufe läuft erst, wenn die billigere bestanden hat.** Bewertet wird, wo es geht, per Skript statt per LLM-Richter. Verglichen wird immer dein heutiges Setup (ponytail + Pocock) mit heutigem Setup plus `lean-stack`, nicht "ohne alles".

### Stufe 0: Kalibrierung ohne Agent (0 Tokens)

- `lean_check` läuft über **schon vorhandene Diffs** im MAS:
  - den Carrier-Management-Stand vor den Kürzungen (16.600 Zeilen);
  - den Stand nach den Kürzungen;
  - normale Bestands-Commits als Kontrollgruppe.

  Es muss genau das melden, was der Reviewer bemängelt hat: Wrapper um Bibliotheksklassen, Dopplungen, Kommentaranteil, nie gesetzte Config-Optionen. An den Bestands-Commits darf es kaum anschlagen.
- `reuse_index query` bekommt die Begriffe aus dem Review ("aas wrapper", "opc ua client", "http client", "matching") und muss `ShellMetamodelFactory`, `OPCUA_SimpleClient`, `HttpClient` und `matching` unter den Top 5 liefern.
- Unit-Tests der Skripte auf kleinen Fixtures.

**Ergebnis 2026-12-13 (`tests/calibration_stage0.py`, aasmodel + sf.kl-Jars, 6.240 Symbole):** Mit dem Bedarf in einfachen Worten landen 4 von 7 Review-Fällen in den Top 5. Mit einer zweiten Anfrage im Vokabular der Bibliothek sind es 7 von 7 (Rang 1–4). Wortsuche schafft "Preis" → "bid" nicht von selbst, deshalb verlangt der Skill die zweite Anfrage. Ob der Agent sie gut formuliert, prüft erst Stufe 1/2. Embeddings lohnen sich erst, wenn das dort scheitert.

**Ergebnis 2026-12-13 (`tests/calibration_lean_check.py`, `lean_check --head`, nur lesend, mit `--libs` gegen javalibraries, je 0,3–0,8 s):** Die abgelehnte Lieferung (`44afa97`, 16.593 Prod-Zeilen) fällt hart durch: ein Commit mit 26.619 hinzugefügten Zeilen, 7 Dopplungsblöcke (zwei davon gegen die Bibliothek, u. a. eine nachgebaute `Detection`-Klasse), 9 nie gesetzte Config-Optionen, 2 Single-Use-Typen. Der Stand nach den Kürzungen (`cm/v5`, 88 Commits) fällt nur noch wegen 5 Dopplungsblöcken durch: kein Commit über 1.000 Zeilen, 11 über 400 (Warnung), 4 ungesetzte Optionen, Kommentaranteil 6 %. Von 5 kleinen Kontroll-Commits schlägt keiner an; von 5 größeren Bestands-Commits (33–693 Prod-Zeilen) fällt einer wegen 3 Dopplungsblöcken (Feldlisten) hart durch, zwei warnen wegen Größe. Erste Kalibrierung zählte gelöschte Zeilen mit und war ab 400 Zeilen hart: Dann fielen 4 von 5 Bestands-Commits durch, auch ein reiner Aufräum-Commit. Jetzt zählen nur hinzugefügte Prod- und Testzeilen, Warnung ab 400, hart ab 1.000. Der Kommentaranteil trennt nicht (Lieferung 22 % gegen 14 % im Repo, Schwelle 2x); die Schwelle bleibt, bis es mehr Vergleichsfälle gibt.

Damit sind Index und Gate kalibriert, bevor ein einziger Agent läuft.

### Stufe 1: Trigger- und Text-Evals (wenige Tokens, kurze Prompts ohne Repo)

- Werkzeug: `claude plugin eval` mit Grader `tool_used` (Skill) für Trigger, `--runs 3`, `--max-cost-usd` als Deckel, Agent und Richter auf `sonnet`. Ohne Bash-Rechte laufen diese Suiten auch unter nativem Windows.
- Je ca. 10 Anfragen, die `lean` und `reuse-scan` auslösen sollen, und 10, die knapp daneben liegen (z. B. "erklär mir die Klasse", "Release-Checkliste").
- **humanizer gegen eine kurze unslop-artige Variante:** 3 deutsche Texte (MR-Beschreibung, README-Abschnitt, Vault-Notiz), LLM-Richter blind A/B. Ist die kurze Variante gleich gut, fliegt humanizer aus dem Standard.

### Stufe 2: Reuse-Fallen in kleinen Python-Repos (Hauptbenchmark)

Die Aufgaben kommen aus **echten, kleinen Commits** (30–250 Zeilen, mit Tests), und zwar aus Repo-Paaren aus Bibliothek und Nutzer, die lokal liegen:

| Bibliothek → Nutzer | Commit (Kandidaten) | Echte Größe |
|---|---|---|
| `pyuaadapter` → `pyuaadapter-ca-modul` (101 Dateien importieren die Bibliothek) | `cd88f44` add energy and temperature | +46 |
| | `715f3a3` added dummy teachpanel | +170 |
| | `dcb7efd` fix module store and retrieve for enum | +31 |
| | `5de582e` update solder skill logic | +131 |
| `pyuaadapter` selbst | `68ab621` initial support for gripper | +164 |
| | `98c8a8f` support for power train | +169 |

Ablauf pro Aufgabe:
1. Worktree auf dem Eltern-Commit; die Commit-Nachricht (bei Bedarf ein Satz mehr) ist die Aufgabe.
2. Agent-Lauf headless: `claude -p` mit `--max-turns`, `--max-budget-usd` (Deckel, kann leicht überschritten werden) und `--output-format json`. Arm B lädt zusätzlich `--plugin-dir ./lean-stack`.
3. Bewertung per Skript, ohne Richter:
   - Tests grün?
   - Zeilen im Verhältnis zum echten Commit;
   - **Reuse-Recall:** Welche Bibliotheks-Symbole benutzt der echte Commit (automatisch per `reuse_index` aus dem Diff ermittelt), und welche davon nutzt der Agent?
   - Dopplungen gegen die Bibliothek (`jscpd`);
   - Commit-Größen;
   - Kosten und Tokens aus dem JSON (`total_cost_usd`, `usage`, `num_turns`).

Umfang zum Start: 6 Aufgaben × 2 Arme × 2 Läufe = 24 Läufe, alle auf Sonnet. Wenn sich ein klarer Unterschied zeigt, laufen 3 Aufgaben noch einmal auf Opus, weil du damit tatsächlich arbeitest. Den Gesamtdeckel setzt du vorher über die Budgetflags. Zum Vergleich: Dein software-workflow-Eval mit 11 Fällen hat ca. 4,50 USD gekostet.

Warum dieses Paar: Python, Tests laufen schnell, kein Maven/SARL-Build, und es ist dasselbe Muster wie beim gescheiterten Review (Bibliothek in einem anderen Repo als der Nutzer).

**Stand 2026-12-13:** Stufe 1 liegt als Suite unter `plugins/lean-stack/evals/` (10 Trigger-, 10 Beinahe-Fälle, Grader `tool_used: Skill`). Stufe 2 liegt als `bench/stage2.py` mit 4 Aufgaben in `bench/tasks.json` (cd88f44, 715f3a3, dcb7efd aus ca-modul, 98c8a8f aus pyuaadapter). Der Probelauf ohne Agent (`--dry-run` spielt den echten Commit ein) liefert wie erwartet Verhältnis 1,0 und Reuse-Recall 1,0. Der Recall zählt nur spezifische Bibliotheksnamen (snake_case mit Unterstrich oder CamelCase, z. B. `add_monitoring_variable`, `BaseComponent`); die Nenner sind 3, 7, 2 und 2. Versteckte Tests taugen offline nicht: Die venv von ca-modul hat pyuaadapter 4.1.2a4, die alten Commits brauchen eine andere Version, das lokale pyuaadapter-Repo ist von 2024-12. Neuere ca-modul-Commits ändern keine Tests. Bewertet wird deshalb über Zeilenverhältnis, Recall, Dopplungen, Commit-Größen, Kosten und die eigenen Tests des Agenten. Beide Stufen laufen erst mit angemeldeter Kommandozeile (`claude auth login`).

**Ergebnis Stufe 1 (2026-12-13, Sonnet, 2 Läufe pro Fall, ca. 1,68 USD geschätzt, Abo):** 18 von 20 Fällen bestanden. Alle 10 Beinahe-Fälle ohne lean-stack-Skill. `reuse-scan` sprang in 5 von 5 Fällen an, `scope-cut`, `lean-gate` und "wie gehen wir das schlank an" ebenfalls. Nicht bestanden: "/lean …" (vermutlich Messfehler: ein Slash-Befehl lädt den Skill ohne Skill-Werkzeug, der Grader sieht ihn nicht) und "Setz das bitte schlank um: ein REST-Endpoint …" (echter Fehlschlag).

**Ergebnis Stufe 2 (2026-12-13, Sonnet, 1 Lauf pro Arm, ca. 2,86 USD; ein erster Durchgang für 2,69 USD war ungültig, weil Claude Code unter dem 8.3-Pfad `BENJAM~1` keine Edits erlaubt):**

| Aufgabe | Prod-Zeilen mit / ohne (echt) | Reuse mit / ohne | USD mit / ohne |
|---|---|---|---|
| Energie/Temperatur | 47 / 52 (37) | 3/3 / 3/3 | 0,47 / 0,40 |
| Teachpanel | 53 / 63 (100) | 5/7 / 6/7 | 0,36 / 0,32 |
| Enum Store/Retrieve | 11 / 13 (18) | 2/2 / 1/2 | 0,28 / 0,21 |
| Antriebsstrang (pyuaadapter) | 134 / 91 (169), mit: 1 Dopplungsblock | 2/2 / 2/2 | 0,41 / 0,41 |

Summe 245 gegen 219 Prod-Zeilen, Reuse 12/14 gegen 12/14, 1,52 gegen 1,34 USD. **Kein messbarer Vorteil.** Die Tests taugen nicht als Signal (Timeouts über 120 s, Importfehler durch die pyuaadapter-Version). Die Aufgaben prüfen den eigentlichen Fehler auch schlecht: pyuaadapter liegt in der venv, beide Arme finden die API von selbst. Im gescheiterten Review lagen die Bibliotheken in einer anderen GitLab-Gruppe außerhalb des Repos. Konsequenz: Stufe 3 nicht starten. Stattdessen den Stack in echter Arbeit nutzen und mit `session_stats.py` gegen die Carrier-Sessions vergleichen (b4cdeac1: 59 Subagenten, alle Opus). Ein aussagekräftigerer Benchmark bräuchte Aufgaben, deren Bibliothek nicht im Repo oder in der venv liegt, und mehrere Läufe pro Arm.

**Konsequenz (2026-12-13, Version 0.4.0):** Erzwingen statt empfehlen, weniger konkurrierende Anweisungen. `lean_check` blockt jetzt Agenten-Pushes mit harten Überschreitungen (Git-Guard). Entfernt: Router `lean`, SessionStart-Hook, Modell-Sheet und `commit-slice` (Commit-Regeln stehen kurz in `lean-gate` und `lean-builder`, die Größe erzwingt die Push-Schranke). `scope-cut` ist manuell. Übrig bleiben zwei automatische Skills (`reuse-scan`, `lean-gate`), der manuelle `scope-cut` und die Agenten `lean-scout` (Haiku) und `lean-builder` (Sonnet), deren Modell im Frontmatter steht.

### Stufe 3: ein Replay in deinem echten Stack (selten, teuer)

- **C#:** `carrier-management-system` hat Commits mit sehr ausführlichen Nachrichten, die schon wie Tickets lesen (`51e0179`, `ba75ebc`, `3f0c9eb`). Gut für Umfang und Schlankheit, weniger für Reuse.
- **Java/SARL:** ein einzelnes Carrier-Management-Ticket auf MAS-Stand `44afa97` mit den javalibraries daneben. Die Messlatte ist das Review-Urteil von damals. Das läuft erst ganz am Ende, wenn Stufe 2 positiv war; Maven- und SARL-Builds machen jeden Lauf lang.

### Technik und Fallen

- **Windows:** `claude plugin eval` lehnt Suiten mit Bash/PowerShell auf nativem Windows ab, also alles mit Tests. Stufe 1 geht nativ, Stufe 2 und 3 laufen über ein eigenes kleines Harness (`bench/run.py`: Worktree, `claude -p`, Bewertungsskript) oder unter WSL2. Das eigene Harness ist ohnehin nötig, weil `plugin eval` keine eigenen Code-Grader erlaubt.
- **Claude-CLI:** Hier im Git-Bash ist `claude` nicht im PATH (nur die Desktop-App). Für Headless-Läufe muss die CLI installiert sein, mindestens 2.1.269 für `plugin eval`.
- **Subagenten günstig erzwingen:** In beiden Armen gleich `CLAUDE_CODE_SUBAGENT_MODEL=sonnet` plus `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` setzen (per `--settings`-Datei). Später als Teil von `lean-stack` selbst testen.
- **Kleine Stichproben lügen:** gepaarter Vergleich (gleiche Aufgabe, beide Arme), Median statt Mittelwert. Ein Lauf pro Arm reicht nicht.
- Was im Eval nichts bringt, fliegt raus (gstack-Prinzip). Das gilt auch für übernommene pstack-Teile.

## 7. Reihenfolge

| Phase | Inhalt | Aufwand |
|---|---|---|
| 1 | `reuse_index` (build/query) für Java+Python, Skill `reuse-scan`, Git-Guard-Hook | 1 Tag |
| 2 | `lean_check` + Skill `lean-gate`, `commit-slice` | 1 Tag |
| 3 | `scope-cut`, Router `lean`, Modell pro Rolle, Frontmatter-Diät der bestehenden Skills | ½ Tag |
| 4 | Benchmark: Stufe 0 parallel zu Phase 1–2, dann Stufe 1–2; Stufe 3 nur bei positivem Ergebnis | 1–2 Tage, Tokens per Budgetdeckel |
| 5 | Plugin-Hygiene (README, `validate --strict`, Version), optional für Kolleg:innen und als `AGENTS.md`-Baustein im Craft-Workflow-Template | ½ Tag |

Phase 1 bringt am meisten: Sie behebt genau den Ablehnungsgrund aus dem Review.

## 8. Offene Entscheidungen

- **Welche Repos in den Bibliotheksindex?** Vorschlag: zuerst spronx-javalibraries und die Python-Basispakete. Der Rest des Repo-Bestands liegt auf dem anderen Rechner (`C:\Users\BenjaminBlumhofer\Repos`), dort müsste der Index auch laufen.
- **Budgetgrenzen:** feste Zahlen oder relativ zum Hausstil (z. B. "≤ 1,2 × vergleichbarer Bestandscode")? Vorschlag: relativ, ein Überschreiten muss begründet werden, blockiert aber nicht.
- **Zweitmodell-Review mit Codex:** opt-in. Es schickt Code an einen weiteren Anbieter, deshalb mit Blick auf die Craft-Policy ("nur freigegebene KI-Tools") klären.

## Quellen

- [stackdrop.ai – Most-starred Claude Code skills](https://stackdrop.ai/compare/most-starred-claude-code-skills/) (Sterne Stand 2026-10-26)
- [pstack-claude README](https://raw.githubusercontent.com/michael-denyer/pstack-claude/main/README.md), [explainx.ai zu pstack/poteto-mode](https://explainx.ai/blog/pstack-claude-poteto-mode-agent-workflows-claude-code-codex-copilot-2026)
- [garrytan/gstack](https://github.com/garrytan/gstack) (Evals selbst berichtet, nicht unabhängig geprüft)
- [obra/superpowers](https://github.com/obra/superpowers)
- [pstack-claude Skills](https://github.com/michael-denyer/pstack-claude/tree/main/plugins/pstack/skills), Original: [cursor/plugins/pstack](https://github.com/cursor/plugins/tree/main/pstack)
- Claude-Code-Doku: [CLI-Referenz](https://code.claude.com/docs/en/cli-reference.md), [Plugin-Evals](https://code.claude.com/docs/en/plugin-evals.md), [Subagenten](https://code.claude.com/docs/en/sub-agents.md)
- [The New Stack – Claude Code token reduction](https://thenewstack.io/claude-code-token-reduction/)
- Vault: [[Agentic Skills Best Practices]] (eigene Regeln für Skill-Bau, gelten hier unverändert)
