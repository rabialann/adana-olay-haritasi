"""Bir kez çalıştır: python tema.py  (koyu temayı ayarlar)."""
from pathlib import Path

klasor = Path(__file__).parent / ".streamlit"
klasor.mkdir(exist_ok=True)
(klasor / "config.toml").write_text(
    '[theme]\nbase="dark"\nprimaryColor="#22d3ee"\nbackgroundColor="#0b0f1a"\n'
    'secondaryBackgroundColor="#151b2e"\ntextColor="#e6edf7"\n', encoding="utf-8")
print("Koyu tema ayarlandı. Uygulamayı kapatıp yeniden başlat.")
