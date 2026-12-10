---
name: itsaplan-tracking
description: Connect a workspace to It’s a Plan through MCP in Codex, Gemini CLI, Google Antigravity or Claude Code. Use for project setup by name, code or web link, for development in a bound workspace, and to browse pending work, work in progress or priorities. Let the user pick a real issue in chat and say “do this” to start or resume it. Track tasks, subtasks, blockers, evidence and verification. Türkçe tetikleyiciler arasında görev takibi, projeyi bağla, ticket aç, kaydı güncelle, bekleyen görevleri göster, önceliğe göre listele ve seçtiğim görevi yap bulunur.
---

# It’s a Plan ile proje takibi

Yardımcıları bu SKILL.md dosyasının yanındaki `scripts/` dizininden, kullanıcının çalışma klasörünü hedefleyerek çalıştır. Yeni makinede skill kurulumu, istemciye özel MCP bağlantısı ve oturum açma için [kurulum kılavuzunu](references/setup.md) kullan.

## Sohbet açılışı

Skill her çağrıldığında ilk kullanıcıya görünür yanıtın başında **Bakelor It’s a Plan** logosunu kendi satırında göster. Ardından boş bir satır bırakıp görev özetini, listeyi veya kurulum sorusunu yaz. İlk işlem yerleşik seçim düğmelerini açıyorsa logoyu düğmelerden hemen önce sohbette göster. Aynı kullanımın sonraki mesajlarında başlığı yinelemek gerekmez.

**Codex Desktop** sohbetinde imzayı yerleşik Visualize ile göster. İmza 140 × 24 piksel yer kaplar, temayı izler ve adı metin olarak seçilebilir. İlk kullanımda, bu `SKILL.md` dosyasının bulunduğu dizinden aşağıdaki yardımcıyı çalıştır. Argüman olarak istemcinin **bu sohbete** ayırdığı gerçek görselleştirme dizinini ver.

```sh
python3 scripts/chat_header.py "SOHBETİN_GÖRSELLEŞTİRME_DİZİNİ"
```

Yardımcının döndürdüğü `visualize…` satırını ilk yanıta olduğu gibi, kod bloğunun dışında ve kendi satırında yerleştir. Sonraki satırı boş bırak. Aynı sohbette imzayı tekrar göstermen istendiğinde o referansı kullan. Skill güncellendiyse yardımcıyı yeniden çalıştır. Bu kural ilerleme mesajı ve son yanıt için de geçerlidir.

Diğer istemcilerde destekleniyorsa aynı vektör imzayı çerçevesiz, tıklama veya yakınlaştırma eylemi olmayan bir satır olarak göster. Yüzey yalnızca metin veya tıklanabilir medya destekliyorsa **Bakelor It’s a Plan** adını bağlantısız yaz. Kullanıcı logoyu dosya olarak istediğinde `assets/` içindeki SVG’yi veya temaya uygun 1× ya da 2× şeffaf PNG’yi paylaş.

## Günlük güncelleme

Skill her etkinleştiğinde, kurulu kopyadaki `python3 scripts/update.py check` komutunu çalıştır. Yardımcı, makinenin yerel takvim günü başına GitHub’ı en fazla bir kez denetler. Aynı kullanıcıdaki Codex, Gemini, Antigravity, Claude ve zamanlanmış çağrılar ortak durum dosyasını kullanır.

- Yalnızca `status: update_available` geldiğinde kullanıcıya dönen GitHub bağlantısını göster ve **Şimdi güncelle** ile **Yarın tekrar sor** seçeneklerini sun. Yerleşik yanıt düğmesi varsa kullan. Bu soruyu görev listesi seçiminden ayrı sun ve açık bir soru varsa güncelleme teklifini kısa bir metin olarak ilet. Güncelleme yanıtı beklenirken mevcut görevi sürdürebilirsin.
- Kullanıcı o teklifi açıkça onaylarsa `python3 scripts/update.py apply TAM_SÜRÜM_KİMLİĞİ` çalıştır. Kimlik, teklifteki `revision` olmalı. **Yarın tekrar sor** yanıtında `defer TAM_SÜRÜM_KİMLİĞİ` çalıştır. Yanıt gelmezse sonraki yerel takvim günündeki denetim yeni bir teklif verebilir. Aynı gün tekrar sorma. Zamanlanmış denetim yalnızca teklifi iletir.
- `updated` sonucu, yeni dosyaların kurulduğunu gösterir. Bir sonraki etkinleştirmede kurulu skill dosyasını baştan oku. Yardımcı ayrı yerel kopyaları `skipped` alanında bildirirse kullanıcıya bunları göster. Güncel durumda, aynı günlük denetimde veya geçici bağlantı hatasında normal iş akışına devam et.

