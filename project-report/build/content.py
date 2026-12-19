"""Single source of the report text. Rendered to HTML/PDF by render_pdf.py and to DOCX by
render_docx.py. Every figure, count and metric below was taken from the code, the built
database, the saved model bundle or the test run (see REPORT_VALIDATION.md)."""

META = {
    "title": "CRICKET PERFORMANCE ANALYTICS",
    "subtitle": "A Unified Ball-by-Ball Analytics and Forecasting Dashboard for Indian T20 Cricket",
    "short": "Cricket Performance Analytics",
    "students": [
        ("[Student Name 1]", "[USN 1]"),
        ("[Student Name 2]", "[USN 2]"),
        ("[Student Name 3]", "[USN 3]"),
        ("[Student Name 4]", "[USN 4]"),
    ],
    "guide": "[Guide Name]",
    "guide_desig": "[Designation], [Department Name]",
    "dept": "[Department Name]",
    "college": "[College Name]",
    "university": "[University Name]",
    "place": "[City]",
    "year": "[Academic Year]",
}

ABSTRACT = [
    "A T20 player's record in India is spread across three competitions: the Indian Premier League "
    "(IPL), the Syed Mushtaq Ali Trophy (SMAT) and India's men's T20 internationals. Cricsheet publishes "
    "every recorded delivery of these matches as open data, but in thousands of CSV files in two "
    "different layouts, which makes simple questions, such as how a batter performs in the death "
    "overs or against one particular bowler, slow to answer.",
    "This project builds that data into one SQLite database and presents it through an eleven-page "
    "Streamlit dashboard. A Python pipeline reads both Cricsheet layouts, keeps only T20 internationals "
    "involving India, removes duplicates by match identifier and writes eleven tables in a single "
    "transaction. The result holds 2,360 matches, 552,376 deliveries and 2,738 players from December "
    "2006 to December 2026. Batting and bowling statistics are derived from the deliveries by a small "
    "set of explicit cricket rules, so every page reports figures calculated the same way.",
    "The dashboard covers player profiles, comparison, batting, bowling, batter-versus-bowler match-ups, "
    "match phases, batting positions and an explorer. It also gives next-innings forecasts from four "
    "gradient-boosted regression models. These models were evaluated with a rolling-origin scheme over "
    "the 2020 to 2026 seasons. On the forecast made before each season, the model's mean absolute "
    "error is 16 to 20 percent lower than the player's last-ten-innings form for all four targets: "
    "runs, strike rate, wickets and economy. Calibrated 80 percent ranges are shown for runs and "
    "economy, where the measured coverage is 78.8 and 78.4 percent.",
    "All 171 automated tests pass, and published scorecards confirm the results on three known "
    "innings and seasons. The report also states the gaps in the source data, the limits of the "
    "forecasts and the work that remains.",
]
KEYWORDS = "Cricket analytics, T20, Cricsheet, ball-by-ball data, SQLite, Streamlit, gradient boosting, rolling-origin evaluation"

# Block types:
#   ("ch", "Introduction")                     chapter (auto-numbered, new page)
#   ("h2", "Background")                       section (auto-numbered)
#   ("p", "text")                              paragraph; `code`, *italic*, [@key] citations
#   ("ul", [items])  ("ol", [items])
#   ("eq", "text")                             centred formula line
#   ("fig", file, caption, width_percent)      figure (auto-numbered per chapter)
#   ("figgrid", [(file, subcaption), ...], caption)
#   ("tab", caption, header, rows, col_widths_percent)
#   ("ref", "fig:key") etc. are not used; figure numbers are written via {fig:name} tokens.

