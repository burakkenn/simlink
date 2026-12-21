"""Builds 3 style mockups (same content, different look) for the MaterialFit UI redesign."""
import json
d = json.load(open("data.json"))
W, H, PL, PB, PT, PR = 760, 380, 58, 40, 16, 16
xs = [p[0] for p in d["curve"]]; ys = [p[1] for p in d["curve"]]
xmax, ymax = 0.32, 550
X = lambda x: PL + x / xmax * (W - PL - PR)
Y = lambda y: H - PB - y / ymax * (H - PB - PT)
pts = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in d["curve"])

def chart(c):
    g = []
    for t in [0, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3]:
        g.append(f'<line x1="{X(t)}" y1="{PT}" x2="{X(t)}" y2="{H-PB}" stroke="{c["grid"]}"/>'
                 f'<text x="{X(t)}" y="{H-PB+18}" text-anchor="middle" class="tick">{t:g}</text>')
    for s in range(0, 551, 100):
        g.append(f'<line x1="{PL}" y1="{Y(s)}" x2="{W-PR}" y2="{Y(s)}" stroke="{c["grid"]}"/>'
                 f'<text x="{PL-8}" y="{Y(s)+4}" text-anchor="end" class="tick">{s}</text>')
    e2 = (d["rp"] * 1.15) / d["E"] + 0.002
    off = f'<line x1="{X(0.002)}" y1="{Y(0)}" x2="{X(e2)}" y2="{Y(d["E"]*(e2-0.002))}" stroke="{c["aux"]}" stroke-dasharray="4 4" stroke-width="1.5"/>'
    i = ys.index(max(ys))
    return f'''<svg viewBox="0 0 {W} {H}" class="chart">{''.join(g)}
<polyline points="{pts}" fill="none" stroke="{c["line"]}" stroke-width="2.4" stroke-linejoin="round"/>{off}
<circle cx="{X(d["erp"])}" cy="{Y(d["rp"])}" r="5.5" fill="{c["mark"]}" stroke="{c["bg"]}" stroke-width="2"/>
<text x="{X(d["erp"])+10}" y="{Y(d["rp"])+16}" class="lbl">Rp0.2</text>
<circle cx="{X(xs[i])}" cy="{Y(ys[i])}" r="5.5" fill="{c["mark"]}" stroke="{c["bg"]}" stroke-width="2"/>
<text x="{X(xs[i])}" y="{Y(ys[i])-12}" text-anchor="middle" class="lbl">UTS</text>
<text x="{(PL+W-PR)/2}" y="{H-4}" text-anchor="middle" class="ax">Gerinim (–)</text>
<text x="14" y="{(PT+H-PB)/2}" text-anchor="middle" class="ax" transform="rotate(-90 14 {(PT+H-PB)/2})">Gerilme (MPa)</text></svg>'''

R = [("E", f'{d["E"]/1000:.1f}', "GPa"), ("Rp0.2", f'{d["rp"]:.0f}', "MPa"), ("UTS", f'{d["uts"]:.0f}', "MPa"),
     ("Uniform uzama", f'{d["ag"]*100:.1f}', "%"), ("Kopma uzaması", f'{d["af"]*100:.1f}', "%"), ("Hollomon n", f'{d["n"]:.3f}', "")]
cards = "".join(f'<div class="card"><div class="k">{k}</div><div class="v">{v}<span>{u}</span></div></div>' for k, v, u in R)
rows = "".join(f"<tr><td>{a:.4f}</td><td>{b:.1f}</td></tr>" for a, b in d["table"])
steps = [("Veri", "ornek_celik.csv · 1 512 satır", True), ("Elastik bölge", "81–182 MPa · R² 0.997", True),
         ("Sonuçlar", "Hollomon · Ludwik · UTS sonrası", True), ("ANSYS", "25 + 10 nokta tablo", False)]
def stepper(): return "".join(f'<li class="{"done" if ok else "cur"}"><b>{n+1}</b><div><div class="st">{t}</div><div class="sd">{s}</div></div></li>' for n, (t, s, ok) in enumerate(steps))