## İlk bağlantı

1. `project.py status --workspace KLASÖR` ile klasörün eşlemesini oku. `confirmed: true` ise sonraki işe kayıtlı bağlantıyla başla. Başka makineden gelen veya hedefi dışarıdan değişmiş bir eşlemede kayıtlı site ve projeyi gösterip bir kez doğrulat. Kullanıcı o bağlantıyı zaten verdiyse aynı soruyu tekrarlama. Takip etkinleştirilmemiş bir klasörde sıradan bir geliştirme isteği geldiğinde kendiliğinden proje seçme.
2. Eşleme istendiğinde önce **“Hangi It’s a Plan web adresini kullanıyorsun? İstersen doğrudan proje bağlantısını da verebilirsin.”** diye sor ve yanıtı bekle. Yalnızca site adresi verilirse ikinci soru **“Bu klasörü hangi projeye bağlayalım? Projenin adını, kodunu veya doğrudan web adresini verebilirsin.”** olsun. Kullanıcının diline uy. Sağlanan bilgiyi yeniden sorma.
3. **Doğrudan proje bağlantısı tek başına yeterli girdidir.** Bağlantının başta veya ikinci soruda gelmesi aynı akışı başlatır. `project.py link --project-url BAĞLANTI` ile siteyi, takımı ve proje kodunu ayır. Önceden bir site seçildiyse `--site ADRES` ekle. İki site çelişirse hedefi netleştir. Özel bağlantı biçimlerinde sunucunun döndürdüğü ana proje bağlantısını kullan. Klasör adı veya daha önce başka projede kullanılan bir site varsayılan olamaz.
4. Aktif istemcide seçilen adresi kullanan MCP bağlantısını bul. Eksikse kılavuzdaki `connect.py` ile kur. İstemcinin döndürdüğü bağlantı adıyla **o sunucunun** araçlarını çağır. Önce `list_projects` ile erişilebilen projeyi bul. Ad/kod aramasında birden fazla eşleşme varsa takım ve proje adlarıyla seçim iste. Bağlantı verilmişse hem `teamRef` hem `key` eşleşmeli. `get_project` çağrısında listeden gelen tam `ref` değerini kullan. Dönen proje kimliğini ve MCP erişimini doğrula. Sonuç yoksa kullanıcının erişimini veya bağlantısını kontrol et.
5. `project.py bind` ile doğrulanmış site, uç nokta ve proje alanlarını kaydet. Doğrudan girilen proje bağlantısını da geçir. Yardımcı, klasördeki `.itsaplan/project.json` dosyasını ve dört aracın okuyabildiği proje talimatlarını hazırlar. Kullanıcı açıkça proje değiştirirse yeni hedefi aynı şekilde doğrulayıp `--replace` kullan. Başka bir projedeki açık kaydı yeni hedefe taşıma.

## Sohbette aktif görev

Takip edilen bir işe başladığında, önceki işi yeni bir sohbette sürdürdüğünde veya aktif görev değiştiğinde üzerinde çalışacağın kaydı bul ya da aç. Başlangıç durumunu panoya işledikten sonra `get_issue` veya `get_issue_by_number` ile ayrıntılarını oku. Asıl işe başlamadan önce kullanıcıya ayrı bir sohbet mesajı gönder. Alt görev üzerinde çalışıyorsan başlığa o kaydı al. Aynı kaydı aynı sohbette izlerken özeti bir kez göstermek yeterlidir.

