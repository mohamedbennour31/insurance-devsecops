from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Tendanz Insurance Quote Platform", version="2.0.0")

# In-memory store (resets on restart)
QUOTES_DB: dict[str, "QuoteResponse"] = {}

PROMO_CODES = {
    "SAFE10": 0.10,
    "TENDANZ15": 0.15,
    "ECO5": 0.05,
}


class CoverageTier(str, Enum):
    basic = "basic"
    standard = "standard"
    premium = "premium"


class VehicleType(str, Enum):
    sedan = "sedan"
    suv = "suv"
    hatchback = "hatchback"
    electric = "electric"
    sports = "sports"


class QuoteRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=80)
    driver_age: int = Field(..., ge=18, le=100)
    years_licensed: int = Field(..., ge=0, le=80)
    car_make_model: str = Field(..., min_length=2, max_length=60)
    vehicle_type: VehicleType = VehicleType.sedan
    car_value: float = Field(..., gt=0, le=500000)
    car_year: int = Field(..., ge=1990, le=2027)
    annual_km: int = Field(12000, ge=1000, le=100000)
    deductible: int = Field(500, ge=100, le=2500)
    claims_last_3y: int = Field(0, ge=0, le=10)
    coverage: CoverageTier = CoverageTier.standard
    promo_code: str = ""