def page(name, css, c, fonts):
    return f'''<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?{fonts}&display=swap" rel="stylesheet">
<style>*{{box-sizing:border-box;margin:0;padding:0}} body{{width:1280px;height:820px;overflow:hidden}} {css}</style></head><body>
<header><div class="brand"><i></i>MaterialFit</div><div class="file">ornek_celik.csv — Kuvvet–uzama · A₀ 78.5 mm² · L₀ 50 mm</div><div class="tag">{name}</div></header>
<main><aside><ol class="steps">{stepper()}</ol>
<div class="field"><label>Veri türü</label><div class="seg"><span class="on">Kuvvet–uzama</span><span>Gerilme–gerinim</span></div></div>
<div class="grid2"><div class="field"><label>A₀ (mm²)</label><div class="inp">78.50</div></div><div class="field"><label>L₀ (mm)</label><div class="inp">50.0</div></div></div>
<div class="field"><label>Poisson oranı ν</label><div class="inp">0.30</div></div>
<div class="field"><label>Kesit daralması Z (%)</label><div class="inp muted">—</div></div></aside>
<section><div class="panel"><div class="ph"><h2>Mühendislik gerilme–gerinim</h2><div class="legend"><span class="l1"></span>Veri <span class="l2"></span>%0.2 offset</div></div>{chart(c)}</div>
<div class="cards">{cards}</div>
<div class="bottom"><div class="panel tbl"><div class="ph"><h2>ANSYS · Multilinear Isotropic Hardening</h2></div><table><tr><th>Plastik gerinim</th><th>Gerilme (MPa)</th></tr>{rows}</table></div>
<div class="panel act"><button>Workbench CSV indir</button><button class="sec">APDL komutlarını kopyala</button><p>Birim: N · mm · MPa. Workbench'te gerilme birimini MPa yap.</p></div></div></section></main></body></html>'''

