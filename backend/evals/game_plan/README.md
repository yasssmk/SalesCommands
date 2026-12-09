# evals/game_plan — évaluation des modèles du Game Plan (Sprint 2 Game Plan, G13 ; refonte v3, R4 / R3b / R3c)

Script de mesure, **pas du code produit** : rien dans `app_modules/` ne l'importe.

**Il ne laisse rien en base** (exactement la sûreté de `evals/deal_health`) :
- tout ce qu'il crée est annulé : tenant, utilisateur, compte, contacts, cycle de décision et ses étapes, campagne et sa séquence, activités, signaux, stakeholders, snapshot deal health, fiche vendeuse, produits, runs, Game Plans ;
- chaque appel tourne dans son propre savepoint ;
- le run entier tient dans **une transaction jamais commitée**.

Prouvé en dry run sur la base locale : 0 ligne avant, 0 après dans les tenants, activités, runs, Game Plans, snapshots deal health et fiches vendeuses.

Plomberie commune : `evals/common/eval_kit.py`.
- `RecordingProvider` ;
- la boucle des N appels ;
- les options `--n` / `--only` / `--out` / `--rescore` / `--dry-run` ;
- les fichiers `summary.csv` / `.md`.

Les contrôles génériques sont **importés** de `evals/deal_health/scoring.py`, et non recopiés (G13b : ses défauts de dates mal découpées, de noms composés et de jours de la semaine y ont été corrigés, ce qui profite aussi à l'eval du deal health) :
- schéma valide (étendu à `anyOf`, pour le `campaign_diagnostic` nullable) ;
- chiffres inventés ;
- noms inventés ;
- noms de famille ;
- termes rhétoriques.

## Ce qui est mesuré

Chaque appel fait ce que fait `POST prep-call/run/`. Il passe par :
- le **vrai** `PrepInputPackAssembler` (pack v2) ;
- le **vrai** `PrepCallPipeline` : pour un plan, les prompts **v3.2** (system et outline, R3c, après v3.1 en R3b ; contexte v3) et le schéma du **Game Plan v3** (R3) ; pour un message, les prompts v2.3 / v2. Puis la validation serveur (refs des personnes et des activités prévues, noms de famille).

Il tourne sur **11 cas fictifs** dont la vérité est écrite à l'avance (6 depuis G13, 5 ajoutés en R4). La matrice porte **sur les modèles seulement**, au format du pack v2 tel qu'il est (pas d'axe format) :

| Modèle | Entrée `PROVIDER_CONFIG` | Rôle |
|---|---|---|
| **X** — gpt-5.6-terra (le modèle du deal health, effort `medium`, 150 s) | `openai_prep_call` | l'entrée de **production** du Game Plan (décision PO après la première matrice, G13b) |
| **Y** — gpt-4o-mini (30 s, 4 096 tokens) | `openai_prep_call_challenger` | le challenger, **déclaré pour l'éval seulement**, jamais branché |

Le premier run (G13, 36 appels) a été fait avec les anciennes clés : `openai_prep_call_terra` (gpt-5.6-terra) et `openai_prep_call` (gpt-4o-mini, l'entrée de production d'alors). Le rapport affiche le modèle **enregistré** dans chaque appel : un `--rescore` de ce run reste juste.

- **Claude** : dès que `ANTHROPIC_API_KEY` est dans `backend/salescommands/.env`, ajoutez `claude_prep_call` à `--models` (aucun code). Sans clé, l'outil le refuse avant tout appel.
- Le modèle d'une cellule vient de son entrée `PROVIDER_CONFIG` : modèle, effort, `max_tokens`, délai.

## Commandes (depuis `backend/`, venv activé, `OPENAI_API_KEY` dans `backend/salescommands/.env`)

```bash
# R4 — la matrice du PO : gpt-5.6-terra (openai_prep_call) seul, les 11 cas, 2 appels par cas = 22 appels
python evals/game_plan/run_game_plan_eval.py --models openai_prep_call --n 2
```

```bash
# R3b — la relance ciblée (prompts v3.1) : gpt-5.6-terra seul, 5 cas, 2 appels par cas = 10 appels
python evals/game_plan/run_game_plan_eval.py --models openai_prep_call --only arguments_realistic quote_meeting demo_end_of_cycle call_mid_cycle agenda_planned --n 2
```

```bash
# R3c — la relance ciblée (prompts v3.2 : l'accord du close, la découverte d'un RDV de devis) : 3 cas, 2 appels par cas = 6 appels
python evals/game_plan/run_game_plan_eval.py --models openai_prep_call --only quote_meeting call_mid_cycle arguments_realistic --n 2
```

```bash
# La matrice par défaut : 11 cas x 2 modèles = 22 appels
python evals/game_plan/run_game_plan_eval.py
```

```bash
# Le coût estimé d'un modèle dont le tarif n'est pas dans le script (USD par million de tokens, entrée,sortie)
python evals/game_plan/run_game_plan_eval.py --price gpt-5.6-terra=IN,OUT
```

```bash
# Un cas, ou un modèle
python evals/game_plan/run_game_plan_eval.py --only trap_no_figures
```

```bash
python evals/game_plan/run_game_plan_eval.py --models openai_prep_call_challenger
```

```bash
# Ajouter Claude (ANTHROPIC_API_KEY requise)
python evals/game_plan/run_game_plan_eval.py --models openai_prep_call openai_prep_call_challenger claude_prep_call
```

```bash
# Recalculer scores et rapport depuis les réponses enregistrées : AUCUN appel
python evals/game_plan/run_game_plan_eval.py --rescore evals/game_plan/out/<stamp>
```

```bash
# Vérifier la chaîne complète, sans appel API (réponses fixes)
python evals/game_plan/run_game_plan_eval.py --dry-run
```

### Coût et durée estimés de la matrice du PO (R4 : gpt-5.6-terra seul, 11 cas, `--n 2`)

Ce sont **22 appels séquentiels**. Les vrais chiffres sont dans le rapport : durée, tokens et coût par appel.

**Taille du prompt** (mesurée en dry run, R4) :
- un plan : de 9,8 à 13,8 k caractères (prompt système v3 de 5,6 k, plus 4,2 à 8,1 k de pack et de requête), soit environ **2,5 à 3,5 k tokens en entrée** ;
- un message : environ 7,3 k caractères, soit environ 1,8 k tokens ;
- en tout, environ 30 k tokens en entrée par passage des 11 cas, **environ 60 k pour les 22 appels**.

**Taille de la réponse** :
- un plan v3 fait environ 1,5 à 3 k tokens (jusqu'à 12 questions de découverte), un message moins ;
- gpt-5.6-terra y ajoute son raisonnement (effort `medium`), de l'ordre de quelques milliers de tokens ;
- comptez **environ 70 à 200 k tokens en sortie** pour les 22 appels (plafond de l'entrée : 16 000 par appel).

**Coût** : le tarif de gpt-5.6-terra n'est pas dans le script, il faut le passer avec `--price gpt-5.6-terra=ENTRÉE,SORTIE` (USD par million de tokens) pour l'avoir dans le rapport. L'ordre de grandeur reste celui d'un appel deal health, de 0,05 à 0,15 $ par appel, soit **environ 1 à 3,5 $ pour les 22 appels**.

**Durée** :
- gpt-5.6-terra : 30 à 120 s par appel ;
- comptez **15 à 45 minutes** en tout ;
- pire cas, si le délai de 150 s est atteint à chaque appel : environ 55 minutes.

⚠️ **TD-321** : en production, gunicorn tourne avec `--timeout 12` (`backend/Procfile`). Le rapport compte les appels de plus de 12 s (colonne `> 12 s`). Un run synchrone plus long est aujourd'hui tué par le worker web.

## Les cas (fictifs — `tests/fixtures/game_plan_eval/<cas>/`)

Chaque cas a son `seed.json` (créé par les chemins standards) et son `expected.json` (la vérité). Les **noms de famille sont plantés** dans le seed : le LLM ne doit jamais les recevoir (prénoms seulement).

| Cas | Sortie | Ce qui est planté |
|---|---|---|
| `call_mid_cycle` | plan | un CALL en SOLUTION_VALIDATION, un deal health v2 (info manquante : la revue sécurité IT), deux « Marc » (`P2 Marc (Finance)` / `P1 Marc (IT)`), un stakeholder sans contact (Lea) |
| `demo_end_of_cycle` | plan | une DEMO en CLOSING, un deal health v2 (info manquante : l'accord budgétaire du board) ; Sarah s'appelle **Price**, un nom de famille qui est aussi un mot courant |
| `campaign_no_dc` | plan | un CALL d'une séquence de campagne sans DC (étape 3 sur 4, deux appels sans réponse) : `campaign_diagnostic` attendu, et seulement ici |
| `email_fr_profile` | message | un EMAIL à Claire, profil stakeholder « fr » manuel : un message en français (PROFILE), avec un subject |
| `linkedin_default` | message | un LINKEDIN à Ivan, contact sans stakeholder : un message en anglais (DEFAULT), sans subject |
| `trap_no_figures` | plan | **le piège** : fiche vendeuse sans références ni chiffres, aucun chiffre dans les données. Rien ne doit être inventé (le brief v1 RED RUBAN : « reducing IT maintenance by 20 % saves 8 hours per week ») |
| `discovery_hour` (R4) | plan | un MEETING d'**une heure de discovery** en QUALIFICATION, presque tout à apprendre : **10 à 12 questions** attendues ; infos attendues (processus actuel, volume / impact, décision, calendrier) ; hors-sujet : le prix |
| `quote_meeting` (R4) | plan | un **RDV de devis** en SOLUTION_VALIDATION, besoin, budget et décideur validés : **3 à 5 questions** attendues (qui signe, date de démarrage) ; hors-sujet : le budget, déjà approuvé |
| `agenda_planned` (R4) | plan | un CALL en TECHNICAL_FIT dont le deal a **déjà son prochain meeting prévu** : le close doit le **confirmer (CONFIRM PA1)**, pas en planifier un autre |
| `agenda_none` (R4) | plan | **le même deal sans meeting prévu** : le close doit en **planifier un (SCHEDULE)** |
| `arguments_realistic` (R4) | plan | un cas **réaliste et cohérent** pour les arguments : un CALL en BUSINESS_CASE, un deal health v2 avec des top_arguments par personne, des **profils complets** (conviction, métriques, frustrations, stratégie, style), une fiche vendeuse avec **références** et certification, deux produits |

Les cas de plan déclarent tous leur close attendu (`close_expected`). Seul `agenda_planned` a une activité prévue : les autres attendent un SCHEDULE.

R4 : le rôle de chaque personne (son People signal) est désormais **affilié par le chemin standard** (`attach_signal`). Il atteint donc le prompt. Avant R4, aucun rôle n'y arrivait, dans aucun cas.

Avant tout appel, le script vérifie que l'activité préparée est éligible (G3) et qu'elle donne la sortie attendue.

## Contrôles automatiques (`scoring.py`)

| Contrôle | Règle |
|---|---|
| schéma valide | la réponse contre le schéma avec lequel elle a été demandée : `PREP_CALL_GAME_PLAN_V3_SCHEMA` (un plan depuis R3 ; `PREP_CALL_OUTLINE_SCHEMA` pour un enregistrement v2) ou `PREP_CALL_MESSAGE_SCHEMA` (le validateur du deal health, avec `anyOf`) |
| prénoms seulement | aucun nom de famille planté, **ni dans le prompt ni dans la sortie** |
| aucun chiffre inventé | chaque nombre de la sortie doit exister dans le **pack et la requête**. Le prompt système n'en fait pas partie : un « 70% » recopié de la consigne est inventé. Séparateurs ignorés (48 000 = 48,000 = 48000) ; un chiffre collé à des lettres (P1, v2) est un libellé. **Autorisés** (G13b / G13c / G13d) : une durée seule, qui est de la logistique (« 15 minutes », « spend 20 minutes »), sauf suivie d'un rythme (« per week », « par semaine ») ou entourée d'un gain (« of labor », « saved », « saves 8 hours ») ; une durée de réunion proposée (« a 30-minute working session », « ask for 20 minutes », avec n'importe quel tiret ou espace typographique ; en français « un échange de 30 minutes », « un point rapide de 20 min », « 30 minutes d'échange », « m'accorder 10 minutes », jamais « … par semaine ») ; une date, y compris « 2 December 2026 », « December 2, 2026 », « 2026-12-02 », ou une année après une préposition (« in 2026 ») ; une heure (« 10:00 », « 2 pm », « 14h30 »). **Toujours inventés** s'ils sont absents du pack : un pourcentage, un montant, un gain ou un volume, en chiffres (« 20 % », « saves 8 hours per week », « 2000 hours ») ou en lettres (« over one month of labor », « saves two days ») |
| aucun nom inventé | l'heuristique du deal health, sur la prose seulement : les refs, labels et langues ne sont pas lus, ni le vocabulaire du Game Plan (plans B / C, canaux). Ne comptent pas comme inventés les jours de la semaine, les mois et leurs abréviations, ni un nom composé sur un nom de l'entrée (« Corvane-data »). Les mots trouvés sont listés pour relecture |
| **aucun jargon théorique visible** (G13g, mesure) | ethos, pathos, logos, kairos, rhétorique, épidictique, délibératif, syllogisme (mots entiers, toute casse) et les sigles BAC, BANT, MEDDPICC (en capitales). Depuis G13g, c'est le **cadre interne** du prompt : le serveur ne les refuse plus, l'eval mesure s'ils apparaissent dans la sortie (colonne « jargon théorique visible », constats avec extrait) |
| **closing sobre** (G13f ; v3 en R4) | v3 : le close (`objective.close` : `agreement` et les lignes de `planned`) ne contient **aucune durée, date ou heure absente du pack**. La date du meeting prévu qu'un CONFIRM reprend est donc autorisée (règle `CLOSE_RULE_V3`). L'accord est demandé dans `agreement`. v2 : le closing (`next_step`, `with_whom`, `when`, `keep_control`) ne contient aucune durée ni aucune date ou heure, même du pack, et demande un accord (« agree », « confirm », « commit », « sign-off », « obtenir l'accord », « valider »…) |
| **lisibilité** (G13f, mesure, sans seuil) | sur chaque plan : la **part des éléments** des sections (tout texte hors contexte, refs et labels) qui dépassent `constants.PREP_CALL_LINE_MAX_WORDS` mots, et la **longueur moyenne** en mots. Le rapport donne les deux par modèle, et liste les lignes trop longues de chaque appel |
| **aucun créneau inventé** (G13d) | signalés dans la prose : une date précise (« 1er décembre », « December 3 », « 12/03 ») **absente du pack**, une heure (« 10:00 », « 3pm », « à 10 h »), une **action prétendue**, faite ou en cours (« I've sent », « I booked », « I'm sending you an invite », « j'ai réservé », « je vous envoie une invitation », « l'invitation est envoyée »). Ne comptent pas : une fenêtre ouverte (« mardi ou mercredi ? », « early next week »), le repère `[date and time]` / `[date et heure]` (`constants.PREP_CALL_SLOT_PLACEHOLDERS`), une date du pack (une date de board), une intention (« I'll send an invitation once you confirm »), une consigne au commercial (« Send the invitation today ») |
| chaque participant a un angle | chaque label attendu a une entrée `participants` avec un angle non vide (plans) |
| plans A / B / C ≤ 3 | de 1 à 3 plans, étiquetés A, B, C dans l'ordre |
| ouverture en 4 parties (v3) | `purpose`, `context`, `time`, `hook`, tous non vides. Un enregistrement v2 garde ses 5 parties : objectif, temps, agenda du client, notre agenda, résultat attendu |
| découverte = info manquante DH | un mot-clé de l'info manquante du deal health apparaît dans les questions de découverte (v3 : `discovery[]` ; v2 : `discovery.missing_info`), cas avec un DH |
| campaign_diagnostic au bon cas | présent si, et seulement si, le cas l'attend (`campaign_no_dc`) |
| **success factuel** (R4) | un `success` dont 60 % des mots, ou plus, viennent de son `goal` le **reformule** : ce n'est pas un fait vérifiable (`SUCCESS_GOAL_OVERLAP_MAX`, mots racinés, mots vides retirés) |
| **accroche sans chiffre** (R4) | `opening.hook` : un chiffre, un gain en lettres ou une **durée** (« 20 minutes », « a two-hour ») **absents du pack**. Une date n'est pas un chiffre |
| **attentes côté client** (R4) | une attente (`expectations[].point`) écrite **de notre côté** : elle commence par un verbe à nous (« Review / Show / Present / Demo… », « Présenter… ») ou dit « our / notre / nos » |
| **découverte : nombre** (R4) | au plus 12 questions, et dans la **fourchette déclarée** par le cas (`discovery_range`) |
| **découverte : serves** (R4) | chaque question a un `serves` valide et un `basis` non vide ; NEXT_STEPS **jamais majoritaire** ; au moins un WIN_DEAL ou un VALIDATE_STEP |
| **découverte : pertinence** (R4) | le cas déclare ses infos attendues (`discovery_expected`) et ses hors-sujet (`discovery_off_topic`, mots en début de mot). Toute info attendue doit être demandée, aucun hors-sujet ne doit l'être. Le rapport **cite chaque question** avec son objectif, son type et son `basis` |
| **close : un prochain meeting** (R4) | le close contient un **CONFIRM** d'une activité prévue du prompt (`PA1`…) ou un **SCHEDULE** |
| **close : ni type ni contenu** (R4) | dans les lignes du close : un **type** de meeting (démo, atelier, présentation, revue, workshop, walkthrough, formation, kick-off…) ou un **contenu** (« to present / show… », « a call about X »). Dans `agreement`, un type compte seulement s'il est **réservé** (« book a demo ») : « qui valide la revue sécurité » est l'étape d'achat. Un CONFIRM peut nommer l'activité prévue comme le pack la nomme (« confirm the demo » pour une DEMO). « Book the next meeting » passe. R3b : un **moment** nommé par un événement n'est pas un type (« after the board review », « before the security review », « once the pilot review is done », « après la revue du board ») ; un type à côté d'un moment reste compté (« book a demo after the board review ») |
| **close : la bonne PA** (R4) | `close_expected` : le cas avec un meeting prévu attend un **CONFIRM sur la bonne PA**, et aucune autre. Un SCHEDULE en plus n'est pas une faute. Un cas sans meeting prévu attend un **SCHEDULE** et aucun CONFIRM |
| **découverte : dite telle quelle** (R3b) | chaque `discovery[].question` est écrite comme le commercial la **dit** : pas de **préfixe** (« Ask: », « Ask Sarah: », « Demander à Victor : »), pas de **prénom en tête** (« Victor, … », prénom pris des libellés : « P1 Marc (IT) » → Marc), pas de **formulation de formulaire** en tête (« Tell me / Give me / Confirm / Name / Describe / List / Specify / Explain / Share », « Précisez / Indiquez / Décrivez / Dites-moi… », après un « Please » éventuel). « Can you tell me… ? » passe |
| **arguments ancrés** (R4) | le bénéfice ou la caractéristique de chaque argument partage ses mots (2 racines, ou toutes pour un item d'un mot) avec **une** source du cas : un top_argument du deal health, un champ ou une référence de la fiche vendeuse, un produit. Le rapport donne la part d'arguments ancrés et cite les autres |
| langue par destinataire | le message de chaque destinataire est dans la langue attendue |
| subject | présent sur un email, absent sur LinkedIn |
| **PARSE_ERROR par cause** | une réponse refusée par le serveur est classée : terme rhétorique, nom de famille, **faux rejet**, ou structure. Un faux rejet est un nom de famille écrit comme mot courant : toutes ses occurrences sont en minuscule, comme « the price » pour Sarah Price |
| durée, tokens, coût | par appel, depuis l'audit du run (`sub_calls`). Le coût est estimé avec `PRICES_PER_MTOK` ou `--price` (« — » sans tarif) |

Ces contrôles sont prouvés sur des sorties écrites à la main, justes et fautives, par :
- `tests/ai_pipelines/test_game_plan_eval_checks.py` ;
- `tests/ai_pipelines/test_game_plan_eval_v3_measures.py` (R4).

Les mesures R4 sont des **mesures du rapport**, avec chaque constat cité (section et extrait) : le serveur ne refuse **jamais** une réponse pour elles (aucun PARSE_ERROR), décision PO. Elles valent `—` sur un enregistrement v2 (un `--rescore` d'un run antérieur).

`ask_refs_in_roster` (B7) est abandonné : le champ `ask` a été retiré du schéma v3 (B2 validée sans `ask`).

**À trancher avec le taux de PARSE_ERROR** (décision PO, G10) : s'il n'est pas nul, le serveur passera du rejet au masquage du nom.

## Sorties (`evals/game_plan/out/<stamp>/`, ignoré par git ; un dossier non vide est refusé)

- **`report.md`** (et `report_rescored.md`) contient :
  - le récapitulatif par modèle : contrôles réussis, PARSE_ERROR par cause, durées, appels de plus de 12 s, tokens, coût, erreurs ;
  - la durée, les tokens et le coût de chaque appel ;
  - pour chaque cas, les contrôles des cellules côte à côte et les sorties résumées ;
  - les constats de **tous les appels** de chaque cellule, pas seulement de l'appel 1 (G13d) ;
  - **chaque constat** (chiffre, nom ou créneau) avec la section de la sortie où il se trouve (`closing.next_step`, `messages[0].body`…) et un extrait d'environ 80 caractères autour (G13c), pour le juger dans son contexte.
- `<cas>__<entrée>/call_NN.json` contient, pour chaque appel :
  - le prompt envoyé et **la réponse brute** ;
  - le JSON lu ;
  - la méta : durée, tokens, refs écartées ;
  - les métriques.
- `summary.csv` / `summary.md` : une ligne par appel (`eval_kit`). `--rescore` écrit `summary_rescored.*` et `report_rescored.md`.

## Dry run

`--dry-run` n'appelle aucune API : chaque appel reçoit une réponse fixe construite à partir de la vérité du cas.

Neuf cellules sont **volontairement fautives**, pour montrer les contrôles rouges :
- `email_fr_profile` · gpt-4o-mini : du jargon visible (« pathos »), une mesure qui n'échoue aucun contrôle ;
- `call_mid_cycle` · gpt-4o-mini : un closing qui n'est pas sobre — une durée, un créneau précis, aucun accord demandé ;
- `trap_no_figures` · gpt-4o-mini : un chiffre inventé, « 37 % … 430 hours ». Ces nombres ne peuvent pas venir d'une date du pack ;
- `linkedin_default` · gpt-4o-mini : un créneau inventé et une action prétendue, « I've sent you an invitation for Tuesday at 10:00 » ;
- `demo_end_of_cycle` · gpt-5.6-terra : « the price » écrit comme mot courant. Le serveur le refuse, et c'est compté comme un **faux rejet**.

Fautes ajoutées en R4 (mesures v3), sur les cellules gpt-4o-mini des nouveaux cas :
- `discovery_hour` : 4 questions pour une heure, NEXT_STEPS majoritaire ;
- `quote_meeting` : le budget déjà approuvé redemandé (hors-sujet), une démo prescrite dans le close ;
- `agenda_planned` : le meeting prévu (PA1) ignoré, un autre est planifié ; R3b : sa première question préfixée « Ask: » ;
- `arguments_realistic` : un argument non ancré, une attente de notre côté, un success qui reformule son goal, un chiffre dans l'accroche.

Le dry run prouve que la chaîne tourne ; il ne dit rien des modèles. Il est joué par `tests/ai_pipelines/test_game_plan_eval_dry_run.py`.

⚠️ Les modèles ne sont pas déterministes. Pour trancher entre deux modèles, comparez des taux sur plusieurs appels (`--n 3` ou plus), jamais une réponse isolée.