class QuoteResponse(BaseModel):
    quote_id: str
    created_at: str
    full_name: str
    car_make_model: str
    vehicle_type: VehicleType
    coverage: CoverageTier
    deductible: int
    annual_km: int
    risk_score: int
    risk_label: str
    annual_premium: float
    monthly_premium: float
    currency: str = "EUR"
    promo_applied: str | None = None
    included_benefits: list[str]
    breakdown: dict[str, float]


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Tendanz Assurances — Auto Quote Portal</title>
  <style>
    :root {
      --bg: #f1f5f9;
      --surface: #ffffff;
      --surface-alt: #f8fafc;
      --border: #e2e8f0;
      --text: #0f172a;
      --muted: #64748b;
      --primary: #1d4ed8;
      --primary-hover: #1e40af;
      --success: #16a34a;
      --danger: #dc2626;
      --shadow: 0 6px 24px rgba(15, 23, 42, 0.06);
    }
    * { box-sizing: border-box; font-family: 'Inter', system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }

    /* Top Nav */
    .topbar {
      background: #0f172a;
      padding: 0.9rem 1.5rem;
      border-bottom: 1px solid rgba(255,255,255,0.08);
    }
    .nav { max-width: 1120px; margin: 0 auto; display: flex; justify-content: flex-end; gap: 0.75rem; flex-wrap: wrap; }
    .nav a {
      color: #e2e8f0; text-decoration: none; font-size: 0.85rem;
      padding: 0.4rem 0.8rem; border-radius: 6px; background: rgba(255,255,255,0.08);
    }
    .nav a:hover { background: rgba(255,255,255,0.18); }

    /* Centered Hero Header */
    .hero {
      background: linear-gradient(135deg, #0f172a 0%, #1e3a8a 60%, #0369a1 100%);
      color: #fff;
      text-align: center;
      padding: 4.5rem 1.5rem 5rem;
      box-shadow: 0 6px 24px rgba(15, 23, 42, 0.16);
    }
    .hero-badge {
      display: inline-block;
      padding: 0.35rem 0.9rem;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.18);
      border: 1px solid rgba(56, 189, 248, 0.4);
      color: #7dd3fc;
      font-size: 0.8rem;
      font-weight: 600;
      letter-spacing: 0.05em;
      text-transform: uppercase;
      margin-bottom: 1.25rem;
    }
    .hero-logo {
      width: 64px; height: 64px; margin: 0 auto 1rem;
      border-radius: 16px; background: #38bdf8; color: #0f172a;
      display: grid; place-items: center; font-size: 2rem; font-weight: 900;
      box-shadow: 0 10px 25px rgba(56, 189, 248, 0.35);
    }
    .hero h1 {
      margin: 0; font-size: clamp(2.2rem, 5vw, 3.4rem);
      font-weight: 800; letter-spacing: -0.03em; line-height: 1.1;
    }
    .hero p {
      max-width: 620px; margin: 1rem auto 0;
      font-size: 1.08rem; color: #cbd5e1; line-height: 1.55;
    }

    .container { max-width: 1120px; margin: -2.2rem auto 3rem; padding: 0 1.25rem; }
    .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 1rem; margin-bottom: 2rem; }
    .stat-card { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.15rem 1.25rem; box-shadow: var(--shadow); }
    .stat-label { font-size: 0.76rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }
    .stat-val { font-size: 1.5rem; font-weight: 700; margin-top: 0.25rem; }

    .layout { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 1.5rem; align-items: start; }
    @media (max-width: 860px) { .layout { grid-template-columns: 1fr; } }

    .card { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.6rem; box-shadow: var(--shadow); margin-bottom: 1.5rem; }
    .card-title { margin: 0 0 0.25rem; font-size: 1.15rem; font-weight: 700; }
    .card-sub { margin: 0 0 1.25rem; font-size: 0.88rem; color: var(--muted); }

    .section-tag { font-size: 0.72rem; font-weight: 700; text-transform: uppercase; color: var(--primary); letter-spacing: 0.06em; margin: 1.1rem 0 0.5rem; }
    .grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.85rem; }
    @media (max-width: 520px) { .grid { grid-template-columns: 1fr; } }
    label { display: block; font-size: 0.82rem; font-weight: 600; color: #334155; margin-bottom: 0.3rem; }
    input, select {
      width: 100%; padding: 0.6rem 0.75rem; border-radius: 8px;
      border: 1px solid #cbd5e1; background: var(--surface-alt); color: var(--text); font-size: 0.9rem;
    }
    input:focus, select:focus { outline: none; border-color: var(--primary); box-shadow: 0 0 0 3px rgba(29, 78, 216, 0.12); background: #fff; }

    .tier-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.65rem; margin-top: 0.4rem; }
    .tier-opt { border: 1.5px solid var(--border); border-radius: 10px; padding: 0.65rem; text-align: center; cursor: pointer; background: var(--surface-alt); transition: 0.15s; }
    .tier-opt.active { border-color: var(--primary); background: #eff6ff; color: var(--primary); font-weight: 600; }
    .tier-opt small { display: block; font-size: 0.72rem; color: var(--muted); font-weight: 400; margin-top: 0.15rem; }

    .btn {
      margin-top: 1.25rem; width: 100%; padding: 0.82rem; border: none; border-radius: 10px;
      background: var(--primary); color: #fff; font-weight: 600; font-size: 0.95rem; cursor: pointer;
    }
    .btn:hover { background: var(--primary-hover); }
    .btn-ghost { background: #f1f5f9; color: var(--text); border: 1px solid var(--border); padding: 0.42rem 0.75rem; border-radius: 7px; font-size: 0.8rem; cursor: pointer; text-decoration: none; display: inline-block; }
    .btn-ghost:hover { background: #e2e8f0; }
    .btn-del { background: transparent; border: none; color: var(--danger); cursor: pointer; font-weight: 600; font-size: 0.8rem; }

    .result-box { display: none; }
    .price-banner { background: #0f172a; color: #fff; border-radius: 12px; padding: 1.25rem; margin-bottom: 1rem; }
    .price-main { font-size: 2.1rem; font-weight: 800; color: #38bdf8; }
    .price-sub { font-size: 0.88rem; color: #cbd5e1; margin-top: 0.15rem; }
    .badge { display: inline-block; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.72rem; font-weight: 700; }
    .b-low { background: #dcfce7; color: #166534; }
    .b-med { background: #fef3c7; color: #92400e; }
    .b-high { background: #fee2e2; color: #991b1b; }
    .benefits { list-style: none; padding: 0; margin: 0.5rem 0 1rem; font-size: 0.86rem; }
    .benefits li { padding: 0.22rem 0; color: #334155; }
    .benefits li::before { content: "✓ "; color: var(--success); font-weight: 700; }

    table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
    th, td { text-align: left; padding: 0.55rem 0.5rem; border-bottom: 1px solid var(--border); }
    th { color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; }
    .err { color: var(--danger); font-size: 0.86rem; margin-top: 0.65rem; }
    .flex-between { display: flex; justify-content: space-between; align-items: center; gap: 0.5rem; flex-wrap: wrap; }
    .empty { color: var(--muted); text-align: center; padding: 1.25rem; font-size: 0.88rem; }
  </style>
</head>
<body>
  <div class="topbar">
    <div class="nav">
      <a href="/quotes/export/csv">Export CSV</a>
      <a href="/docs">OpenAPI Docs</a>
      <a href="/health">Health</a>
    </div>
  </div>

  <section class="hero">
    <div class="hero-badge">Instant Online Auto Insurance</div>
    <div class="hero-logo">T</div>
    <h1>Tendanz Assurances</h1>
    <p>Transparent, personalized vehicle coverage in seconds. Compare tiers, apply promo codes, and download your itemized quote.</p>
  </section>

  <main class="container">
    <div class="stats">
      <div class="stat-card"><div class="stat-label">Quotes Generated</div><div class="stat-val" id="s-count">0</div></div>
      <div class="stat-card"><div class="stat-label">Avg. Annual Premium</div><div class="stat-val" id="s-avg">—</div></div>
      <div class="stat-card"><div class="stat-label">Avg. Risk Score</div><div class="stat-val" id="s-risk">—</div></div>
      <div class="stat-card"><div class="stat-label">Promo Codes</div><div class="stat-val" style="font-size:0.95rem;color:#1d4ed8;">SAFE10 · ECO5 · TENDANZ15</div></div>
    </div>

    <div class="layout">
      <div class="card">
        <h2 class="card-title">Auto Insurance Quote Simulator</h2>
        <p class="card-sub">Fill in driver and vehicle details to receive an instant, itemized premium.</p>

        <form id="quote-form">
          <div class="section-tag">1. Driver Profile</div>
          <div class="grid">
            <div><label>Full Name</label><input type="text" id="full_name" value="Amine Ben Ali" required /></div>
            <div><label>Driver Age</label><input type="number" id="driver_age" value="32" min="18" max="100" required /></div>
            <div><label>Years Licensed</label><input type="number" id="years_licensed" value="10" min="0" max="80" required /></div>
            <div><label>Claims (Last 3 years)</label><input type="number" id="claims_last_3y" value="0" min="0" max="10" required /></div>
          </div>

          <div class="section-tag">2. Vehicle Details</div>
          <div class="grid">
            <div><label>Make & Model</label><input type="text" id="car_make_model" value="Peugeot 208" required /></div>
            <div>
              <label>Vehicle Type</label>
              <select id="vehicle_type">
                <option value="hatchback" selected>Hatchback</option>
                <option value="sedan">Sedan</option>
                <option value="suv">SUV</option>
                <option value="electric">Electric (Discount)</option>
                <option value="sports">Sports</option>
              </select>
            </div>
            <div><label>Estimated Value (EUR)</label><input type="number" id="car_value" value="20000" min="500" max="500000" required /></div>
            <div><label>Year</label><input type="number" id="car_year" value="2022" min="1990" max="2027" required /></div>
            <div><label>Annual Mileage (km)</label><input type="number" id="annual_km" value="12000" min="1000" max="100000" step="1000" required /></div>
            <div>
              <label>Deductible (Franchise)</label>
              <select id="deductible">
                <option value="250">250 EUR (Higher premium)</option>
                <option value="500" selected>500 EUR (Balanced)</option>
                <option value="1000">1000 EUR (Lower premium)</option>
                <option value="1500">1500 EUR (Lowest premium)</option>
              </select>
            </div>
          </div>

          <div class="section-tag">3. Coverage Tier & Promo</div>
          <input type="hidden" id="coverage" value="standard" />
          <div class="tier-row">
            <div class="tier-opt" data-tier="basic">Basic<small>Third-party</small></div>
            <div class="tier-opt active" data-tier="standard">Standard<small>+ Theft & Fire</small></div>
            <div class="tier-opt" data-tier="premium">Premium<small>All-risk + Aid</small></div>
          </div>
          <div style="margin-top:0.85rem;">
            <label>Promo Code (optional)</label>
            <input type="text" id="promo_code" placeholder="e.g. SAFE10" />
          </div>

          <button class="btn" type="submit">Generate Instant Quote</button>
          <div id="error" class="err"></div>
        </form>
      </div>

      <div>
        <div class="card result-box" id="result-card">
          <div class="flex-between" style="margin-bottom:0.75rem;">
            <strong id="r-id"></strong>
            <div>
              <span class="badge" id="r-risk-badge"></span>
              <button class="btn-ghost" onclick="window.print()" style="margin-left:0.35rem;">Print</button>
            </div>
          </div>
          <div class="price-banner">
            <div style="font-size:0.82rem;color:#94a3b8;" id="r-meta"></div>
            <div class="price-main" id="r-annual"></div>
            <div class="price-sub" id="r-monthly"></div>
          </div>
          <div class="section-tag" style="margin-top:0.5rem;">Included Coverage</div>
          <ul class="benefits" id="r-benefits"></ul>
          <div class="section-tag">Price Breakdown</div>
          <table id="r-breakdown"></table>
        </div>

        <div class="card" id="placeholder-card" style="text-align:center;color:#64748b;padding:2.5rem 1.5rem;">
          <div style="font-size:1.8rem;margin-bottom:0.4rem;">🛡️</div>
          <strong>Your itemized quote will appear here</strong>
          <p style="font-size:0.86rem;margin:0.35rem 0 0;">Complete the form to compare risk score, benefits, and exact price adjustments.</p>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="flex-between" style="margin-bottom:0.75rem;">
        <div>
          <h3 class="card-title">Recent Quotes</h3>
          <p class="card-sub" style="margin:0;">Stored in memory for this session.</p>
        </div>
        <a class="btn-ghost" href="/quotes/export/csv">Download CSV</a>
      </div>
      <table>
        <thead>
          <tr><th>ID</th><th>Client</th><th>Vehicle</th><th>Tier</th><th>Risk</th><th>Annual</th><th>Monthly</th><th></th></tr>
        </thead>
        <tbody id="history">
          <tr><td colspan="8" class="empty">No quotes generated yet.</td></tr>
        </tbody>
      </table>
    </div>
  </main>

  <script>
    const form = document.getElementById('quote-form');
    const errEl = document.getElementById('error');

    document.querySelectorAll('.tier-opt').forEach(el => {
      el.addEventListener('click', () => {
        document.querySelectorAll('.tier-opt').forEach(x => x.classList.remove('active'));
        el.classList.add('active');
        document.getElementById('coverage').value = el.dataset.tier;
      });
    });

    function riskClass(label) {
      if (label === 'Low') return 'b-low';
      if (label === 'Moderate') return 'b-med';
      return 'b-high';
    }

    async function refreshHistory() {
      const res = await fetch('/quotes');
      const items = await res.json();
      document.getElementById('s-count').textContent = items.length;
      if (items.length) {
        const avgP = items.reduce((a, q) => a + q.annual_premium, 0) / items.length;
        const avgR = items.reduce((a, q) => a + q.risk_score, 0) / items.length;
        document.getElementById('s-avg').textContent = avgP.toFixed(0) + ' EUR';
        document.getElementById('s-risk').textContent = avgR.toFixed(0) + '/100';
      } else {
        document.getElementById('s-avg').textContent = '—';
        document.getElementById('s-risk').textContent = '—';
      }
      const tbody = document.getElementById('history');
      if (!items.length) {
        tbody.innerHTML = '<tr><td colspan="8" class="empty">No quotes generated yet.</td></tr>';
        return;
      }
      tbody.innerHTML = items.map(q => `
        <tr>
          <td><strong>${q.quote_id}</strong></td>
          <td>${q.full_name}</td>
          <td>${q.car_make_model}</td>
          <td style="text-transform:capitalize">${q.coverage}</td>
          <td><span class="badge ${riskClass(q.risk_label)}">${q.risk_score} (${q.risk_label})</span></td>
          <td>${q.annual_premium.toFixed(2)} ${q.currency}</td>
          <td>${q.monthly_premium.toFixed(2)} ${q.currency}</td>
          <td><button class="btn-del" onclick="deleteQuote('${q.quote_id}')">Delete</button></td>
        </tr>`).join('');
    }

    async function deleteQuote(id) {
      await fetch(`/quotes/${id}`, { method: 'DELETE' });
      refreshHistory();
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      errEl.textContent = '';
      const payload = {
        full_name: document.getElementById('full_name').value,
        driver_age: Number(document.getElementById('driver_age').value),
        years_licensed: Number(document.getElementById('years_licensed').value),
        car_make_model: document.getElementById('car_make_model').value,
        vehicle_type: document.getElementById('vehicle_type').value,
        car_value: Number(document.getElementById('car_value').value),
        car_year: Number(document.getElementById('car_year').value),
        annual_km: Number(document.getElementById('annual_km').value),
        deductible: Number(document.getElementById('deductible').value),
        claims_last_3y: Number(document.getElementById('claims_last_3y').value),
        coverage: document.getElementById('coverage').value,
        promo_code: document.getElementById('promo_code').value.trim().toUpperCase(),
      };
      const res = await fetch('/quotes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        errEl.textContent = 'Please verify your inputs and try again.';
        return;
      }
      const q = await res.json();
      document.getElementById('placeholder-card').style.display = 'none';
      document.getElementById('result-card').style.display = 'block';
      document.getElementById('r-id').textContent = q.quote_id;
      const badge = document.getElementById('r-risk-badge');
      badge.textContent = `Risk: ${q.risk_score}/100 (${q.risk_label})`;
      badge.className = `badge ${riskClass(q.risk_label)}`;
      document.getElementById('r-meta').textContent = `${q.full_name} · ${q.car_make_model} · ${q.coverage.toUpperCase()}${q.promo_applied ? ' · Promo: ' + q.promo_applied : ''}`;
      document.getElementById('r-annual').textContent = `${q.annual_premium.toFixed(2)} ${q.currency} / yr`;
      document.getElementById('r-monthly').textContent = `${q.monthly_premium.toFixed(2)} ${q.currency} / mo · Deductible: ${q.deductible} EUR`;
      document.getElementById('r-benefits').innerHTML = q.included_benefits.map(b => `<li>${b}</li>`).join('');
      document.getElementById('r-breakdown').innerHTML = Object.entries(q.breakdown)
        .map(([k, v]) => `<tr><td>${k.replace(/_/g, ' ')}</td><td style="text-align:right;font-weight:600;color:${v < 0 ? '#16a34a' : '#0f172a'}">${v >= 0 ? '+' : ''}${v.toFixed(2)} EUR</td></tr>`).join('');
      refreshHistory();
    });

    refreshHistory();
  </script>
</body>
</html>
""" 


@app.get("/", response_class=HTMLResponse)
def index():
    return INDEX_HTML


@app.get("/health")
def health():
    return {"status": "ok", "service": "quote-api", "version": "2.0.0"}


@app.post("/quotes", response_model=QuoteResponse)
def create_quote(req: QuoteRequest):
    tier_mult = {"basic": 0.025, "standard": 0.035, "premium": 0.05}[req.coverage.value]
    base = req.car_value * tier_mult

    # Vehicle type modifier
    vtype_mult = {
        "hatchback": 0.0,
        "sedan": 0.04,
        "suv": 0.12,
        "electric": -0.08,
        "sports": 0.25,
    }[req.vehicle_type.value]
    vtype_adj = round(base * vtype_mult, 2)

    # Driver adjustments
    age_adj = round(
        base
        * (0.35 if req.driver_age < 25 else (0.15 if req.driver_age > 70 else 0.0)),
        2,
    )
    exp_discount = round(-0.10 * base if req.years_licensed >= 5 else 0.0, 2)
    claims_surcharge = round(0.20 * base * req.claims_last_3y, 2)

    # Mileage & deductible adjustments
    km_adj = round(
        base
        * (0.10 if req.annual_km > 20000 else (-0.05 if req.annual_km < 8000 else 0.0)),
        2,
    )
    ded_discount = round(-base * min(0.18, max(0.0, (req.deductible - 250) / 7000)), 2)

    subtotal = max(
        150.0,
        base
        + vtype_adj
        + age_adj
        + exp_discount
        + claims_surcharge
        + km_adj
        + ded_discount,
    )

    # Promo code
    code = req.promo_code.strip().upper()
    promo_rate = PROMO_CODES.get(code, 0.0)
    promo_discount = round(-subtotal * promo_rate, 2)
    annual = round(max(150.0, subtotal + promo_discount), 2)

    risk_score = min(
        100,
        max(
            10,
            20
            + req.claims_last_3y * 20
            + (18 if req.driver_age < 25 else 0)
            + (12 if req.vehicle_type == VehicleType.sports else 0)
            + max(0, 10 - req.years_licensed),
        ),
    )
    risk_label = (
        "Low" if risk_score < 40 else ("Moderate" if risk_score < 70 else "High")
    )

    benefits_map = {
        "basic": [
            "Third-party liability",
            "Legal defense coverage",
            "24/7 emergency hotline",
        ],
        "standard": [
            "Third-party liability",
            "Theft, fire & glass protection",
            "24/7 emergency hotline",
            "Natural disaster cover",
        ],
        "premium": [
            "All-risk collision coverage",
            "Theft, fire & glass protection",
            "Zero-km roadside assistance",
            "Replacement vehicle (14 days)",
            "Driver personal injury cover",
        ],
    }

    quote = QuoteResponse(
        quote_id=f"QT-{uuid4().hex[:8].upper()}",
        created_at=datetime.now(timezone.utc).isoformat(),
        full_name=req.full_name,
        car_make_model=req.car_make_model,
        vehicle_type=req.vehicle_type,
        coverage=req.coverage,
        deductible=req.deductible,
        annual_km=req.annual_km,
        risk_score=risk_score,
        risk_label=risk_label,
        annual_premium=annual,
        monthly_premium=round(annual / 12, 2),
        promo_applied=code if promo_rate > 0 else None,
        included_benefits=benefits_map[req.coverage.value],
        breakdown={
            "base_coverage": round(base, 2),
            "vehicle_type_adjustment": vtype_adj,
            "driver_age_adjustment": age_adj,
            "experience_discount": exp_discount,
            "claims_surcharge": claims_surcharge,
            "mileage_adjustment": km_adj,
            "deductible_discount": ded_discount,
            "promo_discount": promo_discount,
        },
    )
    QUOTES_DB[quote.quote_id] = quote
    return quote


@app.get("/quotes", response_model=list[QuoteResponse])
def list_quotes():
    return list(reversed(list(QUOTES_DB.values())))


@app.get("/quotes/export/csv", response_class=PlainTextResponse)
def export_quotes_csv():
    lines = [
        "quote_id,created_at,full_name,car_make_model,vehicle_type,coverage,deductible,risk_score,annual_premium,monthly_premium,currency"
    ]
    for q in QUOTES_DB.values():
        lines.append(
            f'{q.quote_id},{q.created_at},"{q.full_name}","{q.car_make_model}",{q.vehicle_type.value},{q.coverage.value},{q.deductible},{q.risk_score},{q.annual_premium},{q.monthly_premium},{q.currency}'
        )
    return "\n".join(lines)


@app.get("/quotes/{quote_id}", response_model=QuoteResponse)
def get_quote(quote_id: str):
    quote = QUOTES_DB.get(quote_id)
    if not quote:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote


@app.delete("/quotes/{quote_id}")
def delete_quote(quote_id: str):
    if quote_id not in QUOTES_DB:
        raise HTTPException(status_code=404, detail="Quote not found")
    del QUOTES_DB[quote_id]
    return {"deleted": quote_id}