styles = {
 "A — Teknik defter": (dict(bg="#f6f3ec", grid="#e2ddd0", line="#1d2a3a", aux="#c2410c", mark="#c2410c"),
  "family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500",
  """body{background:#f6f3ec;color:#1d2a3a;font:14px 'IBM Plex Sans'}
header{height:56px;display:flex;align-items:center;gap:24px;padding:0 28px;border-bottom:1px solid #1d2a3a}
.brand{font-weight:600;font-size:17px;display:flex;gap:10px;align-items:center}.brand i{width:14px;height:14px;background:#c2410c}
.file{font:13px 'IBM Plex Mono';color:#5b6573}.tag{margin-left:auto;font:12px 'IBM Plex Mono';color:#c2410c}
main{display:grid;grid-template-columns:290px 1fr;height:764px}
aside{border-right:1px solid #d6d0c2;padding:24px}.steps{list-style:none;margin-bottom:26px}
.steps li{display:flex;gap:12px;padding:10px 0;border-bottom:1px dashed #d6d0c2}.steps b{font:500 12px 'IBM Plex Mono';width:24px;height:24px;border:1px solid #1d2a3a;display:grid;place-items:center}
.steps .done b{background:#1d2a3a;color:#f6f3ec}.steps .cur b{border-color:#c2410c;color:#c2410c}.st{font-weight:600}.sd{font:12px 'IBM Plex Mono';color:#6b7280;margin-top:2px}
.field{margin-bottom:14px}label{display:block;font-size:12px;color:#5b6573;margin-bottom:5px}
.inp{font:14px 'IBM Plex Mono';border:1px solid #c9c2b2;background:#fffdf8;padding:8px 10px}.muted{color:#a8a294}
.seg{display:flex;border:1px solid #1d2a3a}.seg span{flex:1;text-align:center;padding:7px;font-size:13px}.seg .on{background:#1d2a3a;color:#f6f3ec}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
section{padding:22px 28px;display:flex;flex-direction:column;gap:16px}
.panel{border:1px solid #d6d0c2;background:#fffdf8;padding:14px 16px}.ph{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
h2{font-size:13px;font-weight:600;letter-spacing:.02em;text-transform:uppercase}.legend{font-size:12px;color:#5b6573;display:flex;gap:6px;align-items:center}
.l1,.l2{display:inline-block;width:18px;height:2px;background:#1d2a3a;margin-left:10px}.l2{background:#c2410c}
.chart{width:100%;height:auto;max-height:300px}.tick{font:11px 'IBM Plex Mono';fill:#7b8494}.ax{font:12px 'IBM Plex Sans';fill:#5b6573}.lbl{font:500 12px 'IBM Plex Mono';fill:#c2410c}
.cards{display:grid;grid-template-columns:repeat(6,1fr);border:1px solid #1d2a3a}.card{padding:10px 14px;border-right:1px solid #d6d0c2}.card:last-child{border:0}
.k{font-size:12px;color:#5b6573}.v{font:500 24px 'IBM Plex Mono';margin-top:2px}.v span{font-size:12px;color:#7b8494;margin-left:4px}
.bottom{display:grid;grid-template-columns:1fr 300px;gap:16px;flex:1;min-height:0}.tbl{overflow:hidden}table{width:100%;border-collapse:collapse;font:13px 'IBM Plex Mono'}
th{text-align:left;font:12px 'IBM Plex Sans';color:#5b6573;border-bottom:1px solid #1d2a3a;padding:4px 0}td{padding:3px 0;border-bottom:1px dotted #e2ddd0}
.act{display:flex;flex-direction:column;gap:10px}button{font:600 14px 'IBM Plex Sans';background:#c2410c;color:#fff;border:0;padding:11px}
button.sec{background:none;color:#1d2a3a;border:1px solid #1d2a3a}.act p{font-size:12px;color:#5b6573;line-height:1.5}"""),
 "B — Ölçüm cihazı": (dict(bg="#14171c", grid="#232830", line="#e6e9ee", aux="#3fd0b5", mark="#3fd0b5"),
  "family=Manrope:wght@400;500;700&family=JetBrains+Mono:wght@400;500",
  """body{background:#0f1216;color:#e6e9ee;font:14px 'Manrope'}
header{height:56px;display:flex;align-items:center;gap:24px;padding:0 24px;background:#14171c;border-bottom:1px solid #232830}
.brand{font-weight:700;font-size:16px;display:flex;gap:10px;align-items:center;letter-spacing:.02em}.brand i{width:10px;height:10px;border-radius:50%;background:#3fd0b5;box-shadow:0 0 10px #3fd0b5}
.file{font:12px 'JetBrains Mono';color:#8a94a3}.tag{margin-left:auto;font:12px 'JetBrains Mono';color:#3fd0b5}
main{display:grid;grid-template-columns:280px 1fr;height:764px}
aside{background:#14171c;border-right:1px solid #232830;padding:22px}.steps{list-style:none;margin-bottom:24px;display:flex;flex-direction:column;gap:6px}
.steps li{display:flex;gap:12px;padding:10px;border-radius:8px;background:#181c22}.steps b{font:500 12px 'JetBrains Mono';width:24px;height:24px;border-radius:6px;background:#232830;display:grid;place-items:center;color:#8a94a3}
.steps .done b{background:#3fd0b51f;color:#3fd0b5}.steps .cur{outline:1px solid #3fd0b5}.st{font-weight:700}.sd{font:11px 'JetBrains Mono';color:#7a8493;margin-top:2px}
.field{margin-bottom:12px}label{display:block;font-size:12px;color:#8a94a3;margin-bottom:5px}
.inp{font:14px 'JetBrains Mono';background:#0f1216;border:1px solid #2a303a;border-radius:6px;padding:8px 10px}.muted{color:#4d5562}
.seg{display:flex;background:#0f1216;border:1px solid #2a303a;border-radius:6px;padding:3px}.seg span{flex:1;text-align:center;padding:6px;font-size:13px;border-radius:4px;color:#8a94a3}.seg .on{background:#232830;color:#e6e9ee}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:10px}
section{padding:20px 24px;display:flex;flex-direction:column;gap:14px}
.panel{background:#14171c;border:1px solid #232830;border-radius:10px;padding:14px 16px}.ph{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
h2{font-size:13px;font-weight:700;color:#c3cad4}.legend{font-size:12px;color:#8a94a3;display:flex;gap:6px;align-items:center}
.l1,.l2{display:inline-block;width:18px;height:2px;background:#e6e9ee;margin-left:10px}.l2{background:#3fd0b5}
.chart{width:100%;height:auto;max-height:300px}.tick{font:11px 'JetBrains Mono';fill:#5d6674}.ax{font:12px 'Manrope';fill:#8a94a3}.lbl{font:500 12px 'JetBrains Mono';fill:#3fd0b5}
.cards{display:grid;grid-template-columns:repeat(6,1fr);gap:10px}.card{background:#14171c;border:1px solid #232830;border-radius:10px;padding:10px 14px}
.k{font-size:11px;color:#8a94a3;text-transform:uppercase;letter-spacing:.06em}.v{font:500 24px 'JetBrains Mono';margin-top:4px;color:#fff}.v span{font-size:12px;color:#5d6674;margin-left:4px}
.bottom{display:grid;grid-template-columns:1fr 300px;gap:14px;flex:1;min-height:0}.tbl{overflow:hidden}table{width:100%;border-collapse:collapse;font:13px 'JetBrains Mono'}
th{text-align:left;font:12px 'Manrope';color:#8a94a3;border-bottom:1px solid #2a303a;padding:4px 0}td{padding:3px 0;color:#c3cad4}
.act{display:flex;flex-direction:column;gap:10px}button{font:700 14px 'Manrope';background:#3fd0b5;color:#0b1f1b;border:0;border-radius:8px;padding:11px}
button.sec{background:none;color:#e6e9ee;border:1px solid #2a303a}.act p{font-size:12px;color:#7a8493;line-height:1.5}"""),
 "C — Veri sayfası": (dict(bg="#ffffff", grid="#eceef2", line="#0b0d12", aux="#2347d9", mark="#2347d9"),
  "family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=Source+Sans+3:wght@400;600&family=Source+Code+Pro:wght@400;500",
  """body{background:#fff;color:#0b0d12;font:14px 'Source Sans 3'}
header{height:64px;display:flex;align-items:center;gap:24px;padding:0 36px;border-bottom:3px solid #0b0d12}
.brand{font:600 22px 'Source Serif 4';display:flex;gap:10px;align-items:center}.brand i{display:none}
.file{font:13px 'Source Code Pro';color:#5a6070}.tag{margin-left:auto;font:12px 'Source Code Pro';color:#2347d9}
main{display:grid;grid-template-columns:280px 1fr;height:756px}
aside{padding:26px 26px 26px 36px;border-right:1px solid #eceef2}.steps{list-style:none;margin-bottom:26px}
.steps li{display:flex;gap:12px;padding:9px 0}.steps b{font:600 22px 'Source Serif 4';width:22px;color:#b8bdc8}
.steps .done b{color:#0b0d12}.steps .cur b{color:#2347d9}.st{font-weight:600}.sd{font:12px 'Source Code Pro';color:#6b7180;margin-top:1px}
.field{margin-bottom:14px}label{display:block;font-size:12px;font-weight:600;color:#3a3f4b;margin-bottom:4px}
.inp{font:14px 'Source Code Pro';border:0;border-bottom:1.5px solid #0b0d12;padding:6px 0}.muted{color:#b8bdc8}
.seg{display:flex;gap:16px}.seg span{font-size:13px;padding-bottom:4px;color:#6b7180}.seg .on{color:#0b0d12;font-weight:600;border-bottom:2px solid #2347d9}.grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
section{padding:24px 36px;display:flex;flex-direction:column;gap:18px}
.panel{padding:0}.ph{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:6px;border-bottom:1px solid #0b0d12;padding-bottom:6px}
h2{font:600 17px 'Source Serif 4'}.legend{font-size:12px;color:#5a6070;display:flex;gap:6px;align-items:center}
.l1,.l2{display:inline-block;width:18px;height:2px;background:#0b0d12;margin-left:10px}.l2{background:#2347d9}
.chart{width:100%;height:auto;max-height:290px}.tick{font:11px 'Source Code Pro';fill:#7a8090}.ax{font:12px 'Source Sans 3';fill:#5a6070}.lbl{font:500 12px 'Source Code Pro';fill:#2347d9}
.cards{display:grid;grid-template-columns:repeat(6,1fr);border-top:1px solid #0b0d12;border-bottom:1px solid #0b0d12}.card{padding:10px 0}
.k{font-size:12px;color:#5a6070}.v{font:600 28px 'Source Serif 4'}.v span{font:12px 'Source Sans 3';color:#7a8090;margin-left:4px}
.bottom{display:grid;grid-template-columns:1fr 300px;gap:30px;flex:1;min-height:0}.tbl{overflow:hidden}table{width:100%;border-collapse:collapse;font:13px 'Source Code Pro'}
th{text-align:left;font:600 12px 'Source Sans 3';color:#3a3f4b;padding:4px 0}td{padding:3px 0;border-top:1px solid #eceef2}
.act{display:flex;flex-direction:column;gap:10px;padding-top:30px}button{font:600 14px 'Source Sans 3';background:#0b0d12;color:#fff;border:0;padding:11px}
button.sec{background:none;color:#0b0d12;border:1.5px solid #0b0d12}.act p{font-size:12px;color:#5a6070;line-height:1.5}"""),
}
for i, (name, (c, fonts, css)) in enumerate(styles.items()):
    open(f"stil-{'abc'[i]}.html", "w", encoding="utf-8").write(page(name, css, c, fonts))
