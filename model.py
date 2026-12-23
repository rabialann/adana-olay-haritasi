"""Bulanık Bilişsel Harita: mahalle için neden-sonuç modeli ve senaryo denemesi."""
from math import asin, cos, exp, radians, sin, sqrt
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

KLASOR = Path(__file__).parent
CEVRE = KLASOR / "cevre.csv"
GIRDI = KLASOR / "mahalle_bilgisi.csv"

# (neden, sonuç, ağırlık, gerekçe). Ağırlıklar ölçülmedi: literatüre dayanan varsayımlardır.
BAGLAR = [
    ("Ticari yoğunluk", "Kalabalık", 0.6, "Dükkân ve işletmeler insan çeker"),
    ("Toplu taşıma", "Kalabalık", 0.6, "Duraklar yaya akışını artırır"),
    ("Ticari yoğunluk", "Hedef fırsatı", 0.8, "Rutin aktivite kuramı: uygun hedef"),
    ("Kalabalık", "Hedef fırsatı", 0.4, "Rutin aktivite kuramı: uygun hedef"),
    ("Kalabalık", "Gözetim", 0.3, "Sokaktaki gözler (tartışmalı)"),
    ("Polis yakınlığı", "Gözetim", 0.6, "Rutin aktivite kuramı: koruyucu"),
    ("Aydınlatma yetersizliği", "Gözetim", -0.7, "Çevresel tasarımla suç önleme"),
    ("Hedef fırsatı", "Hırsızlık", 0.7, "Rutin aktivite kuramı"),
    ("Gözetim", "Hırsızlık", -0.5, "Yakalanma riski"),
    ("Ekonomik yoksunluk", "Hırsızlık", 0.4, "Gerilim kuramı"),
    ("Hedef fırsatı", "Gasp", 0.4, "Rutin aktivite kuramı"),
    ("Gözetim", "Gasp", -0.7, "Yakalanma riski"),
    ("Ekonomik yoksunluk", "Gasp", 0.4, "Gerilim kuramı"),
    ("Kalabalık", "Yaralama", 0.4, "Karşılaşma ve çatışma sayısı"),
    ("Ekonomik yoksunluk", "Yaralama", 0.5, "Sosyal düzensizlik kuramı"),
    ("Gözetim", "Yaralama", -0.3, "Caydırıcılık"),
    ("Ekonomik yoksunluk", "Uyuşturucu", 0.6, "Sosyal düzensizlik kuramı"),
    ("Gözetim", "Uyuşturucu", -0.4, "Yakalanma riski"),
]
GIRDILER = ["Ticari yoğunluk", "Toplu taşıma", "Polis yakınlığı",
            "Ekonomik yoksunluk", "Aydınlatma yetersizliği"]
SONUCLAR = ["Hırsızlık", "Gasp", "Yaralama", "Uyuşturucu"]
ONERILER = {
    "Ticari yoğunluk": "Esnafla ortak kamera ve uyarı ağı kurulabilir.",
    "Toplu taşıma": "Durak çevrelerinde görünürlük ve devriye artırılabilir.",
    "Polis yakınlığı": "Devriye sıklığı artırılabilir.",
    "Ekonomik yoksunluk": "İstihdam, gençlik ve sosyal destek programları düşünülebilir.",
    "Aydınlatma yetersizliği": "Sokak aydınlatması iyileştirilebilir.",
}


def calistir(girdi, tur=30, egim=3.0):
    """Girdiler sabit tutulur, diğer kavramlar dengeye gelene kadar güncellenir."""
    a = {k: 0.5 for b in BAGLAR for k in b[:2]}
    a.update(girdi)
    for _ in range(tur):
        yeni = dict(a)
        for kavram in a:
            if kavram not in GIRDILER:
                toplam = sum(w * (a[n] - 0.5) for n, s, w, _ in BAGLAR if s == kavram)
                yeni[kavram] = 1 / (1 + exp(-egim * toplam))
        a = yeni
    return a


def mesafe(e1, b1, e2, b2):
    x = sin(radians(e2 - e1) / 2) ** 2 + cos(radians(e1)) * cos(radians(e2)) * sin(radians(b2 - b1) / 2) ** 2
    return 12742000 * asin(sqrt(x))


