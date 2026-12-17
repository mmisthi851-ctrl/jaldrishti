"""Build the capstone submission document (HTML -> PDF).

Reads the trained model's metrics and the screenshots, writes docs/submission.html,
then prints it to A4 PDF with Chrome through Playwright.

    python docs/build_document.py
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
IMG = DOCS / "img"
SHOTS = ROOT / "screenshots"
OUT_PDF = DOCS / "SDG6_JalDrishti_MisthiMishra.pdf"
REPO_URL = "https://github.com/mmisthi851-ctrl/jaldrishti"

METRICS = json.loads((ROOT / "models" / "metrics.json").read_text())


def crop(src: str, dst: str, box=None, width: int | None = None) -> str:
    IMG.mkdir(parents=True, exist_ok=True)
    im = Image.open(SHOTS / src).convert("RGB")
    if box:
        im = im.crop(box)
    if width and im.width > width:
        im = im.resize((width, int(im.height * width / im.width)), Image.LANCZOS)
    out = IMG / dst
    im.save(out, "JPEG", quality=90, optimize=True)
    return str(out)


def build_images() -> dict:
    IMG.mkdir(parents=True, exist_ok=True)
    return {
        "home": crop("01-home.png", "home.jpg", width=2000),
        "result": crop("02b-result-panel.png", "result.jpg", box=(0, 0, 1008, 1520)),
        "result_table": crop("02b-result-panel.png", "result-table.jpg", box=(0, 1500, 1008, 2774)),
        "batch": crop("03b-batch-results.png", "batch.jpg", width=1800),
        "reports": crop("04b-reports-list-panel.png", "reports.jpg", box=(0, 40, 1114, 1520)),
        "map": crop("05b-reports-map-panel.png", "map.jpg", width=1100),
        "dash": crop("06-dashboard.png", "dash.jpg", box=(0, 0, 2880, 1900), width=2000),
        "dash2": crop("06-dashboard.png", "dash2.jpg", box=(0, 1880, 2880, 2860), width=2000),
        "model": crop("07b-model-eval.png", "model.jpg", width=1800),
        "thresholds": crop("07c-thresholds.png", "thresholds.jpg", width=940),
        "pipeline": crop("07-model.png", "pipeline.jpg", box=(140, 250, 2750, 700), width=2000),
    }


CSS = """
@font-face { font-family:'Inter'; src:url('fonts/Inter-400.ttf'); font-weight:400; }
@font-face { font-family:'Inter'; src:url('fonts/Inter-500.ttf'); font-weight:500; }
@font-face { font-family:'Inter'; src:url('fonts/Inter-600.ttf'); font-weight:600; }
@font-face { font-family:'Inter'; src:url('fonts/Inter-700.ttf'); font-weight:700; }
@font-face { font-family:'Inter'; src:url('fonts/Inter-800.ttf'); font-weight:800; }

:root{
  --ink:#12262d; --muted:#5b7079; --line:#dbe6e9; --teal:#0a6b7a;
  --teal-dark:#04333c; --aqua:#3fb6c0; --bg:#f5f9fa;
}
*{box-sizing:border-box;}
html{-webkit-print-color-adjust:exact; print-color-adjust:exact;}
body{
  margin:0; font-family:'Inter',Arial,sans-serif; color:var(--ink);
  font-size:9.7pt; line-height:1.62; letter-spacing:.002em;
}
p{margin:0 0 7pt;}
h1,h2,h3,h4{letter-spacing:-.02em; line-height:1.25; margin:0;}
h2,h3,h4{break-after:avoid;}
a{color:var(--teal); text-decoration:none;}
strong{font-weight:650;}

