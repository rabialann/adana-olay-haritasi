"""Adana olay haritası - ilk sürüm. Çalıştırma: streamlit run app.py"""
from html import escape
from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from branca.element import MacroElement, Template
from folium.plugins import HeatMap
from geopy.exc import GeopyError
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
from streamlit_folium import st_folium

import model

KLASOR = Path(__file__).parent
VERI = KLASOR / "olaylar.csv"
KOORDINAT = KLASOR / "koordinatlar.csv"
SUTUNLAR = ["Suç türü", "İlçe", "Mahalle"]
RENKLER = {"Hırsızlık": "#22d3ee", "Yaralama": "#fb923c", "Uyuşturucu": "#c084fc",
           "Gasp": "#fb3f6c", "Diğer": "#94a3b8"}
STIL = """
<style>
.baslik {padding: 22px 28px; border-radius: 16px; margin-bottom: 14px;
  background: linear-gradient(120deg, #111a33, #1b1140 55%, #06303a);
  border: 1px solid #2b3a67; box-shadow: 0 0 28px rgba(34,211,238,.18);}
.baslik h1 {margin: 0; padding: 0; font-size: 2.3rem; letter-spacing: .5px;
  background: linear-gradient(90deg, #22d3ee, #c084fc, #fb3f6c);
  -webkit-background-clip: text; background-clip: text; color: transparent;}
.baslik p {margin: 6px 0 0; color: #9fb0d0;}
[data-testid="stMetric"] {background: #151b2e; border: 1px solid #2b3a67;
  border-radius: 14px; padding: 14px 18px; box-shadow: 0 0 14px rgba(34,211,238,.10);}
.etiket {display: inline-block; margin-right: 16px; color: #cbd5e1; font-size: .9rem;}
.etiket i {display: inline-block; width: 11px; height: 11px; border-radius: 50%; margin-right: 6px;}
</style>
"""


class KoyuAltlik(MacroElement):
    """OpenStreetMap altlığını (yalnızca zemini) koyu renge çevirir."""
    _template = Template("""
    {% macro script(this, kwargs) %}
    {{ this._parent.get_name() }}.getPane("tilePane").style.filter =
        "invert(1) hue-rotate(180deg) brightness(.85) contrast(.95) saturate(.6)";
    {% endmacro %}
    """)


def veri_oku():
    df = pd.read_csv(VERI, encoding="utf-8-sig", dtype=str)
    if len(df.columns) == 1:  # noktalı virgülle kaydedilmişse
        df = pd.read_csv(VERI, encoding="utf-8-sig", dtype=str, sep=";")
    eksik = [s for s in SUTUNLAR if s not in df.columns]
    if eksik:
        st.error(f"olaylar.csv içinde şu sütunlar yok: {', '.join(eksik)}")
        st.stop()
    return df.dropna(subset=["Suç türü"]).fillna("")


def koordinatlari_al(df):
    """Her mahallenin koordinatını bir kez sorar ve koordinatlar.csv'ye yazar."""
    if KOORDINAT.exists():
        k = pd.read_csv(KOORDINAT, encoding="utf-8-sig")
    else:
        k = pd.DataFrame(columns=["İlçe", "Mahalle", "enlem", "boylam"])
    bilinen = set(zip(k["İlçe"], k["Mahalle"]))
    gereken = set(zip(df["İlçe"], df["Mahalle"]))
    yeni = sorted((i, m) for i, m in gereken - bilinen if i and m)
    if not yeni:
        return k

    sorgula = RateLimiter(
        Nominatim(user_agent="adana-olay-haritasi-ders-projesi", timeout=10).geocode,
        min_delay_seconds=1.1,
        swallow_exceptions=False,
    )
    cubuk = st.progress(0.0, "Mahalle koordinatları alınıyor...")
    for sira, (ilce, mahalle) in enumerate(yeni, 1):
        try:
            yer = sorgula(f"{mahalle} Mahallesi, {ilce}, Adana, Türkiye")
        except GeopyError:
            st.warning("Harita servisine ulaşılamadı. İnternetini kontrol edip sayfayı yenile.")
            break
        uygun = yer and 36.5 < yer.latitude < 38.5 and 34.6 < yer.longitude < 36.6
        k.loc[len(k)] = [ilce, mahalle,
                         yer.latitude if uygun else None,
                         yer.longitude if uygun else None]
        k.to_csv(KOORDINAT, index=False, encoding="utf-8-sig")
        cubuk.progress(sira / len(yeni))
    cubuk.empty()
    return k