def cevre_verisi():
    """Dükkân, durak ve polis noktalarını OpenStreetMap'ten bir kez indirir."""
    if CEVRE.exists():
        return pd.read_csv(CEVRE, encoding="utf-8-sig")
    kutu = "(36.90,35.18,37.11,35.66)"
    sorgu = (f'[out:json][timeout:90];(nwr["shop"]{kutu};'
             f'nwr["amenity"~"^(restaurant|cafe|fast_food|bank|atm|marketplace|police)$"]{kutu};'
             f'node["highway"="bus_stop"]{kutu};);out center;')
    cevap = requests.post("https://overpass-api.de/api/interpreter", data={"data": sorgu},
                          headers={"User-Agent": "adana-olay-haritasi-ders-projesi"}, timeout=120)
    cevap.raise_for_status()
    satirlar = []
    for o in cevap.json()["elements"]:
        yer, etiket = o.get("center", o), o.get("tags", {})
        tur = ("polis" if etiket.get("amenity") == "police"
               else "durak" if etiket.get("highway") == "bus_stop" else "ticaret")
        satirlar.append((tur, yer["lat"], yer["lon"]))
    if not satirlar:
        raise ValueError("boş cevap")
    df = pd.DataFrame(satirlar, columns=["tur", "enlem", "boylam"])
    df.to_csv(CEVRE, index=False, encoding="utf-8-sig")
    return df


def mahalle_degerleri(koordinat, cevre):
    """Her mahallenin 0-1 arası çevre değerleri (diğer mahallelere göre)."""
    satirlar = []
    for r in koordinat.dropna(subset=["enlem", "boylam"]).itertuples():
        d = [(t, mesafe(r.enlem, r.boylam, e, b)) for t, e, b in cevre.itertuples(index=False)]
        polis = min((m for t, m in d if t == "polis"), default=3000)
        satirlar.append({
            "İlçe": r.İlçe, "Mahalle": r.Mahalle,
            "ticaret": sum(t == "ticaret" and m <= 600 for t, m in d),
            "durak": sum(t == "durak" and m <= 600 for t, m in d),
            "Polis yakınlığı": max(0.0, 1 - polis / 3000),
        })
    df = pd.DataFrame(satirlar)
    n = max(len(df) - 1, 1)
    df["Ticari yoğunluk"] = (df["ticaret"].rank(method="min") - 1) / n
    df["Toplu taşıma"] = (df["durak"].rank(method="min") - 1) / n
    return df


def sema(a):
    satirlar = ['digraph { rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fillcolor="#151b2e", color="#22d3ee", fontcolor="#e6edf7"]; edge [fontcolor="#e6edf7"];']
    satirlar += [f'"{k}" [label="{k}\\n{v:.0%}"];' for k, v in a.items()]
    for n, s, w, _ in BAGLAR:
        renk = "#fb3f6c" if w > 0 else "#38bdf8"
        satirlar.append(f'"{n}" -> "{s}" [label="{w:+.1f}", color="{renk}"];')
    return "".join(satirlar) + "}"