BODY = [
    # ------------------------------------------------------------------ 1
    ("ch", "Introduction"),
    ("h2", "Background"),
    (
        "p",
        "Twenty20 (T20) cricket is the shortest professional format of the game. Each side bats for at most "
        "twenty overs of six legal deliveries, so a single innings is short and highly variable. In India "
        "the format is played at three levels that matter for a player's career: the Indian Premier "
        "League (IPL), a franchise competition held every year since 2008; the Syed Mushtaq Ali Trophy "
        "(SMAT), the domestic inter-state T20 competition; and T20 internationals (T20Is) played by the "
        "national team, including the ICC Men's T20 World Cup.",
    ),
    (
        "p",
        "Cricsheet [@cricsheet] publishes ball-by-ball records of these matches as open data under the Open Data "
        "Commons Attribution Licence [@odcby]. Each delivery records the batter, the non-striker, the bowler, "
        "the runs off the bat, every kind of extra and any dismissal. This level of detail allows "
        "statistics that ordinary scorecards cannot give, such as a batter's strike rate in the last five "
        "overs or the record between one batter and one bowler, provided the data is first cleaned, "
        "joined and summarised consistently.",
    ),
    ("h2", "Motivation"),
    (
        "p",
        "The raw data is not directly usable by analysts, coaches, students or followers of the game. "
        "Matches are stored as thousands of separate CSV files in two layouts. A player appears under "
        "one Cricsheet identifier but under several teams and competitions, and the three competitions "
        "are distributed as separate archives. Typical questions are therefore slow to answer:",
    ),
    (
        "ul",
        [
            "How does a player perform for India compared with the IPL or the SMAT?",
            "Who scores fastest in the powerplay, the middle overs or the death overs?",
            "How has a particular batter fared against a particular bowler?",
            "At which position in the batting order has a batter done best?",
            "Is a player in form, and what is a reasonable expectation for the next innings?",
        ],
    ),
    (
        "p",
        "The project answers these questions by giving every player one identity and one consistent "
        "set of statistics across the three competitions, and by stating clearly where the source data "
        "is incomplete.",
    ),
    ("h2", "Scope of the Project"),
    (
        "p",
        "The project covers men's T20 matches only: all IPL and SMAT matches published by Cricsheet, and "
        "every men's T20 international in which India played, including the T20 World Cup. The data "
        "runs from 1 December 2006 to 6 December 2026. The deliverables are an ingestion and database "
        "pipeline, a statistics layer, an interactive dashboard, next-innings forecasting models with "
        "a documented evaluation, and an automated test suite. Live scoring, women's cricket, longer "
        "formats, match-result prediction and team selection advice are outside the scope.",
    ),
    ("h2", "Organisation of the Report"),
    (
        "p",
        "Chapter 2 reviews related work and existing ways of obtaining these statistics. Chapter 3 "
        "states the problem and the objectives, and Chapter 4 the requirements. Chapter 5 describes the "
        "architecture and the database design, and Chapter 6 the implementation of each stage. Chapter 7 "
        "presents the results and the testing. Chapter 8 lists the limitations and future work, and "
        "Chapter 9 concludes the report.",
    ),
    # ------------------------------------------------------------------ 2
    ("ch", "Literature Survey and Existing System"),
    ("h2", "Related Work"),
    (
        "p",
        "Quantitative study of limited-overs cricket is well established. Duckworth and Lewis [@dl] modelled "
        "the run-scoring resources a side has left as a function of overs and wickets remaining. Their "
        "method resets targets in interrupted matches and shows that run scoring depends strongly on the "
        "stage of the innings. Swartz, Gill and Muthukumarana [@swartz] built a ball-by-ball simulator for "
        "one-day internationals in which the outcome of each delivery depends on the batter, the bowler "
        "and the match situation. That work shows the value of delivery-level data over scorecard totals.",
    ),
    (
        "p",
        "For the T20 format, Petersen et al. [@petersen] analysed team performance in the 2008 IPL and found "
        "that run rate and wickets taken in the final six overs were associated with winning, which "
        "supports treating the powerplay, middle and death overs separately. Davis, Perera and Swartz "
        "[@davis] evaluated T20 players through simulation and expressed each player's contribution as an "
        "expected run differential, a single value per player. Lemmer [@lemmer] combined bowling average, "
        "economy and strike rate into one combined bowling rate. Saikia and Bhattacharjee [@saikia] "
        "classified IPL all-rounders with a naive Bayes classifier. Passi and Pandey [@passi] predicted "
        "the runs and wickets of individual players as classes (score ranges) with several classifiers, "
        "of which random forests performed best.",
    ),
    (
        "p",
        "The forecasting part of this project uses gradient boosting, introduced by Friedman [@friedman], "
        "as implemented in scikit-learn [@sklearn]. The models are evaluated with a rolling-origin scheme, "
        "the time-series form of cross-validation in which each test period is forecast only from "
        "data that precedes it [@hyndman].",
    ),
    ("h2", "Existing Systems"),
    (
        "p",
        "Statistics for these players are usually obtained in one of three ways. Public scorecard and "
        "statistics websites present match scorecards and records, organised largely by competition and "
        "season; this project used such scorecards to verify its own figures (Section 7.4). Raw ball-by-ball "
        "files, such as Cricsheet's, contain everything but require programming to use. Published "
        "research models, such as those reviewed above, usually address one question, often for one "
        "format or one season, and are not distributed as tools that others can explore.",
    ),
    ("h2", "Limitations of Existing Approaches"),
    (
        "tab",
        "Comparison of existing approaches with the proposed system",
        ["Aspect", "Scorecard websites", "Raw Cricsheet files", "Research models", "This project"],
        [
            ["Combines IPL, SMAT and India T20Is", "Separately", "Separately", "Rarely", "Yes, one player identity"],
            [
                "Phase and match-up statistics",
                "Limited",
                "Possible with code",
                "Study-specific",
                "Yes, on every player",
            ],
            [
                "Consistent, documented rules",
                "Not visible",
                "Rules left to the user",
                "Per study",
                "Yes, in one module",
            ],
            ["Forecasts with honest evaluation", "No", "No", "Often a single split", "Rolling origin, baselines"],
            ["Interactive and reproducible", "Interactive only", "Reproducible only", "Rarely", "Both"],
        ],
        [24, 17, 17, 17, 25],
    ),
    (
        "p",
        "The gap addressed here is therefore not a new statistic but an integrated, reproducible system: "
        "one database built from open data by tested rules, an interface that answers the common "
        "questions directly, and forecasts whose accuracy is measured against simple baselines and "
        "reported alongside them.",
    ),
    # ------------------------------------------------------------------ 3
    ("ch", "Problem Statement and Objectives"),
    ("h2", "Problem Statement"),
    (
        "p",
        "To design and implement a system that converts the Cricsheet ball-by-ball records of the IPL, the "
        "SMAT and India's men's T20 internationals into a single, validated database. The system must present "
        "consistent player statistics through an interactive web dashboard and give next-innings "
        "forecasts whose accuracy is tested on later seasons and reported openly, together with the "
        "known gaps in the data.",
    ),
    ("h2", "Objectives"),
    (
        "ol",
        [
            "To ingest both Cricsheet CSV layouts for the three competitions, keep only T20Is involving India, "
            "and remove duplicate matches.",
            "To design a normalised relational schema and build it reproducibly, with integrity checks and "
            "no partially written database on failure.",
            "To derive batting, bowling, phase and position statistics from individual deliveries using one "
            "explicit, tested set of cricket rules.",
            "To provide an interactive dashboard covering profiles, comparison, batting, bowling, match-ups, "
            "phases, positions and exploration, with global filters and CSV export.",
            "To train next-innings models for runs, strike rate, wickets and economy, and to evaluate them on "
            "later seasons against simple baselines before using them.",
            "To verify the system with automated tests, including checks against published scorecards.",
        ],
    ),
    ("h2", "Expected Outcome"),
    (
        "p",
        "A working dashboard backed by a reproducible database, a documented forecasting method with "
        "measured accuracy and calibrated ranges, and a test suite that guards the pipeline, the "
        "statistics and the pages.",
    ),
    # ------------------------------------------------------------------ 4
    ("ch", "System Requirements"),
    ("h2", "Functional Requirements"),
    (
        "ul",
        [
            "Read both Cricsheet CSV layouts (modern and legacy), logging unreadable files instead of stopping.",
            "Build the database in one transaction; replace the old one only after the foreign-key check passes.",
            "Filter every page by competition, seasons and Indian players only, and export tables as CSV.",
            "Show next-innings forecasts with calibrated 80 percent ranges, and report how they were tested.",
            "Refresh from Cricsheet without ever replacing working files unless explicitly asked to.",
        ],
    ),
    ("h2", "Non-Functional Requirements"),
    (
        "ul",
        [
            "Correctness and reproducibility: rates from totals, missing when the denominator is zero; "
            "database and models rebuildable from the raw files by scripts.",
            "Performance: cached queries, each cache miss on its own read-only connection.",
            "Usability: responsive desktop and mobile layout, visible keyboard focus, WCAG 2.1 AA contrast, "
            "reduced motion respected; runs on Python 3.10 and 3.14.",
        ],
    ),
    ("h2", "Hardware and Software Requirements"),
    (
        "tab",
        "Hardware and software used for development",
        ["Item", "Specification used in this project"],
        [
            ["Hardware", "Intel Core i5-13450HX (10 cores, 16 threads), 15.7 GB RAM; no special hardware at run time"],
            ["Operating system", "Windows 11 Home (development); Linux on GitHub Actions"],
            ["Language and web framework", "Python 3.10.11 (CI also 3.14); Streamlit 1.65.0 with custom components"],
            ["Data and machine learning", "pandas 2.3.3, NumPy 2.2.6 (2.3.4 on Python 3.11+), scikit-learn 1.7.2"],
            ["Database", "SQLite 3.40.1 (63.9 MB database; 20.2 MB compressed copy for deployment)"],
            ["Front-end build", "Node.js, esbuild 0.24.0, Three.js 0.187.0; bundles committed to the repository"],
            ["Quality tools and client", "pytest, ruff, axe-core; any current desktop or mobile web browser"],
        ],
        [30, 70],
    ),
    # ------------------------------------------------------------------ 5
    ("ch", "System Architecture and Design"),
    ("h2", "Architecture Overview"),
    (
        "p",
        "The system has two parts (Figure {fig:fig_architecture}). An offline pipeline, run by the maintainer, turns "
        "the Cricsheet archives into a SQLite database and trains the forecasting models. A run-time "
        "Streamlit application then serves the dashboard from these two files. The run-time part has "
        "three layers. The presentation layer holds the eleven pages and the custom JavaScript components. "
        "The application layer holds the analytics queries, the cached query runner and the global "
        "filters. The data layer is the read-only database and the saved model bundle.",
    ),
    ("fig", "fig_architecture", "System architecture", 100),
    (
        "p",
        "The run-time application never writes to the database. Each query opens a new read-only "
        "connection, and its result is cached by Streamlit, so concurrent users do not wait for one "
        "another. On a fresh machine, `bootstrap.py` unpacks the compressed copies in `deploy/` before "
        "the first page loads.",
    ),
    ("h2", "Use Case Model"),
    (
        "p",
        "Figure {fig:fig_usecase} shows the two actors. The user or analyst uses the analysis functions of the "
        "dashboard, all of which respect the global filters. The maintainer refreshes the data, retrains "
        "the models and packages the database and model for deployment.",
    ),
    ("h2", "Data Flow"),
    (
        "p",
        "Figure {fig:fig_dfd0} is the context diagram. Cricsheet supplies the archives, the maintainer issues refresh and "
        "training commands, and the user selects players and filters and receives statistics, charts, "
        "forecasts and CSV files. Figure {fig:fig_dfd1} decomposes the system into five processes and three "
        "data stores: the raw CSV folder (D1), the database (D2) and the model bundle (D3).",
    ),
    ("fig", "fig_usecase", "Use case diagram of the system", 64),
    ("fig", "fig_dfd0", "Data flow diagram, level 0 (context diagram)", 80),
    ("fig", "fig_dfd1", "Data flow diagram, level 1", 90),
    ("h2", "Database Design"),
    (
        "p",
        "The schema has eleven tables (Figure {fig:fig_er}). Reference tables hold competitions, teams and players; "
        "a player is identified by the Cricsheet person identifier, so the same player is recognised in "
        "every competition. Match tables hold matches, the players of each match, innings and "
        "deliveries. Three derived tables hold per-innings batting and bowling figures and career totals. "
        "A `meta` table records when and from which download the database was built. Uniqueness "
        "constraints on the source match identifier and on (innings, ball sequence) prevent duplicate imports.",
    ),
    (
        "tab",
        "Row counts of the built database",
        ["Table", "Rows", "Table", "Rows"],
        [
            ["competitions", "3", "innings", "4,756"],
            ["teams", "74", "deliveries", "552,376"],
            ["players", "2,738", "batting_stats", "36,606"],
            ["matches", "2,360", "bowling_stats", "27,889"],
            ["match_players", "52,621", "player_performance", "2,705"],
            ["meta", "7", "", ""],
        ],
        [30, 20, 30, 20],
    ),
    ("fig", "fig_er", "Entity-relationship diagram of the database", 100),
    # ------------------------------------------------------------------ 6
    ("ch", "Methodology and Implementation"),
    ("h2", "Data Acquisition and Ingestion"),
    (
        "p",
        "The source is Cricsheet's `csv2` archives for the IPL, the SMAT and men's T20 internationals, last "
        "downloaded on 16 December 2026. Two file layouts occur. The modern layout stores each match as "
        "a delivery file and a separate information file, while the legacy layout stores both in one "
        "file. The reader converts both into the same in-memory match record. Of the five source "
        "folders (IPL, SMAT, T20I, T20 World Cup and legacy T20I), the three "
        "international folders require India to be one of the teams; for legacy files this is checked "
        "from the header before the whole file is parsed. Matches are deduplicated by Cricsheet match "
        "identifier, so a World Cup match found in two folders is stored once.",
    ),
    ("fig", "fig_build_flow", "Flowchart of the database build", 72),
    (
        "p",
        "As Figure {fig:fig_build_flow} shows, a file that cannot be read is logged and skipped, and so is a match "
        "without exactly two teams. Separate per-match quality checks report, without changing data, "
        "problems such as extras that do not add up, players missing from the playing eleven or a "
        "target that does not equal the first-innings total plus one.",
    ),
    ("h2", "Cricket Rules and Statistics"),
    (
        "p",
        "All statistics come from deliveries through one module of rules, so every page uses the same "
        "definitions. A legal ball is one that is neither a wide nor a no-ball; a batter faces every "
        "ball except wides; the bowler is charged with runs off the bat plus wides and no-balls; and the "
        "bowler is credited only with bowled, caught, caught and bowled, lbw, stumped and hit-wicket "
        "dismissals. Retired hurt and retired not out are not dismissals. Overs 1 to 6 form the powerplay, "
        "7 to 15 the middle overs and 16 to 20 the death overs. Super overs are excluded from player "
        "statistics. Batting position is the order of arrival at the crease. Rates are always computed "
        "from totals, never as averages of per-innings rates:",
    ),
    ("eq", "Strike rate = 100 × runs ÷ balls faced          Batting average = runs ÷ dismissals"),
    ("eq", "Economy = 6 × runs conceded ÷ legal balls          Bowling strike rate = legal balls ÷ wickets"),
    ("eq", "Impact (batting position) = batting average × strike rate ÷ 100"),
    ("h2", "Database Build and Refresh"),
    (
        "p",
        "The build writes all eleven tables to a temporary file inside one transaction and runs SQLite's "
        "foreign-key check. Only then does it replace the database with an atomic file rename, so a failed "
        "build leaves the previous database untouched and a repeated build never creates duplicates. "
        "The refresh pipeline (Figure {fig:fig_refresh}) adds download, safe extraction (archive members with paths "
        "are refused), an integrity check and a comparison with the current database. A refresh that "
        "would remove a match or change existing totals stops. Live files are replaced, with backups, "
        "only when the `--promote` option is given.",
    ),
    ("fig", "fig_refresh", "Stages of the data refresh pipeline", 100),
    ("h2", "Analytics Layer and Dashboard"),
    (
        "p",
        "The 33 public functions in `src/analytics` return pandas DataFrames [@pandas] built with "
        "parameterised SQL; those behind the pages take a filter object (competitions, season range, Indian "
        "players only). A page calls them "
        "through one cached runner, so a repeated request is answered from memory. The interface is "
        "built with Streamlit [@streamlit] multipage navigation. Its visual elements are custom components "
        "written in JavaScript and bundled with esbuild: counters, bar and range charts, ranked lists, "
        "a scatter plot, heat grids and, on the overview page, a stadium scene drawn with Three.js "
        "[@three]. The components keep their DOM between reruns and remove their observers and graphics "
        "contexts when a page is left. Motion is disabled when the user's system requests reduced motion.",
    ),
    ("h2", "Forecasting Model"),
    (
        "p",
        "The forecasting method is shown in Figure {fig:fig_ml_flow}. For every innings, features are computed only "
        "from the player's earlier innings, using cumulative sums shifted by one innings: career rates, "
        "last-ten-innings form, usual and actual batting position, innings count, the recent scoring "
        "environment of the competition, and competition indicators. Players with few innings are shrunk "
        "towards the league average (8 innings, or 60 balls, of prior weight). Four "
        "`HistGradientBoostingRegressor` models [@sklearn], [@friedman] are trained, for runs, strike "
        "rate, wickets and economy, each with a learning rate of 0.05, at most 400 iterations, 31 leaf "
        "nodes, at least 80 samples per leaf, L2 regularisation of 1.0 and early stopping. The final "
        "forecast is a 50/50 blend of the model output and the player's smoothed last-ten-innings form; "
        "the weight was chosen on the 2022 validation season.",
    ),
    ("fig", "fig_ml_flow", "Model training, evaluation and selection", 100),
    (
        "p",
        "Evaluation follows a rolling origin [@hyndman]. For each season Y from 2019 to 2025, the models are trained on "
        "seasons up to Y and tested on season Y + 1, giving test seasons 2020 to 2026. The model is "
        "compared with five baselines: the league average, the smoothed career average, and the last 5, "
        "last 10 and smoothed last 10 innings. The deciding measure is the pre-season error, which "
        "compares the forecast made before a player's first innings of a season with that player's actual "
        "season average. A target uses the model only if this error is lower than that of raw last-ten "
        "form. The 80 percent ranges are learned from the previous season's errors in ten bins of predicted "
        "value, and a range is shown only if its tested coverage is within five points of 80 percent. "
        "The design choices were locked on 16 December 2026.",
    ),
    # ------------------------------------------------------------------ 7
    ("ch", "Results and Testing"),
    ("h2", "Dataset"),
    (
        "tab",
        "Matches in the built database by competition",
        ["Competition", "Matches", "First match", "Last match", "Seasons"],
        [
            ["IPL", "1,243", "18 Apr 2008", "31 May 2026", "19"],
            ["SMAT", "828", "2 Jan 2016", "6 Dec 2026", "10"],
            ["India T20Is (incl. 45 T20 World Cup matches)", "289", "1 Dec 2006", "1 Nov 2026", "36"],
            ["Total", "2,360", "", "", ""],
        ],
        [40, 14, 17, 17, 12],
    ),
    (
        "p",
        "The database holds 552,376 deliveries and 2,738 players, of whom 1,802 are classed as Indian. "
        "Of the 2,360 matches, 2,313 have a winner, 27 were tied and 20 produced no result; 39 were "
        "decided by a rain rule. Twenty people have no Cricsheet identifier and are kept as separate, "
        "flagged players rather than matched by name.",
    ),
    ("h2", "Dashboard"),
    (
        "figgrid",
        [
            ("shot_ov", "(a) Overview"),
            ("shot_prof", "(b) Players: season by season"),
            ("shot_cmp", "(c) Compare"),
            ("shot_mu", "(d) Matchups"),
            ("shot_ph", "(e) Phases"),
            ("shot_ml", "(f) Models: error against error"),
        ],
        "Screenshots of the running dashboard (1440 × 900 viewport, real data)",
    ),
    (
        "p",
        "Figure {fig:grid} shows six pages captured from the running application. The overview (a) leads with "
        "the dataset's scale. The profile (b) shows a player's season-by-season record. The comparison (c) "
        "places two players' figures on shared bars. The match-up page (d) states the head-to-head record "
        "in words and figures, for example V Kohli against SP Narine: 184 runs from 180 balls with four "
        "dismissals. The phases page (e) moves through the twenty overs, and the model page (f) sets each "
        "forecast error against the last-ten-innings baseline. Every page applies the global filters and "
        "offers CSV downloads.",
    ),
    ("h2", "Model Evaluation"),
    (
        "tab",
        "Pooled pre-season mean absolute error, test seasons 2020 to 2026 (lower is better)",
        ["Target", "Player-seasons", "Model (blended)", "Model alone", "Career", "Last 10", "League"],
        [
            ["Runs per innings", "974", "6.346", "6.279", "6.604", "7.686", "8.801"],
            ["Strike rate", "955", "20.344", "19.541", "20.046", "24.255", "23.666"],
            ["Wickets per innings", "774", "0.318", "0.316", "0.318", "0.398", "0.336"],
            ["Economy (runs per over)", "774", "1.047", "1.041", "1.192", "1.254", "1.330"],
        ],
        [24, 13, 14, 13, 12, 12, 12],
    ),
    ("fig", "fig_mae", "Pre-season error of the model compared with two baselines", 90),
    (
        "p",
        "For all four targets the model's pre-season error is lower than last-ten-innings form, by 17.4, "
        "16.1, 20.1 and 16.5 percent respectively, so the decision rule uses the model everywhere. The "
        "comparison with the career average is closer. The model is clearly better for economy (12.2 percent "
        "lower) and slightly better for runs (3.9 percent), level for wickets, and slightly worse for strike "
        "rate (20.344 against 20.046). The model alone scores marginally better than the 50/50 blend on these "
        "pooled seasons. For runs, the Spearman rank correlation between forecast and actual season "
        "averages is 0.649, against 0.548 for last-ten form.",
    ),
    ("fig", "fig_coverage", "Coverage of the 80 percent ranges by test season", 90),
    (
        "p",
        "The calibrated ranges achieved 78.8 percent coverage for runs and 78.4 percent for economy over "
        "13,384 and 10,154 innings, within the five-point tolerance, so they are shown. The wickets range "
        "covered 87.3 percent and is not shown, and no range is shown for strike rate. A second model, "
        "recommending each batter's best position from playing style, chose the actual best position for "
        "31.1 percent of 241 held-out players, against 42.3 percent for the most-used position and 37.1 "
        "percent for a random choice, so it was not adopted; the Positions page shows the historical best. Because the test seasons were examined during design, these scores are somewhat "
        "optimistic. The first season added after 16 December 2026 will be a true holdout.",
    ),
    ("h2", "Testing"),
    (
        "p",
        "The test suite was run on 19 December 2026 with pytest: all 171 tests passed in 42.9 seconds, "
        "with no failures and no skips (the real database was present). The code passed the ruff linter. "
        "GitHub Actions runs the suite on Python 3.10 and 3.14, where tests that need the real database "
        "are skipped.",
    ),
    (
        "tab",
        "Automated tests by area (171 tests, all passing)",
        ["Test file", "Tests", "What is verified"],
        [
            [
                "test_analytics, test_form, test_edge_cases",
                "43",
                "Queries, filters, phases, recent form, zero denominators",
            ],
            ["test_database_build", "9", "Tables and counts, idempotent rebuild, maidens, no-balls, retired hurt"],
            [
                "test_cricsheet_reader, test_dataset_inspection",
                "14",
                "Both CSV layouts, deduplication, file inspection",
            ],
            ["test_known_scorecards", "3", "Figures match published scorecards"],
            [
                "test_machine_learning, test_deploy_model",
                "21",
                "No look-ahead in features, rolling folds, intervals, saved model",
            ],
            [
                "test_refresh, test_bootstrap, test_config",
                "15",
                "Unsafe archives refused, no replacement on failure, paths",
            ],
            ["test_pages, test_charts, test_theme", "66", "Every page renders, CSV columns, contrast, focus, motion"],
        ],
        [38, 9, 53],
    ),
    (
        "p",
        "The known-scorecard tests compare whole-pipeline output with published scorecards [@espn2016]: V Kohli's "
        "2016 IPL season (973 runs in 16 innings, average 81.08, strike rate 152.03, four hundreds), "
        "B McCullum's 158 not out from 73 balls on 18 April 2008, and R Sharma's 118 from 43 balls at "
        "Indore on 22 December 2017. A production-readiness audit on 19 December 2026 also measured the "
        "running application. An axe-core scan found no WCAG 2.1 AA violations on desktop. The 95th-percentile "
        "frame time was within 16.7 ms on every page at full desktop speed, and fifteen CSV "
        "downloads all returned successfully. Two medium-severity accessibility issues remain on mobile "
        "and are listed in Chapter 8.",
    ),
    # ------------------------------------------------------------------ 8
    ("ch", "Limitations and Future Scope"),
    ("h2", "Limitations"),
    (
        "ul",
        [
            "Cricsheet's T20I archive contains no match involving Afghanistan, so India's T20I totals are "
            "lower than official figures. SMAT coverage is incomplete in every season: 2016/17 and 2025/26 "
            "are absent and 2024/25 has eight matches.",
            '"Indian player" is defined by a rule (SMAT or India T20I appearances), not by nationality.',
            "Phases use fixed over numbers, so phase figures in the 39 rain-affected matches are approximate.",
            "Head-to-head and position figures describe what happened; opposition, venue and match situation "
            "are not modelled.",
            "A single T20 innings is highly random. Forecasts are expectations with wide ranges, and their "
            "reported accuracy is somewhat optimistic because the test seasons informed the design.",
            "On mobile, one definition list on the overview page and the sidebar toggle provided by Streamlit "
            "do not fully meet accessibility guidance, and slow processors drop frames on the explorer.",
        ],
    ),
    ("h2", "Future Scope"),
    (
        "ul",
        [
            "Score the forecasts on the first season played after the design lock, as a true holdout.",
            "Add context to match-ups and forecasts: venue, opposition strength and match situation.",
            "Replace fixed phase boundaries with rules that adapt to overs lost in shortened matches.",
            "Add other data sources to fill the Afghanistan and SMAT gaps, keeping the source of every match.",
            "Extend the continuous-integration checks to render every page with the real database.",
            "Cover women's T20 cricket with the same pipeline.",
        ],
    ),
    # ------------------------------------------------------------------ 9
    ("ch", "Conclusion"),
    (
        "p",
        "This project has turned more than half a million recorded deliveries from the IPL, the Syed "
        "Mushtaq Ali Trophy and India's T20 internationals into one consistent database and an eleven-page "
        "dashboard. Every player has one identity across the three competitions, and every statistic is "
        "derived from deliveries by one tested set of cricket rules. The build is transactional and "
        "reproducible, and the refresh pipeline will not replace working files with a worse build.",
    ),
    (
        "p",
        "The forecasting component shows that a gradient-boosted model, used only with information "
        "available before each innings, gives smaller errors than recent form for runs, strike rate, wickets "
        "and economy across seven test seasons. It also shows where the model adds little: its advantage over "
        "a smoothed career average is small for runs and wickets, and absent for strike rate. Ranges are "
        "shown only where their coverage was confirmed. The second model, for batting position, did not beat "
        "simple baselines, so it was not used.",
    ),
    (
        "p",
        "All 171 automated tests pass, including checks against published scorecards, and the application "
        "met the accessibility and frame-time targets measured on desktop. The main limitations come from "
        "gaps in the source data and from the randomness of T20 cricket itself. Scoring the forecasts on "
        "the next unseen season, and adding match context, are the most useful next steps.",
    ),
]

