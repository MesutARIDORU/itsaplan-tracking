# Sohbetten proje görevlerini görüntüleme

## Seçimi sohbette aç

Her seçimde bağlı projenin güncel `get_project` sonucunu kullan. Aşağıdaki durum türlerini `columns[].stateType` üzerinden o projenin sütun kimliklerine eşleştir. Bir durum türü birden fazla sütuna karşılık gelebilir.

| Seçenek | Dahil olan durum türleri | Görünümde gruplama |
| --- | --- | --- |
| Bekleyen görevler | `backlog`, `unstarted` | Durum (`status`) |
| Devam edenler | `started` | Durum (`status`) |
| Önceliğe göre | `backlog`, `unstarted`, `started` | Öncelik (`priority`) |

Her eşleşen sütun için `list_issues` çağır. `projectKey` olarak doğrulanmış tam proje referansını, `columnId` olarak o sütunun kimliğini ver. `sort="priority"`, `dir="asc"`, `limit=500` kullan. Arşiv kayıtlarını dışarıda tut. Kullanıcı bir öncelik seçmişse o `priority` filtresini de gönder. Önceliği atanmamış görevler için dönen kayıtlardaki boş `priority` değerini kullan.

Sonuçları görev kimliğine göre tekilleştir. Öncelik sırası **Acil** (`urgent`), **Yüksek** (`high`), **Orta** (`medium`), **Düşük** (`low`), **Atanmamış** (boş) şeklindedir. Öncelik listesini bu sırayla grupla. Seçilen listenin toplamını ve bu sayfadaki görevleri tıklanabilir numara, başlık, durum ve öncelikle aynı sohbette göster. Sonuç boşsa bunu tek cümleyle belirt. Bir sütun sorgu sınırına ulaşmışsa sayıyı alt sınır olarak belirt. Başarısız bir sorguda hangi sütunun okunamadığını bildir.

## Listeden görev seç

Sonuç mesajının ardından “Hangi görev üzerinde çalışmak istersin?” sorusunu istemcinin seçim aracıyla sun. Her seçenek gerçek bir kaydın `identifier · title` metnini taşır. Benzer başlıkları görev numarası ayırt eder. Sohbet içinde her seçeneği doğrulanmış site, proje kimliği ve MCP’nin döndürdüğü sayısal görev kimliğiyle eşleştir. Metin tabanlı istemcide satır numarası gösterildiği sayfadaki kaydı seçer.

Sayfaya en fazla on görev koy. İstemcinin seçenek sınırı daha küçükse sayfayı buna göre küçült. Daha fazla görev olduğunda **Sonraki** için yer ayır. **Listelere dön** ile üç listeye geri gidilir. Sonraki sayfa aynı sıralı sonuçlardan devam eder. Yeni liste veya yenileme seçimi önceki görev seçimini temizler ve güncel MCP verisiyle ilk sayfayı açar. Boş listede diğer iki listeyi ve **Menüyü kapat** seçeneğini sun.

## Seçilen görevi yap

1. Görevin düğmesine basıldığında o seçeneğin sayısal kimliğiyle `get_issue` çağır. Dönen `projectId` ve `identifier` değerlerini eşleştirmeyle karşılaştır. Numarayı, başlığı, pano durumunu ve istenen sonucu kısa bir önizleme olarak göster. Eylem sorusunun başlığında da görev numarası yer alsın.
2. **Bunu yap** düğmesi veya aynı seçime verilen “bunu yap” yanıtı işe başlama talimatıdır. **Listeye dön** aynı sayfayı açar. **Menüyü kapat** seçimi kapatır. Geri dönüş ve kapatma önceki görev seçimini temizler. Bağlamda seçili görev yoksa “bunu yap” için görev seçeneklerini sun. Kullanıcı numarayı ve talimatı birlikte verirse doğrudan o kaydı çözümle.
3. Başlama anında aynı görev ve proje kimliğini MCP’den yeniden doğrula. Kayıt açıksa `get_project.columns` üzerinden durumunu eşleştir. `backlog` veya `unstarted` durumunda `update_issue` çağrısına yalnızca seçilen `issueId` ile projenin `started` türündeki uygun `columnId` değerini ver. Zaten `started` ise mevcut ilerlemeyi okuyup işe devam et. Kayıt bu arada kapanmış, arşivlenmiş, taşınmış ya da erişilemez olmuşsa güncel durumu bildir ve listeyi yenile.
4. Başlangıç özetinde seçilen görevi göster ve kayıtlı kapsamındaki ilk uygulanabilir adımı aynı sohbette gerçekleştir. Doğrulama ve kapanış için SKILL.md içindeki görev takibini izle. Aynı eylem yanıtı tekrar iletilirse mevcut çalışmayı ve kaydı kullan.

## Kullanıcı panoda açmayı istediğinde

1. Doğrulanmış proje referansıyla `list_views` çağır. Erişilebilir proje görünümünü adıyla birlikte filtreleri ve gruplaması üzerinden eşleştir. Ek bir filtre veya gizlenmiş bir grup sonucu daraltıyorsa bu görünümü kullanma. Farklı takımlar aynı proje kodunu kullanabilir.
2. Uygun bir görünüm varsa doğrudan onun bağlantısını ver. İstenen pano kısayolu eksikse ilgili görünümü aynı projede `create_view` ile bir kez oluştur. Yukarıdaki durum türlerini tek bir `statusType` koşulunun `values` dizisine ver. Tabloda her alt görevin ayrı satırda bir kez görünmesini sağla. Aşağıdaki örnek öncelik görünümü içindir.

   ```json
   {
     "name": "Önceliğe göre açık görevler",
     "isPrivate": false,
     "filters": {
       "conditions": [
         {"id": "work-state", "field": "statusType", "op": "is", "values": ["backlog", "unstarted", "started"]}
       ]
     },
     "display": {
       "layout": "table", "group": "priority", "sort": {"field": "priority", "dir": "asc"},
       "showEmptyGroups": false, "showSubtasks": false, "separateSubtasks": true
     }
   }
   ```

3. Diğer iki görünüm için adı, durum türlerini ve `group` değerini tablodan al. Mevcut kullanıcı görünümlerini koru. Oluşturma yanıtı belirsizse yeniden denemeden önce `list_views` ile eşleşeni ara. Sonraki sohbetlerde hazır görünümleri yeniden kullan.
4. Her bağlantı için kaydedilmiş görünümün gerçek kimliğini kullan. Adres `{site}/{teamRef}/{key}/view/{id}` biçimindedir. Web sitesinin alt dizinini koru, takım ve proje kodunu ayrı yol parçaları olarak kodla. Bu bağlantı projenin mevcut erişim izinleriyle açılır.
5. Görünümün açılması veya oluşturulması başarısız olursa bunu belirt. Erişilebilen görevleri sohbette göster.