def goster(df, koordinat):
    st.info("Bu bir karar destek denemesidir. Bağlantılar kanıtlanmış nedenler değil, "
            "varsayımlardır; yüzdeler suç olasılığı değil, 0-100 arası model puanıdır (50 = nötr).")
    try:
        degerler = mahalle_degerleri(koordinat, cevre_verisi())
    except (requests.RequestException, ValueError, KeyError):
        st.warning("Çevre verisi alınamadı. Biraz sonra sayfayı yenile.")
        return

    sayilar = df[df["Mahalle"] != ""].groupby(["İlçe", "Mahalle"]).size()
    secenekler = sorted(zip(degerler["İlçe"], degerler["Mahalle"]),
                        key=lambda x: -sayilar.get(x, 0))
    ilce, mahalle = st.selectbox("Mahalle", secenekler,
                                 format_func=lambda x: f"{x[1]} ({x[0]}): {sayilar.get(x, 0)} olay")
    satir = degerler[(degerler["İlçe"] == ilce) & (degerler["Mahalle"] == mahalle)].iloc[0]
    st.caption(f"600 m içinde haritada kayıtlı {satir['ticaret']} işletme ve {satir['durak']} durak "
               "(OpenStreetMap eksik olabilir).")

    kayit = (pd.read_csv(GIRDI, encoding="utf-8-sig") if GIRDI.exists()
             else pd.DataFrame(columns=["İlçe", "Mahalle", "Ekonomik yoksunluk", "Aydınlatma yetersizliği"]))
    bu = (kayit["İlçe"] == ilce) & (kayit["Mahalle"] == mahalle)
    temel = {k: float(satir[k]) for k in GIRDILER[:3]}

    st.markdown("**Senin gözlemin** (bilmiyorsan 0.5 bırak; etkisiz sayılır)")
    for k in GIRDILER[3:]:
        ilk = float(kayit.loc[bu, k].iloc[0]) if bu.any() else 0.5
        temel[k] = st.slider(k, 0.0, 1.0, ilk, 0.1, key=f"g-{ilce}-{mahalle}-{k}")
    if st.button("Bu gözlemi kaydet"):
        kayit = kayit[~bu]
        kayit.loc[len(kayit)] = [ilce, mahalle] + [temel[k] for k in GIRDILER[3:]]
        kayit.to_csv(GIRDI, index=False, encoding="utf-8-sig")
        st.success("Kaydedildi.")

    a = calistir(temel)
    st.subheader("Model puanı ve gözlenen olaylar")
    gozlenen = df[(df["İlçe"] == ilce) & (df["Mahalle"] == mahalle)]["Suç türü"].value_counts()
    st.dataframe(pd.DataFrame({"Suç türü": SONUCLAR,
                               "Model puanı": [round(100 * a[s]) for s in SONUCLAR],
                               "Haberdeki olay": [int(gozlenen.get(s, 0)) for s in SONUCLAR]}),
                 hide_index=True)

    st.subheader("Neden?")
    hedef = st.selectbox("Açıklanacak suç türü", SONUCLAR)
    etkiler = sorted(((w * (a[n] - 0.5), n, g) for n, s, w, g in BAGLAR if s == hedef), reverse=True)
    for etki, neden, gerekce in etkiler:
        if abs(etki) < 0.02:
            continue
        yon = "artırıyor" if etki > 0 else "azaltıyor"
        st.write(f"- **{neden}** (puan {100 * a[neden]:.0f}) riski {yon}. {gerekce}.")
        alt = [n for n, s, w, _ in BAGLAR if s == neden and abs(a[n] - 0.5) > 0.05]
        if alt:
            st.caption(f"{neden} şunlardan etkileniyor: {', '.join(alt)}")
    if all(abs(e[0]) < 0.02 for e in etkiler):
        st.write("Belirgin bir etken yok.")

    st.subheader("Ya şöyle olsaydı?")
    senaryo = {k: st.slider(f"{k} (senaryo)", 0.0, 1.0, float(round(v, 1)), 0.1,
                            key=f"s-{ilce}-{mahalle}-{k}-{v:.1f}") for k, v in temel.items()}
    # Dokunulmayan sürgüler asıl değeri korur
    senaryo = {k: temel[k] if v == round(temel[k], 1) else v for k, v in senaryo.items()}
    b = calistir(senaryo)
    for sutun, s in zip(st.columns(len(SONUCLAR)), SONUCLAR):
        fark = round(100 * b[s]) - round(100 * a[s])
        sutun.metric(s, f"{100 * b[s]:.0f}", f"{fark:+d}" if fark else None, delta_color="inverse")

    degisen = [k for k in GIRDILER if abs(senaryo[k] - temel[k]) > 0.001]
    yuksek = [k for k in ("Ekonomik yoksunluk", "Aydınlatma yetersizliği") if temel[k] > 0.6]
    if temel["Polis yakınlığı"] < 0.4:
        yuksek.append("Polis yakınlığı")
    if temel["Ticari yoğunluk"] > 0.6:
        yuksek.append("Ticari yoğunluk")
    if temel["Toplu taşıma"] > 0.6:
        yuksek.append("Toplu taşıma")
    if yuksek:
        st.subheader("Öneriler")
        for k in yuksek:
            st.write(f"- {ONERILER[k]}")
    if degisen:
        st.caption("Senaryoda değiştirilen: " + ", ".join(degisen))

    with st.expander("Neden-sonuç şeması", expanded=True):
        st.graphviz_chart(sema(b))
    with st.expander("Bağlantıların gerekçeleri"):
        st.dataframe(pd.DataFrame(BAGLAR, columns=["Neden", "Sonuç", "Ağırlık", "Gerekçe"]), hide_index=True)
