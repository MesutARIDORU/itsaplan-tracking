![Bakelor It’s a Plan](assets/bakelor-itsaplan.svg)

# It’s a Plan görev takibi

Codex, Gemini CLI, Google Antigravity ve Claude Code için bir skill. Geliştirme görevlerini çalışma klasörüne bağladığın It’s a Plan projesinde takip eder. Aynı iş için açılmış kaydı bulur, ilerlemeyi günceller ve doğrulama kanıtlarını kayda ekler.

## Kurulum

Node.js 18+ ve Python 3.9+ gerekir. Bu komut Codex, Gemini CLI, Antigravity ve Claude Code için ortak skill kopyasını kurar.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

Komut her açılışta GitHub’daki son kararlı sürümü bulur. Ortak kurulum varsa son kararlı sürüme geçirir. `--clients codex claude` ile istemci seçebilir, `--help` ile seçenekleri görebilirsin.

[Python ile doğrudan kurulum](references/setup.md#python-ile-doğrudan-kurulum)

## Güncellemeler

Skill, açıldığı gün GitHub’ı en fazla bir kez kontrol eder. Yeni bir sürüm bulursa **Şimdi güncelle** veya **Yarın tekrar sor** seçeneklerini gösterir. Aynı kullanıcıdaki dört istemci bu günlük hakkı paylaşır. Güncelleme onayladığın GitHub sürümünü uygular. [Eski bir kurulumdan geçiş ve zamanlanmış denetim](references/setup.md)

## İlk kullanım

Takip etmek istediğin projeyi aç. Yeni bir sohbette **“Bu projeyi It’s a Plan ile takip et”** de. Projenin web bağlantısını aynı mesajda verirsen skill siteyi ve projeyi MCP üzerinden doğrular. Yalnızca site adresini verirsen ardından proje adını, kodunu veya bağlantısını sorar.

Skill’i çağırdığında Codex Desktop’ta ilk yanıtın üstünde 140 × 24 piksellik Bakelor It’s a Plan imzası görünür. İmza açık ve koyu temayı izler. Adı seçip kopyalayabilirsin. Satır içi imza gösteremeyen istemcilerde aynı yerde **Bakelor It’s a Plan** yazar.

Proje seçimi klasöre kaydedilir. Skill, işe başlamadan önce sohbette aktif görevin numarasını, başlığını ve durumunu gösterir. Teslim tarihi, ilişkili görev veya yüksek öncelik varsa bunları da görürsün. Sohbette aktif veya ilişkili bir görev numarasına tıklayarak doğrudan o görevi açabilirsin. Panoda `AI` etiketine göre filtreleyerek skill’in açtığı görevleri ve alt görevleri görebilirsin.

Görev özetinden sonra **Bekleyen görevler**, **Devam edenler** veya **Önceliğe göre** seçeneğini aç. Sohbette çıkan listeden bir görev seç. Başlığını ve kapsamını gördükten sonra **Bunu yap** düğmesine basabilir veya “bunu yap” yazabilirsin. Skill bekleyen görevi başlatır, devam eden bir görevde ise aynı kayıt üzerinden çalışmayı sürdürür. **Listeye dön** ile başka bir görev seçebilirsin. Düğme desteği olmayan istemcilerde menüdeki numarayı veya görev kodunu yazabilirsin. [Sohbetten görev seçme](references/project-queries.md)

[İstemciye göre MCP kurulumu ve kimlik doğrulama](references/setup.md) · [Görev ve kanıt takibi](SKILL.md)

[Başlangıç, görsel kanıt, ölçüm ve engel kaydı](references/delivery.md)
