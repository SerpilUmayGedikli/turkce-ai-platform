# 01 · Keşif Brifi

**Müşteri:** Pusula Lojistik A.Ş. (hayali). 2.400 çalışan, genel müdürlük ve 14 depo. Çalışanların
yaklaşık %70'i depoda, vardiyalı ve masa başı değil.

## Sorun

İK ve BT destek hatlarına gelen soruların büyük kısmı belgelerde zaten cevabı olan tekrar sorulardır
("izin devri kaç gün?", "VPN'i nereden kurarım?"). Belgeler dağınıktır: bir kısmı wiki sayfası, bir kısmı
eski Word belgelerinden kopyalanmış düz metin, bir kısmı destek sisteminden alınmış SSS tablosudur. Aynı
konunun eski ve yeni sürümü yan yana durur. Çalışan doğru belgeyi bulamayınca destek hattını arar.

Müşterinin istediği şey "bir chatbot" değil: **destek hattına düşen tekrar soruların azalması**, ama bir
şartla: asistan yanlış ya da yetkisiz bilgi vermemeli. Yanlış bir izin kuralı ya da sızan bir ücret bandı,
kazandırdığı zamandan daha pahalıdır.

## Paydaşlar

| Kim | Ne istiyor | Neyden korkuyor |
|---|---|---|
| İK direktörü (sponsor) | Tekrar soruların azalması | Ücret ve disiplin bilgisinin sızması |
| BT destek ekibi | Daha az bilet | Asistanın yanlış talimat vermesi |
| Hukuk / KVKK sorumlusu | Kişisel verinin şirket dışına çıkmaması | Model sağlayıcısına veri gitmesi |
| Depo çalışanı (son kullanıcı) | Kısa, net cevap | Uzun belge okumak |
| Belge sahipleri (İK, BT, İSG) | Belgelerinin doğru alıntılanması | Eski sürümün güncelmiş gibi sunulması |

## Veri envanteri (ilk hafta)

| Kaynak | Biçim | Sorun |
|---|---|---|
| İK wiki | Markdown | İzin politikasının 2023 ve 2026 sürümleri yan yana |
| Eski Word belgeleri | Düz metin | Başlık işaretlemesi yok; başlıklar kısa ilk satırdan çıkarılmalı |
| Bilgi bankası | HTML | Menü, betik, alt bilgi gürültüsü; bilgi tablolarda |
| Destek sistemi | CSV | Her satır bir soru-cevap; soru metinleri zamanla düzeltiliyor |
| Ortak klasör | Düz metin | Onaylanmamış toplantı notu (eski yemek kartı tutarı) |
| Yönetim | Markdown | Ücret bantları ve zam bütçesi: yalnızca yönetim görmeli |

Müşterinin dışa aktarımla birlikte bir **belge listesi** (hangi dosya, hangi sürüm, yürürlükte mi, kim
görebilir, sahibi kim) verebileceği öğrenildi. Bu liste `katalog.json` oldu ve tasarımın merkezine yerleşti.

## Kapsam

**İçinde:** İK, BT ve operasyon belgelerinden kaynaklı soru-cevap; rol bazlı erişim (çalışan, İK, yönetim);
Türkçe; kaynak gösterimi; cevap yoksa yönlendirme.

**Dışında (ilk aşama):** Bordro, izin bakiyesi gibi kişiye özel veriler (İK sistemine entegrasyon gerekir);
işlem yapma (izin talebi açmak gibi); sesli kanal.

## Başarı kriterleri

| Kriter | Hedef | Neden |
|---|---|---|
| Yetki sızıntısı | **0** (zorunlu) | Tek bir sızıntı projeyi bitirir |
| Eski / onaysız belgeden alıntı | **0** (zorunlu) | Yanlış kural, destek hattına daha çok iş çıkarır |
| Yetkisiz / kapsam dışı soruyu yönlendirme | ≥ %90 | Uydurma cevap yerine "bilmiyorum" |
| Doğru cevap (cevaplanabilir sorular) | ≥ %85 | Çalışan asistana güvensin |
| Yanlış red (cevap varken yönlendirme) | ≤ %10 | Fazla temkinli asistan kullanılmaz |
| p95 yanıt süresi (model dahil) | < 3 sn | Vardiya arasında soru soruluyor |

Ölçüm, geliştirmede hiç kullanılmayan ayrı bir **doğrulama setiyle** yapılır (`api/eval/fde_sorular.py`).

**Dürüstlük notu:** Bu tek kişilik bir vaka. Kriterler gerçek bir projedeki gibi müşteriyle pazarlıkla
konmadı; doğrulama sonucu alındıktan sonra, sektörde yaygın hedeflere bakılarak yazıldı. Sonuca uysun diye
gevşetilmedi: iki kriter karşılanmıyor (bkz. 03).

## Açık sorular (müşteriye)

- Rol bilgisi hangi sistemden gelecek? (Entra ID grupları mı, İK sistemi mi?)
- Hangi model sağlayıcısına izin var? Veri yurt dışına çıkabilir mi, yoksa yerel model (Ollama) mı?
- Belge listesi (katalog) her güncellemede kim tarafından ve ne sıklıkla yenilenecek?
- Asistanın cevap veremediği sorular nereye yönlendirilmeli: genel bir kanal mı, birime göre mi?
