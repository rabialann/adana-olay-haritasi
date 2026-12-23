# Adana Olay Haritası

Adana'da habere yansıyan adli olayları harita üzerinde gösteren ve mahalle bazında neden-sonuç modeliyle açıklamaya çalışan bir ders projesi (Çoklu Ortam).

> **Uyarı:** Veriler yalnızca haberlere yansıyan olaylardan derlenmiş küçük bir örneklemdir. Gerçek suç oranını göstermez; hiçbir mahalle hakkında güvenlik yargısı olarak kullanılmamalıdır.

## Özellikler

- Suç türü ve ilçeye göre filtrelenebilen harita ve ısı haritası
- Olay listesi ve haber kaynak bağlantıları
- Bulanık Bilişsel Harita ile mahalle için model puanı ve "Neden?" açıklaması
- "Ya şöyle olsaydı?" senaryo denemesi ve öneriler

Modeldeki bağlantı ağırlıkları ölçülmemiştir; literatüre dayanan varsayımlardır. Model puanı suç olasılığı değildir.

## Kurulum ve çalıştırma

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Dosyalar

| Dosya | İçerik |
| --- | --- |
| `app.py` | Arayüz ve harita |
| `model.py` | Neden-sonuç modeli |
| `tema.py` | Koyu tema ayarını yeniden oluşturur |
| `olaylar.csv` | Haberlerden derlenen olaylar |
| `koordinatlar.csv` | Mahalle koordinatları |
| `cevre.csv` | İşletme, durak ve polis noktaları |
| `mahalle_bilgisi.csv` | Elle girilen mahalle gözlemleri |

## Veri kaynakları

- Olaylar: `olaylar.csv` içinde bağlantısı verilen haber siteleri
- Koordinatlar ve çevre verisi: © [OpenStreetMap katkıcıları](https://www.openstreetmap.org/copyright) (ODbL)
