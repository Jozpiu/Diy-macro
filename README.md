# Meme Macro para Discord (ESP32 + App Desktop)

Projeto pessoal para tocar audios de meme durante chamadas no Discord com:
- botoes fisicos no ESP32
- interface digital no PC
- sincronizacao bidirecional (fisico <-> digital)

## Como funciona

1. O ESP32 detecta botoes pressionados e envia eventos via Serial USB (`PRESS <id>` / `RELEASE <id>`).
2. O app Python no PC recebe esses eventos, toca o audio do pad e atualiza a UI.
3. Quando voce clica no pad digital, o app tambem envia comando para o ESP32 (`LED <id> <0|1>`), mantendo estado sincronizado.

## Requisitos

- Windows
- Python 3.10+
- ESP32 DevKit
- Discord
- (Opcional, recomendado) VB-CABLE para rotear o audio do app para o Discord

## Instalacao

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configuracao

1. Edite `config.json`:
   - `serial_port`: porta COM do ESP32 (ex.: `COM5`)
   - `baud_rate`: igual ao firmware
   - `pads`: lista de botoes e arquivos de audio

2. Coloque seus audios na pasta `sounds/` (ou ajuste caminhos no `config.json`).

3. Grave o firmware em `esp32/esp32_soundboard.ino` no ESP32.

## Rodar

```powershell
python app.py
```

## Audio no Discord

Para os memes entrarem na chamada:

1. Instale VB-CABLE.
2. No Windows, defina "CABLE Input" como dispositivo de saida padrao (ou ajuste para o app).
3. No Discord, em Voz & Video, selecione "CABLE Output" como microfone.
4. (Opcional) Ative supressao de ruido com cuidado para nao cortar memes curtos.

## Protocolo serial

- ESP32 -> PC:
  - `PRESS <id>`
  - `RELEASE <id>`
- PC -> ESP32:
  - `LED <id> <0|1>`
  - `PING`

## Observacoes

- Uso pessoal apenas.
- Respeite leis locais e regras de servidores.