st.set_page_config(page_title="Adana Olay Haritası", layout="wide")
st.markdown(STIL + '<div class="baslik"><h1>ADANA OLAY HARİTASI</h1>'
            '<p>Akıllı karar destek sistemi · Yalnızca haberlere yansıyan olayları gösterir; '
            'gerçek suç oranı değildir.</p></div>', unsafe_allow_html=True)

if not VERI.exists():
    st.error("olaylar.csv bulunamadı. Tabloyu CSV olarak indirip app.py ile aynı klasöre koy.")
    st.stop()

df = veri_oku()
turler = st.sidebar.multiselect("Suç türü", sorted(df["Suç türü"].unique()))
ilceler = st.sidebar.multiselect("İlçe", sorted(i for i in df["İlçe"].unique() if i))
isi = st.sidebar.checkbox("Isı haritası")

secim = df
if turler:
    secim = secim[secim["Suç türü"].isin(turler)]
if ilceler:
    secim = secim[secim["İlçe"].isin(ilceler)]

koordinat = koordinatlari_al(df)
birlesik = secim.merge(koordinat, on=["İlçe", "Mahalle"], how="left")
haritada = birlesik.dropna(subset=["enlem", "boylam"])

sekme_harita, sekme_neden = st.tabs(["Harita", "Neden? (model)"])
with sekme_neden:
    model.goster(df, koordinat)
with sekme_harita:
    a, b, c, d = st.columns(4)
    a.metric("Seçili olay", len(secim))
    b.metric("Haritada gösterilen", len(haritada))
    c.metric("Mahalle sayısı", len(haritada[["İlçe", "Mahalle"]].drop_duplicates()))
    d.metric("En sık suç türü", secim["Suç türü"].mode().iat[0] if len(secim) else "-")
    st.markdown("".join(f'<span class="etiket"><i style="background:{r}"></i>{t}</span>'
                        for t, r in RENKLER.items()), unsafe_allow_html=True)

    harita = folium.Map(location=[37.0, 35.32], zoom_start=12)
    KoyuAltlik().add_to(harita)
    for (ilce, mahalle), grup in haritada.groupby(["İlçe", "Mahalle"]):
        dagilim = "<br>".join(f"{escape(t)}: {n}" for t, n in grup["Suç türü"].value_counts().items())
        renk = RENKLER.get(grup["Suç türü"].value_counts().index[0], "#94a3b8")
        konum = [grup["enlem"].iloc[0], grup["boylam"].iloc[0]]
        folium.CircleMarker(konum, radius=14 + 5 * len(grup), stroke=False,
                            fill=True, fill_color=renk, fill_opacity=0.18,
                            interactive=False).add_to(harita)  # parlama halkası
        folium.CircleMarker(
            [grup["enlem"].iloc[0], grup["boylam"].iloc[0]],
            radius=6 + 4 * len(grup),
            color=renk,
            fill=True,
            fill_opacity=0.75,
            tooltip=f"{mahalle} ({ilce}): {len(grup)} olay",
            popup=folium.Popup(f"<b>{escape(mahalle)}</b><br>{dagilim}", max_width=250),
        ).add_to(harita)
    if isi and not haritada.empty:
        HeatMap(haritada[["enlem", "boylam"]].values.tolist(), radius=30).add_to(harita)

    st_folium(harita, use_container_width=True, height=550, returned_objects=[])

    st.subheader("En çok olay görülen mahalleler")
    ozet = (secim[secim["Mahalle"] != ""].groupby(["İlçe", "Mahalle"]).size()
            .reset_index(name="Olay").sort_values("Olay", ascending=False).head(10))
    sol, sag = st.columns(2)
    sol.dataframe(ozet, hide_index=True)
    sag.bar_chart(secim["Suç türü"].value_counts(), color="#22d3ee", horizontal=True)

    with st.expander("Olayların listesi ve kaynakları"):
        st.dataframe(secim, hide_index=True,
                     column_config={"Haber linki": st.column_config.LinkColumn()})

    eksik = birlesik[birlesik["enlem"].isna()]
    if not eksik.empty:
        with st.expander(f"Haritada gösterilemeyen {len(eksik)} olay"):
            st.write("Mahallesi boş ya da koordinatı bulunamadı. "
                     "Koordinatı koordinatlar.csv dosyasına elle yazabilirsin.")
            st.dataframe(eksik[["Suç türü", "İlçe", "Mahalle"]], hide_index=True)
