"""Dashboard layout variants in style B (light) for comparison."""
ns = {}
exec(open("gen.py", encoding="utf-8").read().split("for i, (name, (c, fonts, css))")[0], ns)
d, chart = ns["d"], ns["chart"]
C = dict(bg="#ffffff", grid="#e9edf2", line="#141a22", aux="#0f9d87", mark="#0f9d87")
FONTS = "family=Manrope:wght@400;500;700&family=JetBrains+Mono:wght@400;500"
BASE = """*{box-sizing:border-box;margin:0;padding:0}body{width:1280px;height:820px;overflow:hidden;background:#f4f6f8;color:#141a22;font:14px 'Manrope'}
header{height:52px;display:flex;align-items:center;gap:20px;padding:0 22px;background:#fff;border-bottom:1px solid #e4e8ee}
.brand{font-weight:700;font-size:16px;display:flex;gap:9px;align-items:center}.brand i{width:10px;height:10px;border-radius:50%;background:#0f9d87}
.file{font:12px 'JetBrains Mono';color:#5f6b7a}.tag{margin-left:auto;font:12px 'JetBrains Mono';color:#0f9d87}
.tog{display:flex;align-items:center;gap:8px;font-size:12px;color:#5f6b7a}.sw{width:38px;height:21px;border-radius:11px;background:#d5dbe3;position:relative}.sw i{position:absolute;top:3px;left:3px;width:15px;height:15px;border-radius:50%;background:#fff}
.panel{background:#fff;border:1px solid #e4e8ee;border-radius:10px;padding:14px 16px}
h2{font-size:13px;font-weight:700;color:#2c3440}.ph{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
label{display:block;font-size:12px;color:#5f6b7a;margin-bottom:4px}
.inp{font:13px 'JetBrains Mono';background:#f6f8fa;border:1px solid #d5dbe3;border-radius:6px;padding:7px 9px}.muted{color:#b3bcc8}
.seg{display:flex;background:#f6f8fa;border:1px solid #d5dbe3;border-radius:6px;padding:3px}.seg span{flex:1;text-align:center;padding:5px 8px;font-size:12px;border-radius:4px;color:#5f6b7a;white-space:nowrap}.seg .on{background:#fff;color:#141a22;box-shadow:0 1px 2px #0001}
.chart{width:100%;height:auto}.tick{font:11px 'JetBrains Mono';fill:#8a94a3}.ax{font:12px 'Manrope';fill:#5f6b7a}.lbl{font:500 12px 'JetBrains Mono';fill:#0f9d87}
.k{font-size:11px;color:#5f6b7a;text-transform:uppercase;letter-spacing:.06em}.v{font:500 24px 'JetBrains Mono';color:#0d1218}.v span{font-size:12px;color:#8a94a3;margin-left:4px}
table{width:100%;border-collapse:collapse;font:12.5px 'JetBrains Mono'}th{text-align:left;font:12px 'Manrope';color:#5f6b7a;border-bottom:1px solid #d5dbe3;padding:4px 0}td{padding:3px 0;color:#2c3440}
button{font:700 13px 'Manrope';background:#0f9d87;color:#fff;border:0;border-radius:8px;padding:10px;width:100%}button.sec{background:#fff;color:#141a22;border:1px solid #d5dbe3}
.tabs{display:flex;gap:4px}.tabs span{font-size:12px;padding:5px 10px;border-radius:6px;color:#5f6b7a}.tabs .on{background:#e7f5f2;color:#0b7a69;font-weight:700}
.range{position:relative;height:28px}.range .tr{position:absolute;top:12px;left:0;right:0;height:4px;border-radius:2px;background:#e4e8ee}.range .fi{position:absolute;top:12px;left:16%;width:20%;height:4px;background:#0f9d87}
.range b{position:absolute;top:6px;width:16px;height:16px;border-radius:50%;background:#fff;border:2px solid #0f9d87}.rv{font:11px 'JetBrains Mono';color:#5f6b7a;display:flex;justify-content:space-between}
.note{font-size:12px;color:#6b7684;line-height:1.5}"""
R = [("E", f'{d["E"]/1000:.1f}', "GPa"), ("Rp0.2", f'{d["rp"]:.0f}', "MPa"), ("UTS", f'{d["uts"]:.0f}', "MPa"),
     ("Uniform uzama", f'{d["ag"]*100:.1f}', "%"), ("Kopma uzaması", f'{d["af"]*100:.1f}', "%"), ("Hollomon n", f'{d["n"]:.3f}', "")]
rows = lambda n=8: "".join(f"<tr><td>{a:.4f}</td><td>{b:.1f}</td></tr>" for a, b in d["table"][:n])
rng = '<label>E aralığı (MPa)</label><div class="range"><div class="tr"></div><div class="fi"></div><b style="left:15%"></b><b style="left:34%"></b></div><div class="rv"><span>81</span><span>182</span></div>'
tabs = '<div class="tabs"><span class="on">Mühendislik</span><span>Gerçek σ–ε</span><span>UTS sonrası</span></div>'
def head(label): return f'<header><div class="brand"><i></i>MaterialFit</div><div class="file">ornek_celik.csv — Kuvvet–uzama</div><div class="tag">{label}</div><div class="tog">☀ Açık<div class="sw"><i></i></div></div></header>'
def doc(label, css, body):
    return f'<!DOCTYPE html><html><head><meta charset="utf-8"><link href="https://fonts.googleapis.com/css2?{FONTS}&display=swap" rel="stylesheet"><style>{BASE}{css}</style></head><body>{head(label)}{body}</body></html>'

