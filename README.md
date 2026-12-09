# It’s a Plan görev takibi

Codex, Gemini CLI, Google Antigravity ve Claude Code için bir skill. Geliştirme görevlerini çalışma klasörüne bağladığın It’s a Plan projesinde takip eder. Aynı iş için açılmış kaydı bulur, ilerlemeyi günceller ve doğrulama kanıtlarını kayda ekler.

## Kurulum

Python 3.9 veya üzeriyle çalışır.

```sh
gh repo clone MesutARIDORU/itsaplan-tracking
cd itsaplan-tracking
python3 scripts/install.py
```

Belirli bir araç için örneğin `python3 scripts/install.py --clients claude` komutunu kullanabilirsin.

## İlk kullanım

Takip etmek istediğin projeyi aç. Yeni bir sohbette **“Bu projeyi It’s a Plan ile takip et”** de. Projenin web bağlantısını aynı mesajda verirsen skill siteyi ve projeyi MCP üzerinden doğrular. Yalnızca site adresini verirsen ardından proje adını, kodunu veya bağlantısını sorar.

Seçim klasöre kaydedilir. Skill, işe başlamadan önce sohbette **It’s a Plan** başlığı altında aktif görevin numarasını, başlığını ve durumunu gösterir. Teslim tarihi, ilişkili görev veya yüksek öncelik varsa bunları da görürsün. Sohbette aktif veya ilişkili bir görev numarasına tıklayarak doğrudan o görevi açabilirsin. Panoda `AI` etiketine göre filtreleyerek skill’in açtığı görevleri ve alt görevleri görebilirsin.

Görev özetinde **Bekleyen görevler**, **Devam edenler** ve **Önceliğe göre** seçenekleri yer alır. Bir görünüm bağlantısına tıklayarak güncel listeyi panoda açabilirsin. Sohbet istemcin seçim düğmeleri sunuyorsa düğmeye tıklaman, listeyi MCP’den yeniden getirip sohbette gösterir. Aynı seçenekleri yazarak da kullanabilirsin. [Proje sorguları ve görünüm bağlantıları](references/project-queries.md)

[İstemciye göre MCP kurulumu ve kimlik doğrulama](references/setup.md) · [Görev ve kanıt takibi](SKILL.md)
