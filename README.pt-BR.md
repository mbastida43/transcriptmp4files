# Free Transcription MP4

[![English](https://img.shields.io/badge/lang-EN-blue?style=for-the-badge)](README.md)
[![Português](https://img.shields.io/badge/lang-PT-green?style=for-the-badge)](README.pt-BR.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow?style=for-the-badge)](LICENSE)
[![Website](https://img.shields.io/badge/site-GitHub%20Pages-6ee7b7?style=for-the-badge)](https://mbastida43.github.io/transcriptmp4files/)

Transforme vídeos MP4 em texto (**TXT**) e legendas (**SRT**), **100% local e grátis**. Nada sai do seu computador: a extração de áudio usa o `ffmpeg` e a transcrição usa o [whisper.cpp](https://github.com/ggml-org/whisper.cpp) com modelos GGML, o mesmo stack do [OpenWhispr](https://github.com/OpenWhispr/openwhispr).

O app inteiro são dois arquivos: `server.py` (só biblioteca padrão do Python, sem `pip install`) e `index.html` (a interface web).

![Free Transcription MP4](docs/screenshot-pt.png)

---

## Como funciona

```
 Navegador (index.html)                    server.py (localhost:8000)
 ──────────────────────                    ──────────────────────────
 1. Escolha / arraste .mp4 ─ POST /convert ▶ salva MP4 → ffmpeg → MP3 (mono, 128k)
                       ◀── progresso % ───  apaga o MP4, devolve o id do job
 2. Clique "Transcrever" ─ POST /transcribe ▶ MP3 → WAV 16 kHz → whisper-cli
                       ◀── progresso % ───  grava .txt e .srt
 3. Download           ── GET /file ──────▶ MP3 / TXT / SRT
```

**Etapa 1 — MP4 para MP3.** O vídeo é enviado ao servidor local (máx. **2 GB**), convertido para MP3 mono com o `ffmpeg`, e o MP4 original é apagado. O progresso aparece ao vivo na barra.

**Etapa 2 — Transcrição.** O MP3 é convertido para WAV mono 16 kHz (formato que o whisper.cpp exige) e passado ao `whisper-cli` usando todos os núcleos da CPU. O progresso aparece ao vivo, com o tempo restante estimado (calculado pelo ritmo real da transcrição) e o tempo total ao terminar.

**Etapa 3 — Download.** O texto aparece na página e pode ser baixado em TXT ou SRT. O MP3 intermediário também pode ser baixado.

### Opções (menu ⚙)

| Opção | O que faz |
|---|---|
| **Modelo Whisper** | `tiny`, `base`, `small`, `medium` (padrão), `large`, `large-q5`, `turbo`, `turbo-q5`, cada um com nota de precisão em ★ e velocidade (ex.: `★★★★☆ Medium · Alta precisão · Lento · 1.5GB · recomendado`). Cada modelo é baixado na primeira vez que for escolhido (✓ = já baixado). |
| **Idioma do áudio** | Detecção automática ou um de ~70 idiomas. Definir o idioma deixa mais rápido e preciso. |
| **Traduzir para inglês** | Gera a tradução em inglês em vez do idioma original (`-tr`). |
| **Dicionário personalizado** | Nomes e termos técnicos separados por vírgula (máx. 500 caracteres). Enviado ao Whisper como prompt para melhorar a grafia. |

As opções e o idioma da interface (botões **EN / PT** no topo, inglês por padrão) ficam salvos no navegador (`localStorage`).

### Primeira execução

Na primeira vez, o `server.py` automaticamente:

1. Verifica se o `ffmpeg` está no `PATH` (encerra com a dica de instalação se não estiver).
2. **Windows:** baixa os binários do whisper.cpp (release `b5907`, `whisper-bin-x64.zip`) para `./bin`.
3. Baixa o modelo padrão (`medium`, ~1,5 GB, então a primeira inicialização leva alguns minutos) do Hugging Face para `~/.cache/openwhispr/whisper-models/`. É a mesma pasta do OpenWhispr: quem já usa o app não baixa de novo.

---

## Requisitos

### Sistema operacional

| SO | Suporte |
|---|---|
| **Windows 10/11 x64** | Completo. O whisper.cpp é baixado automaticamente. |
| **macOS** | Manual: instale o whisper.cpp (`brew install whisper-cpp`) e coloque/crie um link do binário `whisper-cli` dentro de `./bin` (subpastas funcionam). |
| **Linux** | Manual: compile o whisper.cpp ([instruções](https://github.com/ggml-org/whisper.cpp#quick-start)) e coloque o `whisper-cli` dentro de `./bin`, com permissão de execução (`chmod +x`). |

### Software

| Requisito | Versão | Observações |
|---|---|---|
| **Python** | **3.8 ou mais recente** | Só biblioteca padrão, nenhum pacote para instalar. Verifique com `python --version`. |
| **ffmpeg + ffprobe** | qualquer recente | Precisam estar no `PATH`. O `ffprobe` (vem junto com o ffmpeg) calcula a % de progresso. |
| **Navegador moderno** | Chrome, Edge, Firefox, Safari | Precisa de suporte a streaming no `fetch` (qualquer navegador dos últimos anos). |
| **Microsoft Visual C++ Redistributable** | 2015–2022 x64 | Só no Windows, se o `whisper-cli.exe` não abrir por falta de DLL. |

Instalando o ffmpeg:

```bash
# Windows
winget install Gyan.FFmpeg
# macOS
brew install ffmpeg
# Debian / Ubuntu
sudo apt install ffmpeg
```

> Depois de instalar o ffmpeg no Windows, abra um terminal **novo** para o `PATH` atualizar.

### Hardware

A transcrição roda na **CPU**. Disco e RAM dependem do modelo:

| Modelo | Download / disco | RAM (aprox.) | Velocidade / qualidade |
|---|---|---|---|
| tiny | 75 MB | ~0,4 GB | mais rápido, menor qualidade |
| base | 142 MB | ~0,5 GB | equilíbrio |
| small | 466 MB | ~1 GB | melhor qualidade, mais lento |
| medium | 1,5 GB | ~2,5 GB | alta qualidade, mais lento (**padrão / recomendado**) |
| large | 3 GB | ~4,5 GB | melhor qualidade, o mais lento |
| large-q5 | 1,1 GB | ~2 GB | Large com 1/3 do download |
| turbo | 1,6 GB | ~2,5 GB | rápido com boa qualidade |
| turbo-q5 | 574 MB | ~1,2 GB | Turbo com 1/3 do download |

Considere também:

- **Espaço temporário em disco:** mais ou menos o tamanho do MP4 durante o envio, mais o MP3/WAV (vídeo de 1 h ≈ 60 MB de MP3 + ~115 MB de WAV). Os arquivos ficam na pasta temporária do sistema (`%TEMP%\free-transcription-mp4` no Windows, `/tmp/free-transcription-mp4` no Linux/macOS).
- **CPU:** qualquer CPU x64 serve; mais núcleos = mais rápido (todos são usados). Como referência, numa CPU moderna de 4–8 núcleos o `base` transcreve mais rápido que o tempo real e o `medium` leva mais ou menos a duração do vídeo.
- **Internet:** só na primeira execução (binários) e na primeira vez que cada modelo é escolhido. Depois funciona totalmente offline.

---

## Instalação e uso

```bash
git clone https://github.com/mbastida43/transcriptmp4files.git
cd transcriptmp4files
python server.py
```

Depois abra **http://localhost:8000** no navegador.

1. Arraste um `.mp4` para a página (ou clique para escolher) e aguarde a Etapa 1.
2. Se quiser, ajuste as opções no menu ⚙.
3. Clique em **Transcrever** e aguarde a Etapa 2.
4. Baixe o **TXT** ou **SRT** (ou o MP3).

### Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `PORT` | `8000` | Porta do servidor. |
| `WHISPER_MODEL` | `medium` | Modelo baixado ao iniciar e usado quando a interface não enviar nenhum. |

```bash
# Windows (PowerShell)
$env:PORT=9000; $env:WHISPER_MODEL="small"; python server.py
# macOS / Linux
PORT=9000 WHISPER_MODEL=small python server.py
```

---

## Privacidade e segurança

- O servidor escuta só em `127.0.0.1`: não é acessível por outras máquinas da rede.
- Nenhum áudio ou texto é enviado para serviços externos. O único acesso à rede é o download do whisper.cpp e dos modelos.
- Os ids dos jobs são UUIDs validados em toda requisição (bloqueia path traversal).

## Solução de problemas

| Problema | Solução |
|---|---|
| `ffmpeg not found in PATH` | Instale o ffmpeg (veja acima) e abra um terminal novo. |
| `Not on Windows: install whisper.cpp...` | No macOS/Linux, coloque o `whisper-cli` em `./bin` (veja Requisitos). |
| `whisper-cli.exe` não abre (falta DLL) | Instale o Visual C++ Redistributable x64. |
| "falha ao baixar o modelo" | Sem internet ou Hugging Face fora do ar; verifique a conexão e tente de novo. |
| Progresso parado em 0% na Etapa 2 | O modelo está sendo baixado no primeiro uso; veja o terminal. |
| "arquivo vazio ou maior que 2 GB" | O arquivo passou do limite de 2 GB; corte ou comprima o vídeo. |
| Porta 8000 já em uso | Use outra porta: `PORT=9000`. |
| Pasta temporária crescendo | MP3/TXT/SRT de jobs anteriores ficam na pasta temporária; apague quando quiser. |

## Estrutura do projeto

```
server.py   servidor HTTP local, orquestra ffmpeg + whisper.cpp
index.html  interface web (3 etapas, menu de opções, barras de progresso)
bin/        binários do whisper.cpp (criado automaticamente, ignorado pelo git)
```

## Créditos

- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT) — motor de transcrição
- [OpenWhispr](https://github.com/OpenWhispr/openwhispr) (MIT) — listas de modelos e idiomas, pasta de modelos
- [FFmpeg](https://ffmpeg.org) — conversão de áudio

## Licença

[MIT](LICENSE) © 2026 Marlon Bastida