Tıklanabilir görev numarasını (`identifier`) ve görev başlığını (`title`) birlikte yaz. Bu özet açılış mesajıysa doğrudan logonun altına gelir. Ayrıntıları sohbetin dilinde normal Markdown olarak göster. Aşağıdaki şablonda yer tutucuları gerçek değerlerle değiştir ve yalnızca dolu satırları kullan.

```markdown
**[{görev numarası}]({görev adresi}) · {görev başlığı}**

- Durum · {pano sütunu}
- Teslim tarihi · {gün ay yıl}
- {ilişki türü} · [{diğer görevin numarası}]({diğer görevin adresi}) · {başlığı}
```

- Sohbette bir görev numarası yazdığında onu doğrudan o görevin sayfasına bağla. Normal web adresi `{site}/{teamRef}/issue/{identifier}` biçimindedir. Eşlemedeki web sitesi adresinin sonundaki `/` işaretini kaldır, varsa kurulumun alt dizinini koru. `teamRef` için görevin ait olduğu projenin güncel MCP değerini kullan. `teamRef` ve `identifier` değerlerini ayrı URL yol parçaları olarak kodla. Bu adresi MCP yanıtında URL alanı bulunmadığında da oluşturabilirsin. Bağlantı mevcut oturum ve proje izinleriyle çalışır.
- Durum için `columnId` ile `get_project.columns` içindeki sütun adını eşleştir. `dueDate` varsa takvim gününü koruyarak yaz. Yüksek veya acil öncelik kaydedilmişse onu da göster.
- Üst ve alt görevleri `parent` ve `subtasks` alanlarından, diğer ilişkileri `links` alanından al. `blocks` ilişkisinde `inward` diğer görevin bu görevi engellediğini, `outward` bu görevin diğerini engellediğini belirtir. Açık bir engeli ve üst görevi önce göster. Çok ilişki varsa kalanların sayısını ver. Kapanmış veya arşivlenmiş bir bağımlılığı güncel engel olarak gösterme.
- MCP erişilemiyorsa aynı başlığın altında görev bilgisinin doğrulanamadığını kısaca belirt. Bağlantı geri geldiğinde güncel kaydı okuyup özeti göster.

## Sohbetten proje görevlerine erişim

- İşin başlangıç özetinde veya kullanıcı görev seçmek istediğinde **Bekleyen görevler**, **Devam edenler** ve **Önceliğe göre** seçeneklerini sohbetin yerleşik yanıt düğmeleriyle sun. Codex’te mevcutsa `request_user_input_async` kullan. Seçim isteğe bağlıdır. Açık bir soru varken menüyü çoğaltma. Menü kapatılmışsa kullanıcının tekrar istemesini bekle.
- Liste seçilince resmi MCP’den güncel görevleri getir. Kullanıcı listenin adını zaten verdiyse bu adımdan başla. Sonuçlarla birlikte o sayfadaki gerçek görevleri **görev numarası · başlık** biçiminde seçilebilir düğmelerle sun. Liste boşsa diğer listeleri ve **Menüyü kapat** seçeneğini göster. Metin tabanlı istemcilerde aynı seçimleri numaralı olarak sun.
- Bir görev seçilince `get_issue` ile o kaydı oku, kapsamını sohbette kısaca göster ve **Bunu yap**, **Listeye dön**, **Menüyü kapat** eylemlerini sun. Listeleme ve önizleme salt okunurdur. **Bunu yap** yanıtı, düğmenin sunulduğu görevi başlatır. Kullanıcı görev numarasıyla birlikte doğrudan çalışma talimatı verdiyse o talimatla başla.
- Başlatırken proje ve görev kimliğini doğrula. Bekleyen kaydı devam sütununa taşı veya başlamış işe kaldığı yerden devam et. Seçilen kayıt üzerinde istenen işi gerçekleştir, doğrula ve sonucu o kayda işle. Pano görünümünü kullanıcı ayrıca istediğinde aç. [Görev seçimi, sayfalama ve işe başlama](references/project-queries.md)

## Her geliştirme görevinde