REFERENCES = {
    "cricsheet": 'Cricsheet, "Downloads," cricsheet.org. [Online]. Available: https://cricsheet.org/downloads/ (data downloaded Dec. 16, 2026).',
    "odcby": 'Open Data Commons, "Open Data Commons Attribution License (ODC-By) v1.0." [Online]. Available: https://opendatacommons.org/licenses/by/1-0/',
    "dl": 'F. C. Duckworth and A. J. Lewis, "A fair method for resetting the target in interrupted one-day cricket matches," J. Oper. Res. Soc., vol. 49, no. 3, pp. 220–227, 1998, doi: 10.1057/palgrave.jors.2600524.',
    "swartz": 'T. B. Swartz, P. S. Gill, and S. Muthukumarana, "Modelling and simulation for one-day cricket," Can. J. Statist., vol. 37, no. 2, pp. 143–160, 2009, doi: 10.1002/cjs.10017.',
    "petersen": 'C. Petersen, D. B. Pyne, M. J. Portus, and B. Dawson, "Analysis of Twenty/20 cricket performance during the 2008 Indian Premier League," Int. J. Perform. Anal. Sport, vol. 8, no. 3, pp. 63–69, 2008, doi: 10.1080/24748668.2008.11868448.',
    "davis": 'J. Davis, H. Perera, and T. B. Swartz, "Player evaluation in Twenty20 cricket," J. Sports Anal., vol. 1, no. 1, pp. 19–31, 2015, doi: 10.3233/JSA-150002.',
    "lemmer": 'H. H. Lemmer, "The combined bowling rate as a measure of bowling performance in cricket," S. Afr. J. Res. Sport Phys. Educ. Recreat., vol. 24, no. 2, pp. 37–44, 2002, doi: 10.4314/sajrs.v24i2.25839.',
    "saikia": 'H. Saikia and D. Bhattacharjee, "On classification of all-rounders of the Indian Premier League (IPL): A Bayesian approach," Vikalpa, vol. 36, no. 4, pp. 51–66, 2011, doi: 10.1177/0256090920110404.',
    "passi": 'K. Passi and N. Pandey, "Increased prediction accuracy in the game of cricket using machine learning," Int. J. Data Min. Knowl. Manag. Process, vol. 8, no. 2, pp. 19–36, 2018, doi: 10.5121/ijdkp.2018.8203.',
    "friedman": 'J. H. Friedman, "Greedy function approximation: A gradient boosting machine," Ann. Statist., vol. 29, no. 5, pp. 1189–1232, 2001, doi: 10.1214/aos/1013203451.',
    "sklearn": 'F. Pedregosa et al., "Scikit-learn: Machine learning in Python," J. Mach. Learn. Res., vol. 12, pp. 2825–2830, 2011.',
    "hyndman": "R. J. Hyndman and G. Athanasopoulos, Forecasting: Principles and Practice, 3rd ed. Melbourne, Australia: OTexts, 2021. [Online]. Available: https://otexts.com/fpp3/",
    "pandas": 'W. McKinney, "Data structures for statistical computing in Python," in Proc. 9th Python in Science Conf. (SciPy 2010), Austin, TX, USA, 2010, pp. 56–61, doi: 10.25080/Majora-92bf1922-00a.',
    "streamlit": "Snowflake Inc., Streamlit, version 1.65.0. [Software]. Available: https://streamlit.io",
    "three": "three.js authors, three.js, version 0.187.0. [Software]. Available: https://threejs.org",
    "espn2016": 'ESPNcricinfo, "Indian Premier League 2016" and match scorecards 335982 and 1122730. [Online]. Available: https://www.espncricinfo.com/series/ipl-2016-968923',
}
