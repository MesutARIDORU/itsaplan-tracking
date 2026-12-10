# Kurulum ve ilk kullanım

## Skill paketini kur

Node.js 18+ ve Python 3.9+ ile terminalde çalıştır.

```sh
npx --yes --package=https://github.com/MesutARIDORU/itsaplan-tracking/releases/latest/download/itsaplan-tracking.tgz itsaplan-tracking --latest
```

Dört istemci varsayılan olarak seçilir. Belirli istemciler için komutun sonuna `--clients gemini claude` ekle. Kurulum ortak kopyayı kişisel `.agents/skills` dizinine yerleştirir. İstemci dizinlerinde bu kopyaya bağlantı kurar. Dizin bağlantısı desteklenmiyorsa dosyaları kopyalar. Kurulumu tekrar çalıştırabilirsin.

`--latest` GitHub Releases’ta yayımlanmış son kararlı sürümü indirir ve varsa eski ortak kurulumu yükseltir. Belirli bir sürüm için o sürümün numaralı paketini kullan. Sonraki güncellemeleri sohbetten de onaylayabilirsin. Bir Git kaynak klasöründe doğrudan çalışan skill’i Git ile güncelle.

Denetim makinenin yerel takvim gününü kullanır. Kişisel `.config/itsaplan-tracking/updates.json` dosyası aynı kullanıcıdaki istemciler arasında denetimi ve bekleyen teklifi eşler. Proje ve MCP ayar dosyalarına yazmaz. İstemci açık değilken de denetim istiyorsan istemcinin zamanlayıcısında kurulu yardımcıya `check` çağrısı yap. Yalnızca `update_available` sonucunda kullanıcıya teklif göster ve kurulum için o teklife verilen açık onayı bekle.

Çalışacağın projeyi aç. Yeni bir sohbette **“Bu projeyi It’s a Plan ile takip et”** de. Codex'te `$itsaplan-tracking`, Claude Code'da `/itsaplan-tracking` de kullanılabilir. Doğrudan projenin web bağlantısını bu ilk mesaja ekleyebilirsin.

### Python ile doğrudan kurulum

GitHub arşivini aç ve bu dizinde çalıştır. Windows’ta Python başlatıcısı kuruluysa `python3` yerine `py -3` kullanabilirsin.

```sh
python3 scripts/install.py
```

### GitHub sürümünü yayımla

`package.json` sürümünü artırıp değişiklikleri GitHub’a gönder. Ardından `bash scripts/publish-release.sh SURUM_NOTLARI.md` çalıştır. Betik hem numaralı paketi hem de sabit kurulum bağlantısının kullandığı `itsaplan-tracking.tgz` dosyasını yayımlar.

## MCP bağlantısını kur

Komutlardaki büyük harfli sözcükleri gerçek değerlerle değiştir. Komutları skill dizininden çalıştır. Çalışma klasörü proje köküdür. PowerShell veya başka bir kabukta aynı bağımsız değişkenleri o kabuğun tırnak kurallarıyla geçir.

```sh
python3 scripts/project.py status --workspace "KLASÖR"
python3 scripts/project.py link --project-url "PROJENİN_WEB_ADRESİ"
python3 scripts/connect.py --client codex --workspace "KLASÖR" --site "SİTE_ADRESİ"
```

`--client` için aşağıdaki adlardan aktif olanı kullan. Yardımcı mevcut adresi yeniden kullanır. Aynı adlı bir bağlantı başka sunucuya aitse ayrı bir ad seçer ve kullanacağın `alias` değerini döndürür. CLI paketli bir Codex kurulumunda gerekirse `--codex-bin` ile çalıştırılabilir dosyanın yolunu ver.

