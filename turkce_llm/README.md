# turkce_llm — ücretsiz, Türkçe'ye özel LLM çatısı

Araştırma: [ARASTIRMA.md](ARASTIRMA.md). Saf PyTorch + `tokenizers`; ücretli API yok.

```
pip install -r requirements.txt            # python -m turkce_llm ... (bu klasörden)
python -m turkce_llm tokenizer --kaynak wiki --sozluk 32000 --cikti runs/tok            # morfolojili BPE
python -m turkce_llm tokenizer --kaynak wiki --cikti runs/tok_duz --morfolojisiz         # A/B için
python -m turkce_llm veri --kaynak wiki fineweb2 --tok runs/tok --cikti runs/veri --belge 200000
python -m turkce_llm egit --boyut mini --tok runs/tok --veri runs/veri --cikti runs/mini   # Colab/Kaggle ücretsiz GPU
python -m turkce_llm sft --ck runs/mini/son.pt --tok runs/tok --jsonl sohbet.jsonl --cikti runs/mini/sft.pt
python -m turkce_llm uret --ck runs/mini/son.pt --tok runs/tok --istem "Türkiye'nin başkenti"
python -m turkce_llm degerlendir --ck runs/mini/son.pt --tok runs/tok --veri runs/veri
```
SFT verisi: her satır `{"mesajlar":[{"rol":"kullanici","icerik":"..."},{"rol":"asistan","icerik":"..."}]}`.

| Modül | İş |
|---|---|
| `dilbilgisi.py` | İ/ı küçültme, ünlü uyumu, ek üretimi, kök/ek ön-bölme |
| `tokenizer.py` | biçimbirim-bilinçli, kayıpsız BPE + fertility ölçümü |
| `model.py` | Llama-3 tarzı model (RoPE, GQA, SwiGLU, KV önbellek) |
| `veri.py` | HF akışı, temizlik, tekilleştirme, `.bin` |
| `egitim.py` | AdamW β=(0.9,0.95), cosine/WSD, z-loss, devam |
| `lora.py` | LoRA + sohbet SFT |
| `degerlendir.py` | ppl, ünlü uyumu minimal-çift sınaması |

**Durum:** kod yazıldı, sözdizimi derlendi; **uçtan uca test henüz yapılmadı** (torch bu ortamda kurulu değil). Bilinen riskler: `ekleri_bol` sezgiseldir (yanlış bölme olabilir; sık-sözcük listesi bunu azaltır), `Split` ayracı + ByteLevel birleşimi tokenizer testinde doğrulanmalı.