# L2: top input strip, big chart + vertical results column
l2 = doc("Yerleşim 2 — Üst şerit", """
.strip{display:flex;gap:14px;align-items:flex-end;padding:12px 22px;background:#fff;border-bottom:1px solid #e4e8ee}.strip>div{min-width:0}
.drop{border:1.5px dashed #b3bcc8;border-radius:8px;padding:8px 12px;font:12px 'JetBrains Mono';color:#2c3440;background:#f6f8fa}
main{display:grid;grid-template-columns:1fr 330px;gap:16px;padding:16px 22px;height:680px}
.res{display:flex;flex-direction:column;gap:14px}.list .row{display:flex;justify-content:space-between;align-items:baseline;padding:9px 0;border-bottom:1px solid #eef1f5}.list .row:last-child{border:0}
.list .v{font-size:22px}""", f"""
<div class="strip"><div><label>Dosya</label><div class="drop">⤒ ornek_celik.csv</div></div>
<div><label>Veri türü</label><div class="seg"><span class="on">Kuvvet–uzama</span><span>Gerilme–gerinim</span></div></div>
<div style="width:90px"><label>A₀ (mm²)</label><div class="inp">78.50</div></div><div style="width:80px"><label>L₀ (mm)</label><div class="inp">50.0</div></div>
<div style="width:64px"><label>ν</label><div class="inp">0.30</div></div><div style="width:72px"><label>Z (%)</label><div class="inp muted">—</div></div>
<div style="width:230px">{rng}</div></div>
<main><div class="panel" style="display:flex;flex-direction:column"><div class="ph"><h2>Gerilme–gerinim</h2>{tabs}</div>{chart(C)}</div>
<div class="res"><div class="panel list">{''.join(f'<div class="row"><div class="k">{k}</div><div class="v">{v}<span>{u}</span></div></div>' for k,v,u in R)}</div>
<div class="panel" style="display:flex;flex-direction:column;gap:9px"><h2>ANSYS</h2><button>Workbench CSV indir</button><button class="sec">Tabloyu göster (35 nokta)</button><button class="sec">APDL komutlarını kopyala</button></div></div></main>""")

# L3: three columns: inputs | chart + elastic zoom | results + ANSYS table
l3 = doc("Yerleşim 3 — Üç sütun", """
main{display:grid;grid-template-columns:250px 1fr 300px;gap:14px;padding:16px 18px;height:768px}
.col{display:flex;flex-direction:column;gap:12px;min-height:0}.f{margin-bottom:10px}
.mini{display:grid;grid-template-columns:1fr 1fr;gap:10px}.cards{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.card{border:1px solid #eef1f5;border-radius:8px;padding:8px 10px}.card .v{font-size:19px}""", f"""
<main><div class="col"><div class="panel"><h2 style="margin-bottom:10px">Veri</h2><div class="f"><div class="inp">⤒ ornek_celik.csv</div></div>
<div class="f"><label>Veri türü</label><div class="seg"><span class="on">Kuvvet–uzama</span><span>Gerilme–ger.</span></div></div>
<div class="mini f"><div><label>A₀ (mm²)</label><div class="inp">78.50</div></div><div><label>L₀ (mm)</label><div class="inp">50.0</div></div></div>
<div class="mini"><div><label>ν</label><div class="inp">0.30</div></div><div><label>Z (%)</label><div class="inp muted">—</div></div></div></div>
<div class="panel"><h2 style="margin-bottom:8px">Elastik bölge</h2>{rng}<p class="note" style="margin-top:8px">E = 200.4 GPa · R² 0.997</p></div></div>
<div class="col"><div class="panel"><div class="ph"><h2>Gerilme–gerinim</h2>{tabs}</div>{chart(C)}</div>
<div class="panel" style="flex:1"><h2>Uyarılar</h2><p class="note" style="margin-top:6px">✓ Kopma sonrası veri kesildi.<br>! UTS sonrası kısım tahmin (Swift–Voce, α = 0.50). Z% girersen ölçüme bağlanır.</p></div></div>
<div class="col"><div class="panel"><h2 style="margin-bottom:8px">Sonuçlar</h2><div class="cards">{''.join(f'<div class="card"><div class="k">{k}</div><div class="v">{v}<span>{u}</span></div></div>' for k,v,u in R)}</div></div>
<div class="panel" style="flex:1;overflow:hidden"><h2 style="margin-bottom:6px">ANSYS tablosu</h2><table><tr><th>εₚ</th><th>σ (MPa)</th></tr>{rows(7)}</table></div>
<div class="panel" style="display:flex;flex-direction:column;gap:8px"><button>Workbench CSV indir</button><button class="sec">APDL kopyala</button></div></div></main>""")
open("yerlesim-2.html", "w", encoding="utf-8").write(l2)
open("yerlesim-3.html", "w", encoding="utf-8").write(l3)