| İstemci | Yeni MCP kaydı | Bağlantıyı etkinleştirme |
| --- | --- | --- |
| `codex` | Yerleşik `codex mcp add` ile kullanıcı yapılandırması | OAuth gerekiyorsa `codex mcp login BAĞLANTI_ADI`. Araç listesini yeni oturumda yenile. |
| `gemini` | Proje `.gemini/settings.json` dosyasında `mcpServers` ve `httpUrl` | Gemini CLI'de `/mcp` ile kontrol et. İstenirse `/mcp auth BAĞLANTI_ADI` ile giriş yap. |
| `antigravity` | Proje `.agents/mcp_config.json` dosyasında `mcpServers` ve `serverUrl` | MCP sunucuları ekranında yenile ve istenen oturumu aç. Eski IDE kişisel `.gemini/antigravity/mcp_config.json` dosyasını kullanıyorsa `--legacy-antigravity` ver. |
| `claude` | Proje `.mcp.json` dosyasında `type: http` ve `url` | Claude Code'da projeyi aç, gerekiyorsa bağlantıyı onayla ve `/mcp` içinden kimlik doğrulamayı tamamla. |

Araç, sunucu yolu olarak seçilen site altında `api/mcp` kullanır. Kurulum farklı bir yol yayımlıyorsa sitenin MCP ayarlarında gösterilen tam adresi `--endpoint` ile geçir. Proje bağlantısı ile MCP uç noktası ayrı girdilerdir. Bir oturum açma ekranı veya 404 dönerse gerçek MCP adresini kontrol et. Kurumsal MCP ağ geçidi ayrı bir adresteyse site yöneticisinin verdiği adresi kullanıcıyla doğrula. Bu eşleşme için `connect.py` ve `project.py bind` komutlarına `--separate-endpoint` ekle. Yeni sunucuda kendi kimlik doğrulamasını kullan.

OAuth onayını kullanıcı kendi istemcisinde tamamlar. Kurulum erişim anahtarı gerektiriyorsa seçilen istemcinin kişisel güvenli kimlik bilgisi veya secret-provider mekanizmasını kullan. Anahtarı sohbete, proje ayar dosyalarına, komut satırı argümanlarına veya göreve koyma. Yorumlu/özel biçimli bir ayar dosyası yardımcıyla düzenlenemiyorsa istemcinin kendi MCP ayarlarından aynı bağlantıyı ekle. Yerel JSON/CLI kaydı bağlantı tanımıdır. Erişimi seçilen bağlantının gerçek `list_projects` ve `get_project` çağrılarıyla doğrula.

## Projeyi kaydet ve kullan

Site ve uç nokta aynı kuruluma ait olmalı. Bağlantı verilmişse liste sonucundaki `teamRef` ve `key` ile karşılaştır. Doğrulanan projenin `id`, `ref`, `name`, `teamRef` ve `key` alanlarını aşağıdaki sırayla kullan.

```sh
python3 scripts/project.py bind --workspace "KLASÖR" \
  --site "SİTE_ADRESİ" --endpoint "MCP_ADRESİ" \
  --id SAYISAL_KİMLİK --ref "TAM_REFERANS" --name "PROJE_ADI" \
  --team "TAKIM_REFERANSI" --key "PROJE_KODU" --project-url "PROJENİN_WEB_ADRESİ"
```

Ad veya kodla seçildiğinde `--project-url` isteğe bağlıdır. Git deposunda eşleme depo köküne yazılır. Git dışı çalışmada seçilen klasör kullanılır. `.itsaplan/project.json` proje kimliğini tutar. Kişisel `.config/itsaplan-tracking/workspaces` dizini o klasör için onayladığın siteyi, uç noktayı ve proje kimliğini saklar. `AGENTS.md`, `GEMINI.md` ve `CLAUDE.md` içine eklenen kısa talimat sonraki sohbetlerde takibi başlatır. Yeni istemcide de aynı proje dosyası okunur. Gerekirse o istemcinin MCP kaydı da eklenir. Başka bir projeye geçmek için yeni seçimi kullanıcıyla doğruladıktan sonra `bind` komutuna `--replace` ekle.

## Görsel kanıt

```sh
python3 scripts/evidence.py "EKRAN_GÖRÜNTÜSÜ" "dogrulama.jpg"
```

Görsel dönüşümü Pillow, ImageMagick veya macOS'teki sips ile çalışır. Görsel aracı yoksa istemcinin JPEG dışa aktarmasını %70 kaliteyle kullanabilirsin. Yüklemeden önce kanıtın ilgili görevi gösterdiğini, okunabildiğini ve paylaşılabilir olduğunu kontrol et.
