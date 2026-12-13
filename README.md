# HackRF MeshCore
Projeto experimental de integração entre HackRF One e MeshCore.

Objetivo inicial proposto: investigar a receção e descodificação dos sinais MeshCore/LoRa no computador, antes de qualquer ensaio de transmissão.

Equipamento conhecido de projetos anteriores: duas HackRF One e computador Linux. Confirmar versões de firmware, números de série e acessórios neste projeto.

Consultar ROADMAP.md, ESTADO_ATUAL.md e DECISOES.md.

O módulo independente destina-se a enviar e receber mensagens MeshCore por LoRa. A auditoria de reutilização e compatibilidade está no [relatório da Fase 1](logs/reports/fase-1-auditoria.md). O equipamento ligado tem LNA externo e está reservado à receção. O desenvolvimento TX será validado em simulação.

## Uso na Fase 2

O [JSON inicial](config/meshcore.json) usa Portugal 433. `rx.enabled` controla a aquisição física e `tx.enabled` controla o envio simulado quando existe um destino explícito de simulação. A montagem com LNA permanece em RX. O módulo bloqueia TX físico independentemente do JSON.

Use os números de série USB completos de 32 dígitos hexadecimais em `rx.serial` e `tx.serial`. Ganhos são em dB e os campos de frequência, largura de banda, taxas de amostragem e filtro são em Hz. `bandwidth_hz` é a largura de banda LoRa e `baseband_filter_hz` é o filtro analógico do HackRF. `sync_word` está em decimal, `preamble_symbols` em símbolos e `tx_padding_samples` em amostras de banda base à taxa do modem. `explicit_header`, `payload_crc`, `invert_iq` e `ldro` configuram a PHY. Para Portugal 868, ajuste em conjunto o perfil, frequência, SF e preâmbulo de acordo com a tabela do relatório da Fase 1. Os ganhos RX iniciais são valores conservadores para o ensaio de aquisição e podem ser afinados com base em sinais medidos.

`src.meshcore_module.MeshCoreModule` expõe `start()`, `read_iq(timeout)`, `get_status()` e `stop()`. Use `stop()` num bloco `finally` para libertar o USB. `read_iq()` devolve bytes I/Q intercalados de 8 bits com sinal ou `None` em timeout. `send_iq()` está disponível em simulação explícita. Os métodos de mensagens serão integrados na Fase 4.

Para preparar as revisões e dependências fixadas, use `bash scripts/prepare-local.sh` com o `uv` e as ferramentas de compilação já disponíveis no Ubuntu. Todos os artefactos ficam em `.local/`. A compilação usa o Python do sistema e `PYTHONNOUSERSITE=1`. No Ubuntu x86_64, a importação da PHY usa estes caminhos locais:

```bash
PYTHONPATH="$PWD/.local/gr-lora-prefix/local/lib/python3.10/dist-packages" \
LD_LIBRARY_PATH="$PWD/.local/gr-lora-prefix/lib/x86_64-linux-gnu" \
/usr/bin/python3 -s -c 'from gnuradio import lora_sdr'
```

Verifique o subprocesso de protocolo e execute os testes:

```bash
/usr/bin/python3 -s -c 'from src.meshcore_protocol import check_protocol_runtime; print(check_protocol_runtime())'
/usr/bin/python3 -s -m unittest discover -s tests -v
```

Resultados e limites no [relatório da Fase 2](logs/reports/fase-2-tx-rx.md).

## Receção LoRa na Fase 3

Use o prefixo local da secção anterior e execute:

```bash
PYTHONPATH="$PWD/.local/gr-lora-prefix/local/lib/python3.10/dist-packages" \
LD_LIBRARY_PATH="$PWD/.local/gr-lora-prefix/lib/x86_64-linux-gnu" \
/usr/bin/python3 -s -m src.lora_listen --seconds 180
```

O terminal mostra UTC, conteúdo hexadecimal e estado do CRC por trama, mais o total de bytes IQ e blocos descartados. As métricas indisponíveis aparecem como `null`. O receptor centra digitalmente o perfil Portugal 433 e abre apenas a série configurada em `rx.serial`. Para testar a cadeia LoRa em memória, use os mesmos caminhos locais com `/usr/bin/python3 -s -m unittest discover -s tests -v`.

O [relatório da Fase 3](logs/reports/fase-3-lora.md) inclui as tramas recebidas.