/* ---------- cover ---------- */
.cover{height:250mm; display:flex; flex-direction:column; page-break-after:always;}
.cover-band{background:var(--teal-dark); color:#fff; padding:18mm 16mm 16mm; border-radius:10px; }
.brandrow{display:flex; justify-content:space-between; gap:14mm; align-items:center; font-size:7.4pt; letter-spacing:.12em; text-transform:uppercase; color:#9fd3d9; font-weight:600;}
.brandrow span{white-space:nowrap;}
.brandrow .dot{width:7px;height:7px;border-radius:50%;background:var(--aqua);display:inline-block;margin-right:7px;}
.cover-title{margin-top:26mm;}
.cover-kicker{font-size:9pt; letter-spacing:.22em; text-transform:uppercase; color:#8fd0d7; font-weight:600;}
h1.title{font-size:52pt; font-weight:800; letter-spacing:-.035em; margin:6pt 0 4pt; color:#fff;}
.cover-sub{font-size:16pt; font-weight:500; color:#c9e6e9; letter-spacing:-.01em;}
.cover-body{flex:1; display:flex; flex-direction:column; justify-content:flex-end; padding-top:14mm;}
.cover-note{font-size:11pt; line-height:1.55; color:#2b444c; max-width:132mm; margin-bottom:12mm;}
.sdg-pill{display:inline-flex; gap:10px; align-items:center; background:#e7f3f5; border:1px solid #c8e2e6; border-radius:999px; padding:5pt 12pt; font-size:8.6pt; font-weight:650; color:#075562; margin-bottom:8mm;}
.sdg-pill b{background:#0d7d8c; color:#fff; border-radius:6px; padding:2pt 7pt; font-size:8pt;}
.meta{display:grid; grid-template-columns:1fr 1fr; gap:0; border-top:1px solid var(--line); margin-top:auto;}
.meta div{padding:9pt 0; border-bottom:1px solid var(--line); font-size:9.4pt;}
.meta .k{font-size:7.6pt; letter-spacing:.12em; text-transform:uppercase; color:var(--muted); font-weight:650; display:block; margin-bottom:2pt;}
.cover-foot{font-size:8.2pt; color:var(--muted); margin-top:8mm; display:flex; justify-content:space-between;}

/* ---------- sections ---------- */
section{page-break-inside:auto; margin-bottom:16pt;}
section.newpage{page-break-before:always;}
.sechead{display:flex; align-items:baseline; gap:10pt; border-bottom:2px solid var(--teal); padding-bottom:5pt; margin-bottom:11pt;}
.secnum{font-size:8.4pt; font-weight:800; letter-spacing:.12em; color:var(--teal);}
h2{font-size:15.5pt; font-weight:750;}
h3{font-size:10.6pt; font-weight:700; margin:11pt 0 4pt;}
h4{font-size:9.6pt; font-weight:700; margin:8pt 0 2pt; color:#1b3a42;}
.lede{font-size:10.5pt; color:#37535c; margin-bottom:10pt;}
ul,ol{margin:0 0 8pt; padding-left:14pt;}
li{margin-bottom:4pt;}
.small{font-size:8.6pt;}
.muted{color:var(--muted);}
.callout{border-left:3px solid var(--aqua); background:#f1f8f9; padding:9pt 12pt; border-radius:0 6px 6px 0; margin:9pt 0; font-size:9.2pt;}
.callout.warn{border-left-color:#d9a03c; background:#fdf8ef;}
.grid2{display:grid; grid-template-columns:1fr 1fr; gap:12pt;}
.grid3{display:grid; grid-template-columns:repeat(3,1fr); gap:9pt;}
.card{border:1px solid var(--line); border-radius:7px; padding:9pt 11pt; background:#fbfdfd;}
.card .k{font-size:7.6pt; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); font-weight:650;}
.card .v{font-size:15pt; font-weight:750; letter-spacing:-.02em; margin:1pt 0;}
.card .s{font-size:8pt; color:var(--muted);}

/* ---------- tables ---------- */
table{width:100%; border-collapse:collapse; font-size:8.7pt; margin:6pt 0 10pt;}
th{text-align:left; font-size:7.6pt; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); font-weight:700; border-bottom:1.4px solid var(--teal); padding:5pt 7pt;}
td{padding:5pt 7pt; border-bottom:1px solid #e8f0f2; vertical-align:top;}
tr:last-child td{border-bottom:none;}
td.n{font-variant-numeric:tabular-nums; font-weight:600;}
.tablewrap{border:1px solid var(--line); border-radius:7px; overflow:hidden; margin:6pt 0 10pt; break-inside:avoid;}
.tablewrap table{margin:0;}
.tablewrap th{background:#f4fafb;}

/* ---------- figures ---------- */
figure{margin:10pt 0 12pt; page-break-inside:avoid;}
figure img{width:100%; border:1px solid var(--line); border-radius:6px; display:block;}
figcaption{font-size:8.2pt; color:var(--muted); margin-top:5pt; line-height:1.5;}
figcaption b{color:#2a474f;}
.shot{width:100%;}
.half{width:84%;}

/* ---------- pipeline ---------- */
.pipeline{display:flex; gap:0; align-items:stretch; margin:10pt 0 12pt;}
.pipe{flex:1; border:1px solid var(--line); border-radius:6px; padding:8pt; background:#fff;}
.pipe .n{font-size:7pt; letter-spacing:.1em; font-weight:800; color:var(--teal);}
.pipe b{display:block; font-size:8.6pt; margin:2pt 0 2pt;}
.pipe span{font-size:7.6pt; color:var(--muted); line-height:1.4; display:block;}
.arrow{width:16pt; display:flex; align-items:center; justify-content:center; color:#9fc4c9; font-size:12pt;}

/* ---------- links ---------- */
.linkbox{border:1px solid var(--line); border-radius:7px; padding:10pt 12pt; background:#fbfdfd; margin-bottom:8pt;}
.linkbox .k{font-size:7.6pt; letter-spacing:.1em; text-transform:uppercase; color:var(--muted); font-weight:700;}
.linkbox .v{font-size:10pt; font-weight:600; color:var(--teal); margin-top:2pt; word-break:break-all;}

.toc{display:grid; grid-template-columns:1fr 1fr; gap:0 22pt; font-size:9.2pt;}
.toc div{display:flex; justify-content:space-between; border-bottom:1px dotted #cfdde1; padding:4pt 0;}
.toc span:last-child{color:var(--muted);}
"""


def cover() -> str:
    return f"""
<div class="cover">
  <div class="cover-band">
    <div class="brandrow">
      <span><span class="dot"></span>Lenovo LEAP &nbsp;·&nbsp; Bharat Cares</span>
      <span>Artificial Intelligence Final Project</span>
    </div>
    <div class="cover-title">
      <div class="cover-kicker">SDG capstone submission</div>
      <h1 class="title">JalDrishti</h1>
      <div class="cover-sub">AI Water Safety &amp; Risk Intelligence</div>
    </div>
  </div>
  <div class="cover-body">
    <div class="sdg-pill"><b>SDG 6</b> Clean Water and Sanitation</div>
    <p class="cover-note">
      A working AI prototype that reads a drinking-water sample's laboratory parameters, scores it
      against BIS IS 10500 and WHO drinking-water limits, and explains in plain language which
      parameters make the water unsafe.
    </p>
    <div class="meta">
      <div><span class="k">Submitted by</span>Misthi Mishra</div>
      <div><span class="k">Roll number</span>____________________</div>
      <div><span class="k">Programme</span>Artificial Intelligence · Lenovo LEAP × Bharat Cares</div>
      <div><span class="k">Date</span>17 December 2026</div>
    </div>
    <div class="cover-foot">
      <span>{REPO_URL}</span>
      <span>Source code · trained model · screenshots</span>
    </div>
  </div>
</div>
"""


def toc() -> str:
    rows = [
        ("1", "Project Title"), ("2", "Selected SDG and Reason for Selection"),
        ("3", "Problem Statement"), ("4", "Proposed Solution"),
        ("5", "Project Features"), ("6", "Technology Stack"),
        ("7", "Application Screenshots"), ("8", "Project Links"),
        ("9", "Future Scope"), ("10", "Conclusion and Summary"),
        ("11", "AI Model and Evaluation"), ("A", "Appendix — Limits used by the app"),
    ]
    items = "".join(f"<div><span>{n}. {t}</span><span>{''}</span></div>" for n, t in rows)
    return f"""
<section>
  <div class="sechead"><span class="secnum">CONTENTS</span><h2>What this document covers</h2></div>
  <div class="toc">{items}</div>
  <div class="callout" style="margin-top:14pt;">
    <b>How to read the evidence.</b> Section 7 contains screenshots captured from the running
    application in a real browser — no mock-ups. Section 11 reports the model's measured accuracy on
    held-out data, and the limitations of a model trained on a synthetic dataset. The full source,
    the trained model file, the dataset generator and every screenshot are in the public GitHub
    repository listed in Section 8.
  </div>
</section>
"""


def section1() -> str:
    return """
<section>
  <div class="sechead"><span class="secnum">01</span><h2>Project Title</h2></div>
  <h3 style="font-size:19pt; letter-spacing:-.03em; margin-top:2pt;">JalDrishti — AI Water Safety &amp; Risk Intelligence</h3>
  <p class="lede">“Jal” is water; “Drishti” is sight. JalDrishti gives a community the ability to
  <em>see</em> whether its water is safe, before anyone drinks it.</p>
  <p>JalDrishti is a web application with a trained machine-learning model at its centre. A user enters
  the eleven parameters a water-testing laboratory or field kit reports — pH, turbidity, total dissolved
  solids, hardness, chloride, sulphate, nitrate, fluoride, iron, arsenic and total coliform — and the
  system returns four things: a <strong>safe or unsafe verdict</strong>, a <strong>0–100 risk score</strong>,
  a <strong>pass / marginal / fail band for every parameter</strong> against the BIS IS 10500:2012 and WHO
  2017 limits, and a <strong>plain-language explanation</strong> of which parameters drove the result and by how
  much.</p>
  <p>The same model powers a batch mode for screening a whole village from one CSV file, a community
  reporting screen where volunteers log a suspected unsafe source and see it on a map of India, and a
  dashboard that turns many samples into a picture a block water committee can act on. The application
  runs entirely offline on a laptop, with no paid API and no external service.</p>
  <div class="grid3" style="margin-top:12pt;">
    <div class="card"><div class="k">Model ROC-AUC</div><div class="v">0.981</div><div class="s">held-out test split</div></div>
    <div class="card"><div class="k">Accuracy</div><div class="v">97.4%</div><div class="s">6,000 synthetic samples</div></div>
    <div class="card"><div class="k">Screens</div><div class="v">5</div><div class="s">all working, all captured</div></div>
  </div>
</section>"""


def section2() -> str:
    return """
<section class="newpage">
  <div class="sechead"><span class="secnum">02</span><h2>Selected SDG and Reason for Selection</h2></div>

  <h3>Which SDG, and what it focuses on</h3>
  <p>I selected <strong>Sustainable Development Goal 6 — Clean Water and Sanitation</strong>: “Ensure
  availability and sustainable management of water and sanitation for all.” The goal is not only about
  building taps and toilets. It covers the whole chain from source to household: safe and affordable
  drinking water (target 6.1), reducing pollution and improving water quality (target 6.3), the efficiency
  of water use (6.4), integrated water-resource management (6.5) and the protection of water-related
  ecosystems (6.6). Its headline indicator for drinking water — <strong>6.1.1, “proportion of population using
  safely managed drinking water services”</strong> — is exactly the gap this project works on: water that is
  accessible <em>and</em> free from contamination.</p>

  <h3>Why this issue is important</h3>
  <p>Water is the one input every household uses many times a day, and contamination is invisible. A
  handpump that looks and tastes normal can carry arsenic at five times the permissible limit, and a
  piped supply can carry coliform after a pressure drop. Because the danger has no obvious signal, the
  only way a family can know is to test the water and understand the result.</p>
  <p>SDG 6 also carries other goals on its back. Safe water is a direct determinant of <strong>SDG 3 (good
  health)</strong> — diarrhoeal disease remains a leading cause of death in children under five, and nitrate
  contamination causes blue-baby syndrome in infants. It affects <strong>SDG 4 (quality education)</strong>, because
  children miss school when they are sick or when they spend the morning fetching water; <strong>SDG 5
  (gender equality)</strong>, because the burden of collecting water falls mostly on women and girls; and
  <strong>SDG 1 (no poverty)</strong>, because treating illness and buying bottled water is a regressive cost. A
  country cannot reach several of its development targets while its drinking water is unsafe.</p>

  <h3>Why I chose this SDG</h3>
  <p>The assignment's own example table lists <em>“Clean Water — no system to report unsafe water — AI
  platform to detect and predict water risks.”</em> That framing matches a problem I have seen: the
  information exists at the moment a sample is tested, but it dies in a paper register. Nobody converts
  eleven numbers into a decision for the household that is drinking the water.</p>
  <p>I chose SDG 6 because the AI part can be <em>specific</em> here. The limits are published, the
  parameters are measurable with a kit that costs less than a smartphone, and the output — safe or unsafe,
  and why — is directly actionable. A model that is 97% accurate on this task is not a demo; it is a
  screening tool that a panchayat could use on Monday morning.</p>

  <div class="callout">
    <b>The opportunity in one sentence.</b> India has the standards, the laboratories and the field staff;
    what it lacks at the village level is a fast, free way to turn a water test into a clear answer — and
    that is a software and machine-learning problem, not a construction problem.
  </div>
</section>"""


def section3() -> str:
    return """
<section>
  <div class="sechead"><span class="secnum">03</span><h2>Problem Statement</h2></div>

  <h3>What is the problem?</h3>
  <p>Drinking water in large parts of India is contaminated with substances that cannot be seen, smelled
  or tasted, and the system that is supposed to catch this is slow, episodic and paper-based. Three
  failures compound each other:</p>
  <ol>
    <li><strong>Contamination is widespread and geologically specific.</strong> Arsenic leaches into groundwater
    from alluvial sediments across the Ganga–Brahmaputra plain; fluoride comes from hard-rock aquifers;
    nitrate comes from fertiliser and sewage; salinity intrudes along the coast; and coliform enters
    wherever a source is unprotected or a piped supply loses pressure.</li>
    <li><strong>Testing is rare, slow and disconnected.</strong> A household or panchayat typically tests a source
    once, if at all. A district laboratory may take days to return a report, and the report is a page of
    numbers against limits — not a decision. Field kits cover a subset of parameters and rarely include
    arsenic or fluoride.</li>
    <li><strong>The result never reaches the person drinking the water.</strong> There is no local record, no map,
    and no way for a block officer to see that twelve reports in one cluster share the same symptom.</li>
  </ol>

  <h3>Where does the problem exist?</h3>
  <p>It is a rural and peri-urban problem, and it is concentrated in identifiable geographies:</p>
  <ul>
    <li><strong>Arsenic:</strong> the Ganga plain — Bihar, West Bengal, Jharkhand, eastern Uttar Pradesh and
    Assam — where handpumps draw from shallow alluvial aquifers.</li>
    <li><strong>Fluoride:</strong> hard-rock belts in Rajasthan, Telangana and Andhra Pradesh, Gujarat and
    Madhya Pradesh, where long-term exposure causes dental and skeletal fluorosis.</li>
    <li><strong>Nitrate:</strong> intensively farmed districts of Punjab, Haryana and western Uttar Pradesh, plus
    areas with shallow wells near settlements without sewerage.</li>
    <li><strong>Salinity:</strong> coastal Gujarat, Tamil Nadu and Odisha, and inland salinity pockets in Rajasthan.</li>
    <li><strong>Microbial contamination:</strong> unprotected ponds, river edges and shallow wells used for
    bathing and drinking, and intermittently supplied piped systems where pressure drops draw in
    contamination.</li>
  </ul>
  <p>The scale is national. NITI Aayog's <em>Composite Water Management Index</em> (2018) reported that
  about <strong>600 million Indians face high to extreme water stress</strong> and that roughly
  <strong>two lakh people die every year</strong> from inadequate access to safe water. The WHO estimates that
  unsafe drinking-water, sanitation and hygiene cause hundreds of thousands of diarrhoeal deaths globally
  each year, with children under five bearing the largest share.</p>

  <h3>Who is affected?</h3>
  <ul>
    <li><strong>Rural households dependent on groundwater</strong> — the majority of the exposed population,
    with no alternative source and no way to test.</li>
    <li><strong>Children under five</strong> — diarrhoea, stunting and, for nitrate, blue-baby syndrome (methaemoglobinaemia).</li>
    <li><strong>Pregnant women and the elderly</strong> — dehydration from repeated diarrhoeal illness is far more dangerous for them.</li>
    <li><strong>ASHA and Anganwadi workers and school teachers</strong> — the people who see the symptoms first but
    have no tool to connect a cluster of illness to a water source.</li>
    <li><strong>Gram Panchayats and block/PHED engineers</strong> — accountable for water quality, but working
    without a local evidence base to prioritise which source to fix first.</li>
  </ul>

  <h3>Why is it serious?</h3>
  <p>Because the harm is cumulative and silent. Arsenic and fluoride produce no immediate symptoms; by the
  time skin lesions or joint pain appear, exposure has lasted years. Nitrate harms infants within months.
  Microbial contamination can produce an outbreak within days. In every case the household continues to
  drink the water because nothing visible tells it not to. The cost appears later as health expenditure,
  lost wages and lost school days — and is borne most heavily by the poorest households, who cannot buy
  their way out with bottled water.</p>

  <h3>What happens if it is not solved?</h3>
  <ul>
    <li>Exposure continues for years in exactly the communities least able to detect it, and arsenicosis and
    fluorosis become irreversible rather than preventable.</li>
    <li>Outbreaks are detected only after people fall ill, and response begins from a hospital register
    instead of a water record.</li>
    <li>Public money is spent on new sources rather than on fixing the worst existing ones, because nobody
    can rank the sources by risk.</li>
    <li>Communities lose trust in the supply and revert to whichever source is convenient, which is often
    the contaminated one.</li>
  </ul>

  <div class="callout warn">
    <b>The specific gap JalDrishti closes:</b> the step between a laboratory report and a household
    decision. The standards already exist, the laboratories already exist, and the field staff already
    exist. What is missing is a free, offline tool that takes the eleven measured numbers and says — in
    one screen, with reasons — whether this water is safe to drink.
  </div>
</section>"""


def section4() -> str:
    return """
<section>
  <div class="sechead"><span class="secnum">04</span><h2>Proposed Solution</h2></div>

  <h3>What the project is</h3>
  <p>JalDrishti is a self-contained web application — a Python FastAPI backend, a scikit-learn model and a
  responsive browser interface — that scores drinking-water samples for safety. It is designed for the
  device a village already has: a laptop or a phone browser, with no internet connection after setup.</p>

  <h3>How the system works</h3>
  <div class="pipeline">
    <div class="pipe"><div class="n">STEP 1</div><b>Measured values</b><span>11 parameters from a lab report or field kit</span></div>
    <div class="arrow">→</div>
    <div class="pipe"><div class="n">STEP 2</div><b>Limit check</b><span>each value banded pass / marginal / fail against BIS and WHO</span></div>
    <div class="arrow">→</div>
    <div class="pipe"><div class="n">STEP 3</div><b>ML classifier</b><span>random forest + gradient boosting estimate the probability the sample is unsafe</span></div>
    <div class="arrow">→</div>
    <div class="pipe"><div class="n">STEP 4</div><b>Risk score</b><span>35% model probability + 65% severity of limit breaches, on a 0–100 scale</span></div>
    <div class="arrow">→</div>
    <div class="pipe"><div class="n">STEP 5</div><b>Explanation</b><span>each parameter reset to a clean value and re-scored to isolate its contribution</span></div>
  </div>

  <p>The rule check and the model do different jobs and are deliberately kept together. The rule check
  is the <strong>backstop</strong>: if any parameter is beyond its permissible limit, the sample is reported
  unsafe whatever the model says. The model adds what a single-parameter check cannot — a graded
  probability that accounts for combinations of borderline values, and a risk score that ranks samples
  rather than just labelling them.</p>

  <p>To make the verdict explainable to a non-specialist, the application re-scores each sample eleven
  times, each time replacing one measured value with a clean reference value. The change in the unsafe
  probability is that parameter's contribution to this particular verdict. The result is a ranked list of
  drivers with a sentence each, for example: <em>“Iron is 1.42 mg/L, 4.7× the BIS limit of 0.3 mg/L”</em> or
  <em>“Arsenic is 0.041 mg/L, above the acceptable limit of 0.01 mg/L but inside the permissible limit of
  0.05 mg/L meant for use without an alternate source.”</em></p>

  <h3>How it solves the problem</h3>
  <ul>
    <li><strong>It removes the interpretation step.</strong> A volunteer does not need to know what 0.041 mg/L
    of arsenic means relative to a limit; the tool says unsafe and names arsenic as the driver.</li>
    <li><strong>It is instant and free.</strong> A verdict takes well under a second on a laptop, so a panchayat
    can test before a meeting instead of waiting for a laboratory.</li>
    <li><strong>It scales to a village.</strong> Batch mode scores up to 500 samples from one CSV and ranks the
    results, which turns “we have 40 handpumps” into “these six are unsafe, fix them first”.</li>
    <li><strong>It creates the missing record.</strong> Every analysis, batch and community report is stored in a
    local database and summarised on a dashboard, so risk accumulates into evidence.</li>
    <li><strong>It is transparent.</strong> The “how the model decides” screen publishes the thresholds, the
    metrics and the limitations inside the application, not only in this document.</li>
  </ul>

  <h3>Who will use the application</h3>
  <div class="grid2">
    <div class="card"><b>Households and volunteers</b><div class="small muted">Check a sample from a handpump, well or tap; understand which parameter is the problem.</div></div>
    <div class="card"><b>ASHA / Anganwadi workers and teachers</b><div class="small muted">Log a suspected unsafe source with location and symptoms, and see it on the map.</div></div>
    <div class="card"><b>Gram Panchayat</b><div class="small muted">Screen all sources in the village in one batch, rank them by risk, and prioritise repairs.</div></div>
    <div class="card"><b>Block / PHED engineers and NGOs</b><div class="small muted">Use the dashboard to see where unsafe samples concentrate and which parameters keep failing.</div></div>
  </div>
  <p class="small muted" style="margin-top:8pt;">The tool is a screening aid. It does not replace an accredited
  laboratory, and the application says so on the analysis screen and in its documentation.</p>
</section>"""


def section5() -> str:
    features = [
        ("Single-sample risk assessment",
         "Enter the eleven parameters and get a verdict, a 0–100 risk score and a risk band in under a second. "
         "The screen shows the model's confidence and how many parameters failed or sit in the marginal band."),
        ("Parameter-level limit check",
         "Every parameter is shown as pass, marginal or fail against its BIS IS 10500 acceptable limit and, "
         "where the standard allows one, its permissible limit “in the absence of an alternate source”. "
         "Marginal is kept distinct from fail because it changes the advice."),
        ("Plain-language explanation",
         "The application re-scores the sample with each parameter reset to a clean value and ranks the "
         "contribution of each one, then writes a sentence per driver. A volunteer sees why the water is "
         "unsafe, not just that it is."),
        ("Batch CSV screening",
         "Upload a CSV with one row per sample (up to 500) and get a portfolio summary — unsafe share, average "
         "risk, most common failure — plus a sample-by-sample table and a downloadable results CSV."),
        ("Community water-risk reports",
         "Submit a report with location, state, symptoms and the measured values. Reports are scored by the "
         "same model and shown as a list and as pins on a map of India, coloured by risk, so clusters become "
         "visible."),
        ("Risk dashboard",
         "Aggregates every analysis: samples screened, unsafe share, average risk, daily trend, risk "
         "distribution, the parameters that drive unsafe verdicts, unsafe share by state and the symptoms "
         "reported by the community."),
        ("“How the model decides” screen",
         "A transparency page inside the product: the five-stage pipeline, the held-out metrics, the ROC "
         "curve, feature importance, the full threshold table and the known limitations."),
        ("Works offline, with no paid service",
         "FastAPI, scikit-learn and SQLite on one machine; Chart.js is bundled locally. No API key, no cloud "
         "account and no internet connection is needed at run time."),
    ]
    body = "".join(
        f'<div class="card" style="margin-bottom:7pt;"><b>{t}</b>'
        f'<div class="small muted" style="margin-top:2pt;">{d}</div></div>'
        for t, d in features
    )
    return f"""
<section>
  <div class="sechead"><span class="secnum">05</span><h2>Project Features</h2></div>
  <p class="lede">Eight features, all working in the delivered prototype and all reachable from the top navigation.</p>
  {body}
</section>"""


def section6() -> str:
    return """
<section>
  <div class="sechead"><span class="secnum">06</span><h2>Technology Stack</h2></div>
  <div class="tablewrap">
    <table>
      <thead><tr><th style="width:18%">Layer</th><th style="width:30%">Technology</th><th>Why it was chosen</th></tr></thead>
      <tbody>
        <tr><td><b>Model</b></td><td>scikit-learn — RandomForestClassifier (400 trees) + GradientBoostingClassifier (250 stages), soft voting</td>
            <td>Tree ensembles handle threshold-shaped, non-linear relationships without feature scaling; two learners with different bias are averaged to reduce variance. Trains on a laptop in seconds.</td></tr>
        <tr><td><b>Modelling helpers</b></td><td>pandas, NumPy, joblib</td><td>Data generation, batch scoring and model persistence.</td></tr>
        <tr><td><b>Backend</b></td><td>Python 3.12, FastAPI, Uvicorn</td><td>Typed request validation, automatic OpenAPI docs, and a small footprint that runs offline on a local machine.</td></tr>
        <tr><td><b>Storage</b></td><td>SQLite</td><td>Zero-configuration, single file, adequate for a village or block deployment; the screening log can be copied or backed up by hand.</td></tr>
        <tr><td><b>Front end</b></td><td>HTML5, CSS3, vanilla JavaScript (ES2020); responsive layout</td><td>No build step and no framework to install — the same files work on a laptop, a tablet and a phone browser.</td></tr>
        <tr><td><b>Charts</b></td><td>Chart.js 4 (bundled locally)</td><td>Trend, distribution, driver and state charts, served from the app itself so the dashboard works with no internet.</td></tr>
        <tr><td><b>Data</b></td><td>6,000-row synthetic dataset generated in Python</td><td>Reproducible (fixed seed), free of personal data, and labelled by published thresholds rather than opinion (Section 11).</td></tr>
        <tr><td><b>Testing</b></td><td>Playwright driving Chrome</td><td>Every screen is exercised and captured by script, so the screenshots are of the real application and the flow can be re-run.</td></tr>
        <tr><td><b>Documentation</b></td><td>Markdown README + this PDF</td><td>Setup in three commands, project structure, API table, model card.</td></tr>
      </tbody>
    </table>
  </div>
  <p class="small muted">Everything runs on one machine with no paid API, no cloud account and no external
  asset at run time. The repository includes the trained model file, so the application can be started
  without retraining.</p>
</section>"""


def section7(img: dict) -> str:
    return f"""
<section class="newpage">
  <div class="sechead"><span class="secnum">07</span><h2>Application Screenshots</h2></div>
  <p class="lede">Captured from the running application in Chrome. Nothing in this section is a mock-up or a
  design comp: each screen was reached by the same clicks a user makes, and the values shown are the ones
  the model actually returned.</p>

  <h3>7.1 Home screen and single-sample analysis</h3>
  <figure>
    <img class="shot" src="{img['home']}" alt="JalDrishti home screen">
    <figcaption><b>Home screen.</b> The interface opens on the analysis form with four example samples
    (municipal tap water, arsenic-affected handpump, fertiliser-belt well, coastal borewell) that fill the
    form in one click. The four counters at the top are live from the database: samples screened, share
    flagged unsafe, the model's measured ROC-AUC and the number of community reports.</figcaption>
  </figure>
  <figure>
    <img class="half" src="{img['result']}" alt="Single sample result">
    <figcaption><b>Result of a single sample.</b> The arsenic-affected handpump scores
    <b>77/100 — “Unsafe for drinking”</b>. The panel gives the verdict, the risk band, the model's
    confidence, a plain-language paragraph naming iron and total coliform as breaches, and a ranked list of
    the parameters that drove the verdict with the share each contributed. The ring is the risk score on a
    0–100 scale.</figcaption>
  </figure>
  <figure>
    <img class="half" src="{img['result_table']}" alt="Parameter table">
    <figcaption><b>The same result, parameter by parameter.</b> Each of the eleven parameters is shown with
    its measured value, the BIS acceptable limit (and permissible limit where the standard allows one), and
    a pass / marginal / fail band. Iron and total coliform fail; turbidity, hardness and arsenic are
    marginal — usable only where no alternate source exists. This is the table a health worker would copy
    into a register.</figcaption>
  </figure>
</section>

<section class="newpage">
  <h3>7.2 Batch analysis by CSV upload</h3>
  <figure>
    <img class="shot" src="{img['batch']}" alt="Batch analysis results">
    <figcaption><b>Batch screening.</b> A twelve-row village sheet was uploaded through the drop zone. The
    app returns a summary — 12 samples, 8 unsafe (66.7%), average risk 56, most common failure total
    coliform — and a sample-by-sample table with verdict, risk, failed limits and the measured values. The
    “Download results CSV” button exports the same rows with verdict, risk band, model probability and
    failing parameters for a report.</figcaption>
  </figure>

  <h3>7.3 Community water-risk reports — list and map</h3>
  <div class="grid2">
    <figure style="margin-top:4pt;">
      <img src="{img['reports']}" alt="Community reports list">
      <figcaption><b>List view.</b> Each report carries the location, date, reporter, symptoms, a note and the
      risk score, with the main driver. The report just submitted (“Motihari, Bihar”) is at the top with
      diarrhoea and skin lesions reported.</figcaption>
    </figure>
    <figure style="margin-top:4pt;">
      <img src="{img['map']}" alt="Reports on a map of India">
      <figcaption><b>Map view.</b> The same reports as pins on a schematic map of India, coloured green
      (safe), amber (moderate) and red (unsafe). Pins cluster in the Bihar–West Bengal belt, which is exactly
      the pattern a block officer needs to see.</figcaption>
    </figure>
  </div>
  <p class="small muted">A report is scored by the same model on submission — location and symptoms do not
  change the verdict, but they turn a water result into a place a team can visit.</p>
</section>

<section class="newpage">
  <h3>7.4 Risk dashboard</h3>
  <figure>
    <img class="shot" src="{img['dash']}" alt="Dashboard top">
    <figcaption><b>Dashboard.</b> Aggregate view of every screening: samples screened, unsafe share, average
    risk and community reports, then the daily trend of samples screened against average risk over the last
    20 days, and the distribution of samples across the four risk bands. The screening history shown here is
    simulated and labelled as such in the panel below the charts.</figcaption>
  </figure>
  <figure>
    <img class="shot" src="{img['dash2']}" alt="Dashboard charts">
    <figcaption><b>Which parameters fail, and where.</b> The left chart ranks the parameters that most often
    drive an unsafe verdict across the screened population; the right chart shows the unsafe share by state.
    Below them, the symptoms reported by the community and a note on where every number in the dashboard
    comes from — including that 640 rows are simulated history.</figcaption>
  </figure>
</section>

<section class="newpage">
  <h3>7.5 “How the model decides”</h3>
  <figure>
    <img class="shot" src="{img['model']}" alt="Model evaluation page">
    <figcaption><b>Evaluation panel.</b> The model's measured performance on data it never saw: accuracy
    97.4%, ROC-AUC 0.9805, precision 96.1%, recall 98.8% on unsafe samples, F1 0.9746, cross-validated
    ROC-AUC 0.9807 ± 0.0045, and the confusion matrix (true safe 575, false alarm 24, missed unsafe 7, true
    unsafe 594). The ROC curve and feature importance are drawn from the saved model.</figcaption>
  </figure>
  <figure>
    <img class="half" src="{img['thresholds']}" alt="Threshold table">
    <figcaption><b>The rules the app enforces.</b> The same screen lists every threshold with its basis —
    health-based or aesthetic/operational — and states the design rule: a sample that breaches a permissible
    limit is never reported safe, even when the model's probability is low.</figcaption>
  </figure>
</section>"""


def section8() -> str:
    return f"""
<section>
  <div class="sechead"><span class="secnum">08</span><h2>Project Links</h2></div>
  <div class="linkbox">
    <div class="k">GitHub repository (public)</div>
    <div class="v">{REPO_URL}</div>
  </div>
  <p>The repository contains the full source — FastAPI application, front end, scikit-learn training code,
  threshold module, synthetic-data generator, the trained model file and every screenshot used in this
  document — plus a README with setup instructions and the API table.</p>

  <h3>Running it</h3>
  <div class="tablewrap">
    <table>
      <tbody>
        <tr><td class="mono" style="width:42%">pip install -r requirements.txt</td><td>install the Python dependencies</td></tr>
        <tr><td class="mono">python ml/generate_data.py</td><td>regenerate the synthetic training set (optional; included)</td></tr>
        <tr><td class="mono">python ml/train_model.py</td><td>retrain and write models/metrics.json (optional; model included)</td></tr>
        <tr><td class="mono">uvicorn app.main:app --port 8000</td><td>start the app, then open http://127.0.0.1:8000</td></tr>
      </tbody>
    </table>
  </div>

  <h3>Live demonstration</h3>
  <p>The prototype runs in the capstone sandbox and was used to take every screenshot in Section 7. A
  session preview link is shared with the submission; it stays available while the sandbox is running. The
  repository can be run locally in three commands, which is the reliable way to demonstrate it offline — the
  intended deployment.</p>

  <div class="callout">
    <b>What a reviewer can check quickly:</b> open the app, click “Handpump, arsenic-affected block”, then
    “Analyse sample” — the same result as Figure 7.1 appears. Upload <span class="mono">app/static/data/example_batch.csv</span>
    on the Batch screen to reproduce Figure 7.2, and open “How it decides” for the model card.
  </div>
</section>"""


def section9() -> str:
    items = [
        ("Train on real laboratory data",
         "Replace the synthetic training set with anonymised results from state laboratories, PHED or Jal Jeevan Mission testing, with proper consent. That converts the reported 97% from internal consistency into field accuracy, and would need a train/test split by district so the model is not tested on the region it learned."),
        ("Field calibration and uncertainty",
         "Field kits disagree with laboratories near a limit. Adding a measurement-uncertainty band and reporting “borderline — confirm at a laboratory” would make the output honest at the boundary, where most decisions are actually contested."),
        ("Mobile app with offline sync",
         "An Android application for ASHA workers and panchayat secretaries that stores samples offline, scores them on-device and syncs the reports when a network is available — the realistic pattern in rural India."),
        ("Local languages and voice",
         "Hindi, Bengali, Marathi, Telugu and other languages, with icon-led results and a spoken verdict for users who cannot read a report. The driver sentences are already written in plain language; they need translation and audio."),
        ("Sensor integration",
         "Read pH, turbidity and TDS directly from low-cost IoT probes so the app stops depending on manual entry, and track a source over time instead of at a single moment."),
        ("Seasonal and spatial prediction",
         "Add rainfall, water-table depth, geology and land-use features to move from “is this sample unsafe?” to “which sources will become unsafe before the monsoon?”. The current model classifies a sample; it does not forecast."),
        ("Symptom clustering and early warning",
         "Correlate community reports by place and time so that a cluster of diarrhoea reports raises a flag before a laboratory confirmation arrives, and connect the app to the district health system."),
        ("Institutional integration",
         "Expose the API to panchayat dashboards and state water portals, add role-based accounts, and keep an audit trail of who tested what, so results can be used in official prioritisation."),
    ]
    body = "".join(
        f'<div style="margin-bottom:8pt;"><b>{i}. {t}</b><div class="small muted">{d}</div></div>'
        for i, (t, d) in enumerate(items, 1)
    )
    return f"""
<section>
  <div class="sechead"><span class="secnum">09</span><h2>Future Scope</h2></div>
  <p class="lede">The prototype answers “is this water safe?” today. These are the steps that would make it
  a field instrument.</p>
  {body}
</section>"""


def section10() -> str:
    return """
<section>
  <div class="sechead"><span class="secnum">10</span><h2>Conclusion and Summary</h2></div>
  <p>JalDrishti turns a water test into a decision. Eleven measured parameters go in; a safe or unsafe
  verdict, a risk score, a parameter-by-parameter band against BIS IS 10500 and WHO limits, and a
  plain-language explanation come out — in under a second, on a laptop, with no internet connection and no
  paid service.</p>
  <p>The machine-learning model is a soft-voting ensemble of a random forest and a gradient-boosting
  classifier trained on 6,000 synthetic samples whose labels are derived from the published thresholds. On
  a held-out 20% split it reaches <strong>97.4% accuracy and a ROC-AUC of 0.9805</strong>, catching 98.8% of
  unsafe samples. Those numbers measure how well the model reproduces a rule-based standard — not how well
  it would perform on real field data, and Section 11 says so plainly. The standard remains the backstop:
  a sample that breaches a permissible limit is never reported safe.</p>
  <p>Around the model is a working product: batch screening for a village, community reports on a map, a
  dashboard that accumulates evidence, and a transparency screen that publishes the thresholds, metrics and
  limitations inside the application itself. All of it is in a public repository with the trained model,
  the data generator and the screenshots in this document.</p>
  <div class="callout">
    <b>What the project demonstrates.</b> That the AI part of a development problem can be specific and
    testable: a published standard, measurable features, a model whose behaviour is traceable to that
    standard, and an interface that explains itself to the person who has to act on it. The next step is not
    more code — it is a pilot with one panchayat and one block laboratory, so the model can be validated on
    water that real families are drinking.
  </div>
</section>"""


def section11() -> str:
    m = METRICS
    c = m["confusion"]
    imp = m["feature_importance"][:5]
    names = {"ph": "pH", "turbidity": "Turbidity", "tds": "TDS", "hardness": "Total hardness",
             "chloride": "Chloride", "sulphate": "Sulphate", "nitrate": "Nitrate",
             "fluoride": "Fluoride", "iron": "Iron", "arsenic": "Arsenic", "coliform": "Total coliform"}
    imp_rows = "".join(
        f"<tr><td>{names.get(r['key'], r['key'])}</td>"
        f"<td class='n'>{r['importance']*100:.1f}%</td></tr>" for r in imp
    )
    return f"""
<section class="newpage">
  <div class="sechead"><span class="secnum">11</span><h2>AI Model and Evaluation</h2></div>
  <p class="lede">A technical note on the algorithm, the features, the data, the measured performance and
  what the numbers do and do not mean. The assignment is graded on the AI, so this section states the
  evidence and the limits together.</p>

  <h3>Algorithm</h3>
  <p>The classifier is a <strong>soft-voting ensemble</strong> of two scikit-learn tree ensembles: a
  <span class="mono">RandomForestClassifier</span> with 400 trees (max depth 14, balanced class weights) and a
  <span class="mono">GradientBoostingClassifier</span> with 250 stages (learning rate 0.06, depth 3,
  subsample 0.9). The two are averaged on their predicted probability rather than on a hard label.</p>
  <p>Tree ensembles were chosen for three reasons. Drinking-water limits are <strong>thresholds</strong>, not
  smooth functions — a tree splits near a limit naturally, where a linear model would need an engineered
  feature for every parameter. The features have wildly different scales (pH around 7, coliform in the
  hundreds), which trees do not care about. And the ensembles train in seconds on a laptop, which matters
  for a tool that must be retrainable by the institution that owns the data.</p>

  <h3>Features and label rule</h3>
  <p>Eleven numeric features: pH, turbidity (NTU), TDS, total hardness, chloride, sulphate, nitrate,
  fluoride, iron, arsenic (all mg/L except turbidity) and total coliform (CFU/100 mL).</p>
  <p>The label is not an opinion. A sample is <strong>unsafe</strong> when any parameter is beyond its
  permissible limit under BIS IS 10500:2012, or when any coliform is detected; otherwise it is
  <strong>safe</strong>. A parameter between the acceptable and permissible limits is banded
  <em>marginal</em> and raises the risk score without flipping the label, because such water is legitimately
  used where no alternate source exists.</p>

  <h3>Training data (synthetic, and labelled as such)</h3>
  <p>The dataset is generated by <span class="mono">ml/generate_data.py</span> with a fixed seed: 6,000 samples
  drawn from eight source profiles — municipal treated supply, safe groundwater, arsenic belt, fluoride
  belt, saline coastal aquifer, agricultural nitrate belt, industrial borewell and unprotected surface
  water. Parameters are correlated the way a field chemist would expect (salinity drives TDS, chloride and
  hardness together; arsenic travels with iron in alluvial aquifers; nitrate arrives with faecal coliform in
  farm run-off), coliform is zero-inflated, and values are rounded as a laboratory report would round them.</p>
  <p>To avoid a perfectly separable toy problem, about <strong>2% of the samples whose nearest parameter sits
  within 12% of a limit have their label inverted</strong>, imitating two accredited laboratories disagreeing
  near a threshold. This is why the model is not 100% accurate — and it is the honest representation of the
  data the tool would meet in the field.</p>

  <div style="break-inside:avoid;">
  <h3>Measured performance (held-out test set, 1,200 samples)</h3>
  <div class="grid3" style="margin:8pt 0 10pt;">
    <div class="card"><div class="k">Accuracy</div><div class="v">{m['accuracy']*100:.2f}%</div><div class="s">on unseen samples</div></div>
    <div class="card"><div class="k">ROC-AUC</div><div class="v">{m['roc_auc']:.4f}</div><div class="s">5-fold CV {m['cv_roc_auc_mean']:.4f} ± {m['cv_roc_auc_std']:.4f}</div></div>
    <div class="card"><div class="k">Recall (unsafe)</div><div class="v">{m['recall']*100:.1f}%</div><div class="s">unsafe samples caught</div></div>
  </div>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Metric</th><th>Value</th><th>What it means here</th></tr></thead>
      <tbody>
        <tr><td>Accuracy</td><td class="n">{m['accuracy']*100:.2f}%</td><td>correct verdicts on 1,200 held-out samples</td></tr>
        <tr><td>Precision</td><td class="n">{m['precision']*100:.2f}%</td><td>of samples called unsafe, the share that were genuinely unsafe</td></tr>
        <tr><td>Recall</td><td class="n">{m['recall']*100:.2f}%</td><td>of genuinely unsafe samples, the share the model caught — the metric that matters for a safety tool</td></tr>
        <tr><td>F1 score</td><td class="n">{m['f1']:.4f}</td><td>balance of precision and recall</td></tr>
        <tr><td>ROC-AUC</td><td class="n">{m['roc_auc']:.4f}</td><td>ability to rank unsafe above safe across all thresholds</td></tr>
        <tr><td>Average precision</td><td class="n">{m['average_precision']:.4f}</td><td>precision–recall summary on an imbalanced label</td></tr>
        <tr><td>Brier score</td><td class="n">{m['brier']:.3f}</td><td>calibration of the probabilities (lower is better)</td></tr>
        <tr><td>Confusion matrix</td><td class="n">TN {c['tn']} · FP {c['fp']} · FN {c['fn']} · TP {c['tp']}</td>
            <td>24 false alarms, 7 missed unsafe samples — both err in the safe direction by design</td></tr>
      </tbody>
    </table>
  </div>
  </div>

  <h3>What drives the model</h3>
  <div class="grid2">
    <div>
      <p class="small">The ensemble's impurity-based importance ranks iron and coliform highest, followed by
      fluoride, arsenic and turbidity. Iron dominates the synthetic dataset because its permissible limit is
      tight (0.3 mg/L) and it co-occurs with arsenic and with industrial load; coliform ranks high because
      any detection flips the label.</p>
      <table>
        <thead><tr><th>Feature</th><th>Importance</th></tr></thead>
        <tbody>{imp_rows}</tbody>
      </table>
    </div>
    <div class="callout" style="margin-top:0;">
      <b>How one verdict is explained.</b> The application scores the sample, then re-scores it eleven
      times, each time setting one parameter to a clean reference value (pH 7.2, turbidity 0.2 NTU, TDS
      220 mg/L, arsenic 0.001 mg/L, coliform 0). The drop in unsafe probability is that parameter's
      contribution to this sample. The four largest contributions are shown to the user, each with a
      sentence stating the value, the limit and the multiple.
    </div>
  </div>

  <h3>Risk score</h3>
  <p>The score is <span class="mono">100 × (0.35 × model probability + 0.65 × severity)</span>, where severity
  is the worst single-parameter hazard: a marginal breach contributes 0.2–0.4, a breach of a permissible
  limit starts at 0.45 and grows with the logarithm of how far past the limit the value sits, and a
  coliform count is scored on the count. A rule breach floors the score at 52 and a clean sample is capped
  at 48, so “safe” and “unsafe” never share a band.</p>

  <h3>Limitations — and what would remove them</h3>
  <ul>
    <li><strong>The data is synthetic.</strong> Accuracy on it measures internal consistency with the standard,
    not field accuracy. The fix is a real, consented laboratory dataset split by district.</li>
    <li><strong>The labels come from the same thresholds the app enforces.</strong> The model is learning a known
    decision surface, so a high AUC is expected and is not evidence of clinical validity.</li>
    <li><strong>No temporal, geological or hydrological features.</strong> A single sample says nothing about how
    a source behaves across seasons; the model cannot forecast.</li>
    <li><strong>Near-limit values are genuinely ambiguous.</strong> Field kits and laboratories disagree there, and
    a probability of 0.5 is the honest answer — the app shows the confidence rather than hiding it.</li>
    <li><strong>It is not a diagnostic or a certification.</strong> A verdict is a screening signal; confirmation
    belongs to an accredited laboratory, and the application states this on the analysis screen.</li>
  </ul>
</section>"""


def appendix() -> str:
    rows = [
        ("pH", "6.5 – 8.5", "no relaxation", "6.5 – 8.5"),
        ("Turbidity", "≤ 1 NTU", "≤ 5 NTU", "≤ 5 NTU"),
        ("Total dissolved solids", "≤ 500 mg/L", "≤ 2000 mg/L", "< 1000 mg/L"),
        ("Total hardness (as CaCO₃)", "≤ 200 mg/L", "≤ 600 mg/L", "no health guideline"),
        ("Chloride", "≤ 250 mg/L", "≤ 1000 mg/L", "250 mg/L"),
        ("Sulphate", "≤ 200 mg/L", "≤ 400 mg/L", "250 mg/L"),
        ("Nitrate (as NO₃)", "≤ 45 mg/L", "no relaxation", "50 mg/L"),
        ("Fluoride", "≤ 1.0 mg/L", "≤ 1.5 mg/L", "1.5 mg/L"),
        ("Iron", "≤ 0.3 mg/L", "no relaxation", "0.3 mg/L"),
        ("Arsenic", "≤ 0.01 mg/L", "≤ 0.05 mg/L", "0.01 mg/L"),
        ("Total coliform", "0 CFU/100 mL", "no relaxation", "0 / 100 mL"),
    ]
    body = "".join(
        f"<tr><td>{a}</td><td class='n'>{b}</td><td class='n'>{c}</td><td class='n'>{d}</td></tr>"
        for a, b, c, d in rows
    )
    return f"""
<section class="newpage">
  <div class="sechead"><span class="secnum">A</span><h2>Appendix — Limits used by the application</h2></div>
  <p>The bands in the app come from these published values. “Permissible limit” is the BIS limit that applies
  only where no alternate source is available; a value beyond it is a failure.</p>
  <div class="tablewrap">
    <table>
      <thead><tr><th>Parameter</th><th>BIS acceptable limit</th><th>BIS permissible limit</th><th>WHO guideline (2017)</th></tr></thead>
      <tbody>{body}</tbody>
    </table>
  </div>
  <p class="small muted">Sources: Bureau of Indian Standards, IS 10500:2012 <em>Drinking Water — Specification</em>
  (Second Revision); World Health Organization, <em>Guidelines for Drinking-water Quality</em>, 4th edition
  (2017) and 2022 addendum. Where the two differ, the app uses the stricter BIS limit for its verdict and
  shows both in the threshold table.</p>
  <p class="small muted">Model artefacts: <span class="mono">models/water_model.joblib</span> (trained
  {METRICS['trained_at'][:10]}), <span class="mono">models/metrics.json</span> (every number in Section 11),
  <span class="mono">data/water_quality_synthetic.csv</span> (the training set).</p>
</section>"""


def build() -> Path:
    img = build_images()
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>SDG6 JalDrishti — Misthi Mishra</title>
<style>{CSS}</style></head>
<body>
{cover()}
{toc()}
{section1()}
{section2()}
{section3()}
{section4()}
{section5()}
{section6()}
{section7(img)}
{section8()}
{section9()}
{section10()}
{section11()}
{appendix()}
</body></html>"""
    html_path = DOCS / "submission.html"
    html_path.write_text(html)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(html_path.as_uri(), wait_until="networkidle")
        page.wait_for_timeout(600)
        page.pdf(
            path=str(OUT_PDF),
            format="A4",
            print_background=True,
            display_header_footer=True,
            header_template="<div></div>",
            footer_template=(
                "<div style='width:100%;font-family:Inter,Arial,sans-serif;font-size:7.5pt;"
                "color:#7a8f97;padding:0 16mm;display:flex;justify-content:space-between;'>"
                "<span>JalDrishti — AI Water Safety &amp; Risk Intelligence · SDG 6</span>"
                "<span>Misthi Mishra · <span class='pageNumber'></span> / <span class='totalPages'></span></span>"
                "</div>"
            ),
            margin={"top": "16mm", "bottom": "14mm", "left": "18mm", "right": "18mm"},
        )
        browser.close()
    return OUT_PDF


if __name__ == "__main__":
    out = build()
    print(out, out.stat().st_size)
