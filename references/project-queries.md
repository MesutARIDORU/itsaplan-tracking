# Sohbetten proje görevlerini görüntüleme

## Seçimi sohbette aç

Her seçimde bağlı projenin güncel `get_project` sonucunu kullan. Aşağıdaki durum türlerini `columns[].stateType` üzerinden o projenin sütun kimliklerine eşleştir. Bir durum türü birden fazla sütuna karşılık gelebilir.

| Seçenek | Dahil olan durum türleri | Görünümde gruplama |
| --- | --- | --- |
| Bekleyen görevler | `backlog`, `unstarted` | Durum (`status`) |
| Devam edenler | `started` | Durum (`status`) |
| Önceliğe göre | `backlog`, `unstarted`, `started` | Öncelik (`priority`) |

Her eşleşen sütun için `list_issues` çağır. `projectKey` olarak doğrulanmış tam proje referansını, `columnId` olarak o sütunun kimliğini ver. `sort="priority"`, `dir="asc"`, `limit=500` kullan. Arşiv kayıtlarını dışarıda tut. Kullanıcı bir öncelik seçmişse o `priority` filtresini de gönder. Önceliği atanmamış görevler için dönen kayıtlardaki boş `priority` değerini kullan.

Sonuçları görev kimliğine göre tekilleştir. Öncelik sırası **Acil** (`urgent`), **Yüksek** (`high`), **Orta** (`medium`), **Düşük** (`low`), **Atanmamış** (boş) şeklindedir. Öncelik listesini bu sırayla grupla. Seçilen listenin toplamını ve ilk on görevi tıklanabilir numara, başlık, durum ve öncelikle aynı sohbet mesajında göster. Sonuç boşsa bunu tek cümleyle belirt. Bir sütun sorgu sınırına ulaşmışsa sayıyı alt sınır olarak belirt. Başarısız bir sorguda hangi sütunun okunamadığını bildir.

Getirilen sonuçlarda başka satırlar varsa **Sonraki 10** seçimini sun. Bu seçim aynı sorgunun sıralı sonuçlarındaki sonraki satırları sohbete yazar. Metin tabanlı istemcide kullanıcı “devamını göster” yazabilir. Kullanıcı başka bir liste seçtiğinde veya yenileme istediğinde MCP’den güncel sonuçları çekip ilk sayfadan başla.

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
