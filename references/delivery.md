# Görev kaydı, kanıt ve teslim

## İşe başlarken

- Kullanıcının başlattığı işi doğrulanmış projedeki mevcut kayda bağla. Aynı kapsamda kayıt yoksa yeni kayıt aç. Bakım veya geliştirmeye başlamadan önce panoyu devam durumuna al ve gerekirse kapsamı netleştiren bir başlangıç yorumu ekle. Bir listeden görevi açıp kapsamına bakmak işe başlama sayılmaz.
- Performans veya kullanım kolaylığı gibi ölçülebilir bir hedef varsa, değişiklikten önce ilgili ölçümü al. Sonraki karşılaştırmada kullanılacak senaryoyu ve ortamı kısaca kaydet.

## Görsel kanıt

1. **Mevcut ekran.** İşe başlamadan önce etkilenen arayüzü çalışan sürümde aç. İlgili durumun gerçek ekran görüntüsünü görev kaydına ekle. Örnek dosya adı `NAV-123-once-mobil.jpg`.
2. **Tasarım önerisi.** Uygulamadan önce önemli değişikliği gösteren taslak, prototip veya açıklamalı karşılaştırmayı görev kaydına ekle. Taslağın hangi ekranı ve akışı gösterdiğini yorumda belirt. Dosyayı `NAV-123-taslak.jpg` gibi açıkça adlandır. Kullanıcı onayı istenmişse taslağı onay için sun.
3. **Uygulanan ekran.** İş bitince yeni derlemeyi çalıştır, gerçek etkileşimi doğrula ve ortaya çıkan ekranı ekle. Karşılaştırma için mümkünse aynı pencere genişliğini ve ekran durumunu kullan. Gerekiyorsa bir masaüstü, bir mobil görüntü ekle. Örnek dosya adı `NAV-123-sonra-mobil.jpg`.

Her ek için kişisel bilgileri, sırları ve ilgisiz alanları çıkar. `evidence.py KAYNAK ÇIKTI.jpg` ile okunabilir JPEG hazırla. Varsayılan kalite %70, büyük görüntülerde %65 veya %60 kullanılır. `add_attachment` çağrısında gerçek dosyanın Base64 içeriğini, `filename` ve `contentType=image/jpeg` değerlerini gönder. Dönen ek kimliğini doğrula. Görüntü alınamıyorsa hangi aşamanın eksik kaldığını ve nedenini kayda yaz. Görsel olmayan işlerde uygun test sonucunu, ölçümü veya kısa log kesitini kullan.

## Çalışma sürerken

- Planı etkileyen kapsam değişikliğini, önemli ilerlemeyi veya zor bir seçimde alınan kararı olay gerçekleştiğinde yorumla. Birkaç cümleyle neyle karşılaştığını, nasıl karar verdiğini ve kararın hangi kanıta dayandığını yaz. Kayda yalnızca kullanılan belgelerin, PR’ın ve ilgili görevlerin bağlantılarını ekle. Bağlantıyı ilgili cümlenin sonuna koy.
- İş takılırsa beklemeden görev yorumuna engeli, tamamlanan kısmı ve ilerlemek için gereken adımı yaz. Engel başka bir gerçek görevse doğrulayıp `link_issues` ile bağla. Takım panosunda bu duruma ayrılmış uygun bir sütun varsa onu kullan.
- Kullanıcı işi askıya alırsa nedeni ve hangi koşulda devam edileceğini hemen kaydet. Pano destekliyorsa görevi askı sütununa taşı. Bu sütun yoksa durumu yorumda belirt. Engel kalktığında veya iş yeniden başladığında kaydı güncelle ve gerekiyorsa devam sütununa dön.
- Bağlantı kesilirse kayda yazılamayan son durumu sakla. Bağlantı geri geldiğinde önce kaydı oku ve eksik güncellemeyi gönder.

## Teslimi kaydederken

Sonuçla doğrulamayı birkaç cümlede birleştir. Ölçülebilir bir iyileştirme için **ölçüm adı, önceki değer, yeni değer ve birim** ver. Senaryoyu, ortamı ve sonuçları etkileyen sınırlamayı belirt. Farklı koşullarda ölçülen sonuçları ayrı göster. Başlangıç değeri eksikse yalnızca ölçülen değeri ver. Örneğin SQL isteği için aynı veri aralığındaki yanıt süresi, arayüz için aynı genişlikte yatay taşma, akış için tamamlamak gereken adım sayısı.

Doğrulamayı ve ekleri kontrol edip sonucu kayda işle. Kullanıcının istediği kapsam tamamlandıysa ilgili kayıtları tamamlandı sütununa taşı. Bekleyen işi ve açık engeli sonuç yorumuna yaz.

## Türkçe görev metinleri

İstemcinin skill listesinde veya yerel skill dizinlerinde `insanlik-oldu-mu` varsa beceriyi oku. Görev başlığı, açıklaması ve yorumları teknik doküman diliyle doğal Türkçeye getir. Yazım adımı görev ve kanıt güncellemesinin parçasıdır. Tarihleri, sayıları, teknik terimleri, görev kodlarını, durumları ve kaynak bağlantılarını koru. Skill’in imzasını ve metin inceleme çıktısını görev kaydına kopyalama. Görev kaydının kendisini ve `AI` etiketinin uygulandığı durumları mevcut kurallara göre işle. Bu beceri kurulu değilse aynı doğruluk ve açıklıkla doğrudan yaz.