- Yeni sohbette bu klasörün eşlemesini oku. Aktif bağlantıdaki `get_project` sonucunun kimliğini kayıtlı `projectId` ile karşılaştır. Eski referans çalışmıyorsa aynı kurulumda `list_projects` ile aynı kimliği bulup güncel referansı kaydet. Site veya proje kimliği uyuşana kadar yazma işlemini beklet.
- İşin başında başlık ve ayırt edici terimlerle o projede `search_issues` çağır. Kullanıcı bir kayıt numarası verdiyse doğrudan `get_issue_by_number` ile aç ve proje kimliğini karşılaştır. Aynı işi kapsayan kaydı kullan. Tamamlanmış farklı bir teslimata ait benzer başlık, yeni işi o kayda eklemek için yeterli değildir.
- Yeni kayıt gerekiyorsa başlığı istenen sonuçla yaz. Açıklamaya kapsamı ve tamamlandığını nasıl anlayacağımızı ekle. Hatalarda görülen ve beklenen davranışı yaz. Panodaki gerçek sütun ve tür kimliklerini kullan. Çalışma başladığında kaydı devam durumuna al. Bağımsız teslimatları aynı ana kayda bağlı alt görevlere ayır. Alt görev özelliği kapalıysa projenin desteklediği kontrol listesini veya açıklamayı kullan.
  - Yeni görev veya alt görev açacağın zaman bağlı projenin `get_project` yanıtındaki `labels` listesinden `AI` etiketini bul. Önce tam adı, ardından büyük/küçük harf farkıyla aynı adı eşleştir. Bulamazsan aynı projede `create_label` ile `AI` oluştur. Çakışma veya yanıt kaybında projeyi yeniden okuyup oluşan etiketi kullan. Etiket kimliğini doğrulayamazsan kayıt açılışını beklet ve nedeni bildir.
  - `create_issue` çağrısında bu kimliği görev için seçilen diğer etiketlerle birlikte, tekrarsız olarak `labelIds` alanına ekle. Alt görevde aynı çağrıya `parentId` de ver. Böylece bir kişinin açtığı görevin altında skill’in açtığı alt görev kendi `AI` etiketini alır.
- Mevcut bir görevi veya alt görevi güncellerken `AI` etiketini otomatik ekleme. Durum, açıklama ve ilerleme güncellemelerinde `update_issue` çağrısından `labelIds` alanını çıkar. Bu alan gönderildiğinde tüm etiket listesini değiştirir.
- Kapsam, ilerleme ya da engel değiştiğinde mevcut kaydı güncelle. Bir başkasının notlarını, etiketlerini ve atamalarını koru. Cycle seçimini kullanıcının açık dönem kararına bırak. Bağlantı koparsa veya yazma yanıtı belirsizse aynı işlemi tekrarlamadan önce kaydı, alt görevleri, yorumları veya ekleri yeniden oku.
- Görsel değişikliklerde doğrulanan ekrandan, kişisel bilgileri ve sırları dışarıda bırakan bir görüntü al. `evidence.py KAYNAK ÇIKTI.jpg` ile JPEG hazırla. Varsayılan kalite %70, büyük görüntülerde %65 ve %60 kullanılır. Yazıların okunabildiğini kontrol et. `add_attachment` ile `filename`, `contentType=image/jpeg` ve gerçek dosyanın Base64 içeriğini gönder. Dönen ek kimliğini doğrula. Görsel olmayan işlerde gerçek test sonucunu, ölçümü veya kısa bir log kesitini kanıt olarak kullan.
- Tamamlandığında **Sonuç**, **Doğrulama** ve varsa **Açık kalanlar** başlıklarıyla kısa bir yorum yaz. Varsa gerçek PR bağlantısını ekle. Sonuç ve alt görevler doğrulandıktan sonra ilgili kayıtları panodaki tamamlandı durumuna taşı. Son mesajda görev numarasını da aynı biçimde tıklanabilir yaz.
- MCP kullanılamıyorsa hangi adımın aksadığını belirt. Bağımsız yerel çalışmayı sürdür, eşitlenmeyen işi devir özetinde tut. Erişim döndüğünde önce mevcut kayıtları kontrol et ve eksikleri tamamla. Başarılı bir MCP yanıtı almadan kayıt açıldı, dosya yüklendi veya görev kapandı deme.
