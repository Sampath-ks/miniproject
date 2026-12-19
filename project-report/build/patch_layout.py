"""One-off layout edits to content.py (kept for the record of what changed)."""
p = "content.py"
t = open(p, encoding="utf-8").read()
uc = '''    ("fig", "fig_usecase", "Use case diagram of the system", 78),
    ("p", "Figure {fig:fig_usecase} summarises the interactions the objectives lead to. The user or analyst uses "
          "the eleven analysis functions of the dashboard. The maintainer refreshes the data, retrains the "
          "models and packages the database and model for deployment."),
'''
assert uc in t
t = t.replace(uc, "")
new_uc = '''    ("h2", "Use Case Model"),
    ("p", "Figure {fig:fig_usecase} shows the two actors. The user or analyst uses the analysis functions of the "
          "dashboard, all of which respect the global filters. The maintainer refreshes the data, retrains "
          "the models and packages the database and model for deployment."),
    ("fig", "fig_usecase", "Use case diagram of the system", 62),
'''
anchor = '    ("h2", "Data Flow"),\n'
t = t.replace(anchor, new_uc + anchor)

# Chapter 4: tighter
a = t.index('    ("h2", "Functional Requirements"),')
b = t.index('    # ------------------------------------------------------------------ 5')
t = t[:a] + '''    ("h2", "Functional Requirements"),
    ("ul", ["Read both Cricsheet CSV layouts (modern and legacy), logging unreadable files instead of stopping.",
            "Build the database in one transaction; replace the old one only after the foreign-key check passes.",
            "Filter every page by competition, seasons and Indian players only, and export tables as CSV.",
            "Show next-innings forecasts with calibrated 80 percent ranges, and report how they were tested.",
            "Refresh from Cricsheet without ever replacing working files unless explicitly asked to."]),
    ("h2", "Non-Functional Requirements"),
    ("ul", ["Correctness and reproducibility: rates from totals, missing when the denominator is zero; "
            "database and models rebuildable from the raw files by scripts.",
            "Performance: cached queries, each cache miss on its own read-only connection.",
            "Usability: responsive desktop and mobile layout, visible keyboard focus, WCAG 2.1 AA contrast, "
            "reduced motion respected; runs on Python 3.10 and 3.14."]),
    ("h2", "Hardware and Software Requirements"),
    ("tab", "Hardware and software used for development",
     ["Item", "Specification used in this project"],
     [["Hardware", "Intel Core i5-13450HX (10 cores, 16 threads), 15.7 GB RAM; no special hardware at run time"],
      ["Operating system", "Windows 11 Home (development); Linux on GitHub Actions"],
      ["Language and web framework", "Python 3.10.11 (CI also 3.14); Streamlit 1.65.0 with custom components"],
      ["Data and machine learning", "pandas 2.3.3, NumPy 2.2.6 (2.3.4 on Python 3.11+), scikit-learn 1.7.2"],
      ["Database", "SQLite 3.40.1 (61 MB database; 20 MB compressed copy for deployment)"],
      ["Front-end build", "Node.js, esbuild 0.24.0, Three.js 0.187.0; bundles committed to the repository"],
      ["Quality tools and client", "pytest, ruff, axe-core; any current desktop or mobile web browser"]],
     [30, 70]),

''' + t[b:]

for a_, b_ in [('"System architecture", 100)', '"System architecture", 88)'),
               ('"Data flow diagram, level 0 (context diagram)", 80)', '"Data flow diagram, level 0 (context diagram)", 66)'),
               ('"Data flow diagram, level 1", 92)', '"Data flow diagram, level 1", 80)'),
               ('"Entity-relationship diagram of the database", 100)', '"Entity-relationship diagram of the database", 94)'),
               ('"Flowchart of the database build", 78)', '"Flowchart of the database build", 60)'),
               ('"Model training, evaluation and selection", 100)', '"Model training, evaluation and selection", 90)'),
               ('"Pre-season error of the model compared with two baselines", 100)', '"Pre-season error of the model compared with two baselines", 82)'),
               ('"Coverage of the 80 percent ranges by test season", 100)', '"Coverage of the 80 percent ranges by test season", 82)')]:
    assert a_ in t, a_
    t = t.replace(a_, b_)
open(p, "w", encoding="utf-8").write(t)
print("ok")
